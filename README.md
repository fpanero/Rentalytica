<p align="center">
  <img src="marca/logo/rentalytica_logo_color.svg" alt="Rentalytica" width="320">
</p>

<p align="center">
  <b>Informes mensuales para propietarios y paneles de datos para gestores de alquiler vacacional.</b><br>
  <a href="https://fpanero.github.io/Rentalytica/"><b>Ver la web</b></a>
</p>

---

## Qué es Rentalytica

Rentalytica convierte las exportaciones de reservas de Airbnb y Booking en:

- **Un informe mensual en PDF para cada propietario**, con la liquidación línea a línea (comisiones, limpiezas, IVA y gastos) que siempre cuadra al céntimo con lo que se le transfiere.
- **Un panel de cartera** con los ingresos, la ocupación y el precio medio por noche de cada piso.
- **Avisos** de noches sueltas sin vender y de pisos que rinden por debajo de lo normal.

Está pensado para co-anfitriones y gestoras que llevan pisos de varios propietarios y hoy preparan las liquidaciones a mano en Excel.

## Web

**https://fpanero.github.io/Rentalytica/**

| Página | Contenido |
|---|---|
| [Inicio](https://fpanero.github.io/Rentalytica/) | Presentación, del CSV de Airbnb al informe del propietario |
| [Producto](https://fpanero.github.io/Rentalytica/producto.html) | Panel interactivo de ejemplo, informe PDF y avisos |
| [Cómo funciona](https://fpanero.github.io/Rentalytica/como-funciona.html) | Los tres pasos del servicio y el tratamiento de los datos |
| [Calculadora](https://fpanero.github.io/Rentalytica/calculadora.html) | Cuánto le llega al propietario de cada reserva |
| [Precios](https://fpanero.github.io/Rentalytica/precios.html) | Planes y coste por piso |
| [Programa piloto](https://fpanero.github.io/Rentalytica/piloto.html) | Solicitud para probar el servicio |

La web se publica automáticamente en GitHub Pages cada vez que se sube un cambio en la carpeta `web/`.

## Estructura del repositorio

```
├── sistema/         Ingesta de datos, modelos dbt e informe PDF por propietario
├── datos_prueba/    Gestores ficticios con sus resultados esperados, para validar el sistema
├── web/             Código fuente de la web (src/) y script que la genera (build.py)
├── marca/           Logo en SVG/PNG y guía de marca
└── .github/         Publicación automática de la web en GitHub Pages
```

## Tecnología

| Parte | Herramientas |
|---|---|
| Ingesta | Python y pandas: lectura de los CSV de Airbnb (español e inglés), limpieza y anonimización |
| Transformación | dbt Core, con DuckDB en local y BigQuery en producción |
| Calidad | Tests de dbt y comprobación contra resultados esperados al céntimo |
| Informes | PDF generado con ReportLab |
| Web | HTML, CSS y JavaScript sin frameworks, generada con Python y publicada en GitHub Pages |

## Puesta en marcha

### Sistema de datos

```bash
cd sistema
python -m venv .venv
.venv\Scripts\activate            # Windows  (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt

# Prueba completa con un gestor ficticio: carga, modelos, tests y PDF de cada propietario
python ejecutar.py --cliente gestor_a --datos ../datos_prueba/gestor_A_malaga_es --informes 2026-10 --gestor "Costa Sol Gestión"
```

Los resultados se guardan en `sistema/salidas/gestor_a/`. La instalación detallada y la configuración de BigQuery están en [`sistema/README.md`](sistema/README.md).

### Web

```bash
cd web
python build.py                   # genera web/site/
cd site
python -m http.server 8000        # abrir http://localhost:8000
```

Para cambiar contenidos, edita `web/src/pages/` (cada página), `web/src/style.css` (diseño) o `web/src/app.js` (animaciones y calculadoras), y vuelve a ejecutar `build.py`.

## Datos y privacidad

- En este repositorio solo hay **datos ficticios**.
- Los datos reales de clientes, los resultados y las credenciales no se suben nunca: están excluidos en `.gitignore`.
- Al importar reservas se eliminan los nombres de los huéspedes.

## Licencia

© 2026 Rentalytica. Todos los derechos reservados. Las tipografías Inter e Inter Tight se distribuyen bajo la SIL Open Font License.
