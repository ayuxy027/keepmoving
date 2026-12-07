import importlib
import inspect
from pathlib import Path

from .base import Wild


def load():
    found = {}
    for path in sorted(Path(__file__).parent.glob("*.py")):
        if path.stem in ("__init__", "base"):
            continue
        module = importlib.import_module(f"forge.{path.stem}")
        for name, cls in inspect.getmembers(module, inspect.isclass):
            if issubclass(cls, Wild) and cls is not Wild and cls.__module__ == module.__name__:
                found[f"{path.stem}.{name}"] = cls
    return found
