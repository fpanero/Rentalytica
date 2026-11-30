-- Una fila por piso y noche disponible en los meses analizados (desde su fecha de alta).
select
    p.piso_id,
    c.fecha,
    c.mes
from {{ ref('stg_pisos') }} p
join {{ source('crudo', 'raw_calendario') }} c on c.fecha >= p.fecha_alta
join {{ ref('int_meses') }} m on c.mes = m.mes
