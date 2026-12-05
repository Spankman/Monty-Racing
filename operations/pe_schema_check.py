"""Print PuntersEdge's published racing response schemas (OpenAPI, no credits)."""
import json
import urllib.request

for path in ('/openapi.json', '/v1/openapi.json', '/docs/openapi.json'):
    try:
        with urllib.request.urlopen('https://api.puntersedge.online' + path, timeout=20) as r:
            spec = json.loads(r.read())
        break
    except Exception as e:
        print(path, 'failed', type(e).__name__)
else:
    raise SystemExit('no spec')
paths = spec.get('paths', {})
for p in paths:
    if 'racing' in p:
        print('PATH', p, list(paths[p]))
schemas = spec.get('components', {}).get('schemas', {})
for name, s in schemas.items():
    props = s.get('properties', {})
    if any(k in props for k in ('race_number', 'start_time', 'runners', 'inplay', 'status')):
        print('\nSCHEMA', name)
        for k, v in props.items():
            print(' ', k, json.dumps({x: v[x] for x in ('type', 'enum', 'description', 'format', '$ref', 'anyOf') if x in v})[:300])
