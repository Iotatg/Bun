"""The IR written as Rust (boxed dynamic `Val` enum keeping Bun semantics)."""

from __future__ import annotations

from ..ir import PortError
from ..emit import Backend, Writer, import_aliases, module_call, number, quote

RESERVED = {
    "as", "break", "const", "continue", "crate", "else", "enum", "extern",
    "false", "fn", "for", "if", "impl", "in", "let", "loop", "match", "mod",
    "move", "mut", "pub", "ref", "return", "self", "Self", "static", "struct",
    "super", "trait", "true", "type", "unsafe", "use", "where", "while",
    "async", "await", "dyn", "abstract", "become", "box", "do", "final",
    "macro", "override", "priv", "typeof", "unsized", "virtual", "yield",
}

PREC = {"or": 1, "and": 2, "==": 3, "!=": 3, "<": 4, "<=": 4, ">": 4, ">=": 4,
        "+": 5, "-": 5, "*": 6, "/": 6, "truediv": 6, "%": 6, "**": 8}


def _name(text):
    return text + "_" if text in RESERVED else text


PRELUDE = '''#[derive(Clone, Debug)]
enum Val {
    Null,
    Bool(bool),
    Int(i64),
    Float(f64),
    Str(String),
    List(Vec<Val>),
    Dict(Vec<(String, Val)>),
}

fn bun_truthy(v: &Val) -> bool {
    match v {
        Val::Null => false,
        Val::Bool(b) => *b,
        Val::Int(i) => *i != 0,
        Val::Float(f) => *f != 0.0,
        Val::Str(s) => !s.is_empty(),
        Val::List(xs) => !xs.is_empty(),
        Val::Dict(d) => !d.is_empty(),
    }
}

fn bun_to_str(v: &Val) -> String {
    match v {
        Val::Null => "null".to_string(),
        Val::Bool(b) => if *b { "true" } else { "false" }.to_string(),
        Val::Int(i) => i.to_string(),
        Val::Float(f) => {
            let s = format!("{}", f);
            if s.contains('.') || s.contains('e') { s } else { format!("{}.0", s) }
        }
        Val::Str(s) => s.clone(),
        Val::List(xs) => {
            let parts: Vec<String> = xs.iter().map(bun_to_str).collect();
            format!("[{}]", parts.join(", "))
        }
        Val::Dict(d) => {
            let parts: Vec<String> = d.iter().map(|(k, v)| format!("{}: {}", k, bun_to_str(v))).collect();
            format!("{{{}}}", parts.join(", "))
        }
    }
}

fn bun_say(args: &[Val]) {
    let parts: Vec<String> = args.iter().map(bun_to_str).collect();
    println!("{}", parts.join(" "));
}

fn bun_num(v: &Val) -> f64 {
    match v {
        Val::Int(i) => *i as f64,
        Val::Float(f) => *f,
        _ => panic!("expected number"),
    }
}

fn bun_eq(a: &Val, b: &Val) -> bool {
    match (a, b) {
        (Val::Null, Val::Null) => true,
        (Val::Bool(x), Val::Bool(y)) => x == y,
        (Val::Int(x), Val::Int(y)) => x == y,
        (Val::Float(x), Val::Float(y)) => x == y,
        (Val::Int(x), Val::Float(y)) => (*x as f64) == *y,
        (Val::Float(x), Val::Int(y)) => *x == (*y as f64),
        (Val::Str(x), Val::Str(y)) => x == y,
        (Val::List(x), Val::List(y)) => x.len() == y.len() && x.iter().zip(y.iter()).all(|(p, q)| bun_eq(p, q)),
        (Val::Dict(x), Val::Dict(y)) => x.len() == y.len() && x.iter().all(|(k, v)| y.iter().any(|(yk, yv)| yk == k && bun_eq(v, yv))),
        _ => false,
    }
}

fn bun_cmp(a: &Val, b: &Val) -> i32 {
    match (a, b) {
        (Val::Int(x), Val::Int(y)) => x.cmp(y) as i32,
        (Val::Str(x), Val::Str(y)) => x.cmp(y) as i32,
        _ => {
            let (x, y) = (bun_num(a), bun_num(b));
            if x < y { -1 } else if x > y { 1 } else { 0 }
        }
    }
}

fn bun_add(a: &Val, b: &Val) -> Val {
    match (a, b) {
        (Val::Int(x), Val::Int(y)) => Val::Int(x + y),
        (Val::Str(x), y) => Val::Str(format!("{}{}", x, bun_to_str(y))),
        (x, Val::Str(y)) => Val::Str(format!("{}{}", bun_to_str(x), y)),
        (Val::List(x), Val::List(y)) => {
            let mut out = x.clone();
            out.extend(y.iter().cloned());
            Val::List(out)
        }
        _ => Val::Float(bun_num(a) + bun_num(b)),
    }
}

fn bun_sub(a: &Val, b: &Val) -> Val {
    match (a, b) {
        (Val::Int(x), Val::Int(y)) => Val::Int(x - y),
        _ => Val::Float(bun_num(a) - bun_num(b)),
    }
}

fn bun_mul(a: &Val, b: &Val) -> Val {
    match (a, b) {
        (Val::Int(x), Val::Int(y)) => Val::Int(x * y),
        (Val::Str(s), Val::Int(n)) | (Val::Int(n), Val::Str(s)) => Val::Str(s.repeat((*n).max(0) as usize)),
        _ => Val::Float(bun_num(a) * bun_num(b)),
    }
}

fn bun_div(a: &Val, b: &Val) -> Val {
    match (a, b) {
        (Val::Int(x), Val::Int(y)) => Val::Int(x.div_euclid(*y) - if *y < 0 && x % y != 0 { 1 } else { 0 }),
        _ => Val::Float(bun_num(a) / bun_num(b)),
    }
}

fn bun_truediv(a: &Val, b: &Val) -> Val {
    Val::Float(bun_num(a) / bun_num(b))
}

fn bun_mod(a: &Val, b: &Val) -> Val {
    match (a, b) {
        (Val::Int(x), Val::Int(y)) => {
            let r = x % y;
            Val::Int(if r != 0 && (r < 0) != (*y < 0) { r + y } else { r })
        }
        _ => {
            let (x, y) = (bun_num(a), bun_num(b));
            let r = x % y;
            Val::Float(if r != 0.0 && (r < 0.0) != (y < 0.0) { r + y } else { r })
        }
    }
}

fn bun_pow(a: &Val, b: &Val) -> Val {
    match (a, b) {
        (Val::Int(x), Val::Int(y)) if *y >= 0 => Val::Int(x.pow(*y as u32)),
        _ => Val::Float(bun_num(a).powf(bun_num(b))),
    }
}

fn bun_len(v: &Val) -> Val {
    match v {
        Val::Str(s) => Val::Int(s.chars().count() as i64),
        Val::List(xs) => Val::Int(xs.len() as i64),
        Val::Dict(d) => Val::Int(d.len() as i64),
        _ => panic!("len() unsupported type"),
    }
}

fn bun_get(obj: &Val, idx: &Val) -> Val {
    match (obj, idx) {
        (Val::List(xs), Val::Int(i)) => {
            let k = if *i < 0 { xs.len() as i64 + *i } else { *i } as usize;
            xs[k].clone()
        }
        (Val::Str(s), Val::Int(i)) => {
            let chars: Vec<char> = s.chars().collect();
            let k = if *i < 0 { chars.len() as i64 + *i } else { *i } as usize;
            Val::Str(chars[k].to_string())
        }
        (Val::Dict(d), k) => {
            let ks = bun_to_str(k);
            d.iter().find(|(dk, _)| dk == &ks).map(|(_, v)| v.clone()).unwrap_or(Val::Null)
        }
        _ => Val::Null,
    }
}

fn bun_set(obj: &mut Val, idx: &Val, val: Val) {
    match (obj, idx) {
        (Val::List(xs), Val::Int(i)) => {
            let k = if *i < 0 { xs.len() as i64 + *i } else { *i } as usize;
            xs[k] = val;
        }
        (Val::Dict(d), k) => {
            let ks = bun_to_str(k);
            if let Some((_, slot)) = d.iter_mut().find(|(dk, _)| dk == &ks) {
                *slot = val;
            } else {
                d.push((ks, val));
            }
        }
        _ => {}
    }
}

fn bun_range(args: &[Val]) -> Val {
    let (start, stop) = match args {
        [Val::Int(n)] => (0i64, *n),
        [Val::Int(a), Val::Int(b)] => (*a, *b),
        _ => panic!("range() expects 1 or 2 ints"),
    };
    Val::List((start..stop).map(Val::Int).collect())
}

fn bun_items(v: &Val) -> Vec<Val> {
    match v {
        Val::List(xs) => xs.clone(),
        Val::Str(s) => s.chars().map(|c| Val::Str(c.to_string())).collect(),
        Val::Dict(d) => d.iter().map(|(k, _)| Val::Str(k.clone())).collect(),
        _ => panic!("value is not iterable"),
    }
}
'''


class RustBackend(Backend):
    name = "rust"
    extension = ".rs"
    label = "Rust"
    notes = "uses a boxed `Val` enum keeping Bun division, remainder, truthiness and display"

    def emit(self, program, options=None):
        options = options or {}
        self.aliases = import_aliases(program)
        writer = Writer()
        if options.get("header", True):
            writer.line("// Ported to Rust by `bun port`.")
            writer.line()
        writer.line("#![allow(dead_code, unused_mut, unused_variables, unused_parens, non_snake_case)]")
        writer.line()
        writer.line(PRELUDE.rstrip())
        writer.line()
        fns = [s for s in program if s["k"] == "fn"]
        body = [s for s in program if s["k"] != "fn"]
        for fn in fns:
            self.fn(writer, fn)
        writer.line("fn main() {")
        writer.push()
        for statement in body:
            self.stmt(writer, statement)
        writer.pop()
        writer.line("}")
        return writer.text()

    def stmt(self, writer, node):
        kind = node["k"]
        if kind == "let":
            writer.line("let mut %s: Val = %s;" % (_name(node["name"]), self.expr(node["value"])))
        elif kind == "assign":
            self.assign(writer, node["target"], self.expr(node["value"]))
        elif kind == "aug":
            rhs = self.binary({"op": node["op"], "l": node["target"], "r": node["value"]})
            self.assign(writer, node["target"], rhs)
        elif kind == "if":
            self.if_chain(writer, node)
        elif kind == "while":
            writer.line("while bun_truthy(&(%s)) {" % self.expr(node["cond"]))
            writer.push()
            for s in node["body"]:
                self.stmt(writer, s)
            writer.pop()
            writer.line("}")
        elif kind == "for":
            writer.line("for %s in bun_items(&(%s)) {" % (_name(node["var"]), self.expr(node["iter"])))
            writer.push()
            for s in node["body"]:
                self.stmt(writer, s)
            writer.pop()
            writer.line("}")
        elif kind == "fn":
            self.fn(writer, node)
        elif kind == "return":
            if node.get("value") is None:
                writer.line("return Val::Null;")
            else:
                writer.line("return %s;" % self.expr(node["value"]))
        elif kind == "break":
            writer.line("break;")
        elif kind == "continue":
            writer.line("continue;")
        elif kind == "expr":
            writer.line("let _ = %s;" % self.expr(node["expr"]))
        elif kind == "print":
            args = ", ".join(self.expr(a) for a in node["args"])
            writer.line("bun_say(&[%s]);" % args)
        elif kind == "import":
            writer.line("// import %s" % node.get("path", ""))
        else:
            raise PortError("the Rust backend does not know %r" % kind, construct=kind)

    def assign(self, writer, target, value_expr):
        if target["k"] == "var":
            writer.line("%s = %s;" % (_name(target["name"]), value_expr))
        elif target["k"] == "index":
            writer.line("bun_set(&mut %s, &(%s), %s);" % (
                self.expr(target["obj"]), self.expr(target["idx"]), value_expr))
        else:
            raise PortError("Rust backend cannot assign to %r" % target["k"], construct="assign")

    def if_chain(self, writer, node):
        writer.line("if bun_truthy(&(%s)) {" % self.expr(node["cond"]))
        writer.push()
        for s in node["then"]:
            self.stmt(writer, s)
        writer.pop()
        branch = node.get("else")
        while branch:
            if len(branch) == 1 and branch[0]["k"] == "if":
                inner = branch[0]
                writer.line("} else if bun_truthy(&(%s)) {" % self.expr(inner["cond"]))
                writer.push()
                for s in inner["then"]:
                    self.stmt(writer, s)
                writer.pop()
                branch = inner.get("else")
                continue
            writer.line("} else {")
            writer.push()
            for s in branch:
                self.stmt(writer, s)
            writer.pop()
            branch = None
        writer.line("}")

    def fn(self, writer, node):
        params = ", ".join("%s: Val" % _name(p["name"]) for p in node["params"])
        writer.line("fn %s(%s) -> Val {" % (_name(node["name"]), params))
        writer.push()
        for s in node["body"]:
            self.stmt(writer, s)
        writer.line("Val::Null")
        writer.pop()
        writer.line("}")
        writer.line()

    def expr(self, node):
        kind = node["k"]
        if kind == "int":
            return "Val::Int(%d)" % node["v"]
        if kind == "float":
            return "Val::Float(%s)" % number(node["v"])
        if kind == "str":
            return "Val::Str(%s.to_string())" % quote(node["v"])
        if kind == "bool":
            return "Val::Bool(%s)" % ("true" if node["v"] else "false")
        if kind == "null":
            return "Val::Null"
        if kind == "var":
            return "%s.clone()" % _name(node["name"])
        if kind == "list":
            items = ", ".join(self.expr(i) for i in node["items"])
            return "Val::List(vec![%s])" % items
        if kind == "dict":
            pairs = ", ".join("(bun_to_str(&(%s)), %s)" % (self.expr(k), self.expr(v))
                              for k, v in node["entries"])
            return "Val::Dict(vec![%s])" % pairs
        if kind == "bin":
            return self.binary(node)
        if kind == "un":
            inner = self.expr(node["e"])
            if node["op"] in ("not", "!"):
                return "Val::Bool(!bun_truthy(&(%s)))" % inner
            return "bun_sub(&Val::Int(0), &(%s))" % inner
        if kind == "index":
            return "bun_get(&(%s), &(%s))" % (self.expr(node["obj"]), self.expr(node["idx"]))
        if kind == "attr":
            return "bun_get(&(%s), &Val::Str(%s.to_string()))" % (
                self.expr(node["obj"]), quote(node["name"]))
        if kind == "method":
            return self.method(node)
        if kind == "call":
            return self.call(node)
        if kind == "fstring":
            parts = []
            for p in node["parts"]:
                if p.get("lit"):
                    parts.append("Val::Str(%s.to_string())" % quote(p["lit"]))
                else:
                    parts.append("Val::Str(bun_to_str(&(%s)))" % self.expr(p["expr"]))
            if not parts:
                return 'Val::Str("".to_string())'
            expr = parts[0]
            for part in parts[1:]:
                expr = "bun_add(&(%s), &(%s))" % (expr, part)
            return expr
        if kind == "cond":
            return "(if bun_truthy(&(%s)) { %s } else { %s })" % (
                self.expr(node["cond"]), self.expr(node["a"]), self.expr(node["b"]))
        raise PortError("the Rust backend does not know %r" % kind, construct=kind)

    def binary(self, node):
        op = node["op"]
        left = self.expr(node["l"])
        right = self.expr(node["r"])
        if op == "and":
            return "{ let _a = %s; if bun_truthy(&_a) { %s } else { _a } }" % (left, right)
        if op == "or":
            return "{ let _a = %s; if bun_truthy(&_a) { _a } else { %s } }" % (left, right)
        if op == "==":
            return "Val::Bool(bun_eq(&(%s), &(%s)))" % (left, right)
        if op == "!=":
            return "Val::Bool(!bun_eq(&(%s), &(%s)))" % (left, right)
        if op in ("<", "<=", ">", ">="):
            return "Val::Bool(bun_cmp(&(%s), &(%s)) %s 0)" % (left, right, op)
        table = {"+": "bun_add", "-": "bun_sub", "*": "bun_mul",
                 "/": "bun_div", "truediv": "bun_truediv",
                 "%": "bun_mod", "**": "bun_pow"}
        if op in table:
            return "%s(&(%s), &(%s))" % (table[op], left, right)
        raise PortError("Rust backend does not support operator %r" % op, construct="binary")

    def call(self, node):
        callee = node["callee"]
        args = [self.expr(a) for a in node["args"]]
        if callee["k"] == "attr":
            text = module_call(node, self.name, args, self.aliases)
            if text is not None:
                return text
        if callee["k"] == "var":
            fn_name = callee["name"]
            if fn_name == "len":
                return "bun_len(&(%s))" % args[0]
            if fn_name == "str":
                return "Val::Str(bun_to_str(&(%s)))" % args[0]
            if fn_name == "range":
                return "bun_range(&[%s])" % ", ".join(args)
            if fn_name == "abs":
                return "Val::Float(bun_num(&(%s)).abs())" % args[0]
            if fn_name == "int":
                return "Val::Int(bun_num(&(%s)) as i64)" % args[0]
            if fn_name == "float":
                return "Val::Float(bun_num(&(%s)))" % args[0]
            return "%s(%s)" % (_name(fn_name), ", ".join(args))
        raise PortError("Rust backend cannot call expression %r" % callee["k"], construct="call")

    def method(self, node):
        obj = self.expr(node["obj"])
        args = [self.expr(a) for a in node["args"]]
        name = node["name"]
        if name == "len":
            return "bun_len(&(%s))" % obj
        if name == "upper":
            return "Val::Str(bun_to_str(&(%s)).to_uppercase())" % obj
        if name == "lower":
            return "Val::Str(bun_to_str(&(%s)).to_lowercase())" % obj
        if name == "trim":
            return "Val::Str(bun_to_str(&(%s)).trim().to_string())" % obj
        if name == "starts_with":
            return "Val::Bool(bun_to_str(&(%s)).starts_with(&bun_to_str(&(%s))))" % (obj, args[0])
        if name == "ends_with":
            return "Val::Bool(bun_to_str(&(%s)).ends_with(&bun_to_str(&(%s))))" % (obj, args[0])
        if name == "contains":
            return "Val::Bool(bun_to_str(&(%s)).contains(&bun_to_str(&(%s))))" % (obj, args[0])
        if name == "keys":
            return "match %s { Val::Dict(d) => Val::List(d.into_iter().map(|(k, _)| Val::Str(k)).collect()), _ => panic!(\"keys() expects dict\") }" % obj
        if name == "values":
            return "match %s { Val::Dict(d) => Val::List(d.into_iter().map(|(_, v)| v).collect()), _ => panic!(\"values() expects dict\") }" % obj
        raise PortError("Rust has no mapping for the method `%s`" % name, construct="method call")


BACKEND = RustBackend()
