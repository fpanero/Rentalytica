"""Generador de CSV de prueba con formato tipo 'historial de transacciones' de Airbnb.

Genera, para 3 gestores ficticios:
  - CSV mensuales tal como los exportaría el cliente (por cuenta de Airbnb)
  - Tablas de configuración (propietarios, pisos) y hoja de gastos
  - Resultados esperados (liquidaciones por propietario y métricas por piso)
Todo es inventado. Semilla fija: los ficheros son reproducibles.
"""
import csv, os, random, string, calendar, json
from datetime import date, timedelta
from collections import defaultdict

OUT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # carpeta csv_prueba
random.seed(20261109)

# ----------------------------------------------------------------------------- helpers
def d(s):
    return date.fromisoformat(s)

def daterange(a, b):  # [a, b)
    x = a
    while x < b:
        yield x
        x += timedelta(days=1)

def code():
    return "HM" + "".join(random.choices(string.ascii_uppercase + string.digits, k=8))

NOMBRES = ["Laura", "Pierre", "Anna", "Tom", "Sofía", "Lukas", "Emma", "Marco", "Chloé", "Javier", "Olivia", "Noah",
           "Inés", "Lars", "Giulia", "Hugo", "Freya", "Mateo", "Elena", "Jonas", "Marta", "Daniel", "Sara", "Oscar"]
APELLIDOS = ["García", "Martin", "Schmidt", "Rossi", "Smith", "Dubois", "Jensen", "Novak", "Moreno", "Kowalski",
             "Bauer", "Bianchi", "Johnson", "Lefèvre", "Andersson", "Navarro", "Müller", "Silva", "O'Brien", "Torres"]

def guest():
    return f"{random.choice(NOMBRES)} {random.choice(APELLIDOS)}"

SEASON = {8: 1.25, 9: 1.08, 10: 0.92, 11: 0.85}
TARGET_GAP = {8: 0.15, 9: 0.28, 10: 0.42}  # prob. of leaving a gap before next booking

R2 = lambda x: round(x + 1e-9, 2)

# ----------------------------------------------------------------------------- headers
H_ES = ["Fecha", "Fecha de llegada prevista", "Tipo", "Código de confirmación", "Fecha de la reserva", "Fecha de inicio",
        "Fecha de finalización", "Noches", "Huésped", "Anuncio", "Detalles", "Código de referencia", "Moneda", "Importe",
        "Pagado", "Tarifa de servicio", "Tarifa de pago rápido", "Tarifa de limpieza", "Ingresos brutos",
        "Impuestos de ocupación", "Año de ingresos"]
H_EN = ["Date", "Arriving by date", "Type", "Confirmation Code", "Booking date", "Start date", "End date", "Nights",
        "Guest", "Listing", "Details", "Reference code", "Currency", "Amount", "Paid out", "Service fee",
        "Fast pay fee", "Cleaning fee", "Gross earnings", "Occupancy taxes", "Earnings year"]
TYPES = {"es": {"payout": "Pago", "res": "Reserva", "adj": "Ajuste de resolución"},
         "en": {"payout": "Payout", "res": "Reservation", "adj": "Resolution Adjustment"}}

def fmt_date(x, lang):
    if x is None:
        return ""
    return x.strftime("%d/%m/%Y") if lang == "es" else x.strftime("%m/%d/%Y")

def fmt_num(x):
    return "" if x is None else f"{x:.2f}"

# ----------------------------------------------------------------------------- reservation model
class Res:
    def __init__(self, piso, start, nights, nightly, cleaning, fee_pct, booked=None, kind="normal",
                 note="", amount_override=None):
        self.piso = piso
        self.start = start
        self.nights = nights
        self.end = start + timedelta(days=nights)
        self.nightly = nightly
        self.cleaning = cleaning
        self.fee_pct = fee_pct
        self.booked = booked or (start - timedelta(days=random.randint(3, 75)))
        self.code = code()
        self.guest = guest()
        self.kind = kind          # normal | cancel | monthly
        self.note = note
        self.accommodation = R2(nightly * nights)
        self.gross = R2(self.accommodation + cleaning)
        self.fee = R2(self.gross * fee_pct)
        self.amount = R2(self.gross - self.fee)
        self.installments = None  # for monthly stays: list of (payout_date, nights, gross, fee, amount)

    def occupied_nights(self):
        if self.kind == "cancel":
            return []
        return list(daterange(self.start, self.end))


# ----------------------------------------------------------------------------- gestor builder
def build_portfolio(pisos, months, last_checkin, manual, blocked_low=()):
    """Fill each piso's calendar with random stays, respecting manual reservations."""
    res = list(manual)
    occ = defaultdict(set)
    for r in manual:
        for n in r.occupied_nights():
            occ[r.piso["piso_id"]].add(n)
    for p in pisos:
        pid = p["piso_id"]
        cur = max(d(months[0] + "-01"), d(p["fecha_alta"]))
        while cur <= last_checkin:
            m = cur.month
            gap_p = TARGET_GAP.get(m, 0.4) + (0.30 if pid in blocked_low else 0)
            if random.random() < gap_p:
                cur += timedelta(days=random.choice([1, 1, 2, 2, 3, 4, 6] if pid not in blocked_low else [2, 3, 4, 6, 8]))
                continue
            nights = random.choices([1, 2, 3, 4, 5, 6, 7, 10], weights=[3, 14, 22, 20, 14, 10, 9, 3])[0]
            span = list(daterange(cur, cur + timedelta(days=nights)))
            if any(x in occ[pid] for x in span):
                # move to the first free night after the conflict
                cur += timedelta(days=1)
                continue
            wk = sum(1 for x in span if x.weekday() in (4, 5)) / nights
            nightly = R2(p["precio_base"] * SEASON[cur.month] * (1 + 0.12 * wk) * random.uniform(0.92, 1.08))
            r = Res(p, cur, nights, nightly, p["limpieza"], p["fee_pct"])
            res.append(r)
            for x in span:
                occ[pid].add(x)
            cur += timedelta(days=nights)
    return res


def payout_rows(reservations, adjustments, lang, month, account):
    """Build CSV rows for one account and one month (filter by payout date)."""
    T = TYPES[lang]
    events = []  # (payout_date, row_dict_without_payout_fields)
    for r in reservations:
        if r.piso["cuenta_airbnb"] != account:
            continue
        listing = r.piso.get("anuncio_por_mes", {}).get(month, r.piso["anuncio_airbnb"])
        if r.installments:
            parts = r.installments
        else:
            parts = [(r.start + timedelta(days=1), r.nights, r.gross, r.fee, r.amount, r.cleaning)]
        for i, (pd_, nts, gross, fee, amount, clean) in enumerate(parts):
            if pd_.strftime("%Y-%m") != month:
                continue
            det = r.note
            if r.kind == "monthly":
                det = (f"Estancia mensual: pago {i+1} de {len(parts)}" if lang == "es"
                       else f"Monthly stay: payment {i+1} of {len(parts)}")
            events.append((pd_, {
                "type": T["res"], "code": r.code, "booked": r.booked, "start": r.start, "end": r.end, "nights": nts,
                "guest": r.guest, "listing": listing, "details": det, "amount": amount, "fee": fee,
                "cleaning": clean, "gross": gross}))
    for a in adjustments:
        if a["cuenta"] != account or a["fecha"].strftime("%Y-%m") != month:
            continue
        events.append((a["fecha"], {
            "type": T["adj"], "code": a["code"], "booked": None, "start": None, "end": None, "nights": None,
            "guest": a["guest"], "listing": a["listing"], "details": a["detalle"], "amount": a["importe"],
            "fee": None, "cleaning": None, "gross": None}))
    events.sort(key=lambda e: (e[0], e[1]["listing"]))
    rows = []
    by_day = defaultdict(list)
    for pd_, e in events:
        by_day[pd_].append(e)
    for pd_ in sorted(by_day):
        items = by_day[pd_]
        total = R2(sum(e["amount"] for e in items))
        arrive = pd_ + timedelta(days=2)
        rows.append([fmt_date(pd_, lang), fmt_date(arrive, lang), T["payout"], "", "", "", "", "", "", "",
                     ("Transferencia a ES** **** **** 4821" if lang == "es" else "Transfer to ES** **** **** 7310"),
                     "", "EUR", "", fmt_num(total), "", "", "", "", "", ""])
        for e in items:
            rows.append([fmt_date(pd_, lang), "", e["type"], e["code"], fmt_date(e["booked"], lang),
                         fmt_date(e["start"], lang), fmt_date(e["end"], lang),
                         "" if e["nights"] is None else str(e["nights"]), e["guest"], e["listing"], e["details"], "",
                         "EUR", fmt_num(e["amount"]), "", fmt_num(e["fee"]), "" if e["fee"] is None else "0.00",
                         fmt_num(e["cleaning"]), fmt_num(e["gross"]), "" if e["gross"] is None else "0.00",
                         pd_.year])
    return rows


def write_csv(path, header, rows, sep=",", decimal="."):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, delimiter=sep, quoting=csv.QUOTE_MINIMAL)
        w.writerow(header)
        for r in rows:
            if decimal != ".":
                r = [c.replace(".", ",") if isinstance(c, str) and _isnum(c) else c for c in r]
            w.writerow(r)

def _isnum(c):
    try:
        float(c); return "." in c
    except ValueError:
        return False

def write_table(path, rows, fields):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in fields})


# ----------------------------------------------------------------------------- expected results
def expected_liquidaciones(owners, pisos, reservations, adjustments, gastos, month):
    pmap = {p["piso_id"]: p for p in pisos}
    acc = {o["propietario_id"]: defaultdict(float) for o in owners}
    for r in reservations:
        parts = r.installments or [(r.start + timedelta(days=1), r.nights, r.gross, r.fee, r.amount, r.cleaning)]
        for pd_, nts, gross, fee, amount, clean in parts:
            if pd_.strftime("%Y-%m") != month:
                continue
            a = acc[r.piso["propietario_id"]]
            a["n_lineas_reserva"] += 1
            a["ingresos_brutos"] += gross
            a["tarifa_servicio_airbnb"] += fee
            a["importe_reservas"] += amount
            a["limpieza_cobrada"] += clean
    for x in adjustments:
        if x["fecha"].strftime("%Y-%m") == month:
            acc[pmap[x["piso_id"]]["propietario_id"]]["ajustes"] += x["importe"]
    for g in gastos:
        if g["fecha"][:7] == month and g["a_cargo_de"] == "propietario":
            acc[pmap[g["piso_id"]]["propietario_id"]]["gastos_propietario"] += float(g["importe"])
    out = []
    for o in owners:
        a = acc[o["propietario_id"]]
        neto_plat = a["importe_reservas"] + a["ajustes"]
        base = neto_plat - a["limpieza_cobrada"] if o["base_comision"] == "alojamiento" else neto_plat
        # Redondeo como en una factura: comisión a céntimos, IVA sobre la comisión redondeada
        com = R2(base * float(o["comision_pct"]) / 100)
        iva = R2(com * 0.21) if o["iva_comision"] == "si" else 0.0
        limp_ret = a["limpieza_cobrada"] if o["limpieza_para"] == "gestor" else 0.0
        neto = R2(neto_plat) - com - iva - R2(limp_ret) - R2(a["gastos_propietario"])
        out.append({"propietario_id": o["propietario_id"], "propietario": o["nombre"], "mes": month,
                    "n_lineas_reserva": int(a["n_lineas_reserva"]),
                    "ingresos_brutos": R2(a["ingresos_brutos"]),
                    "tarifa_servicio_airbnb": R2(a["tarifa_servicio_airbnb"]),
                    "importe_reservas": R2(a["importe_reservas"]),
                    "ajustes": R2(a["ajustes"]), "neto_plataforma": R2(neto_plat),
                    "limpieza_cobrada": R2(a["limpieza_cobrada"]), "base_comision": R2(base),
                    "comision_gestor": R2(com), "iva_comision": R2(iva),
                    "limpieza_retenida_gestor": R2(limp_ret), "gastos_propietario": R2(a["gastos_propietario"]),
                    "neto_a_pagar": R2(neto)})
    return out


def expected_metricas(pisos, reservations, month):
    y, m = map(int, month.split("-"))
    first = date(y, m, 1)
    ndays = calendar.monthrange(y, m)[1]
    last = date(y, m, ndays)
    out = []
    for p in pisos:
        pid = p["piso_id"]
        start_avail = max(first, d(p["fecha_alta"]))
        if start_avail > last:
            continue
        avail = (last - start_avail).days + 1
        sold = set()
        acc_rev = 0.0
        for r in reservations:
            if r.piso["piso_id"] != pid or r.kind == "cancel":
                continue
            per_night = r.accommodation / r.nights
            for n in r.occupied_nights():
                if first <= n <= last:
                    sold.add(n)
                    acc_rev += per_night
        # orphan nights: free runs of 1-2 nights bounded by occupied nights (within the month)
        orphan = 0
        cur = start_avail
        while cur <= last:
            if cur in sold:
                cur += timedelta(days=1); continue
            run = []
            while cur <= last and cur not in sold:
                run.append(cur); cur += timedelta(days=1)
            before = run[0] - timedelta(days=1)
            after = run[-1] + timedelta(days=1)
            if len(run) <= 2 and (run[0] - timedelta(days=1)) in sold and after in sold:
                orphan += len(run)
        ns = len(sold)
        out.append({"piso_id": pid, "nombre_interno": p["nombre_interno"], "mes": month,
                    "noches_disponibles": avail, "noches_vendidas": ns,
                    "ocupacion_pct": R2(100 * ns / avail),
                    "ingreso_alojamiento": R2(acc_rev),
                    "adr": R2(acc_rev / ns) if ns else 0.0,
                    "revpar": R2(acc_rev / avail),
                    "noches_huerfanas": orphan})
    return out


F_LIQ = ["propietario_id", "propietario", "mes", "n_lineas_reserva", "ingresos_brutos", "tarifa_servicio_airbnb",
         "importe_reservas", "ajustes", "neto_plataforma", "limpieza_cobrada", "base_comision", "comision_gestor",
         "iva_comision", "limpieza_retenida_gestor", "gastos_propietario", "neto_a_pagar"]
F_MET = ["piso_id", "nombre_interno", "mes", "noches_disponibles", "noches_vendidas", "ocupacion_pct",
         "ingreso_alojamiento", "adr", "revpar", "noches_huerfanas"]
F_OWN = ["propietario_id", "nombre", "email", "comision_pct", "base_comision", "limpieza_para", "iva_comision", "notas"]
F_PISO = ["piso_id", "propietario_id", "nombre_interno", "anuncio_airbnb", "alias_anuncio", "cuenta_airbnb", "ciudad",
          "barrio", "licencia", "habitaciones", "fecha_alta"]
F_GASTO = ["gasto_id", "fecha", "piso_id", "concepto", "importe", "a_cargo_de", "notas"]

# ============================================================================= GESTOR A (Málaga, español, 2 cuentas)
A_OWNERS = [
    dict(propietario_id="PR01", nombre="María López Ruiz", email="maria.lopez@ejemplo.test", comision_pct=20,
         base_comision="alojamiento", limpieza_para="gestor", iva_comision="si", notas=""),
    dict(propietario_id="PR02", nombre="James Whitaker", email="j.whitaker@ejemplo.test", comision_pct=18,
         base_comision="total", limpieza_para="propietario", iva_comision="si",
         notas="El propietario cobra la limpieza y paga a las limpiadoras (se le cargan como gasto)"),
    dict(propietario_id="PR03", nombre="Carmen Ortega Vidal", email="carmen.ortega@ejemplo.test", comision_pct=20,
         base_comision="alojamiento", limpieza_para="gestor", iva_comision="si", notas=""),
    dict(propietario_id="PR04", nombre="Antonio Ríos Campos", email="antonio.rios@ejemplo.test", comision_pct=15,
         base_comision="alojamiento", limpieza_para="gestor", iva_comision="si",
         notas="Pisos en su propia cuenta de Airbnb; el gestor es co-anfitrión"),
    dict(propietario_id="PR05", nombre="Lucía Fernández Gil", email="lucia.fg@ejemplo.test", comision_pct=22,
         base_comision="total", limpieza_para="propietario", iva_comision="si",
         notas="El propietario cobra la limpieza y paga a las limpiadoras (se le cargan como gasto)"),
    dict(propietario_id="PR06", nombre="Inversiones Demo Mar SL", email="admin@demomar.test", comision_pct=17,
         base_comision="alojamiento", limpieza_para="gestor", iva_comision="si", notas="Sociedad"),
]
FEE_SPLIT = 0.03 * 1.21   # 3% tarifa de anfitrión + IVA
A_PISOS_RAW = [
    ("P01", "PR01", "Larios 1", "Apartamento Calle Larios con balcón", "Centro Histórico", 2, 135, 55),
    ("P02", "PR01", "Larios 2", "Estudio luminoso junto a Plaza de la Constitución", "Centro Histórico", 1, 105, 45),
    ("P03", "PR01", "Merced", "Piso familiar Plaza de la Merced", "Centro Histórico", 3, 165, 65),
    ("P04", "PR02", "Malagueta mar", "Malagueta a 2 min de la playa", "La Malagueta", 2, 150, 55),
    ("P05", "PR02", "Malagueta terraza", "Terraza con vistas al puerto - Malagueta", "La Malagueta", 2, 145, 55),
    ("P06", "PR03", "Soho 1", "Loft Soho arte urbano", "Soho", 1, 110, 45),
    ("P07", "PR03", "Soho ático", "Ático Soho con terraza", "Soho", 2, 155, 60),
    ("P08", "PR03", "Lagunillas", "Casita Lagunillas con patio", "Lagunillas", 2, 115, 50),
    ("P09", "PR05", "Pedregalejo", "Pedregalejo frente al mar", "Pedregalejo", 2, 160, 60),
    ("P10", "PR05", "El Palo", "El Palo casa de pescadores", "El Palo", 3, 140, 60),
    ("P11", "PR05", "Teatinos", "Apartamento tranquilo Teatinos", "Teatinos", 2, 85, 45),
    ("P12", "PR04", "Huelin 1", "Huelin cerca de la playa de la Misericordia", "Huelin", 2, 100, 50),
    ("P13", "PR04", "Huelin 2", "Huelin estudio con piscina comunitaria", "Huelin", 1, 90, 45),
    ("P14", "PR06", "Trinidad", "Trinidad moderno con garaje", "La Trinidad", 2, 105, 50),
    ("P15", "PR06", "Perchel", "Perchel recién reformado", "El Perchel", 2, 120, 55),
]
A_PISOS = []
for i, (pid, own, ni, ann, barrio, hab, price, clean) in enumerate(A_PISOS_RAW):
    A_PISOS.append(dict(piso_id=pid, propietario_id=own, nombre_interno=ni, anuncio_airbnb=ann, alias_anuncio="",
                        cuenta_airbnb=("cuenta_propietario_PR04" if own == "PR04" else "cuenta_principal"),
                        ciudad="Málaga", barrio=barrio, licencia=f"VFT/MA/{31000 + 137 * i}", habitaciones=hab,
                        fecha_alta=("2026-09-15" if pid == "P15" else "2025-03-01"),
                        precio_base=price, limpieza=clean, fee_pct=FEE_SPLIT))
pA = {p["piso_id"]: p for p in A_PISOS}
# renamed listing in October (caso límite)
pA["P07"]["anuncio_airbnb"] = "Ático Soho terraza y vistas"
pA["P07"]["alias_anuncio"] = "Ático Soho con terraza"
pA["P07"]["anuncio_por_mes"] = {"2026-08": "Ático Soho con terraza", "2026-09": "Ático Soho con terraza"}

A_MONTHS = ["2026-08", "2026-09", "2026-10"]
manualA = []
# long stay 45 nights paid in two instalments
long_stay = Res(pA["P05"], d("2026-09-20"), 45, R2(145 * 0.80), 55, FEE_SPLIT, booked=d("2026-08-28"), kind="monthly")
g1 = R2(long_stay.nightly * 30 + 55); f1 = R2(g1 * FEE_SPLIT)
g2 = R2(long_stay.nightly * 15);      f2 = R2(g2 * FEE_SPLIT)
long_stay.installments = [(d("2026-09-21"), 30, g1, f1, R2(g1 - f1), 55.0),
                          (d("2026-10-20"), 15, g2, f2, R2(g2 - f2), 0.0)]
manualA.append(long_stay)
# stay crossing the month (paid in September, nights in October)
cross = Res(pA["P02"], d("2026-09-28"), 5, 112.40, 45, FEE_SPLIT)
manualA.append(cross)

resA = build_portfolio(A_PISOS, A_MONTHS, d("2026-10-30"), manualA, blocked_low={"P11"})

# cancellation with partial refund (does not occupy nights)
canc = Res(pA["P09"], d("2026-10-14"), 3, 150.00, 0, FEE_SPLIT, kind="cancel",
           note="Cancelada por el huésped - reembolso parcial (50%)")
canc.accommodation = R2(150 * 3 * 0.5); canc.gross = canc.accommodation; canc.fee = R2(canc.gross * FEE_SPLIT)
canc.amount = R2(canc.gross - canc.fee); canc.cleaning = 0.0
canc.start_payout = d("2026-10-11")
canc.installments = [(d("2026-10-11"), 3, canc.gross, canc.fee, canc.amount, 0.0)]
resA.append(canc)

# resolution adjustments
def find_res(pid, month):
    c = [r for r in resA if r.piso["piso_id"] == pid and r.start.strftime("%Y-%m") == month and r.kind == "normal"
         and not r.installments]
    return c[len(c) // 2]
r_a = find_res("P03", "2026-10"); r_b = find_res("P08", "2026-10")
adjA = [
    dict(fecha=r_a.end + timedelta(days=3), cuenta="cuenta_principal", code=r_a.code, guest=r_a.guest, piso_id="P03",
         listing=pA["P03"]["anuncio_airbnb"], importe=-45.00, detalle="Compensación al huésped: aire acondicionado averiado"),
    dict(fecha=r_b.end + timedelta(days=6), cuenta="cuenta_principal", code=r_b.code, guest=r_b.guest, piso_id="P08",
         listing=pA["P08"]["anuncio_airbnb"], importe=120.00, detalle="Cobro por daños: mesa de cristal rota"),
]
for a in adjA:
    assert a["fecha"].strftime("%Y-%m") == "2026-10", a

# gastos (hoja que rellena el gestor)
gastosA = []
gid = 1
def gasto(fecha, pid, concepto, importe, cargo, notas=""):
    global gid
    gastosA.append(dict(gasto_id=f"G{gid:04d}", fecha=fecha, piso_id=pid, concepto=concepto, importe=f"{importe:.2f}",
                        a_cargo_de=cargo, notas=notas)); gid += 1
for r in sorted(resA, key=lambda r: r.end):
    own = r.piso["propietario_id"]
    if r.kind == "cancel":
        continue
    if own in ("PR02", "PR05") and r.end.strftime("%Y-%m") in A_MONTHS:
        gasto(r.end.isoformat(), r.piso["piso_id"], "Limpieza tras salida", 35.0, "propietario")
gasto("2026-09-12", "P10", "Cambio de cerradura inteligente", 189.00, "propietario")
gasto("2026-10-07", "P03", "Reparación aire acondicionado", 145.00, "propietario")
gasto("2026-10-09", "P01", "Reposición de amenities", 24.90, "gestor", "No se repercute al propietario")
gasto("2026-10-21", "P05", "Limpieza profunda tras estancia larga", 90.00, "propietario")
gasto("2026-10-26", "P14", "Fotografía profesional del anuncio", 120.00, "gestor", "Inversión del gestor")

# ----- write gestor A files
base = f"{OUT}/gestor_A_malaga_es"
write_table(f"{base}/config/propietarios.csv", A_OWNERS, F_OWN)
write_table(f"{base}/config/pisos.csv", A_PISOS, F_PISO)
write_table(f"{base}/gastos/gastos_gestor_A.csv", sorted(gastosA, key=lambda g: g["fecha"]), F_GASTO)
for m in A_MONTHS:
    for acc in ("cuenta_principal", "cuenta_propietario_PR04"):
        rows = payout_rows(resA, adjA, "es", m, acc)
        if m == "2026-10" and acc == "cuenta_principal":
            # duplicated line (export glitch): repeat one reservation row
            idx = next(i for i, r in enumerate(rows) if r[2] == "Reserva" and r[9] == pA["P06"]["anuncio_airbnb"])
            rows.insert(idx + 1, list(rows[idx]))
            DUP_CODE = rows[idx][3]
        write_csv(f"{base}/airbnb/airbnb_{acc}_{m}.csv", H_ES, rows)
# format variants for robustness tests (October, main account)
rows = payout_rows(resA, adjA, "es", "2026-10", "cuenta_principal")
write_csv(f"{base}/variantes/airbnb_cuenta_principal_2026-10_excel_punto_y_coma.csv", H_ES, rows, sep=";", decimal=",")
H_MISSING = [h for h in H_ES if h != "Tarifa de limpieza"]
rows_m = [[c for j, c in enumerate(r) if H_ES[j] != "Tarifa de limpieza"] for r in rows]
write_csv(f"{base}/variantes/airbnb_cuenta_principal_2026-10_SIN_COLUMNA_LIMPIEZA.csv", H_MISSING, rows_m)

expA_liq = {m: expected_liquidaciones(A_OWNERS, A_PISOS, resA, adjA, gastosA, m) for m in A_MONTHS}
expA_met = {m: expected_metricas(A_PISOS, resA, m) for m in ("2026-09", "2026-10")}
for m, v in expA_liq.items():
    write_table(f"{base}/esperado/liquidaciones_{m}.csv", v, F_LIQ)
for m, v in expA_met.items():
    write_table(f"{base}/esperado/metricas_piso_{m}.csv", v, F_MET)

# ============================================================================= GESTOR B (Marbella, inglés, tarifa solo anfitrión)
FEE_HOST_ONLY = 0.155
B_OWNERS = [
    dict(propietario_id="PB01", nombre="Henrik Sørensen", email="henrik@ejemplo.test", comision_pct=20,
         base_comision="total", limpieza_para="gestor", iva_comision="si", notas="Escribe en inglés"),
    dict(propietario_id="PB02", nombre="Rocío Domínguez", email="rocio.d@ejemplo.test", comision_pct=18,
         base_comision="alojamiento", limpieza_para="gestor", iva_comision="si", notas=""),
    dict(propietario_id="PB03", nombre="Puerto Demo Holdings SL", email="ops@puertodemo.test", comision_pct=16,
         base_comision="alojamiento", limpieza_para="gestor", iva_comision="si", notas=""),
]
B_RAW = [("M01", "PB01", "Golden Mile", "Golden Mile beachfront apartment", "Milla de Oro", 2, 210, 70),
         ("M02", "PB01", "Puerto Banús", "Puerto Banús penthouse with rooftop pool", "Puerto Banús", 3, 290, 90),
         ("M03", "PB02", "Casco Antiguo", "Old Town Marbella charming flat", "Casco Antiguo", 1, 125, 50),
         ("M04", "PB02", "Nueva Andalucía 1", "Nueva Andalucía golf view", "Nueva Andalucía", 2, 160, 60),
         ("M05", "PB02", "Nueva Andalucía 2", "Family home near Aloha golf", "Nueva Andalucía", 3, 185, 70),
         ("M06", "PB03", "San Pedro 1", "San Pedro boulevard studio", "San Pedro Alcántara", 1, 95, 45),
         ("M07", "PB03", "San Pedro 2", "San Pedro 2-bed with terrace", "San Pedro Alcántara", 2, 120, 55),
         ("M08", "PB03", "Elviria", "Elviria beach house", "Elviria", 3, 230, 80)]
B_PISOS = []
for i, (pid, own, ni, ann, barrio, hab, price, clean) in enumerate(B_RAW):
    B_PISOS.append(dict(piso_id=pid, propietario_id=own, nombre_interno=ni, anuncio_airbnb=ann, alias_anuncio="",
                        cuenta_airbnb="main", ciudad="Marbella", barrio=barrio, licencia=f"VFT/MA/{52000 + 211 * i}",
                        habitaciones=hab, fecha_alta="2024-06-01", precio_base=price, limpieza=clean,
                        fee_pct=FEE_HOST_ONLY))
pB = {p["piso_id"]: p for p in B_PISOS}
B_MONTHS = ["2026-09", "2026-10"]
resB = build_portfolio(B_PISOS, B_MONTHS, d("2026-10-30"), [])
rb = [r for r in resB if r.piso["piso_id"] == "M02" and r.start.month == 10][0]
adjB = [dict(fecha=rb.end + timedelta(days=4), cuenta="main", code=rb.code, guest=rb.guest, piso_id="M02",
             listing=pB["M02"]["anuncio_airbnb"], importe=-60.00, detalle="Guest refund: pool heater not working")]
if adjB[0]["fecha"].month != 10:
    adjB[0]["fecha"] = d("2026-10-29")
gastosB = [dict(gasto_id="G0001", fecha="2026-10-15", piso_id="M08", concepto="Mantenimiento piscina", importe="160.00",
                a_cargo_de="propietario", notas=""),
           dict(gasto_id="G0002", fecha="2026-09-03", piso_id="M01", concepto="Sustitución de sofá cama", importe="420.00",
                a_cargo_de="propietario", notas="Aprobado por el propietario por email")]
base = f"{OUT}/gestor_B_marbella_en"
write_table(f"{base}/config/propietarios.csv", B_OWNERS, F_OWN)
write_table(f"{base}/config/pisos.csv", B_PISOS, F_PISO)
write_table(f"{base}/gastos/gastos_gestor_B.csv", gastosB, F_GASTO)
for m in B_MONTHS:
    write_csv(f"{base}/airbnb/airbnb_main_{m}.csv", H_EN, payout_rows(resB, adjB, "en", m, "main"))
expB_liq = {m: expected_liquidaciones(B_OWNERS, B_PISOS, resB, adjB, gastosB, m) for m in B_MONTHS}
expB_met = {"2026-10": expected_metricas(B_PISOS, resB, "2026-10")}
for m, v in expB_liq.items():
    write_table(f"{base}/esperado/liquidaciones_{m}.csv", v, F_LIQ)
write_table(f"{base}/esperado/metricas_piso_2026-10.csv", expB_met["2026-10"], F_MET)

# ============================================================================= GESTOR C (diagnóstico, 1 CSV)
C_RAW = [("C01", "Torremolinos playa Bajondillo", 115, 50), ("C02", "Torremolinos estudio La Carihuela", 85, 40),
         ("C03", "Benalmádena Puerto Marina vistas", 140, 55), ("C04", "Benalmádena Pueblo casa blanca", 120, 55),
         ("C05", "Arroyo de la Miel junto al tren", 80, 40), ("C06", "Torremolinos dúplex con piscina", 150, 60),
         ("C07", "Benalmádena Costa primera línea", 165, 60), ("C08", "Torremolinos centro San Miguel", 90, 45),
         ("C09", "Benalmádena Torrequebrada golf", 130, 55), ("C10", "La Carihuela ático", 145, 55),
         ("C11", "Montemar apartamento familiar", 110, 50), ("C12", "Torremolinos El Pinillo", 75, 40)]
C_PISOS = [dict(piso_id=pid, propietario_id="?", nombre_interno=pid, anuncio_airbnb=ann, cuenta_airbnb="unica",
                fecha_alta="2025-01-01", precio_base=pr, limpieza=cl, fee_pct=FEE_SPLIT)
           for pid, ann, pr, cl in C_RAW]
resC = build_portfolio(C_PISOS, ["2026-10"], d("2026-10-30"), [], blocked_low={"C05", "C12"})
base = f"{OUT}/gestor_C_diagnostico"
write_csv(f"{base}/airbnb_ganancias_2026-10.csv", H_ES, payout_rows(resC, [], "es", "2026-10", "unica"))
metC = expected_metricas(C_PISOS, [r for r in resC if r.start >= d("2026-10-01")], "2026-10")
for row in metC:
    row["nombre_interno"] = next(p["anuncio_airbnb"] for p in C_PISOS if p["piso_id"] == row["piso_id"])
write_table(f"{base}/esperado/metricas_piso_2026-10.csv", metC, F_MET)

# ----- facts for the README / internal checks
facts = dict(
    dup_code=DUP_CODE,
    long_stay=dict(code=long_stay.code, piso="P05"),
    cross=dict(code=cross.code, piso="P02"),
    cancel=dict(code=canc.code, piso="P09"),
    adj=[dict(code=a["code"], piso=a["piso_id"], importe=a["importe"], fecha=a["fecha"].isoformat()) for a in adjA],
    adjB=[dict(code=a["code"], piso=a["piso_id"], importe=a["importe"], fecha=a["fecha"].isoformat()) for a in adjB],
)
print(json.dumps(facts, indent=1, ensure_ascii=False))
