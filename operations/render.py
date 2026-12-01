"""White/black/gold tickets from the normalized forecast; no scoring decisions."""
from base64 import b64encode
import html
import json
from pathlib import Path
from monty_operations import refresh_view, ticket
from operations.single_race import quote_text


def render(view, *, archived=False, now=None):
    if not archived:
        view = refresh_view(view, now)
    e=html.escape
    title=f"MONTY {view['version']} — "+('SHADOW SELECTION SLIP (RESEARCH ONLY)' if view['version']=='V7' else 'OFFICIAL SELECTION SLIP' if view['view']=='official' else 'PROVISIONAL SELECTION SLIP')
    if view['view']=='combined':title='MONTY — SMART BETTING TICKET'
    parts=['<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">',
      '<title>'+e(title)+'</title><style>body{background:white;color:#111;font:16px Arial;margin:0;padding:24px}main{max-width:760px;margin:auto;border-top:6px solid #b29446;padding-top:12px}h1{font-size:22px}h2{font-size:18px;color:#715917;margin-top:24px}table{width:100%;border-collapse:collapse}td{padding:6px 0;vertical-align:top}td:last-child{text-align:right;white-space:nowrap}p{line-height:1.5}textarea{box-sizing:border-box;width:100%;min-height:240px}section{border-bottom:1px solid #ded5bc;padding-bottom:12px}footer{color:#715917;margin-top:24px;font-weight:bold}</style><main>',
      '<h1>'+e(title)+'</h1><p>'+e(view['date'])+' · Australia/Brisbane</p><p><b>No qualified wagers — prediction and betting decisions are separate. Diagnostic rankings are not betting recommendations.</b></p>']
    if view['view'] == 'combined':
        master = Path(__file__).parent / 'assets' / 'Monty-Vision-Official-Master.jpeg'
        if master.is_file():
            original = b64encode(master.read_bytes()).decode('ascii')
            parts.insert(1, '<img alt="Monty Vision" style="max-width:100%;height:auto" '
                         'src="data:image/jpeg;base64,' + original + '">')
    if view.get('provider'):
        parts.append('<p>Provider '+e(str(view['provider']))+' · Capture '+e(str(view.get('captured_at') or 'UNVERIFIED'))+'</p>')
    if view.get('privacy_notice'):parts.append('<p><b>'+e(view['privacy_notice'])+'</b></p>')
    if view['view']=='provisional':parts.append('<p><b>PROVISIONAL ASSESSMENT — incomplete verification; not a qualified bet</b></p>')
    if archived:
        parts.append('<p>ARCHIVED SNAPSHOT — check request freshness before use</p>')
    from operations.ruffies import daily_text, MIN_ROUGHIE_ODDS
    daily = 'daily_ruffies' in view
    if not archived:
        parts.extend('<p>'+e(line)+'</p>' for line in daily_text(view, now))
    for meeting in dict.fromkeys(r['meeting'] for r in view['races']):
        parts.append('<h2>'+e(meeting)+'</h2>')
        for race in [r for r in view['races'] if r['meeting']==meeting]:
            result=race['result'];diag=result.get('diagnostic_assessment');parts.append('<section><p>R'+e(str(race['race']))+' · '+e(diag['progression_bet_type'] if diag else result.get('progression_bet_type','NO BET'))+' assessment · <b>'+e(result.get('betting_decision',result.get('official_classification','UNKNOWN')))+'</b></p>')
            parts.append('<p>Prediction: '+e(result.get('prediction_classification',result.get('status','UNKNOWN')))+' · Betting: '+e(result.get('betting_decision',result.get('official_classification','UNKNOWN')))+'</p>')
            if result.get('daily_best_bet') and result.get('freshness_at_retrieval') == 'FRESH AT CHECK TIME':
                from operations.daily_best_bets import label
                parts.append('<p>'+e(label(result['daily_best_bet']))+'</p>')
            if result.get('assessment_engine'):
                parts.append('<p>'+e(result['assessment_engine'])+'</p>')
            diag=result.get('diagnostic_assessment')
            market=result.get('market_integrity') or race.get('market_integrity')
            if market:
                book='UNKNOWN (incomplete field)' if market['book_percentage'] is None else f"{market['book_percentage']:.3f}%"
                parts.append('<p><b>MARKET '+e(market['status'])+' · book '+e(book)+' · NO BET</b><br>'+e(', '.join(market['warnings']))+'</p>')
            if diag:parts.append('<p><b>DIAGNOSTIC '+e(diag['classification'])+' — NOT QUALIFIED</b></p>')
            if race.get('single_race_assessment'):
                parts.append('<p><b>'+e(result.get('assessment_level','NO CURRENT ASSESSMENT'))+'</b> · REDUCED CONFIDENCE</p>')
            if result.get('form_assessment_request') and not result.get('freshness_at_retrieval','').startswith(('STALE','CLOSED')):
                parts.append('<p>No Monty model rankings were generated.</p>')
            parts.append('<table>')
            for i,row in enumerate(diag['ordered_selections'] if diag else result.get('ordered_selections',[])):
                text='#'+str(row['number'])+' '+row['horse'];text=e(text)
                if i==0:text='<b>'+text+'</b>'
                parts.append('<tr><td>'+text+'</td><td>'+e(quote_text(row)+((' ('+row['bookmaker']+')') if row.get('bookmaker') else ''))+'</td></tr>')
            section=result.get('ruffies_to_watch') or {}
            displayed=set(section.get('covered_runner_numbers',[]))
            for roughie in (() if daily else (diag or result).get('roughies', [])):
                if (roughie.get('odds') or 0) < MIN_ROUGHIE_ODDS or str(roughie['number']) in displayed:continue
                book = f" ({roughie['bookmaker']})" if roughie.get('bookmaker') else ''
                parts.append('<tr><td>RUFFY / VALUE WATCH · WIN ONLY · #'+e(str(roughie['number']))+' '+e(roughie['horse'])+' · '+e(roughie.get('assessment_engine','diagnostic'))+' · NO BET</td><td>'+e(quote_text(roughie)+book)+'</td></tr>')
                if roughie.get('value_attribution'):parts.append('<tr><td colspan="2">'+e(roughie['value_attribution'])+' · diagnostic only</td></tr>')
            value=result.get('value_selection')
            if race.get('single_race_assessment') and result.get('ordered_selections'):
                parts.append('<tr><td>VALUE WATCH · WIN ONLY · '+e('#'+str(value['number'])+' '+value['horse'])+'</td><td>'+e(quote_text(value))+'</td></tr>' if value else '<tr><td colspan="2">VALUE: no supported positive-edge candidate</td></tr>')
            from operations.ruffies import text as ruffie_text
            details=[] if daily else ruffie_text(result)
            if details:parts.append('</table><h3>'+e(details[0])+'</h3>'+''.join('<p>'+e(line)+'</p>' for line in details[1:])+'<table>')
            parts.append('</table><p>'+e('; '.join(result.get('no_bet_reasons',[])))+'</p><p>Captured '+e(str(race['captured_at']))+' · '+e('Historical quote' if archived else result.get('freshness_at_retrieval','UNKNOWN'))+'</p></section>')
    parts+=['<footer>IN MONTY WE TRUST</footer><h2>Copy plain text</h2><textarea readonly aria-label="Copyable Monty ticket">'+e(ticket(view, archived=archived, now=now))+'</textarea></main></html>']
    return ''.join(parts)


def render_all(directory):
    for p in Path(directory).glob('v[67]-*.json'):
        view=json.loads(p.read_text());p.with_suffix('.html').write_text(render(view, archived=True))

if __name__=='__main__':
    import sys
    render_all(sys.argv[1])
