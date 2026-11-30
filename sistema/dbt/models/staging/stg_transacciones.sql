-- Todas las filas del historial de Airbnb, con tipos normalizados.
select
    fichero,
    fecha_pago,
    mes_pago,
    tipo,                                   -- reserva | ajuste | pago
    codigo,
    fecha_inicio,
    fecha_fin,
    noches,
    anuncio,
    detalles,
    coalesce(importe, 0)          as importe,
    coalesce(pagado, 0)           as pagado,
    coalesce(tarifa_servicio, 0)  as tarifa_servicio,
    coalesce(tarifa_limpieza, 0)  as tarifa_limpieza,
    coalesce(ingresos_brutos, 0)  as ingresos_brutos,
    -- Una reserva cancelada cobra (reembolso parcial) pero no ocupa noches
    case when lower(coalesce(detalles, '')) like '%cancel%' then true else false end as es_cancelada
from {{ source('crudo', 'raw_transacciones') }}
