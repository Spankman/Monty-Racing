"""Read-only audit of price provenance. No model or payout/finish analysis."""
import argparse
from collections import Counter, defaultdict
import csv
from datetime import date
import gzip
import json
import math
import os
from pathlib import Path
import sys

from operations.form_ledger_history import krok_days, partition
from operations.meeting_names import normal
from research.form_blend_dataset import AU, horse_name, iso, krok_race

YEARS=range(2020,2024)
MONTHS=(1,4,7,10)
FIELDS=('sp','starting_price','win_bsp','last_fixed_price','tote_dividend')
SOURCES=('starting_price_source','win_bsp_source','last_fixed_price_source','tote_dividend_source','sp_source')
ACTIVE={'ran','win_flag_only','loss_flag_only'}

def price(x):
    try:
        v=float(x)
        return v if math.isfinite(v) and v>1 else None
    except (TypeError,ValueError):
        return None

def integer(x):
    try:
        v=float(x)
        return int(v) if math.isfinite(v) and v.is_integer() and v>0 else None
    except (TypeError,ValueError):
        return None

def identity(tab,name):
    return integer(tab),horse_name(name)

def uniq(rows):
    if any(not k[0] or not k[1] for k,_ in rows) or len({k for k,_ in rows})!=len(rows) or len({k[0] for k,_ in rows})!=len(rows):
        return None
    return dict(rows)

def ledgers(root,year):
    p=root/f'{year}.csv.gz'
    if p.is_symlink() or not p.resolve().is_relative_to(root.resolve()): raise ValueError('unsafe_ledger_path')
    groups=defaultdict(list); c=Counter()
    with gzip.open(p,'rt',newline='') as f:
        for r in csv.DictReader(f):
            d=r['date']
            if date.fromisoformat(d).year!=year or r['period']!=('history_validation' if year==2023 else 'history_dev'):
                raise ValueError('ledger_partition')
            if r['country']!='AU': continue
            c['au_rows']+=1
            if r.get('outcome_status')=='scratched': continue
            groups[(d,normal(r['meeting']),integer(r['race']))].append(r)
    admitted={}
    for k,rows in groups.items():
        n=len(rows)
        if not k[1] or not k[2] or not 4<=n<=24 or any(r['outcome_status'] not in ACTIVE or r.get('scratched')=='true' or integer(r['field_size'])!=n for r in rows):
            c['ledger_field_rejected']+=1; continue
        roster=uniq([(identity(r['number'],r['horse']),r) for r in rows])
        if roster is None: c['ledger_identity_rejected']+=1; continue
        admitted[k]=roster
        c['ledger_fields']+=1
        c['ledger_starters']+=n
        c['ledger_sp_valid']+=sum(price(r.get('sp')) is not None for r in rows)
        c['ledger_sp_complete_fields']+=int(all(price(r.get('sp')) is not None for r in rows))
    return admitted,c

def markets(root,year,month):
    p=root/f'ANZ_Thoroughbreds_{year}_{month:02}.csv.gz'
    partition(p,root,'betfair',date(2023,12,31))
    groups=defaultdict(list); c=Counter()
    with gzip.open(p,'rt',newline='') as f:
        reader=csv.DictReader(f)
        required={'LOCAL_MEETING_DATE','TRACK','STATE_CODE','RACE_NO','TAB_NUMBER','SELECTION_NAME','WIN_MARKET_ID','WIN_RESULT','BEST_AVAIL_BACK_AT_SCHEDULED_OFF','WIN_BSP'}
        if not required.issubset(reader.fieldnames or []): raise ValueError('betfair_schema')
        for r in reader:
            d=iso(r['LOCAL_MEETING_DATE'])
            if not d or not d.startswith(f'{year}-{month:02}-'): c['date_excluded']+=1; continue
            if date.fromisoformat(d).year!=year: raise ValueError('betfair_partition')
            if r.get('RACING_TYPE') not in (None,'','Thoroughbred') or r['STATE_CODE'].upper() not in AU: continue
            k=(d,normal(r['TRACK']),integer(r['RACE_NO']))
            groups[k,str(r['WIN_MARKET_ID'])].append(r)
    out=defaultdict(list)
    for (k,mid),rows in groups.items():
        if not mid or not k[1] or not k[2]: continue
        if any(r['WIN_RESULT'].upper() not in ('WINNER','LOSER','REMOVED') for r in rows): c['unresolved_market']+=1; continue
        active=[r for r in rows if r['WIN_RESULT'].upper()!='REMOVED']
        if not 4<=len(active)<=24: continue
        roster=uniq([(identity(r['TAB_NUMBER'],r['SELECTION_NAME']),r) for r in active])
        if roster is None: c['market_identity_rejected']+=1; continue
        out[k].append(roster)
    return out,c

def reconcile(ledger,market):
    if set(ledger)!=set(market): return False
    for k,r in ledger.items():
        a=price(r.get('scheduled_off_back')); b=price(market[k].get('BEST_AVAIL_BACK_AT_SCHEDULED_OFF'))
        if (a is None)!=(b is None) or a is not None and abs(a-b)>1e-8: return False
    return True

def source_counts(ledger,raw,c):
    native=uniq([(identity(r.get('tab_number'),r.get('name')),r) for r in raw if r.get('is_scratched') is not True])
    if native is None: c['native_identity_rejected']+=1; return
    match=set(ledger)&set(native)
    if 5*len(match)<4*len(ledger): c['native_match_under80pct']+=1; return
    exact=set(ledger)==set(native)
    c['native_candidate_fields']+=1
    c['native_exact_fields']+=int(exact)
    c['native_matched_starters']+=len(match)
    for f in FIELDS:
        vals=[native[k].get(f) for k in match]
        c[f+'_present']+=sum(v is not None and v!='' for v in vals)
        c[f+'_valid']+=sum(price(v) is not None for v in vals)
        c[f+'_complete_exact_fields']+=int(exact and all(price(v) is not None for v in vals))
    for f in SOURCES:
        c[f+'_present']+=sum(bool(native[k].get(f)) for k in match)
    c['sp_and_starting_price_both_valid']+=sum(price(native[k].get('sp')) is not None and price(native[k].get('starting_price')) is not None for k in match)
    c['sp_and_starting_price_disagree']+=sum(price(native[k].get('sp')) is not None and price(native[k].get('starting_price')) is not None and abs(price(native[k]['sp'])-price(native[k]['starting_price']))>1e-8 for k in match)

def audit(ledger_root,bf_root,krok_root,decrypt):
    out={}
    for year in YEARS:
        ledger,c=ledgers(ledger_root,year); sample=Counter(); dates=set(); exact_dates=set(); sample_dates=set(); cache={}
        for month in range(1,13):
            bf,b=markets(bf_root,year,month); c.update(b)
            for k,lr in ledger.items():
                if not k[0].startswith(f'{year}-{month:02}-'): continue
                hits=bf.get(k,[])
                if len(hits)!=1:
                    c['no_unique_market']+=1; continue
                if not reconcile(lr,hits[0]):
                    c['roster_or_proxy_mismatch']+=1; continue
                c['exact_matched_fields']+=1; c['exact_matched_starters']+=len(lr); exact_dates.add(k[0])
                values=[price(r.get('WIN_BSP')) for r in hits[0].values()]
                c['valid_bsp_starters']+=sum(v is not None for v in values)
                if all(v is not None for v in values):
                    c['complete_bsp_fields']+=1; dates.add(k[0])
                if month in MONTHS and k[0]==f'{year}-{month:02}-15':
                    sample['ledger_sample_fields']+=1
                    if k[0] not in sample_dates:
                        sample_dates.add(k[0])
                    # Cache the one local-day race index, built from exact ±1 paths.
                    if k[0] not in cache:
                        cache[k[0]]=krok_days(krok_root,date.fromisoformat(k[0]),date(2023,12,31),decrypt,{})
                    native=krok_race(cache[k[0]],k[1],str(k[2]))
                    if not native: sample['native_race_missing']+=1; continue
                    source_counts(lr,native.get('runners') or [],sample)
        out[str(year)]={'coverage':dict(c),'exact_dates':len(exact_dates),'complete_bsp_dates':len(dates),'krok_sample_dates':len(sample_dates),'krok_sample':dict(sample)}
    return out

def selftest():
    k=(1,'runner'); p={k:{'scheduled_off_back':'2.5'}}
    assert reconcile(p,{k:{'BEST_AVAIL_BACK_AT_SCHEDULED_OFF':'2.50'}})
    assert not reconcile(p,{k:{'BEST_AVAIL_BACK_AT_SCHEDULED_OFF':'2.55'}})
    assert not reconcile(p,{(1,'other'):{'BEST_AVAIL_BACK_AT_SCHEDULED_OFF':'2.50'}})
    assert price('NaN') is None and price('1') is None and price('2.5')==2.5
    assert uniq([(k,{}),(k,{})]) is None
    c=Counter(); source_counts(p,[{'tab_number':1,'name':'Runner','starting_price':3.5,'win_bsp':4}],c)
    assert c['starting_price_valid']==1 and c['sp_valid']==0 and c['win_bsp_complete_exact_fields']==1
    print('synthetic checks passed')

def main():
    p=argparse.ArgumentParser();p.add_argument('--selftest',action='store_true');p.add_argument('--ledger',type=Path);p.add_argument('--betfair',type=Path);p.add_argument('--krok',type=Path);p.add_argument('--output',type=Path);args=p.parse_args()
    if args.selftest: selftest();return
    if os.environ.get('GITHUB_ACTIONS')!='true': raise ValueError('actions_only')
    from operations.recovery_check import decryptor
    decrypt,cleanup=decryptor(os.environ['MONTY_RECOVERY_KEY'],os.environ['MONTY_RECOVERY_PASSPHRASE'])
    try: r=audit(args.ledger,args.betfair,args.krok,decrypt)
    finally: cleanup()
    out={'source_pins':{'ledger':'389217b56db527668fbbbbd184e04106c2db5475','betfair':'ee6bcec0179e624bf968a55c2a4c32fa94870b03','krok':'83b67978bac82d1cffcecd4c26578634de0a094e'},'years':r,'notes':'Aggregate-only price provenance. WIN_BSP separate from bookmaker SP and scheduled-off quote. No return, winner or predictive evaluation. Krok sample not representative coverage proof.'}
    args.output.write_text(json.dumps(out,indent=2)+'\n')
    print(json.dumps(out,separators=(',',':')))

if __name__=='__main__':
    try: main()
    except Exception as e:
        print('Price provenance audit stopped: '+type(e).__name__,file=sys.stderr)
        sys.exit(1)
