"""Lectura y limpieza de los ficheros de un cliente.

Lee el historial de transacciones de Airbnb (en español o inglés, con coma o punto y coma),
las tablas de configuración y la hoja de gastos, y devuelve tablas limpias listas para cargar.
Los datos personales de los huéspedes (nombre) se eliminan aquí y nunca llegan a la base de datos.
"""
from __future__ import annotations

import csv
import logging
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

log = logging.getLogger("rentalytica.ingesta")


class ErrorDeDatos(Exception):
    """Un fichero no tiene el formato esperado. No se carga nada hasta corregirlo."""


# Nombre de columna en el CSV -> nombre interno. Se buscan por nombre, nunca por posición.
COLUMNAS = {
    "es": {
        "Fecha": "fecha_pago", "Tipo": "tipo", "Código de confirmación": "codigo",
        "Fecha de inicio": "fecha_inicio", "Fecha de finalización": "fecha_fin", "Noches": "noches",
        "Anuncio": "anuncio", "Detalles": "detalles", "Moneda": "moneda", "Importe": "importe",
        "Pagado": "pagado", "Tarifa de servicio": "tarifa_servicio", "Tarifa de limpieza": "tarifa_limpieza",
        "Ingresos brutos": "ingresos_brutos",
    },
    "en": {
        "Date": "fecha_pago", "Type": "tipo", "Confirmation Code": "codigo",
        "Start date": "fecha_inicio", "End date": "fecha_fin", "Nights": "noches",
        "Listing": "anuncio", "Details": "detalles", "Currency": "moneda", "Amount": "importe",
        "Paid out": "pagado", "Service fee": "tarifa_servicio", "Cleaning fee": "tarifa_limpieza",
        "Gross earnings": "ingresos_brutos",
    },
}
# Columnas que pueden traer datos personales y se descartan siempre
COLUMNAS_PERSONALES = {"Huésped", "Guest"}

TIPOS = {
    "Reserva": "reserva", "Reservation": "reserva",
    "Ajuste de resolución": "ajuste", "Resolution Adjustment": "ajuste",
    "Pago": "pago", "Payout": "pago",
}
NUMERICAS = ["importe", "pagado", "tarifa_servicio", "tarifa_limpieza", "ingresos_brutos"]
FECHAS = ["fecha_pago", "fecha_inicio", "fecha_fin"]


def _detectar_formato(ruta: Path) -> tuple[str, str]:
    """Devuelve (separador, decimal). Excel en español guarda con ';' y coma decimal."""
    with open(ruta, encoding="utf-8-sig") as f:
        cabecera = f.readline()
    sep = ";" if cabecera.count(";") > cabecera.count(",") else ","
    return sep, ("," if sep == ";" else ".")


def leer_transacciones(ruta: Path) -> pd.DataFrame:
    sep, dec = _detectar_formato(ruta)
    df = pd.read_csv(ruta, sep=sep, dtype=str, encoding="utf-8-sig", keep_default_na=False)
    df.columns = [c.strip() for c in df.columns]

    idioma = "es" if "Fecha" in df.columns else "en" if "Date" in df.columns else None
    if idioma is None:
        raise ErrorDeDatos(f"{ruta.name}: no reconozco las cabeceras (ni español ni inglés).")
    mapa = COLUMNAS[idioma]
    faltan = [c for c in mapa if c not in df.columns]
    if faltan:
        raise ErrorDeDatos(f"{ruta.name}: faltan columnas obligatorias: {', '.join(faltan)}. "
                           "Pide al cliente que exporte de nuevo el informe completo.")

    df = df[[c for c in df.columns if c not in COLUMNAS_PERSONALES]]
    df = df[list(mapa)].rename(columns=mapa)

    desconocidos = sorted(set(df["tipo"]) - set(TIPOS))
    if desconocidos:
        raise ErrorDeDatos(f"{ruta.name}: tipos de línea desconocidos: {desconocidos}. Revisa cómo tratarlos.")
    df["tipo"] = df["tipo"].map(TIPOS)

    for c in NUMERICAS:
        v = df[c].str.strip()
        if dec == ",":
            v = v.str.replace(".", "", regex=False).str.replace(",", ".", regex=False)
        df[c] = pd.to_numeric(v.replace("", None), errors="raise")
    formato = "%d/%m/%Y" if idioma == "es" else "%m/%d/%Y"
    for c in FECHAS:
        df[c] = pd.to_datetime(df[c].replace("", None), format=formato).dt.date
    df["noches"] = pd.to_numeric(df["noches"].replace("", None)).astype("Int64")

    monedas = set(df["moneda"]) - {"", "EUR"}
    if monedas:
        raise ErrorDeDatos(f"{ruta.name}: hay importes en otra moneda ({monedas}). Solo se admite EUR.")

    df["mes_pago"] = pd.to_datetime(df["fecha_pago"]).dt.strftime("%Y-%m")
    df["fichero"] = ruta.name
    df["idioma"] = idioma
    return df.drop(columns=["moneda"])


def leer_carpeta_cliente(carpeta: Path) -> dict[str, pd.DataFrame]:
    """Lee toda la carpeta de un cliente: airbnb/*.csv, config/, gastos/."""
    carpeta = Path(carpeta)
    ficheros = sorted((carpeta / "airbnb").glob("*.csv"))
    if not ficheros:
        raise ErrorDeDatos(f"No hay CSV en {carpeta / 'airbnb'}")

    trans = pd.concat([leer_transacciones(f) for f in ficheros], ignore_index=True)
    clave = [c for c in trans.columns if c != "fichero"]
    n = len(trans)
    trans = trans.drop_duplicates(subset=clave, keep="first").reset_index(drop=True)
    if len(trans) < n:
        log.warning("Eliminadas %d filas duplicadas en los CSV de Airbnb.", n - len(trans))

    # ---- configuración
    prop = pd.read_csv(carpeta / "config" / "propietarios.csv", dtype=str, keep_default_na=False)
    prop["comision_pct"] = pd.to_numeric(prop["comision_pct"])
    for col, validos in {"base_comision": {"alojamiento", "total"}, "limpieza_para": {"gestor", "propietario"},
                         "iva_comision": {"si", "no"}}.items():
        malos = set(prop[col]) - validos
        if malos:
            raise ErrorDeDatos(f"propietarios.csv: valores no válidos en {col}: {malos}")
    prop = prop[["propietario_id", "nombre", "email", "comision_pct", "base_comision", "limpieza_para",
                 "iva_comision"]]

    pisos = pd.read_csv(carpeta / "config" / "pisos.csv", dtype=str, keep_default_na=False)
    pisos["fecha_alta"] = pd.to_datetime(pisos["fecha_alta"]).dt.date
    sin_dueno = set(pisos["propietario_id"]) - set(prop["propietario_id"])
    if sin_dueno:
        raise ErrorDeDatos(f"pisos.csv: propietarios que no existen en propietarios.csv: {sin_dueno}")

    # Un piso puede aparecer con varios títulos de anuncio (si se renombró): alias separados por '|'
    alias = []
    for _, p in pisos.iterrows():
        nombres = [p["anuncio_airbnb"]] + [a.strip() for a in p.get("alias_anuncio", "").split("|") if a.strip()]
        alias += [{"piso_id": p["piso_id"], "anuncio": a} for a in nombres]
    alias = pd.DataFrame(alias).drop_duplicates()
    repetidos = alias[alias.duplicated("anuncio", keep=False)]
    if len(repetidos):
        raise ErrorDeDatos(f"pisos.csv: el mismo anuncio está asignado a varios pisos: {set(repetidos['anuncio'])}")

    lineas = trans[trans["tipo"] != "pago"]
    sin_piso = sorted(set(lineas["anuncio"]) - set(alias["anuncio"]))
    if sin_piso:
        raise ErrorDeDatos("Anuncios del CSV que no están en pisos.csv (añádelos o ponlos como alias): "
                           + "; ".join(sin_piso))

    pisos = pisos[["piso_id", "propietario_id", "nombre_interno", "ciudad", "barrio", "fecha_alta"]]

    # ---- gastos
    fg = sorted((carpeta / "gastos").glob("*.csv")) if (carpeta / "gastos").exists() else []
    if fg:
        gastos = pd.concat([pd.read_csv(f, dtype=str, keep_default_na=False) for f in fg], ignore_index=True)
        gastos["importe"] = pd.to_numeric(gastos["importe"])
        gastos["fecha"] = pd.to_datetime(gastos["fecha"]).dt.date
        gastos["mes"] = pd.to_datetime(gastos["fecha"]).dt.strftime("%Y-%m")
        malos = set(gastos["a_cargo_de"]) - {"propietario", "gestor"}
        if malos:
            raise ErrorDeDatos(f"gastos: valores no válidos en a_cargo_de: {malos}")
        desconocidos = set(gastos["piso_id"]) - set(pisos["piso_id"])
        if desconocidos:
            raise ErrorDeDatos(f"gastos: pisos que no existen en pisos.csv: {desconocidos}")
        gastos = gastos[["gasto_id", "fecha", "mes", "piso_id", "concepto", "importe", "a_cargo_de"]]
    else:
        gastos = pd.DataFrame({"gasto_id": pd.Series(dtype=str), "fecha": pd.Series(dtype="object"),
                               "mes": pd.Series(dtype=str), "piso_id": pd.Series(dtype=str),
                               "concepto": pd.Series(dtype=str), "importe": pd.Series(dtype=float),
                               "a_cargo_de": pd.Series(dtype=str)})

    return {"raw_transacciones": trans, "raw_propietarios": prop, "raw_pisos": pisos,
            "raw_pisos_alias": alias, "raw_gastos": gastos, "raw_calendario": calendario()}


def calendario(desde: date = date(2024, 1, 1), hasta: date = date(2030, 12, 31)) -> pd.DataFrame:
    """Una fila por día. Evita depender de funciones de fechas distintas en cada base de datos."""
    dias = []
    d = desde
    while d <= hasta:
        dias.append(d)
        d += timedelta(days=1)
    cal = pd.DataFrame({"fecha": dias})
    s = pd.to_datetime(cal["fecha"])
    cal["mes"] = s.dt.strftime("%Y-%m")
    cal["primer_dia_mes"] = s.dt.to_period("M").dt.start_time.dt.date
    cal["ultimo_dia_mes"] = s.dt.to_period("M").dt.end_time.dt.date
    return cal
