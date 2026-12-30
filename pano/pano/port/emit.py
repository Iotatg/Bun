"""Shared printing helpers: indentation, literals, and the shape of a backend.

A backend is a class with a name, a file extension and an ``emit`` method.
Everything else -- how to indent, how to quote a string, how to spell a
float so it stays a float -- is here, once, because those are the details
that make a port compile in eleven languages instead of one.
"""

from __future__ import annotations


class Writer:
    """An indented buffer.  One method per line, no string concatenation."""

    def __init__(self, indent="    "):
        self.lines = []
        self.level = 0
        self.indent = indent

    def line(self, text=""):
        if text:
            self.lines.append(self.indent * self.level + text)
        else:
            self.lines.append("")

    def push(self):
        self.level += 1

    def pop(self):
        self.level = max(0, self.level - 1)

    def block(self, opener, body, closer="}"):
        """`opener {` / body one level in / `closer`."""
        self.line(opener)
        self.push()
        body()
        self.pop()
        self.line(closer)

    def text(self):
        while self.lines and not self.lines[-1].strip():
            self.lines.pop()
        return "\n".join(self.lines) + "\n"


def number(value):
    """A numeric literal that keeps its type: `2` stays int, `2.0` stays float."""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value)
    text = repr(float(value))
    if text in ("inf", "-inf", "nan"):
        # No target spells these as a literal; a port says so rather than
        # emitting something that does not compile.
        raise ValueError("a float of %s cannot be written as a literal" % text)
    if "e" in text or "E" in text:
        # 1e+20 has no fractional part; every target wants a digit after the
        # point for it to be a float rather than an integer.
        head, _, exp = text.partition("e")
        if "." not in head:
            head += ".0"
        text = head + "e" + exp
    if "." not in text:
        text += ".0"
    return text


_ESCAPES = {
    "\\": "\\\\",
    '"': '\\"',
    "\n": "\\n",
    "\r": "\\r",
    "\t": "\\t",
    "\0": "\\0",
}


def quote(text, unicode_escape=True):
    """A double-quoted literal, escaped for every target that has `\\uXXXX`.

    Go, Java, C#, JavaScript, Python, Rust and Pano all read `\\uXXXX`, so
    one escaper serves them.  PHP, Ruby and Lua get their own below.
    """
    out = ['"']
    for char in text:
        if char in _ESCAPES:
            out.append(_ESCAPES[char])
        elif char == "\b":
            out.append("\\b")
        elif char == "\f":
            out.append("\\f")
        elif ord(char) < 0x20:
            out.append("\\u%04x" % ord(char))
        elif ord(char) > 0x7E and unicode_escape:
            out.append(char)
        else:
            out.append(char)
    out.append('"')
    return "".join(out)


def quote_lua(text):
    """Lua has no `\\uXXXX` escape; a codepoint above ASCII is written raw."""
    out = ['"']
    for char in text:
        if char in _ESCAPES:
            out.append(_ESCAPES[char])
        elif ord(char) < 0x20:
            out.append("\\%d" % ord(char))
        else:
            out.append(char)
    out.append('"')
    return "".join(out)


def quote_php(text):
    """PHP double quotes interpolate `$`; it is escaped or the string moves."""
    out = ['"']
    for char in text:
        if char == "$":
            out.append("\\$")
        elif char in _ESCAPES:
            out.append(_ESCAPES[char])
        elif ord(char) < 0x20:
            out.append("\\x%02x" % ord(char))
        else:
            out.append(char)
    out.append('"')
    return "".join(out)


def apply_builtin(template, args, name):
    """Fill a builtin's template, refusing an argument count it cannot hold."""
    from .ir import PortError

    wanted = template.count("{")
    if wanted != len(args):
        raise PortError("%s takes %d argument%s, not %d"
                        % (name, wanted, "" if wanted == 1 else "s", len(args)),
                        construct="builtin call")
    return template.format(*args)


def import_aliases(program):
    """Map local alias names to `pano:kit/<subpath>` module paths."""
    aliases = {}
    for node in program:
        if not isinstance(node, dict) or node.get("k") != "import":
            continue
        path = node.get("path", "")
        alias = node.get("alias")
        if alias and path.startswith("pano:kit/"):
            aliases[alias] = path[len("pano:kit/"):]
    return aliases


def module_call(node, target, args, aliases=None):
    """`json.string(x)` in the target, or a refusal naming the call."""
    from .ir import PortError
    from .mapping import module_call as lookup

    callee = node["callee"]
    if callee["k"] != "attr" or callee["obj"]["k"] != "var":
        return None
    raw = callee["obj"]["name"]
    module = aliases.get(raw, raw) if aliases else raw
    line = lookup(module, callee["name"], target, args)
    if line is not None:
        return line
    raise PortError("%s.%s has no %s equivalent in the port core"
                    % (raw, callee["name"], target),
                    construct="module call")


def resolve_import(node, target):
    """The line for an import, or None when this language has no equivalent."""
    from . import mapping

    return mapping.mapped_import(node.get("path", ""), target, node.get("alias"))


def write_import(writer, node, target, comment="//"):
    """One import line: a real import, a comment about a mapping, or a note."""
    line = resolve_import(node, target)
    if line is None and node.get("path", "").startswith("."):
        from .mapping import local_import

        line = local_import(node["path"], node.get("names"), node.get("alias"), target)
    if line is not None:
        writer.line(line)
        return
    path = node.get("path", "")
    if path.startswith("pano:kit/"):
        writer.line("%s %s: no standard-library equivalent was mapped" % (comment, path))
    elif node.get("alias"):
        writer.line("%s import %s as %s (not mapped)" % (comment, path, node["alias"]))
    elif node.get("names"):
        writer.line("%s import {%s} from %s (not mapped)"
                    % (comment, ", ".join(node["names"]), path))
    else:
        writer.line("%s import %s (not mapped)" % (comment, path))


class Backend:
    """What a target language has to answer."""

    name = ""
    extension = ""
    label = ""
    notes = ""

    def emit(self, program, options=None):
        raise NotImplementedError

    def prelude(self, features):
        return []

    def features(self, program):
        """Which runtime helpers this program needs.

        A port that prints nothing and divides nothing should not open with
        thirty lines of helper functions, so the prelude is assembled from
        what the program actually uses.
        """
        from .ir import walk

        found = set()
        for node in walk(program):
            if not isinstance(node, dict):
                continue
            kind = node.get("k")
            if kind == "print":
                found.add("print")
            elif kind == "bin" and node.get("op") == "/":
                found.add("div")
            elif kind == "bin" and node.get("op") in ("and", "or"):
                found.add("bool")
            elif kind in ("if", "while"):
                found.add("truthy")
            elif kind in ("fstring",):
                found.add("text")
            elif kind in ("list", "dict"):
                found.add("container")
            elif kind == "for":
                found.add("loop")
        if "print" in found:
            found.add("text")
        return found
