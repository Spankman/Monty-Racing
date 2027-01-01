"""Read-only: what does the stored 'last gear change' look like? Prints shapes and counts of standard gear words only."""
import os, re
from collections import Counter
from pathlib import Path
from operations.recovery_check import decryptor
from research.form_blend_dataset import load
d, done = decryptor(os.environ['MONTY_RECOVERY_KEY'], os.environ['MONTY_RECOVERY_PASSPHRASE'])
types, shape, words, years, inner, n = Counter(), Counter(), Counter(), Counter(), Counter(), 0
WORDS = ('blinkers', 'winkers', 'tongue tie', 'gelded', 'visor', 'pacifier', 'nose band', 'noseband', 'ear muffs', 'lugging bit', 'cross-over', 'norton bit', 'bar plates', 'first time', 'off', 'again', 'on')
def profs(x):
    if isinstance(x, dict):
        if isinstance(x.get('profile'), dict): yield x['profile']
        else:
            for v in x.values(): yield from profs(v)
    elif isinstance(x, list):
        for v in x: yield from profs(v)
try:
    for f in sorted(Path('private-pe/pe-backfill/rows').glob('*/*.json.gz.cms')):
        for p in profs(load(str(f), d)):
            g = p.get('last_gear_change'); n += 1; types[type(g).__name__] += 1
            if isinstance(g, dict): inner.update(k for k, v in g.items() if v not in (None, '', []))
            t = str(g or '').lower()
            if not t or t == 'none': types['empty'] += 1; continue
            words.update(w for w in WORDS if re.search(r'\b' + w + r'\b', t))
            m = re.search(r'\b(20\d\d)\b', t); years[m[1] if m else 'no year'] += 1
            shape[re.sub(r'[a-z]+', 'a', re.sub(r'\d', '9', t))[:60]] += 1
finally: done()
print('RESULT', n, types, inner); print('RESULT words', words); print('RESULT years', sorted(years.items())); print('RESULT shapes', shape.most_common(12))
