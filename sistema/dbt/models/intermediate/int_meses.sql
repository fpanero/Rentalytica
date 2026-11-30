-- Meses con datos de pago: son los meses que se liquidan y se analizan.
select distinct mes_pago as mes
from {{ ref('stg_transacciones') }}
