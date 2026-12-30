from __future__ import annotations
from .records import record

from .dict import PanoDict
from .errors import PanoRuntimeError
from .set import PanoSet


SECRET_MASK = "***"


@record
class PanoFunction:
    name: str
    params: list[str]
    body: object
    closure: object
    filename: object = None
    source: object = None
    param_specs: list[object] = None
    is_generator: bool = False
    is_method: bool = False


@record
class Builtin:
    name: str
    func: object


class PanoStruct:
    """A value of a user-declared struct type.

    Assignment copies nested structs. A method call borrows the same
    object, so mutations through ``self`` are visible on the receiver.
    """

    def __init__(self, type_name, fields, field_order=None):
        self.type_name = type_name
        self.fields = fields
        self.field_order = field_order if field_order is not None else list(fields)


def copy_value(value):
    """Copy a struct (recursively). Other values are shared."""
    if isinstance(value, PanoStruct):
        return PanoStruct(
            value.type_name,
            {name: copy_value(item) for name, item in value.fields.items()},
            list(value.field_order),
        )
    return value


class PanoSecret:
    """A value that is redacted in every rendering.

    The wrapped value is only reachable through the ``reveal`` method, which
    keeps the escape hatch greppable.
    """

    def __init__(self, value):
        self.value = value


class PanoBytes:
    """A native byte buffer, not a list of integers.

    The buffer is a ``memoryview`` over an immutable ``bytes`` object.  A
    slice hands out another view onto the same memory, so slicing a byte
    buffer never builds a list and never copies the payload.  Pano programs
    reach the bytes through the ``bytes_*`` builtins; ``type_of`` calls this
    value ``bytes``.
    """

    __slots__ = ("data",)

    def __init__(self, data):
        if isinstance(data, memoryview):
            self.data = data
        elif isinstance(data, (bytes, bytearray)):
            self.data = memoryview(bytes(data))
        elif isinstance(data, list):
            self.data = memoryview(bytes(data))
        else:
            raise TypeError("PanoBytes expects bytes, a bytearray or a list")

    def __len__(self):
        return len(self.data)


class PanoErrorValue:
    """A typed error that a program can hold and inspect.

    Throwing is a separate act: ``fail_with`` builds the value and ``throw``
    raises it.  Keeping the error as a value lets a ``catch`` clause read its
    code instead of pattern matching on a message string.
    """

    __slots__ = ("code", "message")

    def __init__(self, code, message=""):
        self.code = code
        self.message = message


class ReturnSignal(Exception):
    def __init__(self, value, line=0, col=0):
        super().__init__(value)
        self.value = value
        self.line = line
        self.col = col


class LoopSignal(Exception):
    def __init__(self, line=0, col=0, label=None):
        super().__init__()
        self.line = line
        self.col = col
        self.label = label


class BreakSignal(LoopSignal):
    pass


class ContinueSignal(LoopSignal):
    pass


def is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def is_truthy(value):
    if value is None:
        return False
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value != 0
    if isinstance(value, str):
        return len(value) > 0
    if isinstance(value, list):
        return len(value) > 0
    if isinstance(value, PanoBytes):
        return len(value.data) > 0
    return True


def stringify(value):
    return _stringify(value, frozenset())


def _stringify(value, seen):
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return str(value)
    if isinstance(value, str):
        return value
    if isinstance(value, PanoSecret):
        return SECRET_MASK
    if isinstance(value, PanoBytes):
        return "bytes[" + ", ".join(str(b) for b in value.data) + "]"
    if isinstance(value, PanoErrorValue):
        return "error(%s)" % value.code
    if isinstance(value, list):
        if id(value) in seen:
            return "[...]"
        nested = seen | {id(value)}
        return "[" + ", ".join(_stringify(v, nested) for v in value) + "]"
    if isinstance(value, PanoDict):
        if id(value) in seen:
            return "{...}"
        nested = seen | {id(value)}
        pairs = ", ".join(
            "%s: %s" % (_stringify(k, nested), _stringify(v, nested)) for k, v in
            zip(value.keys(), value.values()))
        return "{" + pairs + "}"
    if isinstance(value, PanoSet):
        if id(value) in seen:
            return "{...}"
        nested = seen | {id(value)}
        items = ", ".join(_stringify(item, nested) for item in value.values())
        return "{" + items + "}"
    if isinstance(value, PanoFunction):
        return "<fn %s>" % value.name
    if isinstance(value, Builtin):
        return "<builtin %s>" % value.name
    if isinstance(value, PanoStruct):
        if id(value) in seen:
            return "..."
        nested = seen | {id(value)}
        pairs = ", ".join(
            "%s: %s" % (name, _stringify(value.fields[name], nested))
            for name in value.field_order)
        return "%s{%s}" % (value.type_name, pairs)
    return str(value)


def values_equal(a, b):
    if isinstance(a, PanoSecret) or isinstance(b, PanoSecret):
        if not isinstance(a, PanoSecret) or not isinstance(b, PanoSecret):
            return False
        return values_equal(a.value, b.value)
    if isinstance(a, bool) or isinstance(b, bool):
        return isinstance(a, bool) and isinstance(b, bool) and a == b
    if a is None or b is None:
        return a is None and b is None
    if is_number(a) and is_number(b):
        return a == b
    if isinstance(a, str) and isinstance(b, str):
        return a == b
    if isinstance(a, PanoBytes) or isinstance(b, PanoBytes):
        # Byte buffers compare by their content, not by identity: two
        # buffers holding the same bytes are the same value.
        if not isinstance(a, PanoBytes) or not isinstance(b, PanoBytes):
            return False
        return bytes(a.data) == bytes(b.data)
    if isinstance(a, PanoErrorValue) or isinstance(b, PanoErrorValue):
        if not isinstance(a, PanoErrorValue) or not isinstance(b, PanoErrorValue):
            return False
        return a.code == b.code and a.message == b.message
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(values_equal(x, y) for x, y in zip(a, b))
    if isinstance(a, PanoDict) and isinstance(b, PanoDict):
        if len(a) != len(b):
            return False
        for key in a.keys():
            if not b.has(key):
                return False
            if not values_equal(a.get(key), b.get(key)):
                return False
        return True
    if isinstance(a, PanoSet) and isinstance(b, PanoSet):
        if len(a) != len(b):
            return False
        for item in a.values():
            if not b.contains(item):
                return False
        return True
    if isinstance(a, PanoStruct) or isinstance(b, PanoStruct):
        if not isinstance(a, PanoStruct) or not isinstance(b, PanoStruct):
            return False
        if a.type_name != b.type_name:
            return False
        if a.field_order != b.field_order:
            return False
        for name in a.field_order:
            if not values_equal(a.fields[name], b.fields[name]):
                return False
        return True
    return False


def quote_string(text):
    escaped = text.replace("\\", "\\\\")
    escaped = escaped.replace('"', '\\"')
    escaped = escaped.replace("\n", "\\n")
    escaped = escaped.replace("\t", "\\t")
    escaped = escaped.replace("\r", "\\r")
    return '"' + escaped + '"'


def repr_value(value):
    """Render a value the way the `!r` f-string conversion should."""
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return str(value)
    if isinstance(value, str):
        return quote_string(value)
    if isinstance(value, PanoSecret):
        return SECRET_MASK
    if isinstance(value, PanoBytes):
        return "bytes[" + ", ".join(str(b) for b in value.data) + "]"
    if isinstance(value, PanoErrorValue):
        return "error(%s, %s)" % (value.code, quote_string(value.message))
    if isinstance(value, list):
        return "[" + ", ".join(repr_value(item) for item in value) + "]"
    if isinstance(value, PanoDict):
        pairs = ", ".join(
            "%s: %s" % (repr_value(key), repr_value(item))
            for key, item in zip(value.keys(), value.values()))
        return "{" + pairs + "}"
    if isinstance(value, PanoSet):
        items = ", ".join(repr_value(item) for item in value.values())
        return "{" + items + "}"
    if isinstance(value, PanoFunction):
        return "<fn %s>" % value.name
    if isinstance(value, Builtin):
        return "<builtin %s>" % value.name
    if isinstance(value, PanoStruct):
        pairs = ", ".join(
            "%s: %s" % (name, repr_value(value.fields[name]))
            for name in value.field_order)
        return "%s{%s}" % (value.type_name, pairs)
    return str(value)


def format_fstring_part(spec, conv, source_text, value):
    """Render one interpolated part of an f-string."""
    if source_text is not None:
        # The self-documenting form: f"{expr=}" prints the source first.
        return source_text + format_value(value, spec)
    if conv == "r":
        return repr_value(value)
    if conv == "s":
        return stringify(value)
    if spec is not None:
        return format_value(value, spec)
    return stringify(value)


def _group_digits(text):
    """Insert thousands separators into the integer part of `text`."""
    negative = text.startswith("-")
    if negative:
        text = text[1:]
    parts = text.split(".")
    integer = parts[0]
    groups = []
    while len(integer) > 3:
        groups.insert(0, integer[-3:])
        integer = integer[:-3]
    groups.insert(0, integer)
    joined = ",".join(groups)
    if negative:
        joined = "-" + joined
    if len(parts) > 1:
        joined = joined + "." + ".".join(parts[1:])
    return joined


def _pad(text, fill, align, width):
    if len(text) >= width:
        return text
    padding = width - len(text)
    if align == "<":
        return text + fill * padding
    if align == "^":
        left = padding // 2
        return fill * left + text + fill * (padding - left)
    if align == "=":
        return text
    return fill * padding + text


def format_value(value, spec):
    """Apply a Python-style format specification to a value.

    Supports the common subset: fill/align, sign, zero padding, width,
    thousands grouping, precision, and the `d f e g s x X o b c %` types.
    """
    if isinstance(value, PanoSecret):
        return SECRET_MASK
    if spec is None or spec == "":
        return stringify(value)
    fill = " "
    align = None
    index = 0
    if len(spec) >= 2 and spec[1] in "<>^=":
        fill = spec[0]
        align = spec[1]
        index = 2
    elif spec[0] in "<>^=":
        align = spec[0]
        index = 1
    sign = ""
    if index < len(spec) and spec[index] in "+- ":
        sign = spec[index]
        index += 1
    if index < len(spec) and spec[index] == "#":
        index += 1
    zero = False
    if index < len(spec) and spec[index] == "0":
        zero = True
        index += 1
    width = 0
    while index < len(spec) and spec[index].isdigit():
        width = width * 10 + int(spec[index])
        index += 1
    grouping = False
    if index < len(spec) and spec[index] == ",":
        grouping = True
        index += 1
    precision = None
    if index < len(spec) and spec[index] == ".":
        index += 1
        precision = 0
        while index < len(spec) and spec[index].isdigit():
            precision = precision * 10 + int(spec[index])
            index += 1
    kind = ""
    if index < len(spec):
        kind = spec[index]
        index += 1
    if index != len(spec):
        raise PanoRuntimeError("invalid format spec '%s'" % spec)

    negative = False
    if isinstance(value, bool):
        text = "true" if value else "false"
    elif isinstance(value, int):
        if kind in ("", "d"):
            text = str(abs(value))
        elif kind == "b":
            text = format(abs(value), "b")
        elif kind == "o":
            text = format(abs(value), "o")
        elif kind == "x":
            text = format(abs(value), "x")
        elif kind == "X":
            text = format(abs(value), "X")
        elif kind == "c":
            text = chr(value)
        elif kind in ("f", "F", "e", "E", "g", "G"):
            text = ("%.*" + kind) % (
                6 if precision is None else precision, abs(value))
            negative = value < 0
        elif kind == "%":
            text = "%.*f%%" % (
                6 if precision is None else precision, abs(value) * 100)
            negative = value < 0
        elif kind == "s":
            text = str(value)
        else:
            raise PanoRuntimeError("invalid format spec '%s'" % spec)
        if kind not in ("f", "F", "e", "E", "g", "G", "%") and value < 0:
            negative = True
    elif isinstance(value, float):
        if kind in ("", "f"):
            text = "%.*f" % (6 if precision is None else precision, value)
        elif kind in ("F", "e", "E", "g", "G"):
            text = ("%.*" + kind) % (
                6 if precision is None else precision, value)
        elif kind == "%":
            text = "%.*f%%" % (2 if precision is None else precision, value * 100)
        elif kind == "s":
            text = str(value)
        else:
            raise PanoRuntimeError("invalid format spec '%s'" % spec)
        negative = text.startswith("-")
        if negative:
            text = text[1:]
    elif isinstance(value, str):
        if kind not in ("", "s"):
            raise PanoRuntimeError("invalid format spec '%s'" % spec)
        text = value if precision is None else value[:precision]
    elif value is None:
        text = "null"
    else:
        text = stringify(value)

    if negative:
        prefix = "-"
    elif sign == "+":
        prefix = "+"
    elif sign == " ":
        prefix = " "
    else:
        prefix = ""

    if grouping and kind in ("", "d", "f", "F", "e", "E", "g", "G"):
        text = _group_digits(text)

    if align is None and zero and kind in ("", "d", "f", "F", "e", "E", "g", "G"):
        align = "="
        fill = "0"

    if align == "=":
        sign_part = prefix
        body = text
        total = len(sign_part) + len(body)
        if total < width:
            body = fill * (width - total) + body
        return sign_part + body

    text = prefix + text
    if align is None:
        align = "<" if isinstance(value, str) else ">"
    return _pad(text, fill, align, width)


def canonical_dump(value):
    """Render a value as canonical JSON with sorted dictionary keys."""
    if value is None:
        return "null"
    if value is True:
        return "true"
    if value is False:
        return "false"
    if isinstance(value, str):
        return quote_string(value)
    if isinstance(value, float):
        return repr(value)
    if isinstance(value, int):
        return str(value)
    if isinstance(value, list):
        return "[" + ", ".join(canonical_dump(item) for item in value) + "]"
    if isinstance(value, PanoBytes):
        return "[" + ", ".join(str(b) for b in value.data) + "]"
    if isinstance(value, PanoErrorValue):
        return "{" + quote_string("code") + ": " + quote_string(value.code) + "}"
    if isinstance(value, PanoSecret):
        return quote_string(SECRET_MASK)
    if isinstance(value, PanoSet):
        return "[" + ", ".join(canonical_dump(item) for item in value.values()) + "]"
    if isinstance(value, PanoDict):
        items = sorted(
            ((canonical_dump(key), canonical_dump(item))
             for key, item in zip(value.keys(), value.values())),
            key=lambda pair: pair[0])
        rendered = [key + ": " + item for key, item in items]
        return "{" + ", ".join(rendered) + "}"
    if isinstance(value, tuple):
        return "[" + ", ".join(canonical_dump(item) for item in value) + "]"
    if isinstance(value, dict):
        items = sorted(
            ((canonical_dump(key), canonical_dump(item))
             for key, item in value.items()),
            key=lambda pair: pair[0])
        rendered = [key + ": " + item for key, item in items]
        return "{" + ", ".join(rendered) + "}"
    raise PanoRuntimeError("cannot canonicalize %s" % type(value).__name__)
