# CSV de prueba para validar el sistema

Datos **100% inventados** que imitan el historial de transacciones (ganancias) que exporta Airbnb. Sirven para construir y probar el sistema antes de tener un cliente real, y para comparar tus resultados con los **resultados correctos**, que están en cada carpeta `esperado/`.

> **Importante:** el formato está basado en las columnas conocidas del export de Airbnb, pero no es una copia de un fichero real. En cuanto consigas un CSV real (de un conocido o del primer gestor), compara cabeceras y formatos y ajusta tu ingesta. Por eso la ingesta debe buscar las columnas **por nombre**, no por posición.

## Contenido

```
csv_prueba/
├── gestor_A_malaga_es/          Caso principal: Málaga, español, 15 pisos, 6 propietarios, 2 cuentas, ago–oct 2026
│   ├── airbnb/                  6 CSV: uno por cuenta y mes (lo que te mandaría el gestor)
│   ├── config/                  propietarios.csv y pisos.csv (lo que rellenas en el alta)
│   ├── gastos/                  hoja de gastos que rellena el gestor
│   ├── variantes/               el CSV de octubre con otros formatos, para probar robustez
│   └── esperado/                liquidaciones por propietario (ago, sep, oct) y métricas por piso (sep, oct)
├── gestor_B_marbella_en/        Marbella, cuenta en inglés, 8 pisos, 3 propietarios, sep–oct 2026
│   └── (misma estructura)
├── gestor_C_diagnostico/        Un solo CSV de octubre, 12 pisos, sin configuración: para el diagnóstico gratis
│   └── esperado/                métricas por piso
└── herramientas/
    ├── comparar_resultados.py   compara tu salida con la esperada
    └── generar.py               regenera todo (semilla fija: siempre salen los mismos datos)
```

## Formato de los CSV de Airbnb

Cada fichero tiene dos tipos de filas:

- **Pago** (`Pago` / `Payout`): la transferencia de Airbnb al banco. Solo trae `Pagado`. **No la sumes como ingreso**: es la suma de las líneas que la siguen. Úsala para cuadrar.
- **Líneas** debajo de cada pago: `Reserva` / `Reservation` y `Ajuste de resolución` / `Resolution Adjustment`.

Columnas clave de una reserva:

| Columna (ES) | Columna (EN) | Significado |
|---|---|---|
| Ingresos brutos | Gross earnings | Lo que paga el huésped al anfitrión: alojamiento + limpieza |
| Tarifa de servicio | Service fee | Comisión de Airbnb al anfitrión |
| Importe | Amount | Lo que cobra el anfitrión = brutos − tarifa de servicio |
| Tarifa de limpieza | Cleaning fee | Parte de los brutos que corresponde a limpieza |
| Noches | Nights | Noches de esa línea (en estancias mensuales, solo las de ese pago) |
| Anuncio | Listing | Título del anuncio en Airbnb: se cruza con `pisos.csv` |

Diferencias entre gestores, a propósito:

| | Gestor A | Gestor B | Gestor C |
|---|---|---|---|
| Idioma de cabeceras | Español | Inglés | Español |
| Formato de fecha | DD/MM/AAAA | **MM/DD/AAAA** | DD/MM/AAAA |
| Tarifa de servicio Airbnb | 3% + IVA = 3,63% (tarifa dividida) | 15,5% (tarifa solo anfitrión) | 3,63% |
| Cuentas de Airbnb | 2 (principal + la de un propietario) | 1 | 1 |

## Reglas de cálculo usadas en `esperado/`

**Liquidación por propietario y mes.** Se asigna al mes en el que **Airbnb paga** (columna `Fecha`). Es lo que trae el CSV mensual y lo que suelen usar los gestores.

```
importe_reservas  = Σ Importe de las líneas "Reserva"
ajustes           = Σ Importe de las líneas "Ajuste de resolución" (pueden ser negativos)
neto_plataforma   = importe_reservas + ajustes
limpieza_cobrada  = Σ Tarifa de limpieza
base_comision     = neto_plataforma − limpieza_cobrada   si base_comision = "alojamiento"
                  = neto_plataforma                      si base_comision = "total"
comision_gestor   = base_comision × comision_pct / 100
iva_comision      = comision_gestor × 21%                si iva_comision = "si"
limpieza_retenida = limpieza_cobrada                     si limpieza_para = "gestor", si no 0
gastos_propietario= Σ gastos del mes (por fecha del gasto) con a_cargo_de = "propietario"
neto_a_pagar      = neto_plataforma − comision_gestor − iva_comision − limpieza_retenida − gastos_propietario
```

**Métricas por piso y mes.** Se calculan **por noche de estancia**, no por fecha de pago. Por eso necesitan también el CSV del mes anterior (reservas que empiezan a finales de mes y siguen en el siguiente).

```
noches_disponibles = días del mes (desde la fecha de alta si el piso empezó a mitad de mes)
noches_vendidas    = noches del mes ocupadas por reservas no canceladas
ingreso_alojamiento= Σ (Ingresos brutos − Tarifa de limpieza) / Noches, por cada noche del mes
ocupacion_pct      = noches_vendidas / noches_disponibles × 100
adr                = ingreso_alojamiento / noches_vendidas
revpar             = ingreso_alojamiento / noches_disponibles
noches_huerfanas   = huecos libres de 1–2 noches entre dos noches ocupadas, dentro del mes
```

Se asume que todas las noches estaban disponibles (el CSV no trae bloqueos de calendario). Agosto no tiene métricas esperadas porque faltaría el CSV de julio.

Si decides otra convención (por ejemplo, liquidar por fecha de entrada), tus cifras no coincidirán: es normal. Lo importante es elegir una, escribirla en el contrato y aplicarla siempre igual.

## Casos trampa escondidos (gestor A, salvo que se indique)

| # | Caso | Dónde | Qué debe hacer tu sistema |
|---|---|---|---|
| 1 | **Fila duplicada** exacta (fallo de exportación) | Octubre, cuenta principal, código `HM644L5RBS` | Detectarla y eliminarla; si no, el pago no cuadra con la suma de líneas |
| 2 | **Dos cuentas de Airbnb** | Pisos P12 y P13 (propietario PR04) vienen en `airbnb_cuenta_propietario_PR04_*.csv` | Unir los ficheros de todas las cuentas del gestor antes de liquidar |
| 3 | **Anuncio renombrado** | P07: "Ático Soho con terraza" hasta septiembre, "Ático Soho terraza y vistas" en octubre | Reconocer ambos nombres con la columna `alias_anuncio` de `pisos.csv` |
| 4 | **Estancia mensual pagada en 2 plazos** | P05, `HMGRWPG559`: 45 noches del 20/09 al 04/11; pago 1 el 21/09 (30 noches), pago 2 el 20/10 (15 noches) | Liquidar cada plazo en su mes y repartir las noches correctamente en las métricas |
| 5 | **Reserva que cruza de mes** | P02, entrada 28/09, salida 03/10 (y otras parecidas) | Ingreso en la liquidación de septiembre; noches de octubre en las métricas de octubre |
| 6 | **Cancelación con reembolso parcial** | P09, `HMRD4CMP0Y`: 3 noches, cobra el 50% | Cuenta como ingreso en la liquidación, **no** como noches ocupadas |
| 7 | **Ajuste negativo** | P03, `HMA3HCR2JH`: −45,00 € el 31/10 (compensación al huésped) | Restarlo del propietario |
| 8 | **Ajuste positivo** | P08, `HM8OJB4KXZ`: +120,00 € el 28/10 (cobro por daños) | Sumarlo al propietario |
| 9 | **Piso dado de alta a mitad de mes** | P15, alta el 15/09 | Noches disponibles en septiembre = 16, no 30 |
| 10 | **Piso que rinde poco** | P11 Teatinos (29% de ocupación en octubre) | Debe destacar en el ranking como el peor |
| 11 | **Limpieza a cargo del propietario** | PR02 y PR05: la limpieza no la retiene el gestor, pero cada limpieza (35 €) se carga como gasto | Aplicar la regla de cada propietario |
| 12 | **Gastos del gestor** | 24,90 € de amenities (P01) y 120,00 € de fotos (P14) | **No** descontarlos al propietario |
| 13 | **Ajuste en inglés** (gestor B) | M02, `HMSPNNOYZU`: −60,00 € | Mismo tratamiento que en español |
| 14 | **Formato Excel español** | `variantes/..._excel_punto_y_coma.csv`: separador `;` y decimales con coma | Leerlo igual que el original y obtener las mismas cifras |
| 15 | **Falta una columna** | `variantes/..._SIN_COLUMNA_LIMPIEZA.csv` | **No** generar informes: lanzar una alerta clara |

## Cómo usarlo

1. Carga los CSV del gestor A con tu ingesta (los 6 de `airbnb/`, juntos).
2. Ejecuta tus modelos de dbt.
3. Exporta tu liquidación de octubre a CSV con las mismas columnas que `esperado/liquidaciones_2026-10.csv` (al menos `propietario_id`, `mes` y `neto_a_pagar`).
4. Compara:
   ```
   python herramientas/comparar_resultados.py gestor_A_malaga_es/esperado/liquidaciones_2026-10.csv mi_liquidacion_2026-10.csv
   ```
5. Repite con las métricas (`metricas_piso_2026-10.csv`), con el gestor B y con las variantes.
6. Para el diagnóstico, usa solo `gestor_C_diagnostico/airbnb_ganancias_2026-10.csv`, sin configuración, y compara con sus métricas esperadas. Ese CSV no trae las reservas de finales de septiembre, así que los primeros días de octubre salen más vacíos: es una limitación real de pedir un solo mes.

Cuando todo cuadre con A, B y las dos variantes, tu sistema está listo para un cliente real.

## Datos de control

| Gestor | Mes | Total pagado por Airbnb (suma de filas "Pago") | Ficheros |
|---|---|---|---|
| A | ago 2026 | 68.362,03 € | ambas cuentas |
| A | sep 2026 | 55.357,84 € | ambas cuentas |
| A | oct 2026 | 41.319,63 € | ambas cuentas |
| B | sep 2026 | 35.284,03 € | |
| B | oct 2026 | 27.220,28 € | |

Si la suma de tus líneas de un mes no da exactamente esa cifra, algo se ha perdido o duplicado en la ingesta.
