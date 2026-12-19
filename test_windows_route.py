import unittest
from operations.windows_replay import fenced
from operations.runner_routing_prototype import select_runner


class Route(unittest.TestCase):
    def test_home_and_unavailable(self):
        candidate = dict(status="online",busy=False,labels=[dict(name=x) for x in ("self-hosted","Windows","monty-single")])
        for change, want in (({}, "home"), (dict(busy=True), "cloud"), (dict(status="offline"), "cloud"),
                             (dict(labels=[]), "cloud")):
            self.assertEqual(select_runner([{**candidate,**change}],trusted=True,single=True),want)
        self.assertEqual(select_runner([candidate],trusted=False,single=True),"cloud")
        self.assertEqual(select_runner([candidate],trusted=True,single=False),"cloud")

    def test_one_grant_only(self):
        for winner in ("home","cloud",None):
            allowed = [job for job in ("home","cloud") if fenced(winner,job,1)]
            self.assertEqual(allowed,[winner] if winner else [])
            self.assertFalse(fenced(winner,winner,2))
        self.assertFalse(fenced("","",1))
