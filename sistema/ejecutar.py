"""Ejecuta el proceso completo de un cliente: ingesta -> dbt (modelos + tests) -> exportación.

Ejemplos:
    python ejecutar.py --cliente gestor_a --datos ../03_Datos_de_prueba/csv_prueba/gestor_A_malaga_es
    python ejecutar.py --cliente gestor_a --datos datos/clientes/gestor_a --destino prod
    python ejecutar.py --cliente gestor_a --datos ... --informes 2026-10 --gestor "Costa Gestión" --logo logo.png

--destino dev   -> DuckDB local (por defecto, gratis, sin cuentas)
--destino prod  -> BigQuery sandbox (necesita GCP_PROJECT y GCP_KEYFILE, ver README)
"""
from __future__ import annotations

import argparse
import logging
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ))

from ingesta.lector_airbnb import ErrorDeDatos, leer_carpeta_cliente  # noqa: E402
from ingesta import destinos  # noqa: E402

logging.basicConfig(level=logging.INFO, format="%(levelname)-7s %(message)s")
log = logging.getLogger("rentalytica")


def cargar_env() -> None:
    """Lee el archivo .env (si existe) sin depender de librerías externas."""
    f = RAIZ / ".env"
    if not f.exists():
        return
    for linea in f.read_text(encoding="utf-8").splitlines():
        linea = linea.strip()
        if linea and not linea.startswith("#") and "=" in linea:
            k, v = linea.split("=", 1)
            if v.strip():
                os.environ.setdefault(k.strip(), v.strip().strip('"'))


def ruta_duckdb() -> Path:
    return Path(os.environ.get("RENTALYTICA_DUCKDB", RAIZ / "datos" / "rentalytica.duckdb")).resolve()


def comprobar_entorno(destino: str) -> None:
    if destino == "prod":
        faltan = [v for v in ("GCP_PROJECT", "GCP_KEYFILE") if not os.environ.get(v)]
        if faltan:
            sys.exit(f"Faltan variables de entorno para BigQuery: {', '.join(faltan)}. Mira el README.")


def ejecutar_dbt(cliente: str, destino: str) -> None:
    dbt = shutil.which("dbt")
    if not dbt:
        sys.exit("No encuentro dbt. Activa el entorno virtual e instala requirements.txt.")
    env = dict(os.environ, RENTALYTICA_DUCKDB=str(ruta_duckdb()))
    cmd = [dbt, "build", "--project-dir", str(RAIZ / "dbt"), "--profiles-dir", str(RAIZ / "dbt"),
           "--target", destino, "--vars", f"{{cliente: {cliente}}}"]
    log.info("dbt build (%s, %s)", cliente, destino)
    r = subprocess.run(cmd, env=env)
    if r.returncode != 0:
        sys.exit("dbt ha fallado: revisa el error de arriba. No se han generado resultados.")


def exportar(cliente: str, destino: str, salida: Path) -> None:
    salida.mkdir(parents=True, exist_ok=True)
    if destino == "dev":
        esquema = f'"{cliente}"'
    else:
        esquema = f"`{os.environ['GCP_PROJECT']}.{cliente}`"
    liq = destinos.consulta(f"select * from {esquema}.liquidaciones_mensuales order by mes, propietario_id",
                            destino, ruta_duckdb())
    met = destinos.consulta(f"select * from {esquema}.metricas_piso_mes order by mes, piso_id",
                            destino, ruta_duckdb())
    for mes, df in liq.groupby("mes"):
        df.to_csv(salida / f"liquidaciones_{mes}.csv", index=False)
    for mes, df in met.groupby("mes"):
        df.to_csv(salida / f"metricas_piso_{mes}.csv", index=False)
    log.info("Resultados en %s", salida)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cliente", required=True, help="identificador: minúsculas, números y _ (ej. gestor_a)")
    ap.add_argument("--datos", required=True, help="carpeta del cliente con airbnb/, config/ y gastos/")
    ap.add_argument("--destino", choices=["dev", "prod"], default="dev")
    ap.add_argument("--salida", help="carpeta para los CSV de resultados (por defecto salidas/<cliente>)")
    ap.add_argument("--informes", metavar="AAAA-MM", help="genera también el PDF de cada propietario para ese mes")
    ap.add_argument("--gestor", default="Tu gestora", help="nombre de la gestora que firma los informes")
    ap.add_argument("--logo", help="PNG con el logo de la gestora para los informes (opcional)")
    a = ap.parse_args()
    cargar_env()

    if not re.fullmatch(r"[a-z][a-z0-9_]{1,40}", a.cliente):
        sys.exit("--cliente: usa minúsculas, números y _ (ej. gestor_a)")
    comprobar_entorno(a.destino)

    try:
        tablas = leer_carpeta_cliente(Path(a.datos))
    except ErrorDeDatos as e:
        sys.exit(f"ERROR EN LOS DATOS, no se ha cargado nada:\n  {e}")

    esquema_crudo = f"{a.cliente}_raw"
    if a.destino == "dev":
        ruta_duckdb().parent.mkdir(parents=True, exist_ok=True)
        destinos.escribir_duckdb(tablas, esquema_crudo, ruta_duckdb())
    else:
        destinos.escribir_bigquery(tablas, esquema_crudo)

    ejecutar_dbt(a.cliente, a.destino)
    salida = Path(a.salida) if a.salida else RAIZ / "salidas" / a.cliente
    exportar(a.cliente, a.destino, salida)
    if a.informes:
        from informes.informe_propietario import generar
        pdfs = generar(a.cliente, a.informes, a.destino, ruta_duckdb(), salida / "informes" / a.informes,
                       a.gestor, a.logo)
        log.info("%d informes PDF en %s", len(pdfs), salida / "informes" / a.informes)
    log.info("Listo.")


if __name__ == "__main__":
    main()
