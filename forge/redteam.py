"""Red-team archetypes found by learn/redteam.py: the buyer settings that cost our seller the most.

Each found buyer becomes a family: every setting varies by 15% around the found value for each negotiation.
"""
import json
from pathlib import Path

from .domain import Domain

FOUND = Path(__file__).with_name("redteam.json")


def _family(entry):
    spec = {}
    for key, value in entry["config"].items():
        if isinstance(value, int) and not isinstance(value, bool):
            spec[key] = (value, value)
        else:
            spec[key] = (value * 0.85, min(value * 1.15, 1.0) if key in ("take", "top") else value * 1.15)
    spec["take"] = (1.0, 1.0)
    return type(entry["name"], (Domain,), {"SPEC": spec, "__doc__": f"Red team: lost {entry['lost']} points per negotiation.",
                                            "__module__": __name__})


if FOUND.exists():
    for _entry in json.loads(FOUND.read_text()):
        globals()[_entry["name"]] = _family(_entry)
