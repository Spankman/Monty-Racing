"""Pure routing decision for trusted single-race requests (no network or provider calls)."""
from typing import Iterable, Mapping

def select_runner(runners: Iterable[Mapping], *, trusted: bool, single: bool,
                  required_label: str = "monty-single") -> str:
    """Fail closed to cloud unless an explicitly labelled Windows runner is idle."""
    if not trusted or not single:
        return "cloud"
    for runner in runners:
        labels = {str(x.get("name", "")).lower() for x in runner.get("labels", [])
                  if isinstance(x, dict)}
        if (runner.get("status") == "online" and runner.get("busy") is False
                and {"self-hosted", "windows", required_label.lower()} <= labels):
            return "home"
    return "cloud"

if __name__ == "__main__":
    ready = {"status": "online", "busy": False,
             "labels": [{"name": x} for x in ("self-hosted", "Windows", "monty-single")]}
    assert select_runner([ready], trusted=True, single=True) == "home"
    assert select_runner([ready], trusted=False, single=True) == "cloud"
    assert select_runner([ready], trusted=True, single=False) == "cloud"
    assert select_runner([], trusted=True, single=True) == "cloud"
    assert select_runner([{**ready, "busy": True}], trusted=True, single=True) == "cloud"
    assert select_runner([{**ready, "status": "offline"}], trusted=True, single=True) == "cloud"
    assert select_runner([{**ready, "labels": [{"name": "self-hosted"}, {"name": "Windows"}]}], trusted=True, single=True) == "cloud"
