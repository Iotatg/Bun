"""The IR written as PHP 8.

PHP differs from Pano in the places that matter to a port: `.` concatenates
and `+` does not, `%` takes the sign of the dividend, `"0"` is falsy, and
`2.0` prints as `2`.  The prelude answers all four, and every variable is
spelled with the `$` the language requires.
"""

from __future__ import annotations

from ..ir import PortError
from ..emit import Backend, apply_builtin, import_aliases, module_call, write_import, Writer, number, quote_php as quote

PREC = {"or": 1, "and": 2, "==": 3, "!=": 3, "<": 4, "<=": 4, ">": 4, ">=": 4,
        "+": 5, "-": 5, "*": 6, "/": 6, "truediv": 6, "%": 6, "**": 8}

PRELUDE = '''function __to_str($value) {
    if ($value === null) return "null";
    if ($value === true) return "true";
    if ($value === false) return "false";
    if (is_array($value)) {
        if (array_is_list($value)) {
            return "[" . implode(", ", array_map("__to_str", $value)) . "]";
        }
        $parts = [];
        foreach ($value as $key => $item) {
            $parts[] = __to_str($key) . ": " . __to_str($item);
        }
        return "{" . implode(", ", $parts) . "}";
    }
    if (is_float($value)) {
        $text = (string) $value;
        return strpos($text, ".") === false && stripos($text, "e") === false
            ? $text . ".0" : $text;
    }
    return (string) $value;
}

function __say(...$values) {
    echo implode(" ", array_map("__to_str", $values)) . "\\n";
}

function __truthy($value) {
    if (is_array($value)) return count($value) > 0;
    if ($value === null || $value === false) return false;
    if ($value === 0 || $value === 0.0 || $value === "") return false;
    return true;
}

function __add($left, $right) {
    if ((is_int($left) || is_float($left)) && (is_int($right) || is_float($right))) {
        return $left + $right;
    }
    return __to_str($left) . __to_str($right);
}

function __div($left, $right) {
    if (is_int($left) && is_int($right)) return (int) floor($left / $right);
    return $left / $right;
}

function __mod($left, $right) {
    $rest = $left % $right;
    if ($rest !== 0 && ($rest < 0) !== ($right < 0)) $rest += $right;
    return $rest;
}

function __eq($left, $right) { return $left == $right; }

function __len($value) { return is_array($value) ? count($value) : strlen($value); }

function __range($start, $stop) { return range($start, $stop - 1); }

function __push(&$list, $value) { $list[] = $value; return $list; }
'''


GUARD_PRELUDE = r'''function _guard_fail($module, $message) {
    throw new \InvalidArgumentException($module . ": " . $message);
}
function _guard_need_string($module, $name, $value) {
    if (!is_string($value)) _guard_fail($module, $name . " must be a string, got " . get_debug_type($value));
    return $value;
}
function _guard_need_int($module, $name, $value) {
    if (!is_int($value)) _guard_fail($module, $name . " must be an int, got " . get_debug_type($value));
    return $value;
}
function _guard_need_number($module, $name, $value) {
    if (!is_int($value) && !is_float($value)) _guard_fail($module, $name . " must be a number, got " . get_debug_type($value));
    return $value;
}
function _guard_need_list($module, $name, $value) {
    if (!is_array($value) || !array_is_list($value)) _guard_fail($module, $name . " must be a list, got " . get_debug_type($value));
    return $value;
}
function _guard_need_dict($module, $name, $value) {
    if (!is_array($value) || ($value !== [] && array_is_list($value))) _guard_fail($module, $name . " must be a dictionary, got " . get_debug_type($value));
    return $value;
}
function _guard_need_fn($module, $name, $value) {
    if (!is_callable($value)) _guard_fail($module, $name . " must be a function, got " . get_debug_type($value));
    return $value;
}
function _guard_need_index($module, $name, $at, $size) {
    if ($at < 0 || $at >= $size) _guard_fail($module, $name . " " . $at . " is outside 0.." . ($size - 1));
    return $at;
}
function _guard_need_same_length($module, $left, $right) {
    if (count($left) !== count($right)) _guard_fail($module, "expected lists of the same length, got " . count($left) . " and " . count($right));
    return $left;
}
'''


BUILTINS = {
    "len": "__len({0})",
    "str": "__to_str({0})",
    "int": "(int) ({0})",
    "float": "(float) ({0})",
    "abs": "abs({0})",
    "min": "min({0}, {1})",
    "max": "max({0}, {1})",
    "sum": "array_sum({0})",
    "sqrt": "sqrt({0})",
}


class PhpBackend(Backend):
    name = "php"
    extension = ".php"
    label = "PHP 8"
    notes = "PHP 8.1+; `__add` keeps `.` concatenation and `+` arithmetic apart"

    def emit(self, program, options=None):
        options = options or {}
        self.aliases = import_aliases(program)
        writer = Writer("    ")
        if options.get("header", True):
            writer.line("<?php")
            writer.line("// Ported to PHP by `pano port`.")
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

    def var_name(self, ident):
        return "$" + ident

    # ---- statements ---------------------------------------------------

    def stmt(self, writer, node):
        kind = node["k"]
        if kind == "let":
            writer.line("%s = %s;" % (self.var_name(node["name"]), self.expr(node["value"])))
        elif kind == "assign":
            writer.line("%s = %s;" % (self.expr(node["target"]), self.expr(node["value"])))
        elif kind == "aug":
            writer.line("%s %s= %s;" % (self.expr(node["target"]), node["op"],
                                        self.expr(node["value"])))
        elif kind == "if":
            self.if_chain(writer, node)
        elif kind == "while":
            writer.block("while (__truthy(%s)) {" % self.expr(node["cond"]),
                         lambda: [self.stmt(writer, s) for s in node["body"]])
        elif kind == "for":
            writer.block("foreach (%s as %s) {" % (self.iter(node["iter"]),
                                                   self.var_name(node["var"])),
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
            write_import(writer, node, self.name, "//")
        else:
            raise ValueError("the PHP backend does not know %r" % kind)

    def iter(self, node):
        if node["k"] == "call" and node["callee"] == {"k": "var", "name": "range"}:
            args = [self.expr(a) for a in node["args"]]
            if len(args) == 1:
                return "__range(0, %s)" % args[0]
            return "__range(%s, %s)" % (args[0], args[1])
        return self.expr(node)

    def if_chain(self, writer, node):
        writer.block("if (__truthy(%s)) {" % self.expr(node["cond"]),
                     lambda: [self.stmt(writer, s) for s in node["then"]])
        branch = node.get("else")
        while branch:
            if len(branch) == 1 and branch[0]["k"] == "if":
                inner = branch[0]
                writer.line("elseif (__truthy(%s)) {" % self.expr(inner["cond"]))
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

    def fn(self, writer, node):
        params = []
        for item in node["params"]:
            if item.get("default") is not None:
                params.append("%s = %s" % (self.var_name(item["name"]),
                                           self.expr(item["default"])))
            else:
                params.append(self.var_name(item["name"]))
        writer.line("function %s(%s) {" % (node["name"], ", ".join(params)))
        writer.push()
        for statement in node["body"]:
            self.stmt(writer, statement)
        writer.pop()
        writer.line("}")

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
            return self.var_name(node["name"])
        if kind == "list":
            return "[%s]" % ", ".join(self.expr(item) for item in node["items"])
        if kind == "dict":
            return "[%s]" % ", ".join("%s => %s" % (self.expr(k), self.expr(v))
                                      for k, v in node["entries"])
        if kind == "bin":
            return self.binary(node, parent)
        if kind == "un":
            if node["op"] in ("not", "!"):
                return "!__truthy(%s)" % self.expr(node["e"])
            return "-" + self.expr(node["e"], 9)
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
            if callee == {"k": "var", "name": "range"}:
                return self.iter(node)
            if callee["k"] == "var":
                return "%s(%s)" % (callee["name"],
                                   ", ".join(self.expr(a) for a in node["args"]))
            return "%s(%s)" % (self.expr(callee, 9),
                               ", ".join(self.expr(a) for a in node["args"]))
        if kind == "fstring":
            return self.fstring(node)
        raise ValueError("the PHP backend does not know %r" % kind)

    def binary(self, node, parent):
        op = node["op"]
        left, right = node["l"], node["r"]
        if op == "+":
            return "__add(%s, %s)" % (self.expr(left), self.expr(right))
        if op == "/":
            return "__div(%s, %s)" % (self.expr(left), self.expr(right))
        if op == "%":
            return "__mod(%s, %s)" % (self.expr(left), self.expr(right))
        if op in ("==", "!="):
            text = "__eq(%s, %s)" % (self.expr(left), self.expr(right))
            return text if op == "==" else "!" + text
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
            return "__len(%s)" % self.expr(node["obj"])
        if name == "push":
            return "__push(%s, %s)" % (obj, args[0])
        if name == "pop":
            return "array_pop(%s)" % obj
        if name == "join":
            return "implode(%s, %s)" % (args[0] if args else '""', obj)
        if name == "split":
            return "explode(%s, %s)" % (args[0] if args else '""', obj)
        if name == "slice":
            return "array_slice(%s, %s, %s)" % (obj, args[0],
                                                args[1] + " - " + args[0]
                                                if len(args) > 1 else "null")
        if name == "upper":
            return "strtoupper(%s)" % obj
        if name == "lower":
            return "strtolower(%s)" % obj
        if name == "trim":
            return "trim(%s)" % obj
        if name == "starts_with":
            return "str_starts_with(%s, %s)" % (obj, args[0])
        if name == "ends_with":
            return "str_ends_with(%s, %s)" % (obj, args[0])
        if name == "replace":
            return "str_replace(%s)" % ", ".join(args + [obj])
        if name == "keys":
            return "array_keys(%s)" % obj
        if name == "values":
            return "array_values(%s)" % obj
        if name == "contains":
            return "(is_array(%s) ? in_array(%s, %s, true) : str_contains(%s, %s))" % (
                obj, args[0], obj, obj, args[0])
        raise PortError("PHP has no mapping for the method `%s`" % name,
                            construct="method call")

    def fstring(self, node):
        pieces = []
        for part in node["parts"]:
            if part.get("lit"):
                pieces.append(quote(part["lit"]))
            else:
                pieces.append("__to_str(%s)" % self.expr(part["expr"]))
        return " . ".join(pieces) if pieces else '""'


BACKEND = PhpBackend()
