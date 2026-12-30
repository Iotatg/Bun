"""The IR written as JavaScript for Node.

JavaScript is the closest target to Pano in syntax and the furthest in
semantics: `/` is always floating point, `[]` is truthy, `==` is not
structural and `%` takes the sign of the dividend.  Each of those is a
helper in the prelude rather than a silently different answer.
"""

from __future__ import annotations

from ..ir import PortError
from ..emit import Backend, apply_builtin, import_aliases, module_call, Writer, number, quote

PREC = {"or": 1, "and": 2, "==": 3, "!=": 3, "<": 4, "<=": 4, ">": 4, ">=": 4,
        "+": 5, "-": 5, "*": 6, "/": 6, "truediv": 6, "%": 6, "**": 7}

PRELUDE = '''const __toStr = (v) => {
  if (v === null || v === undefined) return "null";
  if (v === true) return "true";
  if (v === false) return "false";
  if (Array.isArray(v)) return "[" + v.map(__toStr).join(", ") + "]";
  if (typeof v === "object")
    return "{" + Object.entries(v).map(([k, x]) => k + ": " + __toStr(x)).join(", ") + "}";
  if (typeof v === "number") return String(v);
  return String(v);
};
const __say = (...args) => console.log(args.map(__toStr).join(" "));
const __truthy = (v) => {
  if (Array.isArray(v)) return v.length > 0;
  if (v && typeof v === "object") return Object.keys(v).length > 0;
  return Boolean(v);
};
const __div = (a, b) =>
  Number.isInteger(a) && Number.isInteger(b) ? Math.floor(a / b) : a / b;
const __mod = (a, b) => {
  const r = a % b;
  return r !== 0 && (r < 0) !== (b < 0) ? r + b : r;
};
const __eq = (a, b) => {
  if (Array.isArray(a) && Array.isArray(b))
    return a.length === b.length && a.every((x, i) => __eq(x, b[i]));
  if (a && b && typeof a === "object" && typeof b === "object") {
    const ka = Object.keys(a), kb = Object.keys(b);
    return ka.length === kb.length && ka.every((k) => __eq(a[k], b[k]));
  }
  return a === b;
};
const __len = (v) => {
  if (Array.isArray(v) || typeof v === "string") return v.length;
  if (v && typeof v === "object") return Object.keys(v).length;
  return 0;
};
const __sum = (items) => items.reduce((total, item) => total + item, 0);
const __range = (a, b) => {
  const out = [];
  if (b === undefined) { b = a; a = 0; }
  for (let i = a; i < b; i += 1) out.push(i);
  return out;
};
'''


GUARD_PRELUDE = '''const _guard_fail = (mod, message) => { throw new Error(`${mod}: ${message}`); };
const _guard_need_string = (mod, name, value) => {
  if (typeof value !== "string") _guard_fail(mod, `${name} must be a string, got ${typeof value}`);
  return value;
};
const _guard_need_int = (mod, name, value) => {
  if (typeof value !== "number" || !Number.isInteger(value)) _guard_fail(mod, `${name} must be an int, got ${typeof value}`);
  return value;
};
const _guard_need_number = (mod, name, value) => {
  if (typeof value !== "number" || Number.isNaN(value)) _guard_fail(mod, `${name} must be a number, got ${typeof value}`);
  return value;
};
const _guard_need_list = (mod, name, value) => {
  if (!Array.isArray(value)) _guard_fail(mod, `${name} must be a list, got ${typeof value}`);
  return value;
};
const _guard_need_dict = (mod, name, value) => {
  if (value === null || typeof value !== "object" || Array.isArray(value)) _guard_fail(mod, `${name} must be a dictionary, got ${typeof value}`);
  return value;
};
const _guard_need_fn = (mod, name, value) => {
  if (typeof value !== "function") _guard_fail(mod, `${name} must be a function, got ${typeof value}`);
  return value;
};
const _guard_need_index = (mod, name, at, size) => {
  if (at < 0 || at >= size) _guard_fail(mod, `${name} ${at} is outside 0..${size - 1}`);
  return at;
};
const _guard_need_same_length = (mod, left, right) => {
  if (left.length !== right.length) _guard_fail(mod, `expected lists of the same length, got ${left.length} and ${right.length}`);
  return left;
};
'''


BUILTINS = {
    "len": "__len({0})",
    "str": "__toStr({0})",
    "int": "Math.trunc({0})",
    "float": "Number({0})",
    "abs": "Math.abs({0})",
    "min": "Math.min({0}, {1})",
    "max": "Math.max({0}, {1})",
    "sum": "__sum({0})",
    "sqrt": "Math.sqrt({0})",
}


class JavaScriptBackend(Backend):
    name = "javascript"
    extension = ".js"
    label = "JavaScript (Node)"
    notes = "ES2020; helpers keep floor division, structural equality and `[]` falsy"

    aliases = {}

    def emit(self, program, options=None):
        options = options or {}
        self.aliases = import_aliases(program)
        writer = Writer("  ")
        if options.get("header", True):
            writer.line("// Ported to JavaScript by `pano port`.")
            writer.line()
        if self.features(program):
            writer.line(PRELUDE.rstrip())
            writer.line()
        if self.uses_guard(program):
            writer.line(GUARD_PRELUDE.rstrip())
            writer.line()
        for statement in program:
            self.stmt(writer, statement)
        return writer.text()

    def uses_guard(self, program):
        from ..ir import walk

        guard_aliases = {alias for alias, path in self.aliases.items()
                         if path == "core/guard"}
        if not guard_aliases:
            return False
        for node in walk(program):
            if (isinstance(node, dict) and node.get("k") == "call"
                    and node["callee"].get("k") == "attr"
                    and node["callee"]["obj"].get("k") == "var"
                    and node["callee"]["obj"]["name"] in guard_aliases):
                return True
        return False

    # ---- statements ---------------------------------------------------

    def stmt(self, writer, node):
        kind = node["k"]
        if kind == "let":
            writer.line("%s %s = %s;" % (self.decl(), node["name"],
                                         self.expr(node["value"])))
        elif kind == "assign":
            writer.line("%s = %s;" % (self.expr(node["target"]), self.expr(node["value"])))
        elif kind == "aug":
            writer.line("%s %s= %s;" % (self.expr(node["target"]), node["op"],
                                        self.expr(node["value"])))
        elif kind == "if":
            self.if_chain(writer, node)
        elif kind == "while":
            writer.block("while (%s) {" % self.cond(node["cond"]),
                         lambda: [self.stmt(writer, s) for s in node["body"]])
        elif kind == "for":
            writer.block("for (const %s of %s) {" % (node["var"], self.iter(node["iter"])),
                         lambda: [self.stmt(writer, s) for s in node["body"]])
        elif kind == "fn":
            self.fn(writer, node)
        elif kind == "return":
            writer.line("return;" if node.get("value") is None
                        else "return %s;" % self.expr(node["value"]))
        elif kind == "break":
            writer.line("break;")
        elif kind == "continue":
            writer.line("continue;")
        elif kind == "expr":
            writer.line(self.expr(node["expr"]) + ";")
        elif kind == "print":
            writer.line("__say(%s);" % ", ".join(self.expr(a) for a in node["args"]))
        elif kind == "import":
            self.import_(writer, node)
        else:
            raise ValueError("the JavaScript backend does not know %r" % kind)

    def decl(self):
        return "let"

    def cond(self, node):
        """`if (x)` is enough for a comparison; a bare value needs `__truthy`."""
        if node["k"] in ("bin", "un") and node.get("op") not in ("and", "or"):
            return self.expr(node)
        if node["k"] in ("bool",):
            return self.expr(node)
        return "__truthy(%s)" % self.expr(node)

    def iter(self, node):
        if node["k"] == "call" and node["callee"] == {"k": "var", "name": "range"}:
            return "__range(%s)" % ", ".join(self.expr(a) for a in node["args"])
        return self.expr(node)

    def if_chain(self, writer, node):
        writer.block("if (%s) {" % self.cond(node["cond"]),
                     lambda: [self.stmt(writer, s) for s in node["then"]])
        branch = node.get("else")
        while branch:
            if len(branch) == 1 and branch[0]["k"] == "if":
                inner = branch[0]
                writer.line("else if (%s) {" % self.cond(inner["cond"]))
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

    def params(self, node):
        return ", ".join(self.param(item) for item in node["params"])

    def param(self, item):
        if item.get("default") is not None:
            return "%s = %s" % (item["name"], self.expr(item["default"]))
        return item["name"]

    def fn(self, writer, node):
        writer.line("function %s(%s) {" % (node["name"], self.params(node)))
        writer.push()
        for statement in node["body"]:
            self.stmt(writer, statement)
        writer.pop()
        writer.line("}")

    def import_(self, writer, node):
        from ..emit import write_import

        write_import(writer, node, self.name, "//")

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
            return "true" if node["v"] else "false"
        if kind == "null":
            return "null"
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
            if node["op"] in ("not", "!"):
                return "!__truthy(%s)" % self.expr(node["e"])
            return "-" + self.expr(node["e"], 8)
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
            if callee["k"] == "var" and callee["name"] in BUILTINS:
                template = BUILTINS[callee["name"]]
                return apply_builtin(template,
                                     [self.expr(a) for a in node["args"]],
                                     callee["name"])
            return "%s(%s)" % (self.expr(node["callee"], 9),
                               ", ".join(self.expr(a) for a in node["args"]))
        if kind == "fstring":
            return self.fstring(node)
        raise ValueError("the JavaScript backend does not know %r" % kind)

    def binary(self, node, parent):
        op = node["op"]
        left, right = node["l"], node["r"]
        if op == "==":
            return "__eq(%s, %s)" % (self.expr(left), self.expr(right))
        if op == "!=":
            return "!__eq(%s, %s)" % (self.expr(left), self.expr(right))
        if op == "/":
            if left["k"] == "float" or right["k"] == "float":
                # One side is written as a float, so this is a real division
                # in the source and JavaScript's `/` is already right.
                return "(%s / %s)" % (self.expr(left), self.expr(right))
            return "__div(%s, %s)" % (self.expr(left), self.expr(right))
        if op == "%":
            return "__mod(%s, %s)" % (self.expr(left), self.expr(right))
        spelled = {"and": "&&", "or": "||"}.get(op, op)
        precedence = PREC[op]
        text = "%s %s %s" % (self.expr(left, precedence), spelled,
                             self.expr(right, precedence + 1))
        if precedence < parent:
            return "(" + text + ")"
        return text

    def method(self, node):
        obj = self.expr(node["obj"], 9)
        args = [self.expr(a) for a in node["args"]]
        name = node["name"]
        if name == "len":
            return "%s.length" % self.expr(node["obj"], 9)
        if name == "push":
            return "%s.push(%s)" % (obj, args[0])
        if name == "pop":
            return "%s.pop()" % obj
        if name == "join":
            return "%s.join(%s)" % (obj, args[0] if args else '""')
        if name == "slice":
            return "%s.slice(%s)" % (obj, ", ".join(args))
        if name == "upper":
            return "%s.toUpperCase()" % obj
        if name == "lower":
            return "%s.toLowerCase()" % obj
        if name == "trim":
            return "%s.trim()" % obj
        if name == "starts_with":
            return "%s.startsWith(%s)" % (obj, args[0])
        if name == "ends_with":
            return "%s.endsWith(%s)" % (obj, args[0])
        if name == "split":
            return "%s.split(%s)" % (obj, args[0] if args else '""')
        if name == "replace":
            return "%s.replace(%s)" % (obj, ", ".join(args))
        if name == "keys":
            return "Object.keys(%s)" % obj
        if name == "values":
            return "Object.values(%s)" % obj
        if name == "contains":
            return "%s.includes(%s)" % (obj, args[0])
        raise PortError("JavaScript has no mapping for the method `%s`" % name,
                            construct="method call")

    def fstring(self, node):
        pieces = []
        for part in node["parts"]:
            if part.get("lit"):
                pieces.append(quote(part["lit"]))
            else:
                pieces.append("__toStr(%s)" % self.expr(part["expr"]))
        return " + ".join(pieces) if pieces else '""'


BACKEND = JavaScriptBackend()
