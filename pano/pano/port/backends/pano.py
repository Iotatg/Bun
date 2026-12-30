"""The IR written back as Pano.  This is the target a port lands on."""

from __future__ import annotations

from ..emit import Backend, apply_builtin, Writer, number, quote
from ..ir import PortError

# Pano's words.  A source program is free to use any of them as a name, so
# the backend writes `from_` where the source wrote `from`, in every place
# that name appears.
RESERVED = {"let", "var", "fn", "struct", "enum", "impl", "protocol", "if",
            "else", "while", "for", "in", "return", "true", "false", "null",
            "and", "or", "not", "import", "from", "export", "try", "catch",
            "finally", "with", "as", "throw", "assert", "break", "continue",
            "del", "yield", "self"}


def name(text):
    """The name this program can use: `from` is `from_` in Pano."""
    return text + "_" if text in RESERVED else text


BUILTINS = {"sqrt": "(float({0}) ** 0.5)",
            "floor": "__pano_floor({0})",
            "ceil": "__pano_ceil({0})",
            "round": "__pano_round({0})",
            "trunc": "int({0})"}

# `int()` truncates toward zero; `floor` and `ceil` do not, and the
# difference is the whole meaning of the call on a negative number.  These
# are the two helpers a port needs, written once and only when used.
HELPERS = {
    "floor": ["fn __pano_floor(x) {",
              "    let f = int(x)",
              "    if float(f) > x {",
              "        return f - 1",
              "    }",
              "    return f",
              "}"],
    "ceil": ["fn __pano_ceil(x) {",
             "    let f = int(x)",
             "    if float(f) < x {",
             "        return f + 1",
             "    }",
             "    return f",
             "}"],
    "round": ["fn __pano_round(x) {",
              "    return __pano_floor(x + 0.5)",
              "}"],
    "to_locale_string": ["fn __pano_to_locale_string(n) {",
                         "    let raw = str(n)",
                         "    var sign = \"\"",
                         "    var rest = raw",
                         "    if raw.starts_with(\"-\") {",
                         "        sign = \"-\"",
                         "        rest = raw.slice(1, raw.len())",
                         "    }",
                         "    let dot = rest.index_of(\".\")",
                         "    var whole = rest",
                         "    var frac = \"\"",
                         "    if dot >= 0 {",
                         "        whole = rest.slice(0, dot)",
                         "        frac = rest.slice(dot, rest.len())",
                         "    }",
                         "    var out = \"\"",
                         "    var i = 0",
                         "    while i < whole.len() {",
                         "        if i > 0 and (whole.len() - i) % 3 == 0 {",
                         "            out += \",\"",
                         "        }",
                         "        out += whole.slice(i, i + 1)",
                         "        i += 1",
                         "    }",
                         "    return sign + out + frac",
                         "}"],
    "is_integer": ["fn __pano_is_integer(x) {",
                   "    if type_of(x) == \"int\" { return true }",
                   "    if type_of(x) == \"float\" {",
                   "        if not (x == x and x - x == 0.0) { return false }",
                   "        if x >= 4503599627370496.0 or x <= -4503599627370496.0 { return true }",
                   "        return int(x) == x",
                   "    }",
                   "    return false",
                   "}"],
    "is_safe_integer": ["fn __pano_is_safe_integer(x) {",
                        "    if not __pano_is_integer(x) { return false }",
                        "    return x >= -9007199254740991 and x <= 9007199254740991",
                        "}"],
    "is_finite": ["fn __pano_is_finite(x) {",
                  "    if type_of(x) != \"int\" and type_of(x) != \"float\" { return false }",
                  "    return x == x and x - x == 0",
                  "}"],
    "is_nan": ["fn __pano_is_nan(x) {",
               "    if type_of(x) != \"float\" { return false }",
               "    return x != x",
               "}"],
    "index": ["fn __pano_index(obj, key) {",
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


class PanoBackend(Backend):
    name = "pano"
    extension = ".pn"
    label = "Pano"
    notes = "the target language; `print`, `len`, `str` are built in"

    def emit(self, program, options=None):
        options = options or {}
        writer = Writer()
        if options.get("header", True):
            writer.line("// Ported to Pano by `pano port`.")
            writer.line()
        self.classes = {node["name"]: node for node in program
                        if isinstance(node, dict) and node.get("k") == "class"}
        self.dict_this = 0
        self.reexport_count = 0
        self.import_count = 0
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
                if callee.get("k") == "var" and callee["name"] in ("floor", "ceil", "round"):
                    used.add(callee["name"])
            if (isinstance(node, dict) and node.get("k") == "index"
                    and node["idx"].get("k") in ("int", "float")):
                used.add("index")
            if (isinstance(node, dict) and node.get("k") == "call"
                    and node["callee"].get("k") == "var"
                    and node["callee"]["name"] in (
                        "__pano_is_integer", "__pano_is_safe_integer",
                        "__pano_is_finite", "__pano_is_nan")):
                used.add(node["callee"]["name"][7:])
            if (isinstance(node, dict) and node.get("k") == "method"
                    and node["name"] == "toLocaleString"):
                used.add("to_locale_string")
        if "round" in used:
            used.add("floor")
        if "is_safe_integer" in used:
            used.add("is_integer")
        return [name for name in ("floor", "ceil", "round", "index",
                                  "to_locale_string", "is_integer",
                                  "is_safe_integer", "is_finite",
                                  "is_nan") if name in used]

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
            writer.line("%s = %s" % (self.target(node["target"]), self.expr(node["value"])))
        elif kind == "aug":
            target = self.target(node["target"])
            if node["op"] == "**":
                rhs = self.binary({"k": "bin", "op": "**",
                                   "l": node["target"],
                                   "r": node["value"]}, 0)
                writer.line("%s = %s" % (target, rhs))
            else:
                writer.line("%s %s= %s" % (target, node["op"],
                                           self.expr(node["value"])))
        elif kind == "if":
            self.if_chain(writer, node)
        elif kind == "while":
            writer.block("while %s {" % self.expr(node["cond"]),
                         lambda: [self.stmt(writer, s) for s in node["body"]])
        elif kind == "for":
            writer.block("for %s in %s {" % (name(node["var"]), self.expr(node["iter"])),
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
        elif kind == "reexport":
            self.reexport_(writer, node)
        else:
            raise ValueError("the Pano backend does not know %r" % kind)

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
        """An anonymous function: Pano spells it `fn (x) { ... }`.

        An object-literal method is wrapped in `__method(...)`, so a
        dictionary that holds it calls it with the object as `self`, and
        `this.field` inside the body reads the dictionary's key.
        """
        items = node["params"]
        method = bool(node.get("method"))
        if method and items and items[0]["name"] == "self":
            params = ", ".join(["self"] + [self.param(item)
                                           for item in items[1:]])
        else:
            params = ", ".join(self.param(item) for item in items)
        body = node["body"]
        if method:
            self.dict_this += 1
        try:
            if len(body) == 1 and body[0].get("k") == "return" \
                    and body[0].get("value") is not None:
                text = "fn (%s) { return %s }" % (
                    params, self.expr(body[0]["value"]))
            else:
                inner = Writer()
                for statement in body:
                    self.stmt(inner, statement)
                body_text = "\n".join("    " + line if line else line
                                      for line in inner.text().splitlines())
                text = "fn (%s) {\n%s\n}" % (params, body_text)
        finally:
            if method:
                self.dict_this -= 1
        if method:
            return "__method(%s)" % text
        return text

    def target(self, node):
        if node["k"] == "index":
            return "%s[%s]" % (self.expr(node["obj"], 9), self.expr(node["idx"]))
        return self.expr(node)

    def import_(self, writer, node):
        if node.get("alias"):
            writer.line('import %s as %s' % (quote(node["path"]), name(node["alias"])))
        elif node.get("names"):
            writer.line('import { %s } from %s' % (", ".join(name(n) for n in node["names"]),
                                                   quote(node["path"])))
        else:
            # Pano's whole-module import always binds a name; a side-effect
            # import binds one nobody reads.
            alias = "__import_%d" % self.import_count
            self.import_count += 1
            writer.line('import %s as %s' % (quote(node["path"]), alias))

    def reexport_(self, writer, node):
        """A re-export becomes a namespace import and exported bindings.

        Pano's `export` precedes a declaration, not a list, so the names
        are bound from the module and exported one by one.  A wildcard
        needs the names the target module exports; the tree porter fills
        them in (`node["resolved"]`) before the backend is called.
        """
        names = node.get("names")
        if names is None:
            names = node.get("resolved")
        if not names:
            raise PortError("a wildcard re-export needs the project to know "
                            "the names of the module it re-exports",
                            construct="reexport")
        alias = "__re_%d" % self.reexport_count
        self.reexport_count += 1
        writer.line('import %s as %s' % (quote(node["path"]), alias))
        for imported, exported in names:
            writer.line("export let %s = %s.%s"
                        % (name(exported), alias, name(imported)))

    # ---- types --------------------------------------------------------

    def class_(self, writer, node):
        """A class becomes a struct, its methods an impl, and a constructor.

        Pano has no classes: a type is a `struct` and its methods are an
        `impl`.  The struct's name is internal (`__cls_Name`) and the
        class name is a function that builds the value, so a class can be
        exported and imported like any other value: `new Name(a)` in
        another module is `Name(a)` there, and the struct's methods are
        found through the value's type.
        """
        name_ = name(node["name"])
        internal = "__cls_" + name_
        fields = node["fields"]
        methods = node["methods"]
        constructor = next((item for item in methods
                            if item["name"] == "constructor"), None)
        plain = constructor is not None and _plain_constructor(constructor, fields)
        writer.line("struct %s {" % internal)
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
            writer.line("impl %s {" % internal)
            writer.push()
            for item in body:
                if item.get("static"):
                    raise PortError("a static method is not in the port core: "
                                    "Pano has no type-level name to call it on",
                                    construct="static method")
                self.fn(writer, item, receiver="self")
            writer.pop()
            writer.line("}")
            writer.line()
        prefix = "export " if node.get("exported") else ""
        if constructor is None:
            writer.line("%sfn %s() {" % (prefix, name_))
            writer.push()
            writer.line("return %s()" % internal)
            writer.pop()
            writer.line("}")
        elif plain:
            params = ", ".join(self.param(item) for item in constructor["params"])
            args = ", ".join(name(item["name"]) for item in constructor["params"])
            writer.line("%sfn %s(%s) {" % (prefix, name_, params))
            writer.push()
            writer.line("return %s(%s)" % (internal, args))
            writer.pop()
            writer.line("}")
        else:
            params = ", ".join(self.param(item) for item in constructor["params"])
            args = ", ".join(name(item["name"]) for item in constructor["params"])
            writer.line("%sfn %s(%s) {" % (prefix, name_, params))
            writer.push()
            writer.line("let self = %s()" % internal)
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
            writer.line("} catch %s {" % name(node["name"]))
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
            if node["op"] == "not":
                text = "not " + self.expr(node["e"], 3)
                return "(" + text + ")" if 2 < parent else text
            operand = self.expr(node["e"], 7)
            text = "-(%s)" % operand if operand.startswith("-") else "-" + operand
            return "(" + text + ")" if 7 < parent else text
        if kind == "index":
            if node["idx"].get("k") in ("int", "float"):
                return "__pano_index(%s, %s)" % (self.expr(node["obj"], 9),
                                                self.expr(node["idx"]))
            return "%s[%s]" % (self.expr(node["obj"], 9), self.expr(node["idx"]))
        if kind == "attr":
            if self.dict_this and node["obj"].get("k") == "this":
                return "%s[%s]" % (self.expr(node["obj"], 9),
                                   quote(node["name"]))
            return "%s.%s" % (self.expr(node["obj"], 9), name(node["name"]))
        if kind == "method":
            if node["name"] == "toLocaleString" and len(node["args"]) <= 1:
                return "__pano_to_locale_string(%s)" % self.expr(node["obj"], 9)
            return "%s.%s(%s)" % (self.expr(node["obj"], 9), name(node["name"]),
                                  ", ".join(self.expr(a) for a in node["args"]))
        if kind == "call":
            callee = node["callee"]
            if callee["k"] == "var" and callee["name"] in BUILTINS:
                return apply_builtin(BUILTINS[callee["name"]],
                                     [self.expr(a) for a in node["args"]],
                                     callee["name"])
            return "%s(%s)" % (self.expr(node["callee"], 9),
                               ", ".join(self.expr(a) for a in node["args"]))
        if kind == "fstring":
            return self.fstring(node, parent)
        if kind == "yield":
            if node.get("value") is None:
                return "yield"
            return "yield %s" % self.expr(node["value"])
        if kind == "this":
            return "self"
        if kind == "lambda":
            text = self.lambda_(node)
            return "(" + text + ")" if parent > 0 else text
        if kind == "cond":
            # The arms are parenthesised: an arm that starts with `{` would
            # otherwise be read as a block, not as a dictionary value.
            return ("(match %s { true => (%s), false => (%s) })"
                    % (self.expr(node["cond"], 1), self.expr(node["a"]),
                       self.expr(node["b"])))
        if kind == "new":
            cls = node["cls"]
            args = ", ".join(self.expr(item) for item in node["args"])
            # Every class is a constructor function now, so `new` is a
            # call whether the class is declared here or imported.
            return "%s(%s)" % (name(cls), args)
        raise ValueError("the Pano backend does not know the expression %r" % kind)

    def binary(self, node, parent):
        op = node["op"]
        if op == "truediv":
            text = "float(%s) / float(%s)" % (self.expr(node["l"]),
                                              self.expr(node["r"]))
            return "(" + text + ")" if 6 < parent else text
        precedence = PREC[op]
        text = "%s %s %s" % (self.expr(node["l"], precedence),
                             op,
                             self.expr(node["r"], precedence + 1))
        if precedence < parent:
            return "(" + text + ")"
        return text

    def fstring(self, node, parent=0):
        pieces = []
        for part in node["parts"]:
            if part.get("lit"):
                pieces.append(quote(part["lit"]))
            else:
                pieces.append("str(%s)" % self.expr(part["expr"]))
        if not pieces:
            return '""'
        text = " + ".join(pieces)
        if len(pieces) > 1 and 5 < parent:
            return "(" + text + ")"
        return text


BACKEND = PanoBackend()
