"""The IR written back as Bun.  This is the target a port lands on."""

from __future__ import annotations

from ..emit import Backend, module_call, Writer, number, quote
from ..ir import PortError

# Bun's words.  A source program is free to use any of them as a name, so
# the backend writes `from_` where the source wrote `from`, in every place
# that name appears.
RESERVED = {"let", "var", "fn", "struct", "enum", "impl", "protocol", "if",
            "else", "while", "for", "in", "return", "true", "false", "null",
            "and", "or", "not", "import", "from", "export", "try", "catch",
            "finally", "with", "as", "throw", "assert", "break", "continue",
            "del", "yield", "self"}


def name(text):
    """The name this program can use: `from` is `from_` in Bun."""
    return text + "_" if text in RESERVED else text


BUILTINS = {"sqrt": "(float({0}) ** 0.5)",
            "floor": "__bun_floor({0})",
            "ceil": "__bun_ceil({0})",
            "round": "__bun_round({0})",
            "trunc": "int({0})"}

# `int()` truncates toward zero; `floor` and `ceil` do not, and the
# difference is the whole meaning of the call on a negative number.  These
# are the two helpers a port needs, written once and only when used.
HELPERS = {
    "floor": ["fn __bun_floor(x) {",
              "    let f = int(x)",
              "    if float(f) > x {",
              "        return f - 1",
              "    }",
              "    return f",
              "}"],
    "ceil": ["fn __bun_ceil(x) {",
             "    let f = int(x)",
             "    if float(f) < x {",
             "        return f + 1",
             "    }",
             "    return f",
             "}"],
    "round": ["fn __bun_round(x) {",
              "    return __bun_floor(x + 0.5)",
              "}"],
    "to_locale_string": ["fn __bun_to_locale_string(n) {",
                         "    let s = str(n)",
                         "    var out = \"\"",
                         "    var i = 0",
                         "    while i < s.len() {",
                         "        if i > 0 and (s.len() - i) % 3 == 0 {",
                         "            out += \",\"",
                         "        }",
                         "        out += s.slice(i, i + 1)",
                         "        i += 1",
                         "    }",
                         "    return out",
                         "}"],
    "index": ["fn __bun_index(obj, key) {",
              "    if type_of(obj) == \"array\" or type_of(obj) == \"string\" or type_of(obj) == \"bytes\" {",
              "        return obj[key]",
              "    }",
              "    return obj[str(key)]",
              "}"],
}


def _plain_constructor(constructor, fields):
    """True when the constructor only copies its parameters into fields.

    Then the struct's own positional construction already is the
    constructor, and emitting a body for it would build the value twice.
    The order matters: `constructor(y, x)` that assigns `x` then `y` is not
    the same program as `P(x, y)`, so the parameters must line up.
    """
    names = [item["name"] for item in fields]
    params = [item["name"] for item in constructor["params"]]
    body = constructor["body"]
    if not names or len(params) != len(names) or len(body) != len(names):
        return False
    for index, statement in enumerate(body):
        if statement.get("k") != "assign":
            return False
        target = statement["target"]
        value = statement["value"]
        if target.get("k") != "attr" or target["obj"].get("k") != "this":
            return False
        if target["name"] != names[index]:
            return False
        if value.get("k") != "var" or value["name"] != params[index]:
            return False
    return True

PREC = {"or": 1, "and": 2, "==": 3, "!=": 3, "<": 4, "<=": 4, ">": 4, ">=": 4,
        "+": 5, "-": 5, "*": 6, "/": 6, "truediv": 6, "%": 6, "**": 8}


class BunBackend(Backend):
    name = "bun"
    extension = ".bun"
    label = "Bun"
    notes = "the target language; `print`, `len`, `str` are built in"

    def emit(self, program, options=None):
        options = options or {}
        writer = Writer()
        if options.get("header", True):
            writer.line("// Ported to Bun by `bun port`.")
            writer.line()
        self.classes = {node["name"]: node for node in program
                        if isinstance(node, dict) and node.get("k") == "class"}
        for name in self.helpers(program):
            for line in HELPERS[name]:
                writer.line(line)
            writer.line()
        for statement in program:
            self.stmt(writer, statement)
        return writer.text()

    def helpers(self, program):
        """Which prelude helpers this program calls, in a stable order."""
        from ..ir import walk

        used = set()
        for node in walk(program):
            if isinstance(node, dict) and node.get("k") == "call":
                callee = node["callee"]
                if callee.get("k") == "var" and callee["name"] in HELPERS:
                    used.add(callee["name"])
            if (isinstance(node, dict) and node.get("k") == "index"
                    and node["idx"].get("k") in ("int", "float")):
                used.add("index")
            if (isinstance(node, dict) and node.get("k") == "method"
                    and node["name"] == "toLocaleString"):
                used.add("to_locale_string")
        if "round" in used:
            used.add("floor")
        return [name for name in ("floor", "ceil", "round", "index",
                                  "to_locale_string") if name in used]

    # ---- statements ---------------------------------------------------

    def stmt(self, writer, node):
        kind = node["k"]
        if kind == "let":
            keyword = "var" if node.get("mutable") else "let"
            if node.get("exported"):
                keyword = "export " + keyword
            writer.line("%s %s = %s" % (keyword, name(node["name"]),
                                        self.expr(node["value"])))
        elif kind == "assign":
            writer.line("%s = %s" % (self.expr(node["target"]), self.expr(node["value"])))
        elif kind == "aug":
            writer.line("%s %s= %s" % (self.expr(node["target"]), node["op"],
                                       self.expr(node["value"])))
        elif kind == "if":
            self.if_chain(writer, node)
        elif kind == "while":
            writer.block("while %s {" % self.expr(node["cond"]),
                         lambda: [self.stmt(writer, s) for s in node["body"]])
        elif kind == "for":
            writer.block("for %s in %s {" % (node["var"], self.expr(node["iter"])),
                         lambda: [self.stmt(writer, s) for s in node["body"]])
        elif kind == "fn":
            self.fn(writer, node)
        elif kind == "return":
            if node.get("value") is None:
                writer.line("return")
            else:
                writer.line("return %s" % self.expr(node["value"]))
        elif kind == "break":
            writer.line("break")
        elif kind == "continue":
            writer.line("continue")
        elif kind == "expr":
            writer.line(self.expr(node["expr"]))
        elif kind == "print":
            writer.line("print(%s)" % ", ".join(self.expr(a) for a in node["args"]))
        elif kind == "import":
            self.import_(writer, node)
        elif kind == "class":
            self.class_(writer, node)
        elif kind == "try":
            self.try_(writer, node)
        elif kind == "throw":
            writer.line("throw %s" % self.expr(node["value"]))
        else:
            raise ValueError("the Bun backend does not know %r" % kind)

    def if_chain(self, writer, node):
        writer.block("if %s {" % self.expr(node["cond"]),
                     lambda: [self.stmt(writer, s) for s in node["then"]], closer="}")
        branch = node.get("else")
        while branch:
            if len(branch) == 1 and branch[0]["k"] == "if":
                inner = branch[0]
                writer.line("else if %s {" % self.expr(inner["cond"]))
                writer.push()
                for statement in inner["then"]:
                    self.stmt(writer, statement)
                writer.pop()
                writer.line("}")
                branch = inner.get("else")
                continue
            writer.line("else {")
            writer.push()
            for statement in branch:
                self.stmt(writer, statement)
            writer.pop()
            writer.line("}")
            branch = None

    def fn(self, writer, node, receiver=None):
        params = []
        if receiver:
            params.append(receiver)
        for item in node["params"]:
            params.append(self.param(item))
        prefix = "export " if node.get("exported") else ""
        writer.line("%sfn %s(%s) {" % (prefix, name(node["name"]),
                                       ", ".join(params)))
        writer.push()
        for statement in node["body"]:
            self.stmt(writer, statement)
        writer.pop()
        writer.line("}")

    def param(self, item):
        if item.get("default") is not None:
            return "%s = %s" % (name(item["name"]), self.expr(item["default"]))
        return name(item["name"])

    def lambda_(self, node):
        """An anonymous function: Bun spells it `fn (x) { ... }`."""
        params = ", ".join(self.param(item) for item in node["params"])
        body = node["body"]
        if len(body) == 1 and body[0].get("k") == "return" \
                and body[0].get("value") is not None:
            return "fn (%s) { return %s }" % (params, self.expr(body[0]["value"]))
        inner = Writer()
        for statement in body:
            self.stmt(inner, statement)
        text = "\n".join("    " + line if line else line
                         for line in inner.text().splitlines())
        return "fn (%s) {\n%s\n}" % (params, text)

    def import_(self, writer, node):
        if node.get("alias"):
            writer.line('import %s as %s' % (quote(node["path"]), node["alias"]))
        elif node.get("names"):
            writer.line('import { %s } from %s' % (", ".join(node["names"]),
                                                   quote(node["path"])))
        else:
            writer.line('import %s' % quote(node["path"]))

    # ---- types --------------------------------------------------------

    def class_(self, writer, node):
        """A class becomes a struct and an impl block.

        Bun has no classes: a type is a `struct`, its methods are an `impl`,
        and a value is built by calling the struct's name with the fields in
        order.  So a constructor that only copies its arguments into fields
        disappears -- `new P(a, b)` is already `P(a, b)` -- and any other
        constructor keeps its body in an `__init` method behind a
        `__new_P` function that builds the value first.
        """
        if node.get("exported"):
            raise PortError("a class exported to another module is not in the "
                            "port core: Bun's `export` precedes only `fn`, "
                            "`let` and `var`", construct="exported class")
        name_ = name(node["name"])
        fields = node["fields"]
        methods = node["methods"]
        constructor = next((item for item in methods
                            if item["name"] == "constructor"), None)
        plain = constructor is not None and _plain_constructor(constructor, fields)
        writer.line("struct %s {" % name_)
        writer.push()
        for item in fields:
            if item.get("default") is not None:
                writer.line("%s: any = %s" % (name(item["name"]),
                                              self.expr(item["default"])))
            else:
                writer.line("%s: any = null" % name(item["name"]))
        writer.pop()
        writer.line("}")
        writer.line()
        body = [item for item in methods if item["name"] != "constructor"]
        if constructor is not None and not plain:
            body.insert(0, {"name": "__init", "params": constructor["params"],
                            "body": constructor["body"]})
        if body:
            writer.line("impl %s {" % name_)
            writer.push()
            for item in body:
                if item.get("static"):
                    raise PortError("a static method is not in the port core: "
                                    "Bun has no type-level name to call it on",
                                    construct="static method")
                self.fn(writer, item, receiver="self")
            writer.pop()
            writer.line("}")
            writer.line()
        if constructor is not None and not plain:
            params = ", ".join(self.param(item) for item in constructor["params"])
            args = ", ".join(name(item["name"]) for item in constructor["params"])
            writer.line("fn __new_%s(%s) {" % (name_, params))
            writer.push()
            writer.line("let self = %s()" % name_)
            writer.line("self.__init(%s)" % args)
            writer.line("return self")
            writer.pop()
            writer.line("}")
            writer.line()

    def try_(self, writer, node):
        writer.line("try {")
        writer.push()
        for statement in node["body"]:
            self.stmt(writer, statement)
        writer.pop()
        if node.get("name"):
            writer.line("} catch %s {" % node["name"])
        else:
            writer.line("} catch {")
        writer.push()
        for statement in node["handler"]:
            self.stmt(writer, statement)
        writer.pop()
        if node.get("final") is not None:
            writer.line("} finally {")
            writer.push()
            for statement in node["final"]:
                self.stmt(writer, statement)
            writer.pop()
        writer.line("}")

    # ---- expressions --------------------------------------------------

    def expr(self, node, parent=0, side=""):
        kind = node["k"]
        if kind == "int":
            return str(node["v"])
        if kind == "float":
            return number(node["v"])
        if kind == "str":
            return quote(node["v"])
        if kind == "bool":
            return "true" if node["v"] else "false"
        if kind == "null":
            return "null"
        if kind == "var":
            return name(node["name"])
        if kind == "list":
            return "[%s]" % ", ".join(self.expr(item) for item in node["items"])
        if kind == "dict":
            pairs = []
            for key, value in node["entries"]:
                pairs.append("%s: %s" % (self.expr(key), self.expr(value)))
            return "{%s}" % ", ".join(pairs)
        if kind == "bin":
            return self.binary(node, parent)
        if kind == "un":
            operand = self.expr(node["e"], 7)
            if node["op"] == "not":
                return "not " + operand
            return "-" + operand
        if kind == "index":
            if node["idx"].get("k") in ("int", "float"):
                return "__bun_index(%s, %s)" % (self.expr(node["obj"], 9),
                                                self.expr(node["idx"]))
            return "%s[%s]" % (self.expr(node["obj"], 9), self.expr(node["idx"]))
        if kind == "attr":
            return "%s.%s" % (self.expr(node["obj"], 9), name(node["name"]))
        if kind == "method":
            if node["name"] == "toLocaleString" and len(node["args"]) <= 1:
                return "__bun_to_locale_string(%s)" % self.expr(node["obj"], 9)
            return "%s.%s(%s)" % (self.expr(node["obj"], 9), name(node["name"]),
                                  ", ".join(self.expr(a) for a in node["args"]))
        if kind == "call":
            callee = node["callee"]
            if callee["k"] == "attr":
                text = module_call(node, self.name, [self.expr(a) for a in node["args"]])
                if text is not None:
                    return text
            if callee["k"] == "var" and callee["name"] in BUILTINS:
                return BUILTINS[callee["name"]].format(
                    *[self.expr(a) for a in node["args"]])
            return "%s(%s)" % (self.expr(node["callee"], 9),
                               ", ".join(self.expr(a) for a in node["args"]))
        if kind == "fstring":
            return self.fstring(node)
        if kind == "this":
            return "self"
        if kind == "lambda":
            return self.lambda_(node)
        if kind == "cond":
            return ("(match %s { true => %s, false => %s })"
                    % (self.expr(node["cond"], 1), self.expr(node["a"]),
                       self.expr(node["b"])))
        if kind == "new":
            cls = node["cls"]
            declaration = getattr(self, "classes", {}).get(cls)
            if declaration is None:
                raise PortError("`new %s` is not a class this file declares; "
                                "a builtin object has no Bun equivalent"
                                % cls, construct="new")
            constructor = next((item for item in declaration["methods"]
                                if item["name"] == "constructor"), None)
            args = ", ".join(self.expr(item) for item in node["args"])
            if constructor is not None and not _plain_constructor(
                    constructor, declaration["fields"]):
                return "__new_%s(%s)" % (name(cls), args)
            return "%s(%s)" % (name(cls), args)
        raise ValueError("the Bun backend does not know the expression %r" % kind)

    def binary(self, node, parent):
        op = node["op"]
        if op == "truediv":
            return "float(%s) / float(%s)" % (self.expr(node["l"]),
                                              self.expr(node["r"]))
        precedence = PREC[op]
        text = "%s %s %s" % (self.expr(node["l"], precedence),
                             op,
                             self.expr(node["r"], precedence + 1))
        if precedence < parent:
            return "(" + text + ")"
        return text

    def fstring(self, node):
        pieces = []
        for part in node["parts"]:
            if part.get("lit"):
                pieces.append(quote(part["lit"]))
            else:
                pieces.append("str(%s)" % self.expr(part["expr"]))
        if not pieces:
            return '""'
        return " + ".join(pieces)


BACKEND = BunBackend()
