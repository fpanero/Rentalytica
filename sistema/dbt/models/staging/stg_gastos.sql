select gasto_id, fecha, mes, piso_id, concepto, importe, a_cargo_de
from {{ source('crudo', 'raw_gastos') }}
