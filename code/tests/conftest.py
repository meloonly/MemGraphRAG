"""
Make ``src.*`` importable without executing ``src/__init__.py``.

``src/__init__.py`` eagerly imports ``MemGraphRAG``, which in turn pulls in every
embedding backend (including optional ones such as ``gritlm``) and a pinned torch
build. The helpers under test here are pure string utilities, so we register
``src`` as a bare package and let normal submodule resolution take over.
"""

import importlib.util
import sys
from pathlib import Path

CODE_ROOT = Path(__file__).resolve().parents[1]


def _register_bare_package(name: str, path: Path) -> None:
    spec = importlib.util.spec_from_loader(name, loader=None, is_package=True)
    module = importlib.util.module_from_spec(spec)
    module.__path__ = [str(path)]
    sys.modules.setdefault(name, module)


if str(CODE_ROOT) not in sys.path:
    sys.path.insert(0, str(CODE_ROOT))

_register_bare_package("src", CODE_ROOT / "src")
