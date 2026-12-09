"""Port: read a program in one language, write it in another.

Two translations and one small representation in the middle, so *n*
languages cost *n* files rather than *n x n* translators.  See
`docs/reference/port.md`.
"""

from __future__ import annotations

from . import ir
from .ir import PortError

__all__ = ["ir", "PortError", "translate", "to_source", "read_source"]


def read_source(text, language, filename="<source>"):
    """Source text in `language` to IR statements."""
    from . import frontends

    module = frontends.get(language)
    return module.read(text, filename)


def to_source(program, language, options=None):
    """IR statements to source text in `language`."""
    from . import backends

    backend = backends.get(language)
    problems = ir.validate(program)
    if problems:
        raise PortError("the program is not well formed: " + problems[0])
    return backend.emit(program, options)


def translate(text, source, target, filename="<source>", options=None):
    """One call: source text in one language, source text in another."""
    return to_source(read_source(text, source, filename), target, options)
