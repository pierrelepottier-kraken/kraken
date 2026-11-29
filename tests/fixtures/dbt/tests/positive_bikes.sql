select station_id
from {{ ref('stations') }}
where bikes < 0
