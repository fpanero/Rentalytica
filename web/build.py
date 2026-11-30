"""Monta la web de Rentalytica: une cabecera, pie y cada página en documentos completos.
Salida: site/ (lista para subir a Netlify) y artifact/ (vista previa en Claude)."""
import os, re, shutil
from pathlib import Path

R = Path(__file__).parent
SRC, SITE, ART = R / "src", R / "site", R / "artifact"

ICON = ('<svg viewBox="0 0 64 64" aria-hidden="true"><path d="M8 30 L32 10 L56 30" fill="none" stroke="#4ED39A" stroke-width="6" '
        'stroke-linecap="round" stroke-linejoin="round"/><rect x="14" y="40" width="9" height="16" rx="2" fill="#fff"/>'
        '<rect x="27.5" y="33" width="9" height="23" rx="2" fill="#fff"/><rect x="41" y="26" width="9" height="30" rx="2" fill="#fff"/></svg>')
CHECK = ('<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="var(--green)" stroke-width="3" stroke-linecap="round" '
         'stroke-linejoin="round" aria-hidden="true"><path d="M5 12l5 5 9-10"/></svg>')
CHECK_MINT = CHECK.replace("var(--green)", "#4ED39A")
ROOF = ('<div class="dots" aria-hidden="true"></div><svg class="roof" viewBox="0 0 1400 600" preserveAspectRatio="xMidYMid slice" aria-hidden="true">'
        '<defs><linearGradient id="rg" x1="0" x2="1"><stop offset="0" stop-color="#4ED39A" stop-opacity="0"/>'
        '<stop offset=".4" stop-color="#4ED39A" stop-opacity=".5"/><stop offset="1" stop-color="#4ED39A" stop-opacity=".9"/></linearGradient></defs>'
        '<path d="M380 640 L960 150 L1480 600" fill="none" stroke="#4ED39A" stroke-opacity=".07" stroke-width="80" stroke-linecap="round" stroke-linejoin="round"/>'
        '<path class="r" d="M380 640 L960 150 L1480 600" fill="none" stroke="url(#rg)" stroke-width="9" stroke-linecap="round" stroke-linejoin="round"/></svg>')
SEAT = '<div class="seat">' + ICON.replace("<svg ", '<svg width="24" height="24" ') + '</div>'

PAGES = [  # archivo, título, enlace del menú
    ("index.html", "Rentalytica · Informes para gestores de alquiler vacacional", None),
    ("producto.html", "Producto · Rentalytica", "Producto"),
    ("como-funciona.html", "Cómo funciona · Rentalytica", "Cómo funciona"),
    ("calculadora.html", "Calculadora del propietario · Rentalytica", "Calculadora"),
    ("precios.html", "Precios · Rentalytica", "Precios"),
    ("piloto.html", "Programa piloto · Rentalytica", None),
    ("aviso-legal.html", "Aviso legal · Rentalytica", None),
    ("privacidad.html", "Política de privacidad · Rentalytica", None),
    ("cookies.html", "Política de cookies · Rentalytica", None),
]
DESC = {
    "index.html": "Informe mensual automático para cada propietario y panel con lo que gana cada piso. Para co-anfitriones y gestoras de alquiler vacacional en España.",
    "producto.html": "Panel de cartera, informe PDF por propietario y avisos de noches sin vender.",
    "como-funciona.html": "Exportas tus reservas, nosotros calculamos y recibes informes y panel cada mes.",
    "calculadora.html": "Calcula cuánto le llega al propietario de cada reserva de Airbnb.",
    "precios.html": "Un precio por gestor, no por piso. Prueba gratis 2 meses.",
    "piloto.html": "5 plazas gratis durante 2 meses para gestores de pisos turísticos.",
    "aviso-legal.html": "Aviso legal de Rentalytica.",
    "privacidad.html": "Cómo trata Rentalytica los datos personales.",
    "cookies.html": "Qué cookies usa la web de Rentalytica.",
}
# Datos del titular: rellenar antes de publicar. Mientras estén vacíos, salen marcados en amarillo.
TITULAR = {"{{TITULAR}}": "Franco Panero", "{{NIF}}": "Y0000000Z",
           "{{DOMICILIO}}": "Calle Jerónimo de Roda 1, 30001 Murcia (España)", "{{EMAIL}}": "contacto.rentalytica@gmail.com"}


AC = ' aria-current="page"'


def header(cur):
    links = "".join(
        f'<a href="{f}"{AC if f == cur else ""}>{lab}</a>'
        for f, _, lab in PAGES if lab)
    pil = AC if cur == "piloto.html" else ""
    return f'''<header class="top"><div class="wrap">
<a class="logo" href="index.html" aria-label="Rentalytica, inicio">{ICON}<span><b>R</b>entalytica</span></a>
<button class="menu-btn" id="menu-btn" aria-expanded="false" aria-controls="nav" aria-label="Abrir menú"><svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M4 7h16M4 12h16M4 17h16"/></svg></button>
<nav class="nav" id="nav" aria-label="Principal">{links}<a class="btn" href="piloto.html"{pil}>Probar gratis</a></nav>
</div></header>'''


FOOTER = f'''<footer><div class="wrap">
<div style="display:grid;gap:14px;align-content:start"><a class="logo" href="index.html">{ICON}<span><b>R</b>entalytica</span></a><p style="max-width:34ch">Informes y datos para co-anfitriones y gestoras de alquiler vacacional. Desde Málaga, para toda España.</p></div>
<div><h4>Producto</h4><nav><a href="producto.html">Qué recibes</a><a href="como-funciona.html">Cómo funciona</a><a href="calculadora.html">Calculadora</a><a href="precios.html">Precios</a></nav></div>
<div><h4>Contacto</h4><nav><a href="piloto.html">Programa piloto</a><a href="https://www.linkedin.com/company/rentalytica" target="_blank" rel="noopener">LinkedIn</a><a href="https://www.instagram.com/rentalytica/" target="_blank" rel="noopener">Instagram</a><span class="mail">contacto.rentalytica@gmail.com</span></nav></div>
<div class="base"><span>© 2026 Rentalytica</span><nav class="legal-links" aria-label="Legal"><a href="aviso-legal.html">Aviso legal</a><a href="privacidad.html">Privacidad</a><a href="cookies.html">Cookies</a></nav></div>
</div></footer>'''

FONTS = ''  # tipografías alojadas en la propia web (fonts/), sin pedir nada a Google


def body(name):
    b = (SRC / "pages" / name).read_text()
    for k, v in TITULAR.items():
        b = b.replace(k, v if not v.startswith("[") else f'<mark class="fill">{v}</mark>')
    for k, v in {"{{ICON}}": ICON, "{{CHECK}}": CHECK, "{{CHECK_MINT}}": CHECK_MINT, "{{ROOF}}": ROOF, "{{SEATS}}": SEAT * 5}.items():
        b = b.replace(k, v)
    return header(name) + "\n<main>\n" + b + "\n</main>\n" + FOOTER + '\n<script src="app.js"></script>\n'


def full(name, title):
    return f'''<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{title}</title>
<meta name="description" content="{DESC[name]}">
<meta property="og:title" content="{title}">
<meta property="og:description" content="{DESC[name]}">
<meta property="og:locale" content="es_ES">
<link rel="icon" type="image/png" href="img/favicon.png">
{FONTS}
<link rel="stylesheet" href="style.css">
</head>
<body>
{body(name)}</body>
</html>
'''


for d in (SITE, ART):
    shutil.rmtree(d, ignore_errors=True); (d / "img").mkdir(parents=True)
    for f in ("style.css", "app.js"):
        shutil.copy(SRC / f, d / f)
    for f in (SRC / "img").iterdir():
        shutil.copy(f, d / "img" / f.name)
    (d / "fonts").mkdir(exist_ok=True)
    for f in (SRC / "fonts").iterdir():
        shutil.copy(f, d / "fonts" / f.name)

for name, title, _ in PAGES:
    (SITE / name).write_text(full(name, title))
    if name == "index.html":   # la página principal del artifact va sin <!doctype>, la envuelve Claude
        (ART / "index.html").write_text(
            f'<title>Rentalytica</title>\n<meta name="claude:viewport-fit-sides" content="cover">\n'
            f'<meta name="description" content="{DESC[name]}">\n{FONTS}\n<link rel="stylesheet" href="style.css">\n{body(name)}')
    else:
        (ART / name).write_text(full(name, title))
print("ok", [p[0] for p in PAGES])
