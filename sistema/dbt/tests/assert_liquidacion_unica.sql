-- Una sola liquidación por propietario y mes.
select propietario_id, mes, count(*) as filas
from {{ ref('liquidaciones_mensuales') }}
group by propietario_id, mes
having count(*) > 1
