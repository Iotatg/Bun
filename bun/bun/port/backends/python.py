"""The IR written as Python 3."""

from __future__ import annotations

from ..ir import PortError
from ..emit import Backend, apply_builtin, module_call, Writer, number, quote

PREC = {"or": 1, "and": 2, "==": 3, "!=": 3, "<": 4, "<=": 4, ">": 4, ">=": 4,
        "+": 5, "-": 5, "*": 6, "/": 6, "truediv": 6, "%": 6, "**": 8}

PRELUDE = '''def _to_str(value):
    """Bun's display form: strings bare, floats always with a point."""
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
    notes = "runs on 3.8+; `_to_str`/`_say`/`_div` keep Bun's output and division"

    def emit(self, program, options=None):
        options = options or {}
        writer = Writer()
        if options.get("header", True):
            writer.line("# Ported to Python by `bun port`.")
            writer.line()
        features = self.features(program)
        if self.needs_math(program):
            writer.line("import math")
            writer.line()
        if features & {"print", "text", "container"} or self.uses_div(program):
            writer.line(PRELUDE.rstrip())
            writer.line()
        for statement in program:
            self.stmt(writer, statement)
        return writer.text()

    def needs_math(self, program):
        from ..ir import walk

        return any(isinstance(node, dict) and node.get("k") == "call"
                   and node.get("callee", {}).get("name") == "sqrt"
                   for node in walk(program))

    def uses_div(self, program):
        from ..ir import walk

        return any(isinstance(node, dict) and node.get("k") == "bin"
                   and node.get("op") == "/" for node in walk(program))

    # ---- statements ---------------------------------------------------

    def stmt(self, writer, node):
        kind = node["k"]
        if kind == "let":
            writer.line("%s = %s" % (node["name"], self.expr(node["value"])))
        elif kind == "assign":
            writer.line("%s = %s" % (self.expr(node["target"]), self.expr(node["value"])))
        elif kind == "aug":
            writer.line("%s %s= %s" % (self.expr(node["target"]), node["op"],
                                       self.expr(node["value"])))
        elif kind == "if":
            self.if_chain(writer, node)
        elif kind == "while":
            writer.block("while %s:" % self.expr(node["cond"]),
                         lambda: [self.stmt(writer, s) for s in node["body"]], closer="")
            writer.line()
        elif kind == "for":
            writer.block("for %s in %s:" % (node["var"], self.expr(node["iter"])),
                         lambda: [self.stmt(writer, s) for s in node["body"]], closer="")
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
        for statement in node["then"]:
            self.stmt(writer, statement)
        writer.pop()
        branch = node.get("else")
        while branch:
            if len(branch) == 1 and branch[0]["k"] == "if":
                inner = branch[0]
                writer.line("elif %s:" % self.expr(inner["cond"]))
                writer.push()
                for statement in inner["then"]:
                    self.stmt(writer, statement)
                writer.pop()
                branch = inner.get("else")
                continue
            writer.line("else:")
            writer.push()
            for statement in branch:
                self.stmt(writer, statement)
            writer.pop()
            branch = None
        writer.line()

    def fn(self, writer, node):
        params = []
        for item in node["params"]:
            if item.get("default") is not None:
                params.append("%s=%s" % (item["name"], self.expr(item["default"])))
            else:
                params.append(item["name"])
        writer.line("def %s(%s):" % (node["name"], ", ".join(params)))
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
            return node["name"]
        if kind == "list":
            return "[%s]" % ", ".join(self.expr(item) for item in node["items"])
        if kind == "dict":
            return "{%s}" % ", ".join("%s: %s" % (self.expr(k), self.expr(v))
                                      for k, v in node["entries"])
        if kind == "bin":
            return self.binary(node, parent)
        if kind == "un":
            if node["op"] == "not":
                return "not " + self.expr(node["e"], 7)
            return "-" + self.expr(node["e"], 7)
        if kind == "index":
            return "%s[%s]" % (self.expr(node["obj"], 9), self.expr(node["idx"]))
        if kind == "attr":
            return "%s.%s" % (self.expr(node["obj"], 9), node["name"])
        if kind == "method":
            return self.method(node)
        if kind == "call":
            callee = node["callee"]
            if callee["k"] == "attr":
                text = module_call(node, self.name, [self.expr(a) for a in node["args"]])
                if text is not None:
                    return text
            if callee["k"] == "var" and callee["name"] in ("min", "max"):
                args = [self.expr(a) for a in node["args"]]
                if len(args) >= 1:
                    return "%s(%s)" % (callee["name"], ", ".join(args))
            if callee["k"] == "var" and callee["name"] in BUILTINS:
                template = BUILTINS[callee["name"]]
                return apply_builtin(template,
                                     [self.expr(a) for a in node["args"]],
                                     callee["name"])
            return "%s(%s)" % (self.expr(node["callee"], 9),
                               ", ".join(self.expr(a) for a in node["args"]))
        if kind == "fstring":
            return self.fstring(node)
        raise ValueError("the Python backend does not know %r" % kind)

    def binary(self, node, parent):
        op = node["op"]
        if op == "/":
            return "_div(%s, %s)" % (self.expr(node["l"]), self.expr(node["r"]))
        if op == "truediv":
            return "%s / %s" % (self.expr(node["l"], 6), self.expr(node["r"], 7))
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
        if name == "slice":
            return "%s[%s:%s]" % (obj, args[0] if args else "",
                                  args[1] if len(args) > 1 else "")
        if name == "index_of":
            return "%s.find(%s)" % (obj, ", ".join(args))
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
        if name in ("upper", "lower", "split", "join", "replace"):
            return "%s.%s(%s)" % (obj, name, ", ".join(args))
        raise PortError("Python has no mapping for the method `%s`" % name,
                            construct="method call")

    def fstring(self, node):
        pieces = []
        for part in node["parts"]:
            if part.get("lit"):
                pieces.append(quote(part["lit"]))
            else:
                pieces.append("_to_str(%s)" % self.expr(part["expr"]))
        return " + ".join(pieces) if pieces else '""'


BACKEND = PythonBackend()
