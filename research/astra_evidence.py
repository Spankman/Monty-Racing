"""Prior result validation and aggregate-only roster diagnostics. No model fitting."""
from collections import Counter, defaultdict


def official_status(r):
    """A race being resulted is insufficient. Require explicit official evidence."""
    result = str(r.get('result_status') or '').strip().casefold()
    state = str(r.get('status') or '').strip().casefold()
    other = str(r.get('race_status') or '').strip().casefold()
    if result not in ('','official'):
        return False
    allowed = ('','official','resulted','final','completed')
    if state not in allowed or other not in allowed:
        return False
    if any(k in r and r[k] is not True for k in ('official','is_official','results_final','is_resulted')):
        return False
    if any(r.get(k) not in (None,False,0) for k in ('abandoned','is_abandoned','cancelled','is_cancelled','void')):
        return False
    return result=='official' or state=='official' or r.get('official') is True


# Inspect only contractual metadata. Never use payout counts or place result values.
TERM_KEYS=('NUMBER_OF_PLACES','PLACE_TERMS','NUM_PLACES','PLACES_PAID',
           'PLACE_NUMBER_OF_WINNERS','PLACE_NUM_WINNERS','PLACE_WINNERS_COUNT',
           'PLACE_NUMBER_OF_PLACES','PLACE_PLACES_PAID','PLACE_MARKET_NUMBER_OF_WINNERS',
           'PLACE_MARKET_NUM_WINNERS','PLACE_MARKET_PLACES','NUMBER_OF_PLACES_PAID')


def terms_schema(columns,stats):
    names={x.strip().upper().replace(' ','_') for x in columns}
    for key in TERM_KEYS:
        if key in names:
            stats['terms_header_'+key]+=1
    stats['months_with_candidate_terms']+=int(bool(names.intersection(TERM_KEYS)))
    stats['months_with_other_terms_like_headers']+=int(any(
        ('PLACE' in k and any(w in k for w in ('TERM','PAID','NUM','COUNT','RULE')))
        and k not in TERM_KEYS for k in names))


def field_difference(c, members, raw):
    from research.astra_extract import active_rows, name
    active=active_rows(raw)
    if active is None:
        c['invalid_scratch_flags']+=1
        return
    live={tab:nm for tab,nm,removed,_ in members if removed is False}
    removed={tab:nm for tab,nm,flag,_ in members if flag is True}
    extra=active.keys()-live.keys()
    absent=live.keys()-active.keys()
    c['mismatch_fields']+=1
    c['krok_extra_tabs']+=len(extra)
    c['betfair_extra_tabs']+=len(absent)
    c['both_sides_extra']+=int(bool(extra and absent))
    c['krok_extra_absent_betfair']+=len(extra-removed.keys())
    c['krok_extra_marked_removed']+=len(extra & removed.keys())
    def agrees(tab,other):
        nm,origin=name(active[tab].get('name'))
        return bool(nm and nm==other[0] and not (origin and other[1] and origin!=other[1]))
    c['krok_extra_removed_same_identity']+=sum(agrees(t,removed[t]) for t in extra & removed.keys())
    common_ok=all(agrees(t,live[t]) for t in live.keys() & active.keys())
    c['common_identity_disagreement']+=int(not common_ok)
    # Diagnostic only. A removal disagreement remains an exclusion.
    c['only_matching_removal_disputes']+=int(bool(extra and len(live)>=2 and not absent
        and common_ok and all(t in removed and agrees(t,removed[t]) for t in extra)))


class Evidence:
    def __init__(self):
        self.years=defaultdict(Counter)
        self.months=defaultdict(Counter)
        self.last={}
        self.tab_ids={}

    def market(self,d,fields):
        c=self.years[str(d.year)]
        m=self.months[d.isoformat()[:7]]
        counts=Counter(n for f in fields for _,(n,_),removed,_ in f['members'] if removed is False)
        for f in fields:
            for tab,(nm,origin),removed,sid in f['members']:
                if removed is not False or not tab or not nm or not sid or counts[nm]!=1:
                    continue
                c['bf_observations']+=1
                previous=self.last.get(nm)
                if previous:
                    old_day,old_tab,old_id,old_origin=previous
                    if old_origin and origin and old_origin!=origin:
                        c['bf_origin_change']+=1
                    elif 1<=(d-old_day).days<=365:
                        key=('same_tab_' if old_tab==tab else 'changed_tab_')+('same_id' if old_id==sid else 'changed_id')
                        c[key]+=1
                        m[key]+=1
                        if old_tab!=tab and old_id!=sid:
                            c['id_changed_numeric_format_only']+=int(
                                old_id.split('.')[0]==sid.split('.')[0] and
                                all(x.isdigit() or (x.endswith('.0') and x[:-2].isdigit()) for x in (old_id,sid)))
                old=self.tab_ids.get((nm,tab))
                if old and 1<=(d-old[0]).days<=365:
                    c['repeat_name_tab_same_id' if old[1]==sid else 'repeat_name_tab_changed_id']+=1
                self.last[nm]=(d,tab,sid,origin)
                self.tab_ids[nm,tab]=(d,sid)

    def conflicts(self,d,roster,gate):
        c=self.years[str(d.year)]
        for a in roster:
            nm=a['name']
            if len(gate.countries[nm])>1:
                continue
            flags=[]
            for source in ('b','k'):
                ids=gate.identities[nm,source]
                if len(ids)>1:
                    flags.append(source+'_name_many_ids')
                if any(len(gate.aliases[source,v])>1 for v in ids):
                    flags.append(source+'_id_many_names')
            if flags:
                c['conflict_'+'__'.join(flags)]+=1
                c['conflict_total']+=1
                self.months[d.isoformat()[:7]]['conflict_total']+=1

    def summary(self):
        return dict(years=self.years,months=self.months)
