from operations import owner_system


class Sink:
    def __init__(self, files):
        self.files = files

    def read(self, path):
        return self.files.get(path)


def test_missing_private_module_is_none():
    assert owner_system.load(Sink({})) is None


def test_loads_private_module_and_tags_only_the_main_pick():
    module = owner_system.load(Sink({owner_system.PATH: b'def record(*a):\n    return {}, None, None\n'}))
    assert module.record() == ({}, None, None)
    rows = owner_system.slip_rows([dict(horse='A', tag='XY', main=True), dict(horse='B', tag='XY')])
    assert [(r['horse'], r['note'], r['owner_system']) for r in rows] == [('A', '  (XY)', True)]
