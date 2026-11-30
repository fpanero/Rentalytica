"""Informe mensual en PDF para cada propietario.

Lee las tablas que ya ha calculado dbt (liquidaciones_mensuales, metricas_piso_mes, stg_gastos)
y genera un PDF por propietario. No calcula dinero por su cuenta: todos los importes salen del
modelo validado, y el informe comprueba que las líneas suman exactamente el neto antes de escribir.

Uso directo:
    python -m informes.informe_propietario --cliente gestor_a --mes 2026-10 --gestor "Costa Gestión"
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

import pandas as pd
from reportlab.lib.colors import HexColor, white
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from ingesta import destinos  # noqa: E402

# ---------------------------------------------------------------- marca
NAVY, GREEN, GREEN_L = HexColor("#12284A"), HexColor("#178A5F"), HexColor("#4ED39A")
GREY, TEXT, LINE, BG = HexColor("#596273"), HexColor("#2B3647"), HexColor("#E6EBF1"), HexColor("#F6F7F9")
RED = HexColor("#B4442F")

_F = Path(__file__).resolve().parent / "fuentes"
for nombre, fichero in [("Inter", "Inter-Regular"), ("Inter-M", "Inter-Medium"),
                        ("Inter-SB", "Inter-SemiBold"), ("Inter-B", "Inter-Bold")]:
    pdfmetrics.registerFont(TTFont(nombre, str(_F / f"{fichero}.ttf")))

MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
         "septiembre", "octubre", "noviembre", "diciembre"]
W, H = A4
M = 42  # margen


def eur(x: float, signo: bool = False) -> str:
    """1234.5 -> '1.234,50 €' (con '−' si signo=True y es negativo)."""
    neg = x < -0.004
    s = f"{abs(x):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"{'−' if neg and signo else ('-' if neg else '')}{s} €"


def pct(x: float) -> str:
    return f"{x:.0f} %".replace(".", ",")


def nombre_mes(mes: str) -> str:
    a, m = mes.split("-")
    return f"{MESES[int(m) - 1]} {a}"


# ---------------------------------------------------------------- datos
def cargar(cliente: str, destino: str, ruta_db) -> dict[str, pd.DataFrame]:
    esq = f'"{cliente}"' if destino == "dev" else f"`{os.environ['GCP_PROJECT']}.{cliente}`"
    q = lambda sql: destinos.consulta(sql, destino, ruta_db)  # noqa: E731
    return {
        "liq": q(f"select * from {esq}.liquidaciones_mensuales"),
        "met": q(f"select * from {esq}.metricas_piso_mes"),
        "own": q(f"select * from {esq}.stg_propietarios"),
        "gas": q(f"select g.fecha, g.mes, g.piso_id, p.nombre_interno, p.propietario_id, g.concepto, g.importe "
                 f"from {esq}.stg_gastos g join {esq}.stg_pisos p on g.piso_id = p.piso_id "
                 f"where g.a_cargo_de = 'propietario'"),
    }


def lineas_liquidacion(r: pd.Series, o: pd.Series) -> list[tuple[str, float]]:
    """Desglose del mes. Devuelve (concepto, importe con signo) y comprueba que suma el neto."""
    base_txt = "sobre el alojamiento" if o["base_comision"] == "alojamiento" else "sobre el total cobrado"
    n = int(r["n_lineas_reserva"])
    filas = [(f"Ingresos de reservas ({n} {'reserva' if n == 1 else 'reservas'})", r["ingresos_brutos"]),
             ("Comisión de Airbnb", -r["tarifa_servicio_airbnb"])]
    if abs(r["ajustes"]) > 0.004:
        filas.append(("Ajustes y resoluciones de Airbnb", r["ajustes"]))
    if r["limpieza_retenida_gestor"] > 0.004:
        filas.append(("Limpiezas (cobradas al huésped)", -r["limpieza_retenida_gestor"]))
    filas.append((f"Comisión de gestión ({pct(float(o['comision_pct']))} {base_txt})", -r["comision_gestor"]))
    if r["iva_comision"] > 0.004:
        filas.append(("IVA de la comisión de gestión (21 %)", -r["iva_comision"]))
    if r["gastos_propietario"] > 0.004:
        filas.append(("Gastos del mes (detalle abajo)", -r["gastos_propietario"]))
    suma = round(sum(v for _, v in filas), 2)
    if abs(suma - r["neto_a_pagar"]) > 0.004:
        raise ValueError(f"{r['propietario_id']} {r['mes']}: las líneas suman {suma} y el neto es "
                         f"{r['neto_a_pagar']}. No se genera el informe.")
    return filas


def observaciones(pisos: pd.DataFrame, prev: pd.DataFrame | None) -> list[str]:
    """Hasta 3 frases automáticas, solo con hechos que salen de los datos."""
    obs = []
    if len(pisos) > 1:
        top = pisos.sort_values("ingreso_alojamiento", ascending=False).iloc[0]
        obs.append(f"{top['nombre_interno']} fue el piso que más ingresó este mes "
                   f"({eur(top['ingreso_alojamiento'])}, {pct(top['ocupacion_pct'])} de ocupación).")
    bajos = pisos[pisos["ocupacion_pct"] < 50]
    for _, p in bajos.head(1).iterrows():
        obs.append(f"{p['nombre_interno']} se quedó en un {pct(p['ocupacion_pct'])} de ocupación: "
                   f"conviene revisar su precio o su disponibilidad.")
    h = int(pisos["noches_huerfanas"].sum())
    if h:
        obs.append(f"Hubo {h} {'noche suelta' if h == 1 else 'noches sueltas'} sin vender entre dos reservas. "
                   f"Permitir estancias de 1 noche en esos huecos puede recuperar ingresos.")
    if prev is not None and len(obs) < 3:
        a, b = prev["ingreso_alojamiento"].sum(), pisos["ingreso_alojamiento"].sum()
        if a > 0:
            d = (b - a) / a * 100
            obs.append(f"Los ingresos por alojamiento {'subieron' if d >= 0 else 'bajaron'} un "
                       f"{pct(abs(d))} respecto al mes anterior.")
    return obs[:3]


# ---------------------------------------------------------------- dibujo
class Informe:
    def __init__(self, ruta: Path, gestor: str, logo: str | None):
        self.c = Canvas(str(ruta), pagesize=A4)
        self.gestor, self.logo, self.pag = gestor, logo, 1
        self.c.setTitle("Informe mensual del propietario")
        self.c.setAuthor(gestor)

    def t(self, x, y, s, font="Inter", size=9.5, color=TEXT, align="l"):
        c = self.c
        c.setFont(font, size); c.setFillColor(color)
        {"l": c.drawString, "r": c.drawRightString, "c": c.drawCentredString}[align](x, y, s)

    def pie(self):
        c = self.c
        c.setStrokeColor(LINE); c.setLineWidth(0.8); c.line(M, 46, W - M, 46)
        self.t(M, 32, f"Informe elaborado por {self.gestor}", size=7.5, color=GREY)
        self.t(W - M, 32, f"Generado con Rentalytica  ·  Página {self.pag}", size=7.5, color=GREY, align="r")

    def nueva_pagina(self) -> float:
        self.pie(); self.c.showPage(); self.pag += 1
        return H - 60

    def cabecera(self, propietario: str, mes: str, n_pisos: int) -> float:
        c = self.c
        c.setFillColor(NAVY); c.rect(0, H - 118, W, 118, stroke=0, fill=1)
        c.setFillColor(GREEN_L); c.rect(0, H - 121, W, 3, stroke=0, fill=1)
        if self.logo and Path(self.logo).exists():
            img = ImageReader(self.logo); iw, ih = img.getSize(); h = 34; w = iw * h / ih
            c.drawImage(img, M, H - 62, w, h, mask="auto")
        else:
            self.t(M, H - 52, self.gestor, "Inter-B", 17, white)
        self.t(M, H - 86, "INFORME MENSUAL DEL PROPIETARIO", "Inter-SB", 8.5, GREEN_L)
        self.t(W - M, H - 52, nombre_mes(mes).capitalize(), "Inter-B", 17, white, "r")
        self.t(W - M, H - 86, f"{propietario}  ·  {n_pisos} {'piso' if n_pisos == 1 else 'pisos'}",
               "Inter", 9.5, HexColor("#C9D3E1"), "r")
        return H - 144

    def kpis(self, y: float, items: list[tuple[str, str, str]]) -> float:
        c = self.c; gap = 10; w = (W - 2 * M - gap * 3) / 4; h = 70
        for i, (lab, val, sub) in enumerate(items):
            x = M + i * (w + gap); dest = i == 0
            c.setFillColor(GREEN if dest else BG); c.roundRect(x, y - h, w, h, 9, stroke=0, fill=1)
            self.t(x + 12, y - 19, lab, "Inter-SB", 7.5, white if dest else GREY)
            self.t(x + 12, y - 44, val, "Inter-B", 16 if dest else 15, white if dest else NAVY)
            self.t(x + 12, y - 60, sub, "Inter", 7.5, HexColor("#D8F3E6") if dest else GREY)
        return y - h - 22

    def titulo(self, y: float, s: str, sub: str | None = None) -> float:
        self.t(M, y, s, "Inter-B", 12, NAVY)
        if sub:
            self.t(W - M, y, sub, "Inter", 8, GREY, "r")
        return y - 18

    def liquidacion(self, y: float, filas, neto: float) -> float:
        c = self.c
        for lab, v in filas:
            self.t(M, y, lab, size=9.5)
            self.t(W - M, y, eur(v, signo=True), "Inter-M", 9.5, TEXT if v < 0 else NAVY, "r")
            c.setStrokeColor(LINE); c.setLineWidth(0.6); c.line(M, y - 7, W - M, y - 7)
            y -= 19
        y -= 6
        c.setFillColor(HexColor("#EAF7F0")); c.roundRect(M, y - 13, W - 2 * M, 32, 7, stroke=0, fill=1)
        self.t(M + 12, y - 1, "Neto a transferir al propietario", "Inter-B", 11, NAVY)
        self.t(W - M - 12, y - 2, eur(neto), "Inter-B", 14, GREEN, "r")
        return y - 38

    def tabla_pisos(self, y: float, pisos: pd.DataFrame) -> float:
        c = self.c
        cols = [("Piso", M, "l"), ("Noches vendidas", M + 150, "r"), ("Ocupación", M + 178, "l"),
                ("Precio medio/noche", M + 375, "r"), ("Ingresos", W - M - 70, "r"), ("Noches sueltas", W - M, "r")]
        for lab, x, al in cols:
            self.t(x, y, lab.upper(), "Inter-SB", 6.8, GREY, al)
        y -= 16
        for _, p in pisos.sort_values("ingreso_alojamiento", ascending=False).iterrows():
            self.t(M, y, str(p["nombre_interno"]), "Inter-M", 9.5)
            self.t(M + 150, y, f"{int(p['noches_vendidas'])} de {int(p['noches_disponibles'])}", size=9.5, align="r")
            bx, bw = M + 178, 120
            c.setFillColor(LINE); c.roundRect(bx, y - 1, bw, 7, 3.5, stroke=0, fill=1)
            occ = max(0.0, min(100.0, float(p["ocupacion_pct"])))
            c.setFillColor(GREEN if occ >= 50 else RED)
            if occ > 0:
                c.roundRect(bx, y - 1, max(7, bw * occ / 100), 7, 3.5, stroke=0, fill=1)
            self.t(bx + bw + 8, y, pct(occ), "Inter-M", 9)
            self.t(M + 375, y, eur(p["adr"]), size=9.5, align="r")
            self.t(W - M - 70, y, eur(p["ingreso_alojamiento"]), "Inter-M", 9.5, NAVY, "r")
            h = int(p["noches_huerfanas"])
            self.t(W - M, y, str(h) if h else "–", size=9.5, color=RED if h else GREY, align="r")
            c.setStrokeColor(LINE); c.setLineWidth(0.6); c.line(M, y - 7, W - M, y - 7)
            y -= 19
        self.t(M, y - 2, "Ingresos por las noches del mes (según fechas de estancia, sin limpieza). "
               "Noches sueltas: 1 o 2 noches libres entre dos reservas.", size=7, color=GREY)
        return y - 26

    def evolucion(self, y: float, serie: pd.DataFrame) -> float:
        """Barras del neto transferido en los últimos meses (máx. 6)."""
        c = self.c; serie = serie.tail(6); n = len(serie)
        h = max(28, min(52, y - 62 - 41))  # se adapta al hueco que queda sobre el pie
        mx = max(serie["neto_a_pagar"].max(), 1)
        ancho = (W - 2 * M) / max(n, 1); bw = min(46, ancho * 0.5)
        for i, (_, r) in enumerate(serie.iterrows()):
            cx = M + ancho * (i + 0.5); bh = h * r["neto_a_pagar"] / mx; ult = i == n - 1
            suelo = y - h - 14
            c.setFillColor(GREEN if ult else HexColor("#BFE8D3"))
            c.roundRect(cx - bw / 2, suelo, bw, bh, 4, stroke=0, fill=1)
            self.t(cx, suelo + bh + 5, eur(r["neto_a_pagar"]),
                   "Inter-SB" if ult else "Inter", 7.5, NAVY if ult else GREY, "c")
            self.t(cx, y - h - 27, nombre_mes(r["mes"]).split()[0][:3].capitalize(), "Inter", 8, GREY, "c")
        return y - h - 44

    def gastos(self, y: float, g: pd.DataFrame) -> float:
        agr = (g.groupby(["nombre_interno", "concepto"], as_index=False)
                .agg(n=("importe", "size"), total=("importe", "sum"))
                .sort_values(["nombre_interno", "total"], ascending=[True, False]))
        for _, r in agr.iterrows():
            if y < 80:
                y = self.nueva_pagina()
            veces = f"  ·  {r['n']} veces" if r["n"] > 1 else ""
            self.t(M, y, f"{r['nombre_interno']}", "Inter-M", 9)
            self.t(M + 120, y, f"{r['concepto']}{veces}", size=9)
            self.t(W - M, y, eur(-r["total"], signo=True), "Inter-M", 9, align="r")
            self.c.setStrokeColor(LINE); self.c.setLineWidth(0.6); self.c.line(M, y - 6, W - M, y - 6)
            y -= 19
        return y - 14

    def lista(self, y: float, frases: list[str]) -> float:
        for f in frases:
            self.c.setFillColor(GREEN); self.c.circle(M + 3, y + 3, 2.4, stroke=0, fill=1)
            y = self.parrafo(M + 13, y, f, W - 2 * M - 13)
            y -= 6
        return y

    def parrafo(self, x, y, s, ancho, size=9.5) -> float:
        palabras, linea = s.split(), ""
        for p in palabras:
            prueba = f"{linea} {p}".strip()
            if pdfmetrics.stringWidth(prueba, "Inter", size) > ancho:
                self.t(x, y, linea, size=size); y -= size * 1.45; linea = p
            else:
                linea = prueba
        if linea:
            self.t(x, y, linea, size=size); y -= size * 1.45
        return y

    def guardar(self):
        self.pie(); self.c.save()


def generar(cliente: str, mes: str, destino: str, ruta_db, salida: Path,
            gestor: str = "Tu gestora", logo: str | None = None) -> list[Path]:
    d = cargar(cliente, destino, ruta_db)
    liq = d["liq"][d["liq"]["mes"] == mes]
    if liq.empty:
        raise SystemExit(f"No hay liquidaciones para {mes}. Meses disponibles: {sorted(d['liq']['mes'].unique())}")
    salida.mkdir(parents=True, exist_ok=True)
    meses = sorted(d["met"]["mes"].unique()); prev_mes = meses[meses.index(mes) - 1] if mes in meses and meses.index(mes) > 0 else None
    hechos = []
    for _, r in liq.sort_values("propietario_id").iterrows():
        o = d["own"].set_index("propietario_id").loc[r["propietario_id"]]
        filas = lineas_liquidacion(r, o)
        pisos = d["met"][(d["met"]["propietario_id"] == r["propietario_id"]) & (d["met"]["mes"] == mes)]
        prev = d["met"][(d["met"]["propietario_id"] == r["propietario_id"]) & (d["met"]["mes"] == prev_mes)] if prev_mes else None
        serie = d["liq"][(d["liq"]["propietario_id"] == r["propietario_id"]) & (d["liq"]["mes"] <= mes)].sort_values("mes")
        gas = d["gas"][(d["gas"]["propietario_id"] == r["propietario_id"]) & (d["gas"]["mes"] == mes)]

        vend, disp = pisos["noches_vendidas"].sum(), pisos["noches_disponibles"].sum()
        ocup = 100 * vend / disp if disp else 0
        adr = pisos["ingreso_alojamiento"].sum() / vend if vend else 0

        nombre = "".join(ch for ch in str(r["propietario"]) if ch.isalnum() or ch in " -_").strip().replace(" ", "_")
        ruta = salida / f"Informe_{mes}_{r['propietario_id']}_{nombre}.pdf"
        inf = Informe(ruta, gestor, logo)
        y = inf.cabecera(str(r["propietario"]), mes, len(pisos))
        y = inf.kpis(y, [("NETO A TRANSFERIR", eur(r["neto_a_pagar"]), "lo que recibes este mes"),
                         ("INGRESOS DE RESERVAS", eur(r["ingresos_brutos"]), f"{int(r['n_lineas_reserva'])} reservas cobradas"),
                         ("OCUPACIÓN", pct(ocup), f"{int(vend)} de {int(disp)} noches"),
                         ("PRECIO MEDIO", eur(adr), "por noche vendida")])
        y = inf.titulo(y, "Liquidación del mes", f"Pagos de Airbnb recibidos en {nombre_mes(mes)}")
        y = inf.liquidacion(y - 2, filas, r["neto_a_pagar"])
        if not gas.empty:
            if y < 110:
                y = inf.nueva_pagina()
            y = inf.titulo(y, "Detalle de gastos", eur(-gas["importe"].sum(), signo=True))
            y = inf.gastos(y - 2, gas)
        if y < 230:
            y = inf.nueva_pagina()
        y = inf.titulo(y, "Tus pisos este mes")
        y = inf.tabla_pisos(y - 2, pisos)
        obs = observaciones(pisos, prev if prev is not None and len(prev) else None)
        if obs:
            if y < 120:
                y = inf.nueva_pagina()
            y = inf.titulo(y, "Observaciones")
            y = inf.lista(y - 2, obs)
            y -= 12
        if len(serie) > 1:
            if y >= 22 + 28 + 41 + 62:
                y = inf.titulo(y, "Evolución de lo que recibes", "Neto transferido por mes")
                y = inf.evolucion(y - 4, serie)
            else:  # poco hueco: versión en una línea para no dejar una página casi vacía
                if y < 90:
                    y = inf.nueva_pagina()
                y = inf.titulo(y, "Evolución de lo que recibes", "Neto transferido por mes")
                inf.t(M, y - 2, "     ·     ".join(f"{nombre_mes(m).split()[0].capitalize()}: {eur(v)}"
                                                   for m, v in zip(serie["mes"].tail(6), serie["neto_a_pagar"].tail(6))),
                      size=9.5)
        inf.guardar()
        hechos.append(ruta)
    return hechos


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cliente", required=True)
    ap.add_argument("--mes", required=True, help="AAAA-MM, mes de pago de Airbnb")
    ap.add_argument("--destino", choices=["dev", "prod"], default="dev")
    ap.add_argument("--gestor", default="Tu gestora", help="nombre de la gestora que firma el informe")
    ap.add_argument("--logo", help="PNG con el logo de la gestora (opcional)")
    ap.add_argument("--salida", help="carpeta de salida (por defecto salidas/<cliente>/informes/<mes>)")
    a = ap.parse_args()
    ruta_db = Path(os.environ.get("RENTALYTICA_DUCKDB", RAIZ / "datos" / "rentalytica.duckdb")).resolve()
    sal = Path(a.salida) if a.salida else RAIZ / "salidas" / a.cliente / "informes" / a.mes
    for p in generar(a.cliente, a.mes, a.destino, ruta_db, sal, a.gestor, a.logo):
        print(p)


if __name__ == "__main__":
    main()
