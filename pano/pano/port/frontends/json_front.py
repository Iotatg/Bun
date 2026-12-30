"""JSON becomes a Pano data module: one exported binding and its literal.

A JSON file is a program that says nothing and means one value, so the
translation is the value written as Pano source.  Nothing is evaluated and
nothing is reordered.
"""

from __future__ import annotations

import json

from .. import ir
from ..ir import PortError


def read(source, filename="<json>"):
    try:
        value = json.loads(source)
    except json.JSONDecodeError as error:
        raise PortError("the file is not JSON: %s" % error.msg, line=error.lineno,
                        construct="JSON", source=filename)
    return [ir.let("data", literal(value), mutable=False, exported=True)]


def literal(value):
    if isinstance(value, dict):
        return ir.dict_([(ir.str_(key), literal(item)) for key, item in value.items()])
    if isinstance(value, list):
        return ir.list_([literal(item) for item in value])
    return ir.literal(value)
