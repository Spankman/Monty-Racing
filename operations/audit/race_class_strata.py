"""Conservative class grouping for verified research inputs, preserving raw labels."""
import re

BANDS = ((50, 55), (56, 60), (61, 65), (66, 70), (71, 78), (79, 85))
GROUPS = ('MAIDEN', *(f'CLASS_{i}' for i in range(1, 7)), 'RESTRICTED_RATINGS',
          *(f'BM_{lo}_{hi}' for lo, hi in BANDS), 'BM_86_PLUS', 'OPEN_HANDICAP',
          'LISTED', 'GROUP_3', 'GROUP_2', 'GROUP_1')


def class_stratum(raw, country):
    """Return (status, stratum, exact benchmark); caller retains raw and provenance."""
    if country != 'AU':
        return 'JURISDICTION_UNMAPPED', None, None
    if not isinstance(raw, str) or not raw.strip():
        return 'MISSING', None, None
    label = ' '.join(raw.upper().split())
    benchmark = {int(n) for n in re.findall(r'\b(?:BM|BENCHMARK)\s*(\d+)\b', label)}
    classes = set(re.findall(r'\b(?:CL|CLASS)\s*([1-6])\b', label))
    elite = set(re.findall(r'\b(?:GROUP|GRP|G)\s*([1-3])\b', label))
    tags = {f'CLASS_{n}' for n in classes} | {f'GROUP_{n}' for n in elite}
    for pattern, tag in (
        (r'\b(?:MAIDEN|MDN)\b', 'MAIDEN'),
        (r'\bLISTED\b', 'LISTED'),
        (r'\b(?:OPEN HANDICAP|OPEN HCAP)\b', 'OPEN_HANDICAP'),
        (r'^0\s*[-–]\s*\d{2,3}\b|\bRESTRICTED RATINGS\b', 'RESTRICTED_RATINGS'),
    ):
        if re.search(pattern, label):
            tags.add(tag)
    if len(benchmark) > 1 or len(tags) + bool(benchmark) > 1:
        return 'AMBIGUOUS', None, None
    if benchmark:
        n = benchmark.pop()
        group = next((f'BM_{lo}_{hi}' for lo, hi in BANDS if lo <= n <= hi), None)
        if n >= 86:
            group = 'BM_86_PLUS'
        return ('MAPPED' if group else 'UNMAPPED'), group, n
    return ('MAPPED', tags.pop(), None) if tags else ('UNMAPPED', None, None)
