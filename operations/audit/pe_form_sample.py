"""One bounded PuntersEdge /v1/racing/form sample (3 credits) to the private archive.

Picks the next AU thoroughbred race from /v1/racing/events (1 credit-class
call) and stores the raw form JSON privately for schema inspection. No
public output beyond counts.
"""
import json
import os
from datetime import datetime, timezone

from puntersedge_adapter import Client
from operations.private_delivery import Sink

client = Client(budget=3)
events = client.get('/v1/racing/events', dict(hours_ahead=48, categories='horse', country='AU'))
races = sorted((r for r in events if r.get('country') == 'AU' and r.get('category') == 'horse'
                and r.get('start_time', '') > datetime.now(timezone.utc).isoformat()), key=lambda r: r['start_time'])
race = races[0]
form = client.get('/v1/racing/form', dict(race_id=race['race_id'], runs=10))
stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
Sink().commit({f'pe-samples/form-{stamp}.json': json.dumps(dict(race=race, form=form), indent=1).encode()},
              message='PuntersEdge form schema sample [skip ci]')
print(json.dumps(dict(runners=len(form.get('runners', [])), runs=sum(len(r.get('runs', [])) for r in form.get('runners', [])))))
