-- Un piso no puede tener dos estancias la misma noche.
select piso_id, fecha, count(*) as estancias
from {{ ref('int_noches_vendidas') }}
group by piso_id, fecha
having count(*) > 1
