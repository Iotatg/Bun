"""The IR written as Lua 5.3.

Lua indexes a sequence from 1 and concatenates with `..`, so a list is a
table with a metatable that adds one on the way in and on the way out, and
`+` goes through `__add` so that two strings concatenate the way they do in
Pano.  Nothing else about Lua is far from Pano: `%` already floors and
`and`/`or` already return an operand.
"""

from __future__ import annotations

from ..ir import PortError
from ..emit import Backend, apply_builtin, import_aliases, module_call, write_import, Writer, number, quote_lua as quote

PREC = {"or": 1, "and": 2, "==": 3, "!=": 3, "<": 4, "<=": 4, ">": 4, ">=": 4,
        "+": 5, "-": 5, "*": 6, "/": 6, "truediv": 6, "%": 6, "**": 8}

PRELUDE = '''local List = {}
List.__index = function(t, k)
  if type(k) == "number" then return rawget(t, k + 1) end
  return nil
end
List.__newindex = function(t, k, v)
  if type(k) == "number" then rawset(t, k + 1, v) else rawset(t, k, v) end
end
local function __list(items)
  local t = {}
  for i = 1, #items do t[i] = items[i] end
  return setmetatable(t, List)
end
local function __to_str(v)
  if v == nil then return "null" end
  if v == true then return "true" end
  if v == false then return "false" end
  if type(v) == "table" then
    local parts = {}
    if getmetatable(v) == List then
      for i = 1, #v do parts[#parts + 1] = __to_str(rawget(v, i)) end
      return "[" .. table.concat(parts, ", ") .. "]"
    end
    local keys = {}
    for k in pairs(v) do keys[#keys + 1] = k end
    table.sort(keys, function(a, b) return tostring(a) < tostring(b) end)
    for _, k in ipairs(keys) do parts[#parts + 1] = __to_str(k) .. ": " .. __to_str(v[k]) end
    return "{" .. table.concat(parts, ", ") .. "}"
  end
  if type(v) == "number" and math.type(v) == "float" then
    local text = tostring(v)
    if not text:find("%.") and not text:find("e") then text = text .. ".0" end
    return text
  end
  return tostring(v)
end
local function __say(...)
  local values = table.pack(...)
  local parts = {}
  for i = 1, values.n do parts[i] = __to_str(values[i]) end
  print(table.concat(parts, " "))
end
local function __truthy(v)
  if type(v) == "table" then
    if getmetatable(v) == List then return #v > 0 end
    return next(v) ~= nil
  end
  return v ~= nil and v ~= false
end
local function __div(a, b)
  if math.type(a) == "integer" and math.type(b) == "integer" then
    return math.floor(a / b)
  end
  return a / b
end
local function __add(a, b)
  if type(a) == "table" or type(b) == "table" or type(a) == "string" or type(b) == "string" then
    return __to_str(a) .. __to_str(b)
  end
  return a + b
end
local function __eq(a, b)
  if type(a) ~= "table" or type(b) ~= "table" then return a == b end
  if getmetatable(a) == List and getmetatable(b) == List then
    if #a ~= #b then return false end
    for i = 1, #a do if not __eq(rawget(a, i), rawget(b, i)) then return false end end
    return true
  end
  for k, v in pairs(a) do if not __eq(v, b[k]) then return false end end
  for k in pairs(b) do if a[k] == nil then return false end end
  return true
end
local function __at(t, k)
  if getmetatable(t) == List and type(k) == "number" then return rawget(t, k + 1) end
  return t[k]
end
local function __set_at(t, k, v)
  if getmetatable(t) == List and type(k) == "number" then rawset(t, k + 1, v) else t[k] = v end
end
local function __pow(a, b)
  if math.type(a) == "integer" and math.type(b) == "integer" and b >= 0 then
    local result = 1
    for _ = 1, b do result = result * a end
    return result
  end
  return a ^ b
end
local function __int(x)
  if x < 0 then return math.ceil(x) end
  return math.floor(x)
end
local function __float(x) return x + 0.0 end
local function __sum(items)
  local total = 0
  for i = 1, #items do total = total + rawget(items, i) end
  return total
end
local function __range(a, b)
  local out = {}
  for i = a, b - 1 do out[#out + 1] = i end
  return __list(out)
end
local function __len(v)
  if type(v) == "table" then
    if getmetatable(v) == List then return #v end
    local n = 0
    for _ in pairs(v) do n = n + 1 end
    return n
  end
  return #v
end
local function __iter(v)
  if getmetatable(v) == List then return ipairs(v) end
  return pairs(v)
end
local function __slice(v, a, b)
  local out = {}
  for i = a, b - 1 do out[#out + 1] = v[i] end
  return __list(out)
end
local function __split(s, sep)
  local out = {}
  if sep == "" then
    for i = 1, #s do out[#out + 1] = s:sub(i, i) end
  else
    local start = 1
    while true do
      local first, last = s:find(sep, start, true)
      if not first then out[#out + 1] = s:sub(start); break end
      out[#out + 1] = s:sub(start, first - 1)
      start = last + 1
    end
  end
  return __list(out)
end
local function __keys(t)
  local out = {}
  for k in pairs(t) do out[#out + 1] = k end
  return __list(out)
end
local function __values(t)
  local out = {}
  for _, v in pairs(t) do out[#out + 1] = v end
  return __list(out)
end
local function __contains(t, v)
  if type(t) == "table" then
    for _, x in pairs(t) do if __eq(x, v) then return true end end
    return false
  end
  return string.find(t, v, 1, true) ~= nil
end
'''


GUARD_PRELUDE = '''local function _guard_fail(mod, message)
  error(tostring(mod) .. ": " .. tostring(message))
end
local function _guard_need_string(mod, name, value)
  if type(value) ~= "string" then _guard_fail(mod, tostring(name) .. " must be a string, got " .. type(value)) end
  return value
end
local function _guard_need_int(mod, name, value)
  if math.type(value) ~= "integer" then _guard_fail(mod, tostring(name) .. " must be an int, got " .. type(value)) end
  return value
end
local function _guard_need_number(mod, name, value)
  if type(value) ~= "number" then _guard_fail(mod, tostring(name) .. " must be a number, got " .. type(value)) end
  return value
end
local function _guard_need_list(mod, name, value)
  if type(value) ~= "table" or getmetatable(value) ~= List then _guard_fail(mod, tostring(name) .. " must be a list, got " .. type(value)) end
  return value
end
local function _guard_need_dict(mod, name, value)
  if type(value) ~= "table" or getmetatable(value) == List then _guard_fail(mod, tostring(name) .. " must be a dictionary, got " .. type(value)) end
  return value
end
local function _guard_need_fn(mod, name, value)
  if type(value) ~= "function" then _guard_fail(mod, tostring(name) .. " must be a function, got " .. type(value)) end
  return value
end
local function _guard_need_index(mod, name, at, size)
  if at < 0 or at >= size then _guard_fail(mod, tostring(name) .. " " .. tostring(at) .. " is outside 0.." .. tostring(size - 1)) end
  return at
end
local function _guard_need_same_length(mod, left, right)
  if #left ~= #right then _guard_fail(mod, "expected lists of the same length, got " .. tostring(#left) .. " and " .. tostring(#right)) end
  return left
end
'''


BUILTINS = {
    "len": "__len({0})",
    "str": "__to_str({0})",
    "int": "__int({0})",
    "float": "__float({0})",
    "abs": "math.abs({0})",
    "min": "math.min({0}, {1})",
    "max": "math.max({0}, {1})",
    "sum": "__sum({0})",
    "sqrt": "math.sqrt({0})",
}


class LuaBackend(Backend):
    name = "lua"
    extension = ".lua"
    label = "Lua 5.3"
    notes = "Lua 5.3; a list is a 1-based table behind a metatable"

    def emit(self, program, options=None):
        options = options or {}
        self.aliases = import_aliases(program)
        writer = Writer("  ")
        if options.get("header", True):
            writer.line("-- Ported to Lua by `pano port`.")
            writer.line()
        guard = self.uses_guard(program)
        if self.features(program) or guard:
            writer.line(PRELUDE.rstrip())
            writer.line()
        if guard:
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
            writer.line("local %s = %s" % (node["name"], self.expr(node["value"])))
        elif kind == "assign":
            target = node["target"]
            if target["k"] == "index":
                writer.line("__set_at(%s, %s, %s)" % (
                    self.expr(target["obj"]), self.expr(target["idx"]),
                    self.expr(node["value"])))
            else:
                writer.line("%s = %s" % (self.expr(target), self.expr(node["value"])))
        elif kind == "aug":
            target = node["target"]
            writer.line("%s = %s" % (self.expr(target),
                                     self.binary({"k": "bin", "op": node["op"],
                                                  "l": target, "r": node["value"]}, 0)))
        elif kind == "if":
            self.if_chain(writer, node)
        elif kind == "while":
            writer.line("while __truthy(%s) do" % self.expr(node["cond"]))
            writer.push()
            for statement in node["body"]:
                self.stmt(writer, statement)
            writer.pop()
            writer.line("end")
            writer.line()
        elif kind == "for":
            writer.line("for _, %s in __iter(%s) do" % (node["var"], self.expr(node["iter"])))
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
            writer.line("-- continue: Lua 5.3 has no `continue`; restructure this loop")
        elif kind == "expr":
            writer.line(self.expr(node["expr"]))
        elif kind == "print":
            writer.line("__say(%s)" % ", ".join(self.expr(a) for a in node["args"]))
        elif kind == "import":
            write_import(writer, node, self.name, "--")
        else:
            raise ValueError("the Lua backend does not know %r" % kind)

    def if_chain(self, writer, node):
        writer.line("if __truthy(%s) then" % self.expr(node["cond"]))
        writer.push()
        for statement in node["then"]:
            self.stmt(writer, statement)
        writer.pop()
        branch = node.get("else")
        while branch:
            if len(branch) == 1 and branch[0]["k"] == "if":
                inner = branch[0]
                writer.line("elseif __truthy(%s) then" % self.expr(inner["cond"]))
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
                # Lua has no default parameter: the caller passes it, or the
                # body reads nil.  A port says so in the header comment.
                params.append(item["name"])
            else:
                params.append(item["name"])
        writer.line("local function %s(%s)" % (node["name"], ", ".join(params)))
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
            return "__list({%s})" % ", ".join(self.expr(item) for item in node["items"])
        if kind == "dict":
            return "{%s}" % ", ".join("[%s] = %s" % (self.expr(k), self.expr(v))
                                      for k, v in node["entries"])
        if kind == "bin":
            return self.binary(node, parent)
        if kind == "un":
            if node["op"] in ("not", "!"):
                return "not __truthy(%s)" % self.expr(node["e"])
            return "-" + self.expr(node["e"], 9)
        if kind == "index":
            return "__at(%s, %s)" % (self.expr(node["obj"]), self.expr(node["idx"]))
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
                    return "__range(0, %s)" % args[0]
                return "__range(%s, %s)" % (args[0], args[1])
            return "%s(%s)" % (self.expr(callee, 9),
                               ", ".join(self.expr(a) for a in node["args"]))
        if kind == "fstring":
            return self.fstring(node)
        raise ValueError("the Lua backend does not know %r" % kind)

    def binary(self, node, parent):
        op = node["op"]
        left, right = node["l"], node["r"]
        if op == "+":
            return "__add(%s, %s)" % (self.expr(left), self.expr(right))
        if op == "/":
            return "__div(%s, %s)" % (self.expr(left), self.expr(right))
        if op in ("==", "!="):
            text = "__eq(%s, %s)" % (self.expr(left), self.expr(right))
            return text if op == "==" else "not " + text
        if op == "**":
            return "__pow(%s, %s)" % (self.expr(left), self.expr(right))
        spelled = {"!=": "~="}.get(op, op)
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
            return "(function(t, v) t[#t + 1] = v; return t end)(%s, %s)" % (obj, args[0])
        if name == "pop":
            return "table.remove(%s)" % obj
        if name == "join":
            return "table.concat(%s, %s)" % (obj, args[0] if args else '""')
        if name == "slice":
            return "(__slice(%s, %s, %s))" % (obj, args[0],
                                              args[1] if len(args) > 1 else "__len(" + obj + ")")
        if name == "upper":
            return "string.upper(%s)" % obj
        if name == "lower":
            return "string.lower(%s)" % obj
        if name == "trim":
            return ("(function(s) return (s:gsub('^%%s*(.-)%%s*$', '%%1')) end)(%s)"
                    % obj)
        if name == "starts_with":
            return "(function(s, p) return s:sub(1, #p) == p end)(%s, %s)" % (obj, args[0])
        if name == "ends_with":
            return "(function(s, p) return s:sub(-#p) == p end)(%s, %s)" % (obj, args[0])
        if name == "split":
            return "(__split(%s, %s))" % (obj, args[0] if args else '""')
        if name == "keys":
            return "(__keys(%s))" % obj
        if name == "values":
            return "(__values(%s))" % obj
        if name == "contains":
            return "(__contains(%s, %s))" % (obj, args[0])
        raise PortError("Lua has no mapping for the method `%s`" % name,
                            construct="method call")

    def fstring(self, node):
        pieces = []
        for part in node["parts"]:
            if part.get("lit"):
                pieces.append(quote(part["lit"]))
            else:
                pieces.append("__to_str(%s)" % self.expr(part["expr"]))
        return " .. ".join(pieces) if pieces else '""'


BACKEND = LuaBackend()
