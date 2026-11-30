-- Líneas de ingreso (reservas y ajustes) con su piso y su propietario.
select
    t.*,
    a.piso_id,
    p.propietario_id
from {{ ref('stg_transacciones') }} t
left join {{ source('crudo', 'raw_pisos_alias') }} a on t.anuncio = a.anuncio
left join {{ source('crudo', 'raw_pisos') }} p on a.piso_id = p.piso_id
where t.tipo in ('reserva', 'ajuste')
