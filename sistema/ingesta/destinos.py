"""Escritura de las tablas en la base de datos: DuckDB (desarrollo) o BigQuery (producción).

BigQuery se usa en modo SANDBOX (proyecto sin cuenta de facturación): Google no puede cobrar nada.
Por eso aquí solo se usan trabajos de carga (gratuitos y permitidos en el sandbox) y nunca
INSERT/UPDATE/DELETE ni streaming. Cada tabla se borra y se vuelve a crear en cada carga: así
su caducidad de 60 días del sandbox se renueva sola en cada ejecución.
"""
from __future__ import annotations

import logging
import os
from pathlib import Path

import pandas as pd

log = logging.getLogger("rentalytica.ingesta")

# Tope de seguridad para cualquier consulta lanzada desde Python (1 GB). Una consulta que
# necesite leer más falla antes de ejecutarse, en lugar de procesar datos.
MAX_BYTES_CONSULTA = 1_000_000_000


def escribir_duckdb(tablas: dict[str, pd.DataFrame], esquema: str, ruta_db: str | Path) -> None:
    import duckdb

    con = duckdb.connect(str(ruta_db))
    con.execute(f'create schema if not exists "{esquema}"')
    for nombre, df in tablas.items():
        con.register("_df", df)
        con.execute(f'create or replace table "{esquema}"."{nombre}" as select * from _df')
        con.unregister("_df")
        log.info("DuckDB  %s.%s  (%d filas)", esquema, nombre, len(df))
    con.close()


def cliente_bigquery():
    from google.cloud import bigquery
    from google.oauth2 import service_account

    proyecto = os.environ["GCP_PROJECT"]
    clave = os.environ.get("GCP_KEYFILE")
    cred = service_account.Credentials.from_service_account_file(clave) if clave else None
    return bigquery.Client(project=proyecto, credentials=cred, location="EU")


# Tipos explícitos en BigQuery (así una tabla vacía, como unos gastos sin filas, también se carga bien)
ESQUEMAS = {
    "raw_transacciones": {"fecha_pago": "DATE", "tipo": "STRING", "codigo": "STRING", "fecha_inicio": "DATE",
                          "fecha_fin": "DATE", "noches": "INT64", "anuncio": "STRING", "detalles": "STRING",
                          "importe": "FLOAT64", "pagado": "FLOAT64", "tarifa_servicio": "FLOAT64",
                          "tarifa_limpieza": "FLOAT64", "ingresos_brutos": "FLOAT64", "mes_pago": "STRING",
                          "fichero": "STRING", "idioma": "STRING"},
    "raw_propietarios": {"propietario_id": "STRING", "nombre": "STRING", "email": "STRING",
                         "comision_pct": "FLOAT64", "base_comision": "STRING", "limpieza_para": "STRING",
                         "iva_comision": "STRING"},
    "raw_pisos": {"piso_id": "STRING", "propietario_id": "STRING", "nombre_interno": "STRING",
                  "ciudad": "STRING", "barrio": "STRING", "fecha_alta": "DATE"},
    "raw_pisos_alias": {"piso_id": "STRING", "anuncio": "STRING"},
    "raw_gastos": {"gasto_id": "STRING", "fecha": "DATE", "mes": "STRING", "piso_id": "STRING",
                   "concepto": "STRING", "importe": "FLOAT64", "a_cargo_de": "STRING"},
    "raw_calendario": {"fecha": "DATE", "mes": "STRING", "primer_dia_mes": "DATE", "ultimo_dia_mes": "DATE"},
}


def escribir_bigquery(tablas: dict[str, pd.DataFrame], dataset: str) -> None:
    from google.cloud import bigquery

    bq = cliente_bigquery()
    ds = bigquery.Dataset(f"{bq.project}.{dataset}")
    ds.location = "EU"
    bq.create_dataset(ds, exists_ok=True)
    for nombre, df in tablas.items():
        tabla = f"{bq.project}.{dataset}.{nombre}"
        bq.delete_table(tabla, not_found_ok=True)          # recrear = caducidad renovada
        tipos = ESQUEMAS[nombre]
        df = df[list(tipos)]
        cfg = bigquery.LoadJobConfig(
            write_disposition="WRITE_EMPTY",
            schema=[bigquery.SchemaField(c, t) for c, t in tipos.items()])
        job = bq.load_table_from_dataframe(df, tabla, job_config=cfg)
        job.result()
        log.info("BigQuery %s  (%d filas)", tabla, len(df))


def consulta(sql: str, destino: str, ruta_db: str | Path | None = None) -> pd.DataFrame:
    """Lanza una consulta de lectura en el destino elegido y devuelve un DataFrame."""
    if destino == "dev":
        import duckdb
        con = duckdb.connect(str(ruta_db), read_only=True)
        try:
            return con.execute(sql).df()
        finally:
            con.close()
    from google.cloud import bigquery
    bq = cliente_bigquery()
    cfg = bigquery.QueryJobConfig(maximum_bytes_billed=MAX_BYTES_CONSULTA, use_legacy_sql=False)
    return bq.query(sql, job_config=cfg).to_dataframe()
