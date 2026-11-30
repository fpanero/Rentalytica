-- Una fila por estancia. Las estancias largas que Airbnb paga en plazos se vuelven a unir aquí.
select
    piso_id,
    codigo,
    min(fecha_inicio)                                         as fecha_inicio,
    max(fecha_fin)                                            as fecha_fin,
    sum(noches)                                               as noches,
    sum(ingresos_brutos - tarifa_limpieza)                    as ingreso_alojamiento,
    sum(ingresos_brutos - tarifa_limpieza) / sum(noches)      as precio_noche
from {{ ref('stg_lineas') }}
where tipo = 'reserva' and not es_cancelada and noches > 0
group by piso_id, codigo
