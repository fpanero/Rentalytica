-- Liquidación mensual por propietario. El mes es el mes en que Airbnb paga (fecha de pago).
with lineas as (
    select
        propietario_id,
        mes_pago                                                        as mes,
        sum(case when tipo = 'reserva' then 1 else 0 end)               as n_lineas_reserva,
        sum(case when tipo = 'reserva' then ingresos_brutos else 0 end) as ingresos_brutos,
        sum(case when tipo = 'reserva' then tarifa_servicio else 0 end) as tarifa_servicio_airbnb,
        sum(case when tipo = 'reserva' then importe else 0 end)         as importe_reservas,
        sum(case when tipo = 'ajuste' then importe else 0 end)          as ajustes,
        sum(case when tipo = 'reserva' then tarifa_limpieza else 0 end) as limpieza_cobrada
    from {{ ref('stg_lineas') }}
    group by propietario_id, mes_pago
),

gastos as (
    select p.propietario_id, g.mes, sum(g.importe) as gastos_propietario
    from {{ ref('stg_gastos') }} g
    join {{ ref('stg_pisos') }} p on g.piso_id = p.piso_id
    where g.a_cargo_de = 'propietario'
    group by p.propietario_id, g.mes
),

base as (
    select
        o.propietario_id,
        o.nombre                                     as propietario,
        m.mes,
        o.comision_pct,
        o.base_comision                              as regla_base,
        o.limpieza_para,
        o.iva_comision                               as regla_iva,
        coalesce(l.n_lineas_reserva, 0)              as n_lineas_reserva,
        coalesce(l.ingresos_brutos, 0)               as ingresos_brutos,
        coalesce(l.tarifa_servicio_airbnb, 0)        as tarifa_servicio_airbnb,
        coalesce(l.importe_reservas, 0)              as importe_reservas,
        coalesce(l.ajustes, 0)                       as ajustes,
        coalesce(l.limpieza_cobrada, 0)              as limpieza_cobrada,
        coalesce(g.gastos_propietario, 0)            as gastos_propietario
    from {{ ref('stg_propietarios') }} o
    cross join {{ ref('int_meses') }} m
    left join lineas l on l.propietario_id = o.propietario_id and l.mes = m.mes
    left join gastos g on g.propietario_id = o.propietario_id and g.mes = m.mes
),

calculo as (
    select
        *,
        importe_reservas + ajustes as neto_plataforma,
        case when regla_base = 'alojamiento'
             then importe_reservas + ajustes - limpieza_cobrada
             else importe_reservas + ajustes end as base_comision
    from base
),

-- Redondeo como en una factura: la comisión se redondea a céntimos y el IVA se calcula
-- sobre la comisión ya redondeada. Así las líneas del informe suman exactamente el neto.
comision as (
    select
        *,
        round(base_comision * comision_pct / 100, 2) as comision_gestor
    from calculo
),

final as (
    select
        *,
        case when regla_iva = 'si' then round(comision_gestor * 0.21, 2) else 0 end as iva_comision,
        case when limpieza_para = 'gestor' then limpieza_cobrada else 0 end         as limpieza_retenida_gestor
    from comision
)

select
    propietario_id,
    propietario,
    mes,
    n_lineas_reserva,
    round(ingresos_brutos, 2)          as ingresos_brutos,
    round(tarifa_servicio_airbnb, 2)   as tarifa_servicio_airbnb,
    round(importe_reservas, 2)         as importe_reservas,
    round(ajustes, 2)                  as ajustes,
    round(neto_plataforma, 2)          as neto_plataforma,
    round(limpieza_cobrada, 2)         as limpieza_cobrada,
    round(base_comision, 2)            as base_comision,
    round(comision_gestor, 2)          as comision_gestor,
    round(iva_comision, 2)             as iva_comision,
    round(limpieza_retenida_gestor, 2) as limpieza_retenida_gestor,
    round(gastos_propietario, 2)       as gastos_propietario,
    round(round(neto_plataforma, 2) - comision_gestor - iva_comision
          - round(limpieza_retenida_gestor, 2) - round(gastos_propietario, 2), 2)
                                       as neto_a_pagar
from final
