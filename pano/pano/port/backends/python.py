"""The IR written as Python 3."""

from __future__ import annotations

import keyword

from ..ir import PortError
from ..emit import Backend, apply_builtin, import_aliases, module_call, Writer, number, quote


def _py_name(text):
    return text + "_" if keyword.iskeyword(text) else text

PREC = {"or": 1, "and": 2, "==": 3, "!=": 3, "<": 4, "<=": 4, ">": 4, ">=": 4,
        "+": 5, "-": 5, "*": 6, "/": 6, "truediv": 6, "%": 6, "**": 8}

PRELUDE = '''def _to_str(value):
    """Pano's display form: strings bare, floats always with a point."""
    if value is None:
        return "null"
    if value is True:
        return "true"
    if value is False:
        return "false"
    if isinstance(value, float):
        return repr(value)
    if isinstance(value, list):
        return "[" + ", ".join(_to_str(item) for item in value) + "]"
    if isinstance(value, dict):
        return "{" + ", ".join(_to_str(k) + ": " + _to_str(v)
                               for k, v in value.items()) + "}"
    return str(value)


def _say(*values):
    print(" ".join(_to_str(value) for value in values))


def _div(left, right):
    if isinstance(left, int) and not isinstance(left, bool) and \\
            isinstance(right, int) and not isinstance(right, bool):
        return left // right
    return left / right
'''

GUARD_PRELUDE = '''def _guard_fail(module, message):
    raise ValueError(f"{module}: {message}")


def _guard_need_string(module, name, value):
    if not isinstance(value, str):
        _guard_fail(module, f"{name} must be a string, got {type(value).__name__}")
    return value


def _guard_need_int(module, name, value):
    if not isinstance(value, int) or isinstance(value, bool):
        _guard_fail(module, f"{name} must be an int, got {type(value).__name__}")
    return value


def _guard_need_number(module, name, value):
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        _guard_fail(module, f"{name} must be a number, got {type(value).__name__}")
    return value


def _guard_need_list(module, name, value):
    if not isinstance(value, list):
        _guard_fail(module, f"{name} must be a list, got {type(value).__name__}")
    return value


def _guard_need_dict(module, name, value):
    if not isinstance(value, dict):
        _guard_fail(module, f"{name} must be a dictionary, got {type(value).__name__}")
    return value


def _guard_need_fn(module, name, value):
    if not callable(value):
        _guard_fail(module, f"{name} must be a function, got {type(value).__name__}")
    return value


def _guard_need_index(module, name, at, size):
    if at < 0 or at >= size:
        _guard_fail(module, f"{name} {at} is outside 0..{size - 1}")
    return at


def _guard_need_same_length(module, left, right):
    if len(left) != len(right):
        _guard_fail(module, f"expected lists of the same length, got {len(left)} and {len(right)}")
    return left
'''

WORDS_PRELUDE = '''def _words_is_digit(ch):
    return ch >= "0" and ch <= "9"


def _words_is_upper(ch):
    return len(ch) == 1 and ch != ch.lower()


def _words_is_lower(ch):
    return len(ch) == 1 and ch != ch.upper()


def _words_is_letter(ch):
    return _words_is_upper(ch) or _words_is_lower(ch)


def _words_is_alnum(ch):
    return _words_is_letter(ch) or _words_is_digit(ch)


def _words_is_space(ch):
    return ch in (" ", "\\t", "\\n", "\\r")


def _words_chars(text):
    return list(_to_str(text))


def _words_words(text):
    src = _to_str(text)
    out = []
    current = ""
    i = 0
    while i < len(src):
        ch = src[i]
        if not _words_is_alnum(ch):
            if current:
                out.append(current)
                current = ""
            i += 1
            continue
        if current and _words_is_upper(ch):
            prev = current[-1]
            boundary = _words_is_lower(prev) or _words_is_digit(prev)
            if not boundary and _words_is_upper(prev) and i + 1 < len(src):
                boundary = _words_is_lower(src[i + 1])
            if boundary:
                out.append(current)
                current = ""
        current += ch
        i += 1
    if current:
        out.append(current)
    return out


def _words_lower_words(text):
    return [part.lower() for part in _words_words(text)]


def _words_count(text):
    return len(_words_words(text))
'''

PAD_PRELUDE = '''def _pad_left(text, width, fill=" "):
    src, ch = _to_str(text), _to_str(fill)
    if len(ch) != 1:
        raise ValueError("pad: fill must be one character")
    return ch * max(0, width - len(src)) + src


def _pad_right(text, width, fill=" "):
    src, ch = _to_str(text), _to_str(fill)
    if len(ch) != 1:
        raise ValueError("pad: fill must be one character")
    return src + ch * max(0, width - len(src))


def _pad_center(text, width, fill=" "):
    src = _to_str(text)
    if len(src) >= width:
        return src
    total = width - len(src)
    left = total // 2
    return _pad_left("", left, fill) + src + _pad_right("", total - left, fill)


def _pad_zero_pad(value, width):
    text = _to_str(value)
    sign = text[0] if text and text[0] in ("-", "+") else ""
    body = text[1:] if sign else text
    return sign + _pad_left(body, width - 1 if sign else width, "0")
'''

LEAP_PRELUDE = '''def _leap_is_leap(year):
    if not isinstance(year, int) or isinstance(year, bool):
        raise ValueError(f"leap_year: year must be an int, got {type(year).__name__}")
    if year % 4 != 0:
        return False
    if year % 100 != 0:
        return True
    return year % 400 == 0


def _leap_days_in_year(year):
    return 366 if _leap_is_leap(year) else 365
'''

DIM_PRELUDE = '''def _dim_of(year, month):
    if month < 1 or month > 12:
        raise ValueError("days_in_month: month must be 1..12")
    if month == 2:
        return 29 if _leap_is_leap(year) else 28
    if month in (4, 6, 9, 11):
        return 30
    return 31
'''


SET_HELPER = '''def _set(d, key, value):
    d[key] = value
    return d
'''

REMOVE_HELPER = '''def _remove(d, key):
    del d[key]
    return None
'''

EACH_HELPER = '''def _each(items, fn):
    for item in items:
        fn(item)
'''

BUILTINS = {
    "len": "len({0})",
    "str": "_to_str({0})",
    "int": "int({0})",
    "float": "float({0})",
    "abs": "abs({0})",
    "min": "min({0}, {1})",
    "max": "max({0}, {1})",
    "sum": "sum({0})",
    "sqrt": "math.sqrt({0})",
}


class PythonBackend(Backend):
    name = "python"
    extension = ".py"
    label = "Python 3"
    notes = "runs on 3.8+; `_to_str`/`_say`/`_div` keep Pano's output and division"

    def emit(self, program, options=None):
        options = options or {}
        writer = Writer()
        if options.get("header", True):
            writer.line("# Ported to Python by `pano port`.")
            writer.line()
        self.aliases = import_aliases(program)
        features = self.features(program)
        methods = self.used_methods(program)
        if self.needs_math(program):
            writer.line("import math")
            writer.line()
        if "reduce" in methods:
            writer.line("import functools")
            writer.line()
        uses_words = self.uses_module(program, "text/words")
        uses_pad = self.uses_module(program, "text/pad")
        uses_dim = self.uses_module(program, "time/days_in_month")
        uses_leap = self.uses_module(program, "time/leap_year") or uses_dim
        if (features & {"print", "text", "container"}
                or self.uses_div(program)
                or self.uses_str(program)
                or uses_words
                or uses_pad):
            writer.line(PRELUDE.rstrip())
            writer.line()
        if self.uses_guard(program):
            writer.line(GUARD_PRELUDE.rstrip())
            writer.line()
        for needed, prelude in ((uses_words, WORDS_PRELUDE),
                                (uses_pad, PAD_PRELUDE),
                                (uses_leap, LEAP_PRELUDE),
                                (uses_dim, DIM_PRELUDE)):
            if needed:
                writer.line(prelude.rstrip())
                writer.line()
        for mname, helper in (("set", SET_HELPER), ("remove", REMOVE_HELPER),
                              ("each", EACH_HELPER)):
            if mname in methods:
                writer.line(helper.rstrip())
                writer.line()
        for statement in program:
            self.stmt(writer, statement)
        return writer.text()

    def used_methods(self, program):
        from ..ir import walk

        return {node["name"] for node in walk(program)
                if isinstance(node, dict) and node.get("k") == "method"}

    def needs_math(self, program):
        from ..ir import walk

        return any(isinstance(node, dict) and node.get("k") == "call"
                   and node.get("callee", {}).get("name") == "sqrt"
                   for node in walk(program))

    def uses_div(self, program):
        from ..ir import walk

        return any(isinstance(node, dict) and node.get("k") == "bin"
                   and node.get("op") == "/" for node in walk(program))

    def uses_str(self, program):
        from ..ir import walk

        return any(isinstance(node, dict) and node.get("k") == "call"
                   and node.get("callee", {}).get("k") == "var"
                   and node["callee"].get("name") == "str"
                   for node in walk(program))

    def uses_module(self, program, module_path):
        from ..ir import walk

        aliases = {alias for alias, path in self.aliases.items()
                   if path == module_path}
        if not aliases:
            return False
        for node in walk(program):
            if (isinstance(node, dict) and node.get("k") == "call"
                    and node["callee"].get("k") == "attr"
                    and node["callee"]["obj"].get("k") == "var"
                    and node["callee"]["obj"]["name"] in aliases):
                return True
        return False

    def uses_guard(self, program):
        return self.uses_module(program, "core/guard")

    # ---- statements ---------------------------------------------------

    def stmt(self, writer, node):
        kind = node["k"]
        if kind == "let":
            writer.line("%s = %s" % (_py_name(node["name"]), self.expr(node["value"])))
        elif kind == "assign":
            writer.line("%s = %s" % (self.expr(node["target"]), self.expr(node["value"])))
        elif kind == "aug":
            writer.line("%s %s= %s" % (self.expr(node["target"]), node["op"],
                                       self.expr(node["value"])))
        elif kind == "if":
            self.if_chain(writer, node)
        elif kind == "while":
            writer.line("while %s:" % self.expr(node["cond"]))
            writer.push()
            if not node["body"]:
                writer.line("pass")
            for statement in node["body"]:
                self.stmt(writer, statement)
            writer.pop()
            writer.line()
        elif kind == "for":
            writer.line("for %s in %s:" % (_py_name(node["var"]), self.expr(node["iter"])))
            writer.push()
            if not node["body"]:
                writer.line("pass")
            for statement in node["body"]:
                self.stmt(writer, statement)
            writer.pop()
            writer.line()
        elif kind == "fn":
            self.fn(writer, node)
        elif kind == "return":
            writer.line("return" if node.get("value") is None
                        else "return %s" % self.expr(node["value"]))
        elif kind == "break":
            writer.line("break")
        elif kind == "continue":
            writer.line("continue")
        elif kind == "expr":
            writer.line(self.expr(node["expr"]))
        elif kind == "print":
            writer.line("_say(%s)" % ", ".join(self.expr(a) for a in node["args"]))
        elif kind == "import":
            self.import_(writer, node)
        else:
            raise ValueError("the Python backend does not know %r" % kind)

    def if_chain(self, writer, node):
        writer.line("if %s:" % self.expr(node["cond"]))
        writer.push()
        if not node["then"]:
            writer.line("pass")
        for statement in node["then"]:
            self.stmt(writer, statement)
        writer.pop()
        branch = node.get("else")
        while branch:
            if len(branch) == 1 and branch[0]["k"] == "if":
                inner = branch[0]
                writer.line("elif %s:" % self.expr(inner["cond"]))
                writer.push()
                if not inner["then"]:
                    writer.line("pass")
                for statement in inner["then"]:
                    self.stmt(writer, statement)
                writer.pop()
                branch = inner.get("else")
                continue
            writer.line("else:")
            writer.push()
            if not branch:
                writer.line("pass")
            for statement in branch:
                self.stmt(writer, statement)
            writer.pop()
            branch = None
        writer.line()

    def fn(self, writer, node):
        params = []
        for item in node["params"]:
            pname = _py_name(item["name"])
            if item.get("default") is not None:
                params.append("%s=%s" % (pname, self.expr(item["default"])))
            else:
                params.append(pname)
        writer.line("def %s(%s):" % (_py_name(node["name"]), ", ".join(params)))
        writer.push()
        if not node["body"]:
            writer.line("pass")
        for statement in node["body"]:
            self.stmt(writer, statement)
        writer.pop()
        writer.line()

    def import_(self, writer, node):
        from ..emit import write_import

        write_import(writer, node, self.name, "#")

    # ---- expressions --------------------------------------------------

    def expr(self, node, parent=0):
        kind = node["k"]
        if kind == "int":
            return str(node["v"])
        if kind == "float":
            return number(node["v"])
        if kind == "str":
            return quote(node["v"])
        if kind == "bool":
            return "True" if node["v"] else "False"
        if kind == "null":
            return "None"
        if kind == "var":
            return _py_name(node["name"])
        if kind == "list":
            return "[%s]" % ", ".join(self.expr(item) for item in node["items"])
        if kind == "dict":
            return "{%s}" % ", ".join("%s: %s" % (self.expr(k), self.expr(v))
                                      for k, v in node["entries"])
        if kind == "bin":
            return self.binary(node, parent)
        if kind == "un":
            if node["op"] in ("not", "!"):
                text = "not " + self.expr(node["e"], 3)
                return "(" + text + ")" if 2 < parent else text
            inner = self.expr(node["e"], 7)
            text = "-(%s)" % inner if inner.startswith("-") else "-" + inner
            return "(" + text + ")" if 7 < parent else text
        if kind == "index":
            return "%s[%s]" % (self.expr(node["obj"], 9), self.expr(node["idx"]))
        if kind == "attr":
            return "%s.%s" % (self.expr(node["obj"], 9), node["name"])
        if kind == "method":
            return self.method(node)
        if kind == "call":
            callee = node["callee"]
            if callee["k"] == "attr":
                text = module_call(node, self.name,
                                   [self.expr(a) for a in node["args"]],
                                   self.aliases)
                if text is not None:
                    return text
            if callee["k"] == "var" and callee["name"] in ("min", "max"):
                args = [self.expr(a) for a in node["args"]]
                if len(args) >= 1:
                    return "%s(%s)" % (callee["name"], ", ".join(args))
            if callee["k"] == "var" and callee["name"] == "int":
                args = [self.expr(a) for a in node["args"]]
                if len(args) in (1, 2):
                    return "int(%s)" % ", ".join(args)
            if callee["k"] == "var" and callee["name"] in BUILTINS:
                template = BUILTINS[callee["name"]]
                return apply_builtin(template,
                                     [self.expr(a) for a in node["args"]],
                                     callee["name"])
            return "%s(%s)" % (self.expr(node["callee"], 9),
                               ", ".join(self.expr(a) for a in node["args"]))
        if kind == "fstring":
            return self.fstring(node, parent)
        if kind == "cond":
            return "(%s if %s else %s)" % (self.expr(node["a"], 1),
                                          self.expr(node["cond"], 1),
                                          self.expr(node["b"], 0))
        raise ValueError("the Python backend does not know %r" % kind)

    def binary(self, node, parent):
        op = node["op"]
        if op == "/":
            return "_div(%s, %s)" % (self.expr(node["l"]), self.expr(node["r"]))
        if op == "truediv":
            text = "%s / %s" % (self.expr(node["l"], 6), self.expr(node["r"], 7))
            return "(" + text + ")" if 6 < parent else text
        precedence = PREC[op]
        text = "%s %s %s" % (self.expr(node["l"], precedence), op,
                             self.expr(node["r"], precedence + 1))
        if precedence < parent:
            return "(" + text + ")"
        return text

    def method(self, node):
        obj = self.expr(node["obj"], 9)
        args = [self.expr(a) for a in node["args"]]
        name = node["name"]
        if name == "len":
            return "len(%s)" % self.expr(node["obj"])
        if name == "push":
            return "%s.append(%s)" % (obj, args[0])
        if name == "pop":
            return "%s.pop(%s)" % (obj, ", ".join(args))
        if name == "shift" and not args:
            return "%s.pop(0)" % obj
        if name == "get" and len(args) in (1, 2):
            return "%s.get(%s)" % (obj, ", ".join(args))
        if name == "set" and len(args) == 2:
            return "_set(%s, %s, %s)" % (obj, args[0], args[1])
        if name == "remove" and len(args) == 1:
            return "_remove(%s, %s)" % (obj, args[0])
        if name == "slice":
            return "%s[%s:%s]" % (obj, args[0] if args else "",
                                  args[1] if len(args) > 1 else "")
        if name == "index_of":
            return "%s.find(%s)" % (obj, ", ".join(args))
        if name == "find_index" and len(args) == 1:
            return "next((__i for __i, __x in enumerate(%s) if (%s)(__x)), -1)" % (obj, args[0])
        if name == "any" and len(args) == 1:
            return "any((%s)(__x) for __x in %s)" % (args[0], obj)
        if name == "all" and len(args) == 1:
            return "all((%s)(__x) for __x in %s)" % (args[0], obj)
        if name == "map" and len(args) == 1:
            return "[(%s)(__x) for __x in %s]" % (args[0], obj)
        if name == "filter" and len(args) == 1:
            return "[__x for __x in %s if (%s)(__x)]" % (obj, args[0])
        if name == "reduce" and len(args) == 2:
            return "functools.reduce(%s, %s, %s)" % (args[1], obj, args[0])
        if name == "each" and len(args) == 1:
            return "_each(%s, %s)" % (obj, args[0])
        if name == "join":
            return "%s.join(%s)" % (args[0] if args else '""', obj)
        if name == "starts_with":
            return "%s.startswith(%s)" % (obj, args[0])
        if name == "ends_with":
            return "%s.endswith(%s)" % (obj, args[0])
        if name == "trim":
            return "%s.strip()" % obj
        if name in ("contains", "has"):
            return "(%s in %s)" % (args[0], obj)
        if name == "keys":
            return "list(%s.keys())" % obj
        if name == "values":
            return "list(%s.values())" % obj
        if name == "items":
            return "[[k, v] for k, v in %s.items()]" % obj
        if name == "reverse" and not args:
            return "list(reversed(%s))" % obj
        if name in ("sort", "clear") and not args:
            return "%s.%s()" % (obj, name)
        if name in ("upper", "lower", "split", "replace"):
            return "%s.%s(%s)" % (obj, name, ", ".join(args))
        raise PortError("Python has no mapping for the method `%s`" % name,
                            construct="method call")

    def fstring(self, node, parent=0):
        pieces = []
        for part in node["parts"]:
            if part.get("lit"):
                pieces.append(quote(part["lit"]))
            else:
                pieces.append("_to_str(%s)" % self.expr(part["expr"]))
        if not pieces:
            return '""'
        text = " + ".join(pieces)
        if len(pieces) > 1 and 5 < parent:
            return "(" + text + ")"
        return text


BACKEND = PythonBackend()
