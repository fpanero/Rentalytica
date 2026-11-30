# Rentalytica · Sistema de datos

Convierte el historial de transacciones de Airbnb de un gestor en:

- **liquidaciones mensuales por propietario** (bruto, comisiones, limpieza, gastos y neto a pagar)
- **métricas por piso y mes** (ocupación, ADR, RevPAR y noches huérfanas)

```
CSV de Airbnb + config + gastos ──► ingesta (Python) ──► tablas *_raw ──► dbt (modelos + 19 tests) ──► resultados
                                    quita huéspedes                                               liquidaciones
                                    quita duplicados                                              métricas
                                    valida columnas
```

Hay dos destinos con el mismo código:

| Destino | Base de datos | Para qué | Coste |
|---|---|---|---|
| `dev` | DuckDB, un archivo en tu portátil | Desarrollar y probar | 0 € |
| `prod` | BigQuery en modo **sandbox** | Clientes reales y dashboards en Looker Studio | 0 € garantizado (ver abajo) |

Validado con los CSV de prueba: las liquidaciones y métricas de los gestores A y B, y la variante en formato Excel, coinciden al céntimo con `esperado/`. El fichero sin columna se rechaza sin cargar nada.

---

## 1. Instalación en Windows (una vez)

1. Instala **Python 3.12 o 3.13** desde python.org y marca *"Add python.exe to PATH"* en el instalador.
2. Abre una terminal (PowerShell) en esta carpeta y ejecuta:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Si PowerShell no deja activar el entorno, ejecuta antes `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.

Cada vez que abras una terminal nueva, activa el entorno con `.venv\Scripts\Activate.ps1`.

## 2. Probar con los datos de prueba (DuckDB, sin cuentas)

Descomprime el ZIP de `03_Datos_de_prueba` y ejecuta:

```powershell
python ejecutar.py --cliente gestor_a --datos "..\03_Datos_de_prueba\csv_prueba\gestor_A_malaga_es"
python herramientas\comparar_resultados.py "..\03_Datos_de_prueba\csv_prueba\gestor_A_malaga_es\esperado\liquidaciones_2026-10.csv" salidas\gestor_a\liquidaciones_2026-10.csv
```

Debe terminar con `PASS=30` y `Todo cuadra.`

### Informes PDF para los propietarios

Añade `--informes` con el mes de pago y el nombre de la gestora (el logo es opcional, en PNG):

```powershell
python ejecutar.py --cliente gestor_a --datos "..\03_Datos_de_prueba\csv_prueba\gestor_A_malaga_es" --informes 2026-10 --gestor "Costa Sol Gestión" --logo logo_gestora.png
```

Crea un PDF por propietario en `salidas\gestor_a\informes\2026-10\`. Antes de escribir cada PDF
se comprueba que las líneas de la liquidación suman exactamente el neto; si no, se para con un error.

## 3. Estructura de la carpeta de un cliente

```
<carpeta del cliente>/
├── airbnb/       uno o varios CSV del historial de Airbnb (todas sus cuentas y meses)
├── config/
│   ├── propietarios.csv   propietario_id, nombre, email, comision_pct, base_comision (alojamiento|total),
│   │                      limpieza_para (gestor|propietario), iva_comision (si|no)
│   └── pisos.csv          piso_id, propietario_id, nombre_interno, anuncio_airbnb, alias_anuncio
│                          (otros títulos separados por |), ciudad, barrio, fecha_alta
└── gastos/       hoja de gastos: gasto_id, fecha, piso_id, concepto, importe, a_cargo_de (propietario|gestor)
```

Los datos de clientes **nunca** van dentro de este repositorio: `.gitignore` bloquea CSV, JSON, `datos/` y `salidas/`.

## 4. BigQuery sin pagar nunca nada

### Por qué es imposible que te cobren

Google solo puede cobrar a un proyecto que tenga una **cuenta de facturación** vinculada. Usamos BigQuery en **modo sandbox**: el proyecto se crea **sin tarjeta y sin cuenta de facturación**. Si algún día se superan los límites gratuitos (10 GB de almacenamiento y 1 TB de consultas al mes), BigQuery da error, pero no cobra.

El límite de consultas diario por sí solo no basta. Según la propia documentación de Google, es aproximado ("no está diseñado para limitar estrictamente los bytes procesados") y no cubre el almacenamiento. La única garantía absoluta es no vincular ninguna tarjeta.

Aun así, el sistema lleva más capas de seguridad:

| Capa | Qué hace |
|---|---|
| Sin cuenta de facturación (sandbox) | Google no tiene a quién cobrar |
| `maximum_bytes_billed: 1 GB` en dbt y en Python | Cualquier consulta que fuera a leer más de 1 GB se rechaza antes de ejecutarse. Una ejecución normal lee unos 100 MB |
| Solo trabajos de carga, nunca streaming ni DML | Las cargas son gratuitas y están permitidas en el sandbox |
| Límite de consultas diario (opcional, paso 6) | Cortafuegos extra |

### Las dos reglas que nunca debes romper

1. **No vincules nunca una tarjeta ni una cuenta de facturación** al proyecto. Si la consola te ofrece "Activar prueba gratuita", "Upgrade" o "Habilitar facturación", **di que no**.
2. **No uses tu clave de la cuenta de servicio en otro proyecto** que sí tenga facturación.

### Limitaciones del sandbox y cómo las resuelve el sistema

- **Las tablas caducan a los 60 días.** El sistema borra y vuelve a crear todas las tablas en cada ejecución, así que la cuenta atrás se reinicia cada vez. Además, los CSV del cliente son la fuente de verdad: si algo caducara, basta con volver a ejecutar.
- **No permite INSERT, UPDATE, DELETE ni streaming.** No se usan: todo son cargas y `CREATE OR REPLACE`.

### Configuración (una vez, unos 15 minutos)

Hazlo con la cuenta de Google de Rentalytica.

1. **Crear el proyecto:** entra en console.cloud.google.com → selector de proyectos → *Proyecto nuevo* → nombre `rentalytica` → *Crear*. Apunta el **ID del proyecto** (por ejemplo, `rentalytica-123456`).
2. **Activar el sandbox:** abre BigQuery desde el menú. Debe aparecer el aviso *"Sandbox"* o *"Estás usando el sandbox de BigQuery"*. Si te pide facturación, cancela.
3. **Comprobar que no hay facturación:** menú → *Facturación*. Debe decir que el proyecto **no tiene ninguna cuenta de facturación vinculada**.
4. **Crear la cuenta de servicio** (el "usuario" con el que se conecta el programa): menú → *IAM y administración* → *Cuentas de servicio* → *Crear cuenta de servicio* → nombre `rentalytica-etl` → asígnale los roles **Editor de datos de BigQuery** y **Usuario de trabajos de BigQuery** → *Listo*.
5. **Descargar su clave:** entra en la cuenta de servicio → *Claves* → *Agregar clave* → *Crear clave nueva* → JSON. Guárdala **fuera** de esta carpeta, por ejemplo en `C:\Users\fran2\claves\rentalytica-bigquery.json`. Es una contraseña: no la compartas ni la subas a GitHub.
6. **(Opcional) Límite diario de consultas:** *IAM y administración* → *Cuotas y límites del sistema* → filtra por *BigQuery API* → *Query usage per day* → *Editar* → pon `0.03` (TiB, unos 30 GB al día) → *Enviar*. Si la consola no te deja en el sandbox, no pasa nada: las dos primeras capas ya garantizan el coste cero.
7. **Configurar el sistema:** copia `.env.example` como `.env` y rellena `GCP_PROJECT` y `GCP_KEYFILE`.
8. **Probar:**

```powershell
python ejecutar.py --cliente gestor_a --datos "..\03_Datos_de_prueba\csv_prueba\gestor_A_malaga_es" --destino prod
```

Verás en BigQuery dos datasets: `gestor_a_raw` (datos cargados) y `gestor_a` (modelos y resultados). Looker Studio se conecta a `gestor_a`.

### Si algún día necesitaras activar la facturación

Por ejemplo, para que las tablas no caduquen o para cargas incrementales. Entonces la garantía absoluta desaparece y hay que poner antes: el límite diario de consultas del paso 6, una alerta de presupuesto de 1 € y mantener `maximum_bytes_billed`. Con el volumen de Rentalytica seguiría costando 0 €, pero ya no sería imposible por diseño. No lo hagas sin revisarlo antes.

---

## 5. Qué hace cada pieza

| Archivo | Qué hace |
|---|---|
| `ejecutar.py` | Orquesta todo: ingesta → `dbt build` → exporta CSV a `salidas/<cliente>/` |
| `ingesta/lector_airbnb.py` | Lee los CSV (español o inglés, `,` o `;`), quita huéspedes y duplicados, valida columnas, anuncios y reglas |
| `ingesta/destinos.py` | Escribe en DuckDB o BigQuery con los topes de seguridad |
| `dbt/models/staging` | Limpieza y tipos |
| `dbt/models/intermediate` | Estancias (une los plazos de estancias largas), noches vendidas y disponibles |
| `dbt/models/marts` | `liquidaciones_mensuales` y `metricas_piso_mes` |
| `dbt/tests` | Cuadre de pagos, noches solapadas, liquidación única, ocupación válida, aviso de neto negativo |
| `informes/informe_propietario.py` | PDF mensual por propietario: resumen, liquidación, gastos, pisos, observaciones y evolución |
| `herramientas/comparar_resultados.py` | Compara un resultado con el esperado |

### Reglas de cálculo

- La liquidación usa el **mes de pago de Airbnb**. Las métricas usan el **mes de cada noche**.
- Una línea cuyo detalle contiene "cancel" cuenta como ingreso, pero no ocupa noches.
- `base_comision = alojamiento` excluye la limpieza de la base. `limpieza_para = gestor` retiene la limpieza al propietario.
- Redondeo como en una factura: la comisión se redondea a céntimos y el IVA se calcula sobre la comisión ya redondeada, para que las líneas del informe sumen exactamente el neto.
- Ningún nombre de piso, propietario ni porcentaje está en el código: todo sale de `config/`.

## 6. Siguientes pasos

- [x] PDF mensual por propietario
- [ ] Informe de diagnóstico de una página (gestor C, sin configuración)
- [ ] Dashboard en Looker Studio sobre BigQuery
- [ ] Ejecución automática con GitHub Actions
- [ ] Ajustar la ingesta al primer CSV real de Airbnb
