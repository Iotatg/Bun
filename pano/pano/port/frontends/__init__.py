"""The source languages, one file each.

A front end answers `read(text, filename) -> [statement]`.  It refuses what
the core cannot hold, by name and by line, instead of approximating it.
"""

from __future__ import annotations

import importlib

NAMES = ["pano", "python", "javascript", "typescript", "go", "json", "csv"]

_ALIASES = {
    "js": "javascript", "node": "javascript", "ts": "typescript",
    "py": "python", "python3": "python", "golang": "go",
}


def get(name):
    name = _ALIASES.get(name.lower(), name.lower())
    if name not in NAMES:
        raise KeyError(name)
    return importlib.import_module(".%s_front" % name, __name__)


def names():
    return list(NAMES)
