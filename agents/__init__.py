"""agents/ — Thin LLM call wrappers for the three debate agents.

The wrapper modules are imported lazily so that ``import agents`` (and hence
``from agents._parsing import ...``) does not force a hard dependency on
``ollama``. This keeps pure-stdlib modules such as ``agents._parsing``
collectible/testable in environments where Ollama is not installed.
"""

__all__ = ["run_generator", "run_prosecutor", "run_judge"]

import importlib

_LAZY_MODULES = {
    "run_generator": "agents.generator",
    "run_prosecutor": "agents.prosecutor",
    "run_judge": "agents.judge",
}


def __getattr__(name):
    if name in _LAZY_MODULES:
        module = importlib.import_module(_LAZY_MODULES[name])
        return getattr(module, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
