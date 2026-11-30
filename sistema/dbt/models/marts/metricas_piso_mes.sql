-- Métricas por piso y mes, calculadas por noche de estancia.
with noches as (
    select
        d.piso_id,
        d.fecha,
        d.mes,
        case when v.piso_id is not null then true else false end as ocupada,
        coalesce(v.precio_noche, 0)                              as ingreso
    from {{ ref('int_noches_disponibles') }} d
    left join {{ ref('int_noches_vendidas') }} v
        on v.piso_id = d.piso_id and v.fecha = d.fecha
),

-- Huecos: tramos seguidos de noches libres (técnica de "islas")
islas as (
    select
        *,
        row_number() over (partition by piso_id, mes order by fecha)
          - row_number() over (partition by piso_id, mes, ocupada order by fecha) as grupo
    from noches
),

limites as (
    select piso_id, mes, min(fecha) as primera, max(fecha) as ultima
    from noches
    group by piso_id, mes
),

huecos as (
    select piso_id, mes, grupo, count(*) as largo, min(fecha) as desde, max(fecha) as hasta
    from islas
    where not ocupada
    group by piso_id, mes, grupo
),

-- Noches huérfanas: huecos de 1-2 noches con ocupación a ambos lados dentro del mes
huerfanas as (
    select h.piso_id, h.mes, sum(h.largo) as noches_huerfanas
    from huecos h
    join limites l on l.piso_id = h.piso_id and l.mes = h.mes
    where h.largo <= 2 and h.desde > l.primera and h.hasta < l.ultima
    group by h.piso_id, h.mes
),

agregado as (
    select
        piso_id,
        mes,
        count(*)                                        as noches_disponibles,
        sum(case when ocupada then 1 else 0 end)        as noches_vendidas,
        sum(ingreso)                                    as ingreso_alojamiento
    from noches
    group by piso_id, mes
)

select
    a.piso_id,
    p.nombre_interno,
    p.propietario_id,
    a.mes,
    a.noches_disponibles,
    a.noches_vendidas,
    round(100.0 * a.noches_vendidas / a.noches_disponibles, 2)                         as ocupacion_pct,
    round(a.ingreso_alojamiento, 2)                                                    as ingreso_alojamiento,
    round(case when a.noches_vendidas > 0
               then a.ingreso_alojamiento / a.noches_vendidas else 0 end, 2)           as adr,
    round(a.ingreso_alojamiento / a.noches_disponibles, 2)                             as revpar,
    coalesce(h.noches_huerfanas, 0)                                                    as noches_huerfanas
from agregado a
join {{ ref('stg_pisos') }} p on p.piso_id = a.piso_id
left join huerfanas h on h.piso_id = a.piso_id and h.mes = a.mes
