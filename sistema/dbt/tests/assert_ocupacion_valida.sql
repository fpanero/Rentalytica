select *
from {{ ref('metricas_piso_mes') }}
where ocupacion_pct < 0 or ocupacion_pct > 100 or noches_vendidas > noches_disponibles
