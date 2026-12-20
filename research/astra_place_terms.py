"""Pure validator for a future, independently pinned pre-off metadata projection.
No raw market files or settlements enter this function. Never certifies completion.
"""
from datetime import date
import re


def three_terms(day,target,market,selection_ids,updates):
    if not (type(day) is date and type(target) is date and date(2020,1,1)<=day<target<date(2023,1,1)):
        return False
    if not isinstance(market,str) or not re.fullmatch(r'1\.[0-9]+',market):
        return False
    def valid(ids):
        return (type(ids) is list and len(ids)>3 and all(type(i) is int and i>0 for i in ids)
                and len(ids)==len(set(ids)))
    if not valid(selection_ids) or not updates:
        return False
    fields={'day','id','countryCode','marketType','numberOfWinners','inPlay','pt','off','active'}
    last=-1
    for u in updates:
        if type(u) is not dict or set(u)!=fields:
            return False
        if (u['id']!=market or u['day']!=day.isoformat() or u['countryCode']!='AU'
                or u['marketType']!='PLACE' or type(u['numberOfWinners']) is not int
                or u['numberOfWinners']!=3 or u['inPlay'] is not False
                or type(u['pt']) is not int or type(u['off']) is not int
                or not last<u['pt']<u['off'] or not valid(u['active'])):
            return False
        last=u['pt']
    return set(updates[-1]['active'])==set(selection_ids)
