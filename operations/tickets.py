"""Paired text/HTML tickets from one shared forecast; never generates an image."""
from monty_operations import projection,ticket,utcnow
from operations.render import render


def paired(forecast,now=None):
    now=now or utcnow();unique={}
    for race in forecast.get('races',[]):
        key=(race['country'],race['meeting'].casefold(),str(race['race']))
        if key in unique and unique[key]!=race:
            raise ValueError('Conflicting duplicate race; refusing to choose a forecast')
        unique[key]=race
    source=dict(forecast,races=list(unique.values()))
    views=[projection(source,dict(version=v,view=mode),now) for v,mode in [('V6','official'),('V7','shadow')]]
    return dict(run_id=forecast['run_id'],provider_snapshot_sha256=forecast.get('provider_snapshot_sha256'),
                tickets=[dict(version=v['version'],text=ticket(v,now=now),html=render(v,now=now)) for v in views],
                image_generated=False)



def combined(forecast, now=None, *, private_daily_ruffies=False):
    """Deduplicate shared forecasts while preserving the selected model's ladder."""
    now = now or utcnow()
    views = [projection(forecast, dict(version=version, view=mode), now)
             for version, mode in [('V6', 'provisional'), ('V7', 'shadow')]]
    selective = private_daily_ruffies and not any(r.get('single_race_assessment') for r in forecast.get('races', []))
    from operations.daily_best_bets import annotate, select
    choices = select(forecast, 'V6', now) if selective else {}
    by_race = {}
    for view in views:
        for race in view['races']:
            result = race['result']
            # Owner 11 Dec: an older price is still a selection (its time is shown); only closed races drop out.
            if result['freshness_at_retrieval'] not in ('FRESH AT CHECK TIME', 'STALE — REQUEST A FRESH RUN'):
                continue
            key = race['country'], race['meeting'].casefold(), str(race['race'])
            entries = by_race.setdefault(key, {})
            if view['version'] in entries and entries[view['version']] != race:
                raise ValueError('Conflicting duplicate race')
            entries[view['version']] = race

    races = []
    for key, entries in by_race.items():
        if selective and (key not in choices or 'V6' not in entries):
            continue
        # Keep V6's current ranked combination intact when the models overlap.
        ranked = [race for race in entries.values() if race['result'].get('ordered_selections')]
        watches = [race for race in entries.values() if race['result'].get('roughies')]
        if not selective and not ranked and not watches:
            continue
        race = entries['V6'] if selective else (ranked or watches)[0]
        version = race['result'].get('model_version') or next(
            model for model, candidate in entries.items() if candidate is race)
        result = dict(race['result'])
        result.pop('ranked_runners', None)
        result.pop('ruffies_to_watch', None)
        # The ticket omits the full scored field. Carry the engine statuses
        # forward rather than trying to assess the shortened ticket again.
        result['combined_ruffie_assessments'] = {
            engine: section['assessment_state']
            for engine, candidate in entries.items()
            if (section := candidate['result'].get('ruffies_to_watch'))
        }
        numbers = {str(row['number']) for row in result.get('ordered_selections', [])}
        roughy = next((row for candidate in watches for row in candidate['result']['roughies']
                       if str(row['number']) not in numbers), None)
        # Avoid showing a V7 watch on a V6 line without its model classification.
        if roughy:
            engine = next(model for model, candidate in entries.items()
                          if roughy in candidate['result'].get('roughies', []))
            roughy = dict(roughy, assessment_engine=engine + (' research only' if engine == 'V7' else ' provisional'))
        result.update(assessment_engine=version + (' research only' if version == 'V7' else ' provisional'),
                      roughies=[roughy] if roughy else [])
        if selective:
            result = annotate(result, choices[key])
        races.append(dict(race, result=result))

    races.sort(key=lambda race: (race['meeting'].casefold(), int(race['race'])))
    combined_view = dict(views[0], version='Combined', view='combined', races=races)
    if selective:
        combined_view['daily_best_bets'] = list(choices.values())
        from operations.ruffies import daily_shortlist
        combined_view['daily_ruffies'] = daily_shortlist(
            forecast.get('races', []), 'V6', now, excluded_races=choices)
        baseline = select(forecast, 'V6', now, intelligence=False)
        combined_view['daily_best_bets_baseline'] = list(baseline.values())
        combined_view['daily_ruffies_baseline'] = daily_shortlist(
            forecast.get('races', []), 'V6', now, excluded_races=baseline, intelligence=False)
    return combined_view
