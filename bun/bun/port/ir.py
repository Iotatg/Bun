"""The intermediate representation every porter meets in the middle.

A port is two translations, not one: the source language is read into this
representation, and this representation is written in the target language.
A language is added on either side by writing one file, which is why the
toolkit can claim "any language to any language" without claiming to have
written *n x m* translators.

The representation is deliberately small.  It holds the part of a program
that means the same thing everywhere -- values, bindings, arithmetic, the
three control-flow forms, functions, calls, indexing -- and it **refuses**
anything else by name.  A refusal is data: it carries the line, the
construct and the reason, so the port report can say "line 14, a generator
expression, not in the core" instead of silently dropping the statement.

Node shapes (every node is a dict with a ``k`` key):

    value      {"k": "int", "v": 1}          {"k": "float", "v": 2.5}
               {"k": "str", "v": "s"}        {"k": "bool", "v": true}
               {"k": "null"}
    container  {"k": "list", "items": [...]}
               {"k": "dict", "entries": [[key, value], ...]}
    name       {"k": "var", "name": "x"}
    operator   {"k": "bin", "op": "+", "l": ..., "r": ...}
               {"k": "un", "op": "-" | "not", "e": ...}
    access     {"k": "index", "obj": ..., "idx": ...}
               {"k": "method", "obj": ..., "name": "len", "args": [...]}
    call       {"k": "call", "callee": ..., "args": [...]}
    text       {"k": "fstring", "parts": [{"lit": "a "} | {"expr": ...}]}

    statement  {"k": "let", "name": "x", "value": ..., "mutable": false}
               {"k": "assign", "target": ..., "value": ...}
               {"k": "aug", "target": ..., "op": "+", "value": ...}
               {"k": "if", "cond": ..., "then": [...], "else": [...] | null}
               {"k": "while", "cond": ..., "body": [...]}
               {"k": "for", "var": "i", "iter": ..., "body": [...]}
               {"k": "fn", "name": "f", "params": [{"name": ..., "default": ...}],
                "body": [...], "exported": false}
               {"k": "return", "value": ... | null}
               {"k": "break"}   {"k": "continue"}
               {"k": "expr", "expr": ...}
               {"k": "print", "args": [...]}
               {"k": "import", "path": "bun:kit/path", "names": [...], "alias": null}

Operators are spelled as Bun spells them: ``+ - * / % ** == != < <= > >=
and or``, plus ``truediv`` for the division a source language does in
floating point (Python's ``/``, JavaScript's ``/``) as opposed to the
floored integer division Bun's ``/`` performs on two integers.  ``/`` and ``%`` mean what they mean in Bun -- floor division and
a floored remainder when both sides are integers -- and every backend is
responsible for that meaning, not for its own language's.
"""

from __future__ import annotations

import json

BINARY_OPS = ("+", "-", "*", "/", "truediv", "%", "**", "==", "!=", "<", "<=", ">", ">=")
LOGICAL_OPS = ("and", "or")
UNARY_OPS = ("-", "not")

COMPARISONS = ("==", "!=", "<", "<=", ">", ">=")


class PortError(Exception):
    """A construct the core cannot hold, named with its place in the file."""

    def __init__(self, message, line=0, construct="", source=""):
        self.message = message
        self.line = line
        self.construct = construct
        self.source = source
        text = message
        if line:
            text = "line %d: %s" % (line, message)
        super().__init__(text)

    def as_dict(self):
        return {"message": self.message, "line": self.line,
                "construct": self.construct, "source": self.source}


# ---- constructors ----------------------------------------------------

def int_(value):
    return {"k": "int", "v": int(value)}


def float_(value):
    return {"k": "float", "v": float(value)}


def str_(value):
    return {"k": "str", "v": value}


def bool_(value):
    return {"k": "bool", "v": bool(value)}


def null():
    return {"k": "null"}


def literal(value):
    """The node for a Python value, the way a front end meets one."""
    if value is None:
        return null()
    if isinstance(value, bool):
        return bool_(value)
    if isinstance(value, int):
        return int_(value)
    if isinstance(value, float):
        return float_(value)
    if isinstance(value, str):
        return str_(value)
    raise PortError("a literal of type %s is not in the core" % type(value).__name__)


def list_(items):
    return {"k": "list", "items": list(items)}


def dict_(entries):
    return {"k": "dict", "entries": [[k, v] for k, v in entries]}


def var(name):
    return {"k": "var", "name": name}


def bin_(op, left, right):
    return {"k": "bin", "op": op, "l": left, "r": right}


def un_(op, expr):
    return {"k": "un", "op": op, "e": expr}


def call(callee, args):
    return {"k": "call", "callee": callee, "args": list(args)}


def call_name(name, args):
    return call(var(name), args)


def index(obj, idx):
    return {"k": "index", "obj": obj, "idx": idx}


def attr(obj, name):
    return {"k": "attr", "obj": obj, "name": name}


def method(obj, name, args=()):
    return {"k": "method", "obj": obj, "name": name, "args": list(args)}


def fstring(parts):
    return {"k": "fstring", "parts": list(parts)}


def let(name, value, mutable=False, exported=False):
    node = {"k": "let", "name": name, "value": value, "mutable": mutable}
    if exported:
        node["exported"] = True
    return node


def assign(target, value):
    return {"k": "assign", "target": target, "value": value}


def aug(target, op, value):
    return {"k": "aug", "target": target, "op": op, "value": value}


def if_(cond, then, otherwise=None):
    return {"k": "if", "cond": cond, "then": list(then), "else": otherwise}


def while_(cond, body):
    return {"k": "while", "cond": cond, "body": list(body)}


def for_(name, iterable, body):
    return {"k": "for", "var": name, "iter": iterable, "body": list(body)}


def fn(name, params, body, exported=False):
    return {"k": "fn", "name": name,
            "params": [dict(p) for p in params],
            "body": list(body), "exported": bool(exported)}


def param(name, default=None):
    return {"name": name, "default": default}


def ret(value=None):
    return {"k": "return", "value": value}


def break_():
    return {"k": "break"}


def continue_():
    return {"k": "continue"}


def expr(expr_node):
    return {"k": "expr", "expr": expr_node}


def print_(args):
    return {"k": "print", "args": list(args)}


def import_(path, names=(), alias=None):
    return {"k": "import", "path": path, "names": list(names), "alias": alias}


# ---- reading the tree ------------------------------------------------

EXPR_KINDS = ("int", "float", "str", "bool", "null", "list", "dict", "var",
              "bin", "un", "index", "method", "call", "fstring", "attr")
STMT_KINDS = ("let", "assign", "aug", "if", "while", "for", "fn", "return",
              "break", "continue", "expr", "print", "import")


def is_expr(node):
    return isinstance(node, dict) and node.get("k") in EXPR_KINDS


def is_stmt(node):
    return isinstance(node, dict) and node.get("k") in STMT_KINDS


def children(node):
    """Every node directly below this one, in source order."""
    if not isinstance(node, dict):
        return []
    kind = node.get("k")
    if kind in ("list",):
        return list(node["items"])
    if kind == "dict":
        out = []
        for key, value in node["entries"]:
            out.extend([key, value])
        return out
    if kind == "bin":
        return [node["l"], node["r"]]
    if kind == "un":
        return [node["e"]]
    if kind in ("index",):
        return [node["obj"], node["idx"]]
    if kind == "attr":
        return [node["obj"]]
    if kind == "method":
        return [node["obj"]] + list(node["args"])
    if kind == "call":
        return [node["callee"]] + list(node["args"])
    if kind == "fstring":
        return [part["expr"] for part in node["parts"] if part.get("expr")]
    if kind in ("let", "return"):
        return [node["value"]] if node.get("value") else []
    if kind in ("assign", "aug"):
        return [node["target"], node["value"]]
    if kind == "if":
        out = [node["cond"]] + list(node["then"])
        out += list(node["else"] or [])
        return out
    if kind == "while":
        return [node["cond"]] + list(node["body"])
    if kind == "for":
        return [node["iter"]] + list(node["body"])
    if kind == "fn":
        out = [p["default"] for p in node["params"] if p.get("default")]
        return out + list(node["body"])
    if kind == "expr":
        return [node["expr"]]
    if kind == "print":
        return list(node["args"])
    return []


def walk(node):
    """Depth first, node then children.  A list of statements is walked too."""
    if isinstance(node, list):
        for item in node:
            for found in walk(item):
                yield found
        return
    yield node
    for child in children(node):
        for found in walk(child):
            yield found


def size(node):
    """How many nodes this program is -- the unit the report counts in."""
    return sum(1 for _ in walk(node))


def count_kinds(nodes):
    """How many of each construct, for a coverage report."""
    found = {}
    for node in nodes:
        for item in walk(node):
            if isinstance(item, dict):
                found[item.get("k")] = found.get(item.get("k"), 0) + 1
    return found


def validate(node, path="program"):
    """Every node has a kind the core knows and the fields that kind needs.

    A backend trusts this: it does not re-check the shape, so the shape is
    checked once, here, and the message names the path to the node.
    """
    problems = []

    def visit(item, where):
        if isinstance(item, list):
            for position, child in enumerate(item):
                visit(child, "%s[%d]" % (where, position))
            return
        if not isinstance(item, dict):
            problems.append("%s: not a node" % where)
            return
        kind = item.get("k")
        if kind not in EXPR_KINDS and kind not in STMT_KINDS:
            problems.append("%s: unknown kind %r" % (where, kind))
            return
        for field, wanted in _REQUIRED.get(kind, ()):
            if field not in item:
                problems.append("%s: %s needs %r" % (where, kind, field))
            elif wanted == "expr" and not is_expr(item[field]):
                problems.append("%s: %s.%s is not an expression" % (where, kind, field))
        for child in children(item):
            visit(child, where)

    visit(node, path)
    return problems


_REQUIRED = {
    "int": (("v", "any"),), "float": (("v", "any"),),
    "str": (("v", "any"),), "bool": (("v", "any"),),
    "list": (("items", "any"),), "dict": (("entries", "any"),),
    "var": (("name", "any"),),
    "bin": (("op", "any"), ("l", "expr"), ("r", "expr")),
    "un": (("op", "any"), ("e", "expr")),
    "index": (("obj", "expr"), ("idx", "expr")),
    "attr": (("obj", "expr"), ("name", "any")),
    "method": (("obj", "expr"), ("name", "any"), ("args", "any")),
    "call": (("callee", "expr"), ("args", "any")),
    "fstring": (("parts", "any"),),
    "let": (("name", "any"), ("value", "expr")),
    "assign": (("target", "expr"), ("value", "expr")),
    "aug": (("target", "expr"), ("op", "any"), ("value", "expr")),
    "if": (("cond", "expr"), ("then", "any")),
    "while": (("cond", "expr"), ("body", "any")),
    "for": (("var", "any"), ("iter", "expr"), ("body", "any")),
    "fn": (("name", "any"), ("params", "any"), ("body", "any")),
    "expr": (("expr", "expr"),),
    "print": (("args", "any"),),
    "import": (("path", "any"),),
}


def to_json(nodes):
    return json.dumps(nodes, ensure_ascii=False, indent=2, sort_keys=False)


def from_json(text):
    return json.loads(text)
