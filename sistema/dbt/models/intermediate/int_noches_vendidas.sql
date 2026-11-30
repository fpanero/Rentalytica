-- Una fila por piso y noche ocupada (la noche de salida no cuenta).
select
    e.piso_id,
    c.fecha,
    c.mes,
    e.codigo,
    e.precio_noche
from {{ ref('int_estancias') }} e
join {{ source('crudo', 'raw_calendario') }} c
    on c.fecha >= e.fecha_inicio and c.fecha < e.fecha_fin
