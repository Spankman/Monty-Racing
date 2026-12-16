"""Loader for the owner's private selection system (owner 16 Dec 2026 11:45).

The system's rules and code live only in the private archive (owner-system/system.py on the private results branch);
nothing in this public repository describes them. Its picks reach the public code as ordinary roughie rows carrying
only a short tag, and its ledgers and slips are written to the private archive.
"""
import types

PATH = 'owner-system/system.py'


def load(sink):
    """The private module, or None when it is not available (the main slip is never blocked by it)."""
    raw = sink.read(PATH)
    if not raw:
        return None
    module = types.ModuleType('owner_system_private')
    module.__file__ = PATH
    exec(compile(raw, PATH, 'exec'), module.__dict__)
    return module


def slip_rows(picks):
    """The pick marked for the main slip, as a roughie row showing only its tag."""
    return [dict(p, note=f"  ({p.get('tag') or '*'})", qualification=p.get('tag') or '*', owner_system=True)
            for p in picks or [] if p.get('main')]
