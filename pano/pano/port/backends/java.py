"""The IR written as Java.

One public class, one boxed type (`Object`), and the same prelude of Pano
semantics as the Go backend.  `long` holds an integer, `Double` a float,
`ArrayList` a list and `LinkedHashMap` a dictionary, so `toStr` can tell
them apart and print what Pano prints.
"""

from __future__ import annotations

from ..ir import PortError
from ..emit import Backend, apply_builtin, import_aliases, module_call, write_import, Writer, number, quote

PREC = {"or": 1, "and": 2, "==": 3, "!=": 3, "<": 4, "<=": 4, ">": 4, ">=": 4,
        "+": 5, "-": 5, "*": 6, "/": 6, "truediv": 6, "%": 6, "**": 8}

PRELUDE = '''import java.util.*;

public class Main {
    static String toStr(Object v) {
        if (v == null) return "null";
        if (v instanceof Boolean) return ((Boolean) v) ? "true" : "false";
        if (v instanceof Long) return v.toString();
        if (v instanceof Double) {
            double d = (Double) v;
            if (!Double.isInfinite(d) && d == Math.floor(d)) {
                return String.format("%.1f", d);
            }
            return v.toString();
        }
        if (v instanceof List) {
            StringBuilder out = new StringBuilder("[");
            List<?> items = (List<?>) v;
            for (int i = 0; i < items.size(); i++) {
                if (i > 0) out.append(", ");
                out.append(toStr(items.get(i)));
            }
            return out.append("]").toString();
        }
        if (v instanceof Map) {
            StringBuilder out = new StringBuilder("{");
            boolean first = true;
            for (Map.Entry<?, ?> entry : ((Map<?, ?>) v).entrySet()) {
                if (!first) out.append(", ");
                first = false;
                out.append(toStr(entry.getKey())).append(": ").append(toStr(entry.getValue()));
            }
            return out.append("}").toString();
        }
        return v.toString();
    }

    static void say(Object... args) {
        StringBuilder out = new StringBuilder();
        for (int i = 0; i < args.length; i++) {
            if (i > 0) out.append(" ");
            out.append(toStr(args[i]));
        }
        System.out.println(out);
    }

    static boolean truthy(Object v) {
        if (v == null) return false;
        if (v instanceof Boolean) return (Boolean) v;
        if (v instanceof Long) return (Long) v != 0L;
        if (v instanceof Double) return (Double) v != 0.0;
        if (v instanceof String) return !((String) v).isEmpty();
        if (v instanceof List) return !((List<?>) v).isEmpty();
        if (v instanceof Map) return !((Map<?, ?>) v).isEmpty();
        return true;
    }

    static double num(Object v) {
        if (v instanceof Long) return (Long) v;
        if (v instanceof Double) return (Double) v;
        return 0.0;
    }

    static Object div(Object a, Object b) {
        if (a instanceof Long && b instanceof Long) {
            long x = (Long) a, y = (Long) b;
            long q = x / y;
            if (x % y != 0 && (x < 0) != (y < 0)) q -= 1;
            return q;
        }
        return num(a) / num(b);
    }

    static Object mod(Object a, Object b) {
        if (a instanceof Long && b instanceof Long) {
            long x = (Long) a, y = (Long) b;
            long r = x % y;
            if (r != 0 && (r < 0) != (y < 0)) r += y;
            return r;
        }
        return num(a) % num(b);
    }

    static Object add(Object a, Object b) {
        if (a instanceof String || b instanceof String) return toStr(a) + toStr(b);
        if (a instanceof Long && b instanceof Long) return (Long) a + (Long) b;
        return num(a) + num(b);
    }

    static Object pow(Object a, Object b) {
        if (a instanceof Long && b instanceof Long && (Long) b >= 0) {
            long base = (Long) a, result = 1L;
            for (long i = 0; i < (Long) b; i++) result *= base;
            return result;
        }
        return Math.pow(num(a), num(b));
    }

    static boolean eq(Object a, Object b) {
        if (a instanceof List && b instanceof List) {
            List<?> x = (List<?>) a, y = (List<?>) b;
            if (x.size() != y.size()) return false;
            for (int i = 0; i < x.size(); i++) if (!eq(x.get(i), y.get(i))) return false;
            return true;
        }
        if (a instanceof Map && b instanceof Map) {
            Map<?, ?> x = (Map<?, ?>) a, y = (Map<?, ?>) b;
            if (x.size() != y.size()) return false;
            for (Map.Entry<?, ?> entry : x.entrySet()) {
                if (!eq(entry.getValue(), y.get(entry.getKey()))) return false;
            }
            return true;
        }
        if (a instanceof Long && b instanceof Long) return ((Long) a).equals(b);
        if (a instanceof Double && b instanceof Double) return ((Double) a).equals(b);
        if (a == null || b == null) return a == b;
        return a.equals(b);
    }

    static boolean less(Object a, Object b) {
        if (a instanceof String && b instanceof String) {
            return ((String) a).compareTo((String) b) < 0;
        }
        return num(a) < num(b);
    }

    static long length(Object v) {
        if (v instanceof String) return ((String) v).length();
        if (v instanceof List) return ((List<?>) v).size();
        if (v instanceof Map) return ((Map<?, ?>) v).size();
        return 0;
    }

    static List<Object> listOf(Object v) {
        List<Object> out = new ArrayList<>();
        if (v instanceof List) {
            out.addAll((List<?>) v);
        } else if (v instanceof Map) {
            for (Object key : keysOf(v)) out.add(key);
        } else if (v instanceof String) {
            for (char c : ((String) v).toCharArray()) out.add(String.valueOf(c));
        }
        return out;
    }

    static List<Object> keysOf(Object v) {
        List<Object> out = new ArrayList<>();
        if (v instanceof Map) out.addAll(((Map<?, ?>) v).keySet());
        return out;
    }

    static List<Object> valuesOf(Object v) {
        List<Object> out = new ArrayList<>();
        if (v instanceof Map) out.addAll(((Map<?, ?>) v).values());
        return out;
    }

    static Object sub(Object a, Object b) {
        if (a instanceof Long && b instanceof Long) return (Long) a - (Long) b;
        return num(a) - num(b);
    }

    static Object mul(Object a, Object b) {
        if (a instanceof Long && b instanceof Long) return (Long) a * (Long) b;
        return num(a) * num(b);
    }

    static Object neg(Object a) {
        if (a instanceof Long) return -(Long) a;
        return -num(a);
    }

    static long toInt(Object v) {
        if (v instanceof Long) return (Long) v;
        if (v instanceof Double) return (long) (double) (Double) v;
        return 0;
    }

    static Object minOf(Object a, Object b) {
        if (a instanceof Long && b instanceof Long) return Math.min((Long) a, (Long) b);
        return Math.min(num(a), num(b));
    }

    static Object maxOf(Object a, Object b) {
        if (a instanceof Long && b instanceof Long) return Math.max((Long) a, (Long) b);
        return Math.max(num(a), num(b));
    }

    static Object sumOf(Object v) {
        Object total = 0L;
        for (Object item : listOf(v)) total = add(total, item);
        return total;
    }

    static List<Object> newList(Object... items) {
        return new ArrayList<>(Arrays.asList(items));
    }

    static Map<String, Object> newMap(Object... pairs) {
        Map<String, Object> map = new LinkedHashMap<>();
        for (int i = 0; i < pairs.length; i += 2) {
            map.put((String) pairs[i], pairs[i + 1]);
        }
        return map;
    }

    static String joinList(Object v, Object sep) {
        StringBuilder out = new StringBuilder();
        List<Object> items = listOf(v);
        for (int i = 0; i < items.size(); i++) {
            if (i > 0) out.append(toStr(sep));
            out.append(toStr(items.get(i)));
        }
        return out.toString();
    }

    static List<Object> splitList(String text, String sep) {
        List<Object> out = new ArrayList<>();
        if (sep.isEmpty()) {
            for (char c : text.toCharArray()) out.add(String.valueOf(c));
            return out;
        }
        int start = 0;
        while (true) {
            int at = text.indexOf(sep, start);
            if (at < 0) { out.add(text.substring(start)); break; }
            out.add(text.substring(start, at));
            start = at + sep.length();
        }
        return out;
    }

    static List<Object> range(long start, long stop) {
        List<Object> out = new ArrayList<>();
        for (long i = start; i < stop; i++) out.add(i);
        return out;
    }

    static Object index(Object v, Object k) {
        if (v instanceof List) return ((List<?>) v).get((int) (long) (Long) k);
        if (v instanceof Map) return ((Map<?, ?>) v).get(toStr(k));
        if (v instanceof String) return String.valueOf(((String) v).charAt((int) (long) (Long) k));
        return null;
    }

    static void setIndex(Object v, Object k, Object value) {
        if (v instanceof List) {
            @SuppressWarnings("unchecked")
            List<Object> items = (List<Object>) v;
            items.set((int) (long) (Long) k, value);
        } else if (v instanceof Map) {
            @SuppressWarnings("unchecked")
            Map<Object, Object> map = (Map<Object, Object>) v;
            map.put(toStr(k), value);
        }
    }

    static Object push(Object v, Object item) {
        @SuppressWarnings("unchecked")
        List<Object> items = (List<Object>) v;
        items.add(item);
        return v;
    }

    static boolean contains(Object v, Object item) {
        if (v instanceof String) return ((String) v).contains(toStr(item));
        for (Object x : listOf(v)) if (eq(x, item)) return true;
        return false;
    }

    static Object sliceOf(Object v, Object a, Object b) {
        List<Object> items = listOf(v);
        int start = (int) (long) (Long) a;
        int stop = b == null ? items.size() : (int) (long) (Long) b;
        start = Math.max(0, start);
        stop = Math.min(items.size(), stop);
        if (start > stop) return new ArrayList<>();
        return new ArrayList<>(items.subList(start, stop));
    }
'''


BUILTINS = {
    "len": "length({0})",
    "str": "toStr({0})",
    "int": "toInt({0})",
    "float": "num({0})",
    "abs": "Math.abs(num({0}))",
    "min": "minOf({0}, {1})",
    "max": "maxOf({0}, {1})",
    "sum": "sumOf({0})",
    "sqrt": "Math.sqrt(num({0}))",
}


class JavaBackend(Backend):
    name = "java"
    extension = ".java"
    label = "Java 17"
    notes = ("one `Main` class (run it with `java File.java`), `Object` "
             "everywhere, a prelude of Pano's semantics")

    def emit(self, program, options=None):
        options = options or {}
        self.aliases = import_aliases(program)
        writer = Writer("    ")
        writer.line(PRELUDE.rstrip())
        writer.line()
        writer.line("    public static void main(String[] args) {")
        writer.push()
        for statement in program:
            if statement["k"] != "fn":
                self.stmt(writer, statement)
        writer.pop()
        writer.line("    }")
        for statement in program:
            if statement["k"] == "fn":
                writer.line()
                self.fn(writer, statement)
        writer.line("}")
        return writer.text()

    # ---- statements ---------------------------------------------------

    def stmt(self, writer, node):
        kind = node["k"]
        if kind == "let":
            writer.line("Object %s = %s;" % (node["name"], self.expr(node["value"])))
        elif kind == "assign":
            if node["target"]["k"] == "index":
                writer.line("setIndex(%s, %s, %s);" % (
                    self.expr(node["target"]["obj"]),
                    self.expr(node["target"]["idx"]),
                    self.expr(node["value"])))
            else:
                writer.line("%s = %s;" % (self.expr(node["target"]),
                                          self.expr(node["value"])))
        elif kind == "aug":
            writer.line("%s = %s;" % (self.expr(node["target"]),
                                      self.binary({"k": "bin", "op": node["op"],
                                                   "l": node["target"],
                                                   "r": node["value"]}, 0)))
        elif kind == "if":
            self.if_chain(writer, node)
        elif kind == "while":
            writer.block("while (truthy(%s)) {" % self.expr(node["cond"]),
                         lambda: [self.stmt(writer, s) for s in node["body"]])
        elif kind == "for":
            writer.block("for (Object %s : listOf(%s)) {" % (node["var"],
                                                             self.expr(node["iter"])),
                         lambda: [self.stmt(writer, s) for s in node["body"]])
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
            writer.line("say(%s);" % ", ".join(self.expr(a) for a in node["args"]))
        elif kind == "import":
            write_import(writer, node, self.name, "//")
        else:
            raise ValueError("the Java backend does not know %r" % kind)

    def if_chain(self, writer, node):
        writer.block("if (truthy(%s)) {" % self.expr(node["cond"]),
                     lambda: [self.stmt(writer, s) for s in node["then"]])
        branch = node.get("else")
        while branch:
            if len(branch) == 1 and branch[0]["k"] == "if":
                inner = branch[0]
                writer.line("else if (truthy(%s)) {" % self.expr(inner["cond"]))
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
        params = ", ".join("Object %s" % item["name"] for item in node["params"])
        writer.line("    static Object %s(%s) {" % (node["name"], params))
        writer.push()
        if not node["body"]:
            writer.line("return null;")
        for statement in node["body"]:
            self.stmt(writer, statement)
        writer.pop()
        writer.line("    }")

    # ---- expressions --------------------------------------------------

    def expr(self, node, parent=0):
        kind = node["k"]
        if kind == "int":
            return "%dL" % node["v"]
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
            return "newList(%s)" % ", ".join(self.expr(item) for item in node["items"])
        if kind == "dict":
            pairs = []
            for key, value in node["entries"]:
                pairs.append("%s, %s" % (quote(key["v"]), self.expr(value)))
            return "newMap(%s)" % ", ".join(pairs)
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
                args = [self.expr(a) for a in node["args"]]
                if len(args) == 1:
                    return "range(0, %s)" % args[0]
                return "range(%s, %s)" % (args[0], args[1])
            return "%s(%s)" % (self.expr(callee, 9),
                               ", ".join(self.expr(a) for a in node["args"]))
        if kind == "fstring":
            return self.fstring(node)
        raise ValueError("the Java backend does not know %r" % kind)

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
            return "(num(%s) / num(%s))" % (self.expr(left), self.expr(right))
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
        obj = self.expr(node["obj"])
        args = [self.expr(a) for a in node["args"]]
        name = node["name"]
        if name == "len":
            return "length(%s)" % obj
        if name == "push":
            return "push(%s, %s)" % (obj, args[0])
        if name == "join":
            return "joinList(%s, %s)" % (obj, args[0] if args else '""')
        if name == "split":
            return "splitList(toStr(%s), %s)" % (obj, args[0] if args else '""')
        if name == "upper":
            return "toStr(%s).toUpperCase()" % obj
        if name == "lower":
            return "toStr(%s).toLowerCase()" % obj
        if name == "trim":
            return "toStr(%s).trim()" % obj
        if name == "starts_with":
            return "toStr(%s).startsWith(toStr(%s))" % (obj, args[0])
        if name == "ends_with":
            return "toStr(%s).endsWith(toStr(%s))" % (obj, args[0])
        if name == "replace":
            return "toStr(%s).replace(toStr(%s), toStr(%s))" % (obj, args[0], args[1])
        if name == "keys":
            return "keysOf(%s)" % obj
        if name == "values":
            return "valuesOf(%s)" % obj
        if name == "contains":
            return "contains(%s, %s)" % (obj, args[0])
        if name == "slice":
            return "sliceOf(%s, %s, %s)" % (obj, args[0],
                                            args[1] if len(args) > 1 else "null")
        raise PortError("Java has no mapping for the method `%s`" % name,
                            construct="method call")

    def fstring(self, node):
        pieces = []
        for part in node["parts"]:
            if part.get("lit"):
                pieces.append(quote(part["lit"]))
            else:
                pieces.append("toStr(%s)" % self.expr(part["expr"]))
        return " + ".join(pieces) if pieces else '""'


BACKEND = JavaBackend()
