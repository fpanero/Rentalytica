-- Aviso (no bloquea): un propietario con neto negativo suele indicar un gasto mal asignado.
{{ config(severity='warn') }}
select propietario_id, mes, neto_a_pagar
from {{ ref('liquidaciones_mensuales') }}
where neto_a_pagar < 0
