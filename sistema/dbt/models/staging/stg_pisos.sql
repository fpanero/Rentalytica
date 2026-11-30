select piso_id, propietario_id, nombre_interno, ciudad, barrio, fecha_alta
from {{ source('crudo', 'raw_pisos') }}
