"""Metered research collectors: one collector per dataset, one shared lock group, estimates."""
import re
import unittest
from pathlib import Path

from operations import metered

ROOT = Path(__file__).resolve().parent


class Metered(unittest.TestCase):
    def test_one_collector_per_dataset_and_branch(self):
        branches = [v[2] for v in metered.COLLECTORS.values()]
        modules = [v[0] for v in metered.COLLECTORS.values()]
        self.assertEqual(len(branches), len(set(branches)))
        self.assertEqual(len(modules), len(set(modules)))

    def test_every_metered_research_workflow_is_registered_and_locked(self):
        registered = {v[1] for v in metered.COLLECTORS.values()}
        for wf in (ROOT / '.github/workflows').glob('*.yml'):
            text = wf.read_text()
            if 'PUNTERSEDGE_API_KEY' not in text or wf.name in ('monty-operations.yml', 'monty-scorecard.yml'):
                continue  # production requests and nightly settlement have their own budgets
            self.assertIn(wf.name, registered, f'{wf.name} spends PuntersEdge credits but is not registered')
            if wf.name in metered.OWN_LOCK:      # owner 17 Dec: own lock, documented reason, never cancelled mid-run
                self.assertRegex(text, r'concurrency:\n  group: [\w-]+\n  cancel-in-progress: false')
                continue
            self.assertRegex(text, r'concurrency:\n  group: ' + re.escape(metered.METERED_GROUP) + r'\n  cancel-in-progress: false')

    def test_no_second_dividend_collector(self):
        self.assertFalse((ROOT / 'operations/acquire_pe_results_history.py').exists())

    def test_estimate_is_capped_by_budget(self):
        self.assertEqual(metered.estimate('puntersedge results + exotic dividends', 400, 600), 600)
        self.assertEqual(metered.estimate('puntersedge next-to-go price tape', 10, 48), 20)

    def test_spent_reports_measured_headers(self):
        class C:
            reserved = 4
            usage = [{'credit_cost_known': True, 'x-credits-cost': 2}, {'credit_cost_known': True, 'x-credits-cost': 2}]
        self.assertEqual(metered.spent(C(), 'puntersedge next-to-go price tape')['total_credits'], 4)


if __name__ == '__main__':
    unittest.main()
