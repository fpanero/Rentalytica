# Rentalytica

Informes mensuales para propietarios y paneles de datos para co-anfitriones y gestoras de alquiler vacacional.
Código del sistema de datos, de la web y recursos de marca.

## Estructura

| Carpeta | Qué hay |
|---|---|
| `sistema/` | Ingesta en Python + modelos dbt + informe PDF por propietario. Ver `sistema/README.md` |
| `datos_prueba/` | 3 gestores ficticios con sus resultados esperados, para validar el sistema |
| `web/` | Código fuente de la web (`src/`) y `build.py`, que genera la web final en `web/site/` |
| `marca/` | Logo en SVG y PNG y guía de marca |

## Trabajo diario

```bash
git pull                 # traer los últimos cambios
# ...cambiar archivos...
git add .
git commit -m "Describe el cambio"
git push
```

## Web

```bash
cd web
python build.py         # genera web/site/ (9 páginas)
cd site && python -m http.server 8000   # verla en http://localhost:8000
```

Para cambiar textos: editar `web/src/pages/*.html` (contenido de cada página), `web/src/style.css` (diseño)
o `web/src/app.js` (animaciones y calculadoras), y volver a ejecutar `build.py`.
Los datos del titular del aviso legal están al principio de `web/build.py`.

## Sistema

Ver `sistema/README.md` (instalación en Windows, BigQuery sandbox y ejecución).
Validación rápida con los datos de prueba:

```bash
cd sistema
python ejecutar.py --cliente gestor_a --datos ../datos_prueba/gestor_A_malaga_es --informes 2026-10 --gestor "Costa Sol Gestión"
```

Nunca se suben al repositorio datos reales de clientes, credenciales ni el archivo `.env`.
