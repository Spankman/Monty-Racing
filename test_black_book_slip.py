from datetime import datetime, timezone
from io import BytesIO
import unittest

from operations.black_book_slip import attach, matches, verified_fields
from operations.ticket_png import render_png, render_text, win_rows

NOW = datetime(2026,12,16,0,tzinfo=timezone.utc)
MASTER = dict(schema='monty.black-book-master.v1', horses=[
    dict(canonical_horse_id='a', active=True, identity_status='VERIFIED'),
    dict(canonical_horse_id='b', active=True, identity_status='VERIFIED'),
    dict(canonical_horse_id='c', active=False, identity_status='VERIFIED'),
    dict(canonical_horse_id='d', active=True, identity_status='PENDING')])


def race(n, identity, *, verified=True, scratched=False, odds=7):
    return dict(country='AU', meeting='East', race=n, independent_field_verified=verified,
        scheduled_start=f'2026-12-16T0{n}:00:00Z', price_observed_at='2026-12-15T23:59:00Z',
        models={'V6': {'ranked_runners': [dict(canonical_horse_id=identity,
            horse_identity_verified=True, number=n, horse=f'Test {identity}', odds=odds, scratched=scratched)]}})


def run(rows, captured_at='2026-12-15T23:59:00Z'):
    return dict(captured_at=captured_at, pool=dict(black_book_fields=verified_fields(rows)))


class BlackBookSlipTests(unittest.TestCase):
    def test_requires_active_identity_and_latest_verified_field(self):
        prior = run([race(1,'a'), race(2,'b'), race(3,'c'), race(4,'d')])
        latest = run([race(1,'a', scratched=True), race(2,'b', verified=False)], '2026-12-16T00:00:00Z')
        self.assertEqual(len(matches(MASTER,[prior],NOW)), 2)
        self.assertEqual(matches(MASTER,[prior,latest],NOW), [])

    def test_png_and_text_show_once_with_matching_classification_and_order(self):
        from PIL import Image
        a,b = matches(MASTER,[run([race(1,'a'),race(3,'b')])],NOW)
        rough = dict(a, number=5, horse='Different horse', odds=12)
        sweet = dict(a, selections=[dict(number=1,horse='Test a',odds=7)])
        view = dict(date='2026-12-16', races=[], black_book=[b,a], win_strategy=True,
                    sweet_spot=[sweet], daily_ruffies=[rough])
        copy = render_text(view,NOW,historical=True)
        self.assertEqual(copy.count('Test a'),1)
        self.assertIn('· BLACK BOOK', copy)                     # owner 30 Dec: tip only
        self.assertNotIn('Monty rates', copy)
        self.assertNotIn('Notification only', copy)   # owner 28 Dec: Black Book horses are bets
        sections = win_rows(view,NOW,historical=True)
        self.assertEqual(sections[-1][0],'BLACK BOOK')
        self.assertIn('BLACK BOOK',sections[0][1][0]['note'])
        self.assertEqual(sections[-1][1][0]['selection'],'3. Test b')
        with Image.open(BytesIO(render_png(view,NOW,historical=True))) as image:
            image.verify()

    def test_no_pre_cutover_write_or_read(self):
        view = {}
        attach(None,'2026-12-15',[],NOW,{},view)
        self.assertEqual(view,{})

    def test_cumulative_owner_view_requires_bound_board_and_keeps_notices_out_of_settlement(self):
        from hashlib import sha256
        import json
        from operations.slip_runs import add_run, latest_board, scored_ledgers, view
        book = matches(MASTER, [run([race(1,'a')])], NOW)
        source = 'runs/2026-12-16/test/day-board'
        txt = b'published copy'
        board = json.dumps(dict(combined=dict(black_book=book, best_bets=[], sweet_spot=[], roughies=[]))).encode()
        index = json.dumps(dict(tickets={'day-board.txt':source+'.txt'}, board_sha256={
            'day-board.txt':sha256(txt).hexdigest(), 'day-board.json':sha256(board).hexdigest()})).encode()

        class Archive:
            files = {'daily/2026-12-16/latest.json': index, source+'.txt': txt, source+'.json': board}

            def read(self, path):
                return self.files.get(path)

        archive = Archive()
        verified = latest_board(archive, '2026-12-16')
        ledger = add_run(None, verified, 123, NOW)
        self.assertEqual(view('2026-12-16', ledger)['black_book'], book)
        self.assertEqual([len(doc['picks']) for doc in scored_ledgers('2026-12-16',ledger,NOW)],[0,0])
        archive.files[source+'.json'] += b' '
        self.assertIsNone(latest_board(archive,'2026-12-16'))

    def test_unavailable_register_keeps_the_rest_of_the_slip(self):
        from subprocess import TimeoutExpired

        class Archive:
            def read(self, path):
                raise TimeoutExpired('private lookup', 1)

        combined, view = {}, {}
        attach(Archive(), '2026-12-16', [], NOW, combined, view)
        self.assertEqual(view['black_book'], [])
        self.assertIn('unavailable', view['black_book_status'])

    def test_name_country_match_on_live_runner_shape_and_duplicate_check(self):
        master = dict(schema=MASTER['schema'], horses=[
            dict(horse="Bred ’em All", country='AU', active=True, identity_status='PENDING'),
            dict(horse='Billecart (NZ)', country='NZ', active=True, identity_status='PENDING')])
        fields = [race(1,'a',verified=False), race(2,'b',verified=False), race(3,'c',verified=False),
                  race(4,'d',verified=False)]
        for field, name, country in zip(fields, ("Bred 'Em  All", 'Bred em All', 'Billecart', 'Billecart NZ'),
                                         ('AU','AU','AU','NZ')):
            field['country'] = country
            runner = field['models']['V6']['ranked_runners'][0]
            runner.clear()
            runner.update(horse=name, number=field['race'], odds=6)
        result = matches(master, [run(fields)], NOW)
        self.assertEqual([r['number'] for r in result], [1,2,4])
        self.assertTrue(all(r['black_book_match'] == 'name match' for r in result))
        self.assertEqual([r['black_book_check'] for r in result], [True, True, False])
        pick = dict(result[0], selections=[result[0]])
        view = dict(date='2026-12-16', races=[], win_strategy=True,
                    sweet_spot=[pick], daily_ruffies=[], black_book=result)
        copy = render_text(view, NOW, historical=True)
        self.assertEqual(copy.count("Bred 'Em  All"),1)
        self.assertIn('BLACK BOOK · check name', copy)          # owner 30 Dec: tip only, no match/quote notes
        self.assertNotIn('Monty rates', copy)
        self.assertNotIn('quote 20', copy)

    def test_conflicting_known_canonical_id_cannot_fall_back_by_name(self):
        master = dict(schema=MASTER['schema'], horses=[
            dict(horse='Test b', country='AU', active=True, canonical_horse_id='a', identity_status='VERIFIED')])
        self.assertEqual(matches(master, [run([race(1,'b')])], NOW), [])
