"""The IR written as Go.

Go is statically typed, so the port uses one boxed type (`any`) and a
prelude of functions that do what Pano does: floor division, a floored
remainder, structural equality and the display form of a value.  The
result compiles and prints the same thing; it is a first draft to be
tightened by hand, not idiomatic Go.
"""

from __future__ import annotations

from ..ir import PortError
from ..emit import Backend, apply_builtin, import_aliases, module_call, write_import, Writer, number

PREC = {"or": 1, "and": 2, "==": 3, "!=": 3, "<": 4, "<=": 4, ">": 4, ">=": 4,
        "+": 5, "-": 5, "*": 6, "/": 6, "truediv": 6, "%": 6, "**": 8}

PRELUDE = '''package main

import (
	"fmt"
	"math"
	"sort"
	"strings"
)

func toStr(v any) string {
	switch x := v.(type) {
	case nil:
		return "null"
	case bool:
		if x {
			return "true"
		}
		return "false"
	case int64:
		return fmt.Sprintf("%d", x)
	case float64:
		text := fmt.Sprintf("%v", x)
		if !strings.Contains(text, ".") && !strings.Contains(text, "e") && !strings.Contains(text, "E") {
			text += ".0"
		}
		return text
	case string:
		return x
	case []any:
		parts := make([]string, len(x))
		for i, item := range x {
			parts[i] = toStr(item)
		}
		return "[" + strings.Join(parts, ", ") + "]"
	case map[string]any:
		keys := make([]string, 0, len(x))
		for k := range x {
			keys = append(keys, k)
		}
		sort.Strings(keys)
		parts := make([]string, 0, len(keys))
		for _, k := range keys {
			parts = append(parts, k+": "+toStr(x[k]))
		}
		return "{" + strings.Join(parts, ", ") + "}"
	}
	return fmt.Sprintf("%v", v)
}

func say(args ...any) {
	parts := make([]string, len(args))
	for i, arg := range args {
		parts[i] = toStr(arg)
	}
	fmt.Println(strings.Join(parts, " "))
}

func truthy(v any) bool {
	switch x := v.(type) {
	case nil:
		return false
	case bool:
		return x
	case int64:
		return x != 0
	case float64:
		return x != 0
	case string:
		return x != ""
	case []any:
		return len(x) > 0
	case map[string]any:
		return len(x) > 0
	}
	return true
}

func toFloat(v any) float64 {
	switch x := v.(type) {
	case int64:
		return float64(x)
	case float64:
		return x
	}
	return 0
}

func div(a, b any) any {
	x, xok := a.(int64)
	y, yok := b.(int64)
	if xok && yok {
		q := x / y
		if x%y != 0 && (x < 0) != (y < 0) {
			q--
		}
		return q
	}
	return toFloat(a) / toFloat(b)
}

func mod(a, b any) any {
	x, xok := a.(int64)
	y, yok := b.(int64)
	if xok && yok {
		r := x % y
		if r != 0 && (r < 0) != (y < 0) {
			r += y
		}
		return r
	}
	return math.Mod(toFloat(a), toFloat(b))
}

func add(a, b any) any {
	if _, ok := a.(string); ok {
		return toStr(a) + toStr(b)
	}
	if _, ok := b.(string); ok {
		return toStr(a) + toStr(b)
	}
	x, xok := a.(int64)
	y, yok := b.(int64)
	if xok && yok {
		return x + y
	}
	return toFloat(a) + toFloat(b)
}

func eq(a, b any) bool {
	switch x := a.(type) {
	case []any:
		y, ok := b.([]any)
		if !ok || len(x) != len(y) {
			return false
		}
		for i := range x {
			if !eq(x[i], y[i]) {
				return false
			}
		}
		return true
	case map[string]any:
		y, ok := b.(map[string]any)
		if !ok || len(x) != len(y) {
			return false
		}
		for k, v := range x {
			if !eq(v, y[k]) {
				return false
			}
		}
		return true
	}
	if xf, ok := a.(int64); ok {
		if yf, ok := b.(int64); ok {
			return xf == yf
		}
	}
	if xf, ok := a.(float64); ok {
		if yf, ok := b.(float64); ok {
			return xf == yf
		}
	}
	return a == b
}

func less(a, b any) bool {
	if x, ok := a.(string); ok {
		if y, ok := b.(string); ok {
			return x < y
		}
	}
	return toFloat(a) < toFloat(b)
}

func length(v any) int64 {
	switch x := v.(type) {
	case string:
		return int64(len(x))
	case []any:
		return int64(len(x))
	case map[string]any:
		return int64(len(x))
	}
	return 0
}

func toList(v any) []any {
	switch x := v.(type) {
	case []any:
		return x
	case map[string]any:
		keys := make([]string, 0, len(x))
		for k := range x {
			keys = append(keys, k)
		}
		sort.Strings(keys)
		out := make([]any, 0, len(keys))
		for _, k := range keys {
			out = append(out, k)
		}
		return out
	case string:
		out := make([]any, 0, len(x))
		for _, r := range x {
			out = append(out, string(r))
		}
		return out
	}
	return nil
}

func rng(a, b int64) []any {
	out := make([]any, 0, b-a)
	for i := a; i < b; i++ {
		out = append(out, i)
	}
	return out
}

func sub(a, b any) any {
	x, xok := a.(int64)
	y, yok := b.(int64)
	if xok && yok {
		return x - y
	}
	return toFloat(a) - toFloat(b)
}

func mul(a, b any) any {
	x, xok := a.(int64)
	y, yok := b.(int64)
	if xok && yok {
		return x * y
	}
	return toFloat(a) * toFloat(b)
}

func neg(a any) any {
	if x, ok := a.(int64); ok {
		return -x
	}
	return -toFloat(a)
}

func toInt(v any) int64 {
	switch x := v.(type) {
	case int64:
		return x
	case float64:
		return int64(x)
	}
	return 0
}

func minOf(a, b any) any {
	x, xok := a.(int64)
	y, yok := b.(int64)
	if xok && yok {
		if x < y {
			return x
		}
		return y
	}
	return math.Min(toFloat(a), toFloat(b))
}

func maxOf(a, b any) any {
	x, xok := a.(int64)
	y, yok := b.(int64)
	if xok && yok {
		if x > y {
			return x
		}
		return y
	}
	return math.Max(toFloat(a), toFloat(b))
}

func sumOf(v any) any {
	var total any = int64(0)
	for _, item := range toList(v) {
		total = add(total, item)
	}
	return total
}

func push(list []any, item any) []any {
	return append(list, item)
}

func index(v any, k any) any {
	switch x := v.(type) {
	case []any:
		return x[toInt(k)]
	case map[string]any:
		return x[toStr(k)]
	case string:
		runes := []rune(x)
		return string(runes[toInt(k)])
	}
	return nil
}

func setIndex(v any, k any, value any) {
	switch x := v.(type) {
	case []any:
		x[toInt(k)] = value
	case map[string]any:
		x[toStr(k)] = value
	}
}

func splitList(s, sep string) []any {
	parts := strings.Split(s, sep)
	out := make([]any, len(parts))
	for i, part := range parts {
		out[i] = part
	}
	return out
}

func joinList(v any, sep string) string {
	items := toList(v)
	parts := make([]string, len(items))
	for i, item := range items {
		parts[i] = toStr(item)
	}
	return strings.Join(parts, sep)
}

func keysOf(v any) []any {
	out := []any{}
	if x, ok := v.(map[string]any); ok {
		keys := make([]string, 0, len(x))
		for k := range x {
			keys = append(keys, k)
		}
		sort.Strings(keys)
		for _, k := range keys {
			out = append(out, k)
		}
	}
	return out
}

func valuesOf(v any) []any {
	out := []any{}
	if x, ok := v.(map[string]any); ok {
		for _, k := range keysOf(x) {
			out = append(out, x[toStr(k)])
		}
	}
	return out
}

func contains(v, item any) bool {
	if text, ok := v.(string); ok {
		return strings.Contains(text, toStr(item))
	}
	for _, x := range toList(v) {
		if eq(x, item) {
			return true
		}
	}
	return false
}

func sliceOf(v any, a any, b any) []any {
	items := toList(v)
	start := toInt(a)
	stop := toInt(b)
	if start < 0 {
		start = 0
	}
	if stop > int64(len(items)) {
		stop = int64(len(items))
	}
	if start > stop {
		return []any{}
	}
	return items[start:stop]
}

func pow(a, b any) any {
	x, xok := a.(int64)
	y, yok := b.(int64)
	if xok && yok && y >= 0 {
		result := int64(1)
		for i := int64(0); i < y; i++ {
			result *= x
		}
		return result
	}
	return math.Pow(toFloat(a), toFloat(b))
}
'''


BUILTINS = {
    "len": "length({0})",
    "str": "toStr({0})",
    "int": "toInt({0})",
    "float": "toFloat({0})",
    "abs": "math.Abs(toFloat({0}))",
    "min": "minOf({0}, {1})",
    "max": "maxOf({0}, {1})",
    "sum": "sumOf({0})",
    "sqrt": "math.Sqrt(toFloat({0}))",
}


class GoBackend(Backend):
    name = "go"
    extension = ".go"
    label = "Go"
    notes = "Go 1.18+; one boxed `any` type and a prelude of Pano's semantics"

    def emit(self, program, options=None):
        options = options or {}
        self.aliases = import_aliases(program)
        writer = Writer("	")
        from ..ir import walk

        self.used = {node["name"] for node in walk(program)
                     if isinstance(node, dict) and node.get("k") == "var"}
        writer.line(PRELUDE.rstrip())
        writer.line()
        for statement in program:
            if statement["k"] == "fn":
                self.fn(writer, statement)
                writer.line()
        writer.line("func main() {")
        writer.push()
        for statement in program:
            if statement["k"] != "fn":
                self.stmt(writer, statement)
        writer.pop()
        writer.line("}")
        return writer.text()

    # ---- statements ---------------------------------------------------

    def stmt(self, writer, node):
        kind = node["k"]
        if kind == "let":
            writer.line("var %s any = %s" % (node["name"], self.expr(node["value"])))
            if node["name"] not in self.used:
                writer.line("_ = %s" % node["name"])
        elif kind == "assign":
            if node["target"]["k"] == "index":
                writer.line("setIndex(%s, %s, %s)" % (
                    self.expr(node["target"]["obj"]),
                    self.expr(node["target"]["idx"]),
                    self.expr(node["value"])))
            else:
                writer.line("%s = %s" % (self.expr(node["target"]),
                                         self.expr(node["value"])))
        elif kind == "aug":
            writer.line("%s = %s" % (self.expr(node["target"]),
                                     self.binary({"k": "bin", "op": node["op"],
                                                  "l": node["target"],
                                                  "r": node["value"]}, 0)))
        elif kind == "if":
            self.if_chain(writer, node)
        elif kind == "while":
            writer.block("for truthy(%s) {" % self.expr(node["cond"]),
                         lambda: [self.stmt(writer, s) for s in node["body"]])
        elif kind == "for":
            writer.block("for _, %s := range toList(%s) {" % (node["var"],
                                                              self.expr(node["iter"])),
                         lambda: [self.stmt(writer, s) for s in node["body"]])
        elif kind == "return":
            writer.line("return" if node.get("value") is None
                        else "return %s" % self.expr(node["value"]))
        elif kind == "break":
            writer.line("break")
        elif kind == "continue":
            writer.line("continue")
        elif kind == "expr":
            inner = node["expr"]
            if inner["k"] in ("call", "method"):
                writer.line(self.expr(inner))
            else:
                writer.line("_ = %s" % self.expr(inner))
        elif kind == "print":
            writer.line("say(%s)" % ", ".join(self.expr(a) for a in node["args"]))
        elif kind == "import":
            write_import(writer, node, self.name, "//")
        else:
            raise ValueError("the Go backend does not know %r" % kind)

    def if_chain(self, writer, node):
        # Go wants `} else {` on one line; the closing brace is written by
        # the caller of the body, so the chain is built here rather than in
        # Writer.block.
        writer.line("if truthy(%s) {" % self.expr(node["cond"]))
        writer.push()
        for statement in node["then"]:
            self.stmt(writer, statement)
        writer.pop()
        branch = node.get("else")
        while branch:
            if len(branch) == 1 and branch[0]["k"] == "if":
                inner = branch[0]
                writer.line("} else if truthy(%s) {" % self.expr(inner["cond"]))
                writer.push()
                for statement in inner["then"]:
                    self.stmt(writer, statement)
                writer.pop()
                branch = inner.get("else")
                continue
            writer.line("} else {")
            writer.push()
            for statement in branch:
                self.stmt(writer, statement)
            writer.pop()
            branch = None
        writer.line("}")

    def fn(self, writer, node):
        params = ", ".join("%s any" % item["name"] for item in node["params"])
        writer.line("func %s(%s) any {" % (node["name"], params))
        writer.push()
        if not node["body"]:
            writer.line("return nil")
        for statement in node["body"]:
            self.stmt(writer, statement)
        writer.pop()
        writer.line("}")

    # ---- expressions --------------------------------------------------

    def expr(self, node, parent=0):
        kind = node["k"]
        if kind == "int":
            return "int64(%d)" % node["v"]
        if kind == "float":
            return "float64(%s)" % number(node["v"])
        if kind == "str":
            return self.quote(node["v"])
        if kind == "bool":
            return "true" if node["v"] else "false"
        if kind == "null":
            return "nil"
        if kind == "var":
            return node["name"]
        if kind == "list":
            return "[]any{%s}" % ", ".join(self.expr(item) for item in node["items"])
        if kind == "dict":
            pairs = []
            for key, value in node["entries"]:
                pairs.append("%s: %s" % (self.quote(key["v"]), self.expr(value)))
            return "map[string]any{%s}" % ", ".join(pairs)
        if kind == "bin":
            return self.binary(node, parent)
        if kind == "un":
            if node["op"] == "not":
                return "!truthy(%s)" % self.expr(node["e"])
            return "neg(%s)" % self.expr(node["e"])
        if kind == "index":
            return "index(%s, %s)" % (self.expr(node["obj"]), self.expr(node["idx"]))
        if kind == "attr":
            return "%s.%s" % (self.expr(node["obj"], 9), node["name"])
        if kind == "method":
            return self.method(node)
        if kind == "call":
            callee = node["callee"]
            if callee["k"] == "attr":
                text = module_call(node, self.name, [self.expr(a) for a in node["args"]], self.aliases)
                if text is not None:
                    return text
            if callee["k"] == "var" and callee["name"] in BUILTINS:
                template = BUILTINS[callee["name"]]
                return apply_builtin(template,
                                     [self.expr(a) for a in node["args"]],
                                     callee["name"])
            if callee == {"k": "var", "name": "range"}:
                args = [self.expr(a) for a in node["args"]]
                if len(args) == 1:
                    return "rng(0, %s)" % args[0]
                return "rng(%s, %s)" % (args[0], args[1])
            return "%s(%s)" % (self.expr(callee, 9),
                               ", ".join(self.expr(a) for a in node["args"]))
        if kind == "fstring":
            return self.fstring(node)
        raise ValueError("the Go backend does not know %r" % kind)

    def quote(self, text):
        from ..emit import quote

        return quote(text)

    def binary(self, node, parent):
        op = node["op"]
        left, right = node["l"], node["r"]
        if op == "+":
            return "add(%s, %s)" % (self.expr(left), self.expr(right))
        if op == "-":
            return "sub(%s, %s)" % (self.expr(left), self.expr(right))
        if op == "*":
            return "mul(%s, %s)" % (self.expr(left), self.expr(right))
        if op == "/":
            return "div(%s, %s)" % (self.expr(left), self.expr(right))
        if op == "truediv":
            return "toFloat(%s) / toFloat(%s)" % (self.expr(left), self.expr(right))
        if op == "%":
            return "mod(%s, %s)" % (self.expr(left), self.expr(right))
        if op == "**":
            return "pow(%s, %s)" % (self.expr(left), self.expr(right))
        if op in ("==", "!="):
            text = "eq(%s, %s)" % (self.expr(left), self.expr(right))
            return text if op == "==" else "!" + text
        if op in ("<", "<=", ">", ">="):
            if op == "<":
                return "less(%s, %s)" % (self.expr(left), self.expr(right))
            if op == ">":
                return "less(%s, %s)" % (self.expr(right), self.expr(left))
            if op == "<=":
                return "!less(%s, %s)" % (self.expr(right), self.expr(left))
            return "!less(%s, %s)" % (self.expr(left), self.expr(right))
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
            return "length(%s)" % self.expr(node["obj"])
        if name == "push":
            return "push(%s, %s)" % (obj, args[0])
        if name == "upper":
            return "strings.ToUpper(toStr(%s))" % obj
        if name == "lower":
            return "strings.ToLower(toStr(%s))" % obj
        if name == "trim":
            return "strings.TrimSpace(toStr(%s))" % obj
        if name == "split":
            return "splitList(toStr(%s), toStr(%s))" % (obj, args[0] if args else '""')
        if name == "join":
            return "joinList(%s, %s)" % (obj, args[0] if args else '""')
        if name == "starts_with":
            return "strings.HasPrefix(toStr(%s), toStr(%s))" % (obj, args[0])
        if name == "ends_with":
            return "strings.HasSuffix(toStr(%s), toStr(%s))" % (obj, args[0])
        if name == "replace":
            return "strings.ReplaceAll(toStr(%s), toStr(%s), toStr(%s))" % (
                obj, args[0], args[1])
        if name == "keys":
            return "keysOf(%s)" % obj
        if name == "values":
            return "valuesOf(%s)" % obj
        if name == "contains":
            return "contains(%s, %s)" % (obj, args[0])
        if name == "slice":
            return "sliceOf(%s, %s, %s)" % (obj, args[0],
                                            args[1] if len(args) > 1 else "length(" + obj + ")")
        raise PortError("Go has no mapping for the method `%s`" % name,
                            construct="method call")

    def fstring(self, node):
        pieces = []
        for part in node["parts"]:
            if part.get("lit"):
                pieces.append(self.quote(part["lit"]))
            else:
                pieces.append("toStr(%s)" % self.expr(part["expr"]))
        return " + ".join(pieces) if pieces else '""'


BACKEND = GoBackend()
