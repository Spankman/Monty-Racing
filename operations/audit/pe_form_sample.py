"""One bounded PuntersEdge results sample (2 credits) to the private archive."""
import json
from datetime import datetime, timezone

from puntersedge_adapter import Client
from operations.private_delivery import Sink

client = Client(budget=2)
results = client.get('/v1/racing/results', dict(date='2026-12-03', categories='horse', country='AU', limit=50))
stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
Sink().commit({f'pe-samples/results-{stamp}.json': json.dumps(results, indent=1).encode()},
              message='PuntersEdge results schema sample [skip ci]')
print('stored')
