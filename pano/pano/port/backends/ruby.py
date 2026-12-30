"""The IR written as Ruby.

Ruby is the easiest target: `/` already floors between two Integers, `%`
already takes the sign of the divisor, and `==` on an Array or a Hash is
already structural.  Only truthiness (`0` and `""` are true in Ruby) and
the display form of a value need a helper.
"""

from __future__ import annotations

from ..ir import PortError
from ..emit import Backend, apply_builtin, import_aliases, module_call, write_import, Writer, number, quote

PREC = {"or": 1, "and": 2, "==": 3, "!=": 3, "<": 4, "<=": 4, ">": 4, ">=": 4,
        "+": 5, "-": 5, "*": 6, "/": 6, "truediv": 6, "%": 6, "**": 7}

PRELUDE = '''def __to_str(value)
  return "null" if value.nil?
  return "true" if value == true
  return "false" if value == false
  return "[" + value.map { |item| __to_str(item) }.join(", ") + "]" if value.is_a?(Array)
  if value.is_a?(Hash)
    return "{" + value.map { |k, v| __to_str(k) + ": " + __to_str(v) }.join(", ") + "}"
  end
  value.to_s
end

def __say(*values)
  puts values.map { |value| __to_str(value) }.join(" ")
end

def __truthy(value)
  return !value.empty? if value.is_a?(Array) || value.is_a?(Hash) || value.is_a?(String)
  value ? true : false
end
'''


GUARD_PRELUDE = '''def _guard_fail(mod, message)
  raise ArgumentError, "#{mod}: #{message}"
end
def _guard_need_string(mod, name, value)
  _guard_fail(mod, "#{name} must be a string, got #{value.class}") unless value.is_a?(String)
  value
end
def _guard_need_int(mod, name, value)
  _guard_fail(mod, "#{name} must be an int, got #{value.class}") unless value.is_a?(Integer)
  value
end
def _guard_need_number(mod, name, value)
  _guard_fail(mod, "#{name} must be a number, got #{value.class}") unless value.is_a?(Numeric)
  value
end
def _guard_need_list(mod, name, value)
  _guard_fail(mod, "#{name} must be a list, got #{value.class}") unless value.is_a?(Array)
  value
end
def _guard_need_dict(mod, name, value)
  _guard_fail(mod, "#{name} must be a dictionary, got #{value.class}") unless value.is_a?(Hash)
  value
end
def _guard_need_fn(mod, name, value)
  _guard_fail(mod, "#{name} must be a function, got #{value.class}") unless value.respond_to?(:call)
  value
end
def _guard_need_index(mod, name, at, size)
  _guard_fail(mod, "#{name} #{at} is outside 0..#{size - 1}") if at < 0 || at >= size
  at
end
def _guard_need_same_length(mod, left, right)
  _guard_fail(mod, "expected lists of the same length, got #{left.length} and #{right.length}") if left.length != right.length
  left
end
'''


BUILTINS = {
    "len": "{0}.length",
    "str": "__to_str({0})",
    "int": "{0}.to_i",
    "float": "{0}.to_f",
    "abs": "{0}.abs",
    "min": "[{0}, {1}].min",
    "max": "[{0}, {1}].max",
    "sum": "{0}.sum",
    "sqrt": "Math.sqrt({0})",
}


class RubyBackend(Backend):
    name = "ruby"
    extension = ".rb"
    label = "Ruby"
    notes = "Ruby 3; only truthiness and display need a helper"

    def emit(self, program, options=None):
        options = options or {}
        self.aliases = import_aliases(program)
        writer = Writer("  ")
        if options.get("header", True):
            writer.line("# Ported to Ruby by `pano port`.")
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
            writer.line("%s = %s" % (node["name"], self.expr(node["value"])))
        elif kind == "assign":
            writer.line("%s = %s" % (self.expr(node["target"]), self.expr(node["value"])))
        elif kind == "aug":
            writer.line("%s %s= %s" % (self.expr(node["target"]), node["op"],
                                       self.expr(node["value"])))
        elif kind == "if":
            self.if_chain(writer, node)
        elif kind == "while":
            writer.line("while %s" % self.cond(node["cond"]))
            writer.push()
            for statement in node["body"]:
                self.stmt(writer, statement)
            writer.pop()
            writer.line("end")
            writer.line()
        elif kind == "for":
            writer.line("%s.each do |%s|" % (self.iter(node["iter"]), node["var"]))
            writer.push()
            for statement in node["body"]:
                self.stmt(writer, statement)
            writer.pop()
            writer.line("end")
            writer.line()
        elif kind == "fn":
            self.fn(writer, node)
        elif kind == "return":
            writer.line("return" if node.get("value") is None
                        else "return %s" % self.expr(node["value"]))
        elif kind == "break":
            writer.line("break")
        elif kind == "continue":
            writer.line("next")
        elif kind == "expr":
            writer.line(self.expr(node["expr"]))
        elif kind == "print":
            writer.line("__say(%s)" % ", ".join(self.expr(a) for a in node["args"]))
        elif kind == "import":
            write_import(writer, node, self.name, "#")
        else:
            raise ValueError("the Ruby backend does not know %r" % kind)

    def cond(self, node):
        if node["k"] in ("bin", "un") and node.get("op") not in ("and", "or"):
            return self.expr(node)
        if node["k"] == "bool":
            return self.expr(node)
        return "__truthy(%s)" % self.expr(node)

    def iter(self, node):
        if node["k"] == "call" and node["callee"] == {"k": "var", "name": "range"}:
            args = [self.expr(a) for a in node["args"]]
            if len(args) == 1:
                return "(0...%s).to_a" % args[0]
            return "(%s...%s).to_a" % (args[0], args[1])
        return self.expr(node)

    def if_chain(self, writer, node):
        writer.line("if %s" % self.cond(node["cond"]))
        writer.push()
        for statement in node["then"]:
            self.stmt(writer, statement)
        writer.pop()
        branch = node.get("else")
        while branch:
            if len(branch) == 1 and branch[0]["k"] == "if":
                inner = branch[0]
                writer.line("elsif %s" % self.cond(inner["cond"]))
                writer.push()
                for statement in inner["then"]:
                    self.stmt(writer, statement)
                writer.pop()
                branch = inner.get("else")
                continue
            writer.line("else")
            writer.push()
            for statement in branch:
                self.stmt(writer, statement)
            writer.pop()
            branch = None
        writer.line("end")
        writer.line()

    def fn(self, writer, node):
        params = []
        for item in node["params"]:
            if item.get("default") is not None:
                params.append("%s = %s" % (item["name"], self.expr(item["default"])))
            else:
                params.append(item["name"])
        writer.line("def %s(%s)" % (node["name"], ", ".join(params)))
        writer.push()
        for statement in node["body"]:
            self.stmt(writer, statement)
        writer.pop()
        writer.line("end")
        writer.line()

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
            return "nil"
        if kind == "var":
            return node["name"]
        if kind == "list":
            return "[%s]" % ", ".join(self.expr(item) for item in node["items"])
        if kind == "dict":
            return "{%s}" % ", ".join("%s => %s" % (self.expr(k), self.expr(v))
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
        raise ValueError("the Ruby backend does not know %r" % kind)

    def binary(self, node, parent):
        op = node["op"]
        spelled = {"and": "&&", "or": "||"}.get(op, op)
        precedence = PREC[op]
        text = "%s %s %s" % (self.expr(node["l"], precedence), spelled,
                             self.expr(node["r"], precedence + 1))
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
            return "%s.pop" % obj
        if name == "join":
            return "%s.join(%s)" % (obj, args[0] if args else '""')
        if name == "slice":
            return "%s[%s]" % (obj, ", ".join(args))
        if name == "upper":
            return "%s.upcase" % obj
        if name == "lower":
            return "%s.downcase" % obj
        if name == "trim":
            return "%s.strip" % obj
        if name == "starts_with":
            return "%s.start_with?(%s)" % (obj, args[0])
        if name == "ends_with":
            return "%s.end_with?(%s)" % (obj, args[0])
        if name == "split":
            return "%s.split(%s)" % (obj, args[0] if args else '""')
        if name == "replace":
            return "%s.gsub(%s)" % (obj, ", ".join(args))
        if name == "keys":
            return "%s.keys" % obj
        if name == "values":
            return "%s.values" % obj
        if name == "contains":
            return "%s.include?(%s)" % (obj, args[0])
        raise PortError("Ruby has no mapping for the method `%s`" % name,
                            construct="method call")

    def fstring(self, node):
        pieces = []
        for part in node["parts"]:
            if part.get("lit"):
                pieces.append(quote(part["lit"]))
            else:
                pieces.append("__to_str(%s)" % self.expr(part["expr"]))
        return " + ".join(pieces) if pieces else '""'


BACKEND = RubyBackend()
