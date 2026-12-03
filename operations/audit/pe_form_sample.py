"""One bounded PuntersEdge /v1/racing/form sample (3 credits) to the private archive.

Picks the next AU thoroughbred race from /v1/racing/events (1 credit-class
call) and stores the raw form JSON privately for schema inspection. No
public output beyond counts.
"""
import json
import os
from datetime import datetime, timezone  # noqa

from puntersedge_adapter import Client
from operations.private_delivery import Sink

client = Client(budget=3)
race = dict(race_id=os.environ.get('PE_RACE_ID', '241524aa-ccd1-495a-811a-9813682d6b32'))
form = client.get('/v1/racing/form', dict(race_id=race['race_id'], runs=10))
stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
Sink().commit({f'pe-samples/form-{stamp}.json': json.dumps(dict(race=race, form=form), indent=1).encode()},
              message='PuntersEdge form schema sample [skip ci]')
print(json.dumps(dict(runners=len(form.get('runners', [])), runs=sum(len(r.get('runs', [])) for r in form.get('runners', [])))))
