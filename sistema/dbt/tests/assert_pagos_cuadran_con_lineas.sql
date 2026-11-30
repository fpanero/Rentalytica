-- Cada pago de Airbnb debe ser exactamente la suma de las líneas que cubre.
-- Si falla, se ha perdido o duplicado alguna fila en la ingesta.
with pagos as (
    select fichero, fecha_pago, sum(pagado) as pagado
    from {{ ref('stg_transacciones') }}
    where tipo = 'pago'
    group by fichero, fecha_pago
),
lineas as (
    select fichero, fecha_pago, sum(importe) as importe
    from {{ ref('stg_transacciones') }}
    where tipo <> 'pago'
    group by fichero, fecha_pago
)
select
    coalesce(p.fichero, l.fichero)       as fichero,
    coalesce(p.fecha_pago, l.fecha_pago) as fecha_pago,
    p.pagado,
    l.importe
from pagos p
full outer join lineas l on p.fichero = l.fichero and p.fecha_pago = l.fecha_pago
where abs(coalesce(p.pagado, 0) - coalesce(l.importe, 0)) > 0.05
