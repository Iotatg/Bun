"""The target languages, one file each.

Adding a language is adding a module here with a `BACKEND` in it: the
registry imports it by name, and `pano port list` reports what it covers.
"""

from __future__ import annotations

import importlib

NAMES = ["pano", "python", "javascript", "typescript", "ruby", "php", "lua",
         "go", "java", "rust"]

_LABELS = {
    "pano": "Pano",
    "python": "Python 3",
    "javascript": "JavaScript (Node)",
    "typescript": "TypeScript",
    "ruby": "Ruby",
    "php": "PHP 8",
    "lua": "Lua 5.3",
    "go": "Go",
    "java": "Java 17",
    "rust": "Rust",
}


def get(name):
    name = name.lower()
    if name in ("js", "node", "javascript"):
        name = "javascript"
    if name in ("ts", "typescript"):
        name = "typescript"
    if name in ("py", "python3"):
        name = "python"
    if name in ("golang",):
        name = "go"
    if name in ("rs",):
        name = "rust"
    if name not in NAMES:
        raise KeyError(name)
    module = importlib.import_module(".%s" % name, __name__)
    return module.BACKEND


def names():
    return list(NAMES)


def label(name):
    return _LABELS.get(name, name)
