select propietario_id, nombre, email, comision_pct, base_comision, limpieza_para, iva_comision
from {{ source('crudo', 'raw_propietarios') }}
