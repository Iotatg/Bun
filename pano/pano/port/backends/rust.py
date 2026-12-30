"""The IR written as Rust (boxed dynamic `Val` enum keeping Pano semantics)."""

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


PRELUDE = '''use std::{cell::RefCell, cmp::Ordering, convert::TryFrom, rc::Rc};

#[derive(Clone, Debug)]
enum Val { Null, Bool(bool), Int(i64), Float(f64), Str(String), List(Rc<RefCell<Vec<Val>>>), Dict(Rc<RefCell<Vec<(Val, Val)>>>) }

fn pano_list(xs: Vec<Val>) -> Val { Val::List(Rc::new(RefCell::new(xs))) }
fn pano_dict(pairs: Vec<(Val, Val)>) -> Val {
    let mut out: Vec<(Val, Val)> = Vec::with_capacity(pairs.len());
    for (k, v) in pairs {
        if let Some((_, slot)) = out.iter_mut().find(|(dk, _)| pano_eq(dk, &k)) { *slot = v; } else { out.push((k, v)); }
    }
    Val::Dict(Rc::new(RefCell::new(out)))
}
fn pano_truthy(v: &Val) -> bool {
    match v {
        Val::Null => false, Val::Bool(b) => *b, Val::Int(i) => *i != 0,
        Val::Float(f) => *f != 0.0, Val::Str(s) => !s.is_empty(),
        Val::List(xs) => !xs.borrow().is_empty(), Val::Dict(_) => true,
    }
}
fn pano_fmt_float(f: f64) -> String {
    if f.is_nan() { return "nan".to_string(); }
    if f.is_infinite() { return if f.is_sign_positive() { "inf" } else { "-inf" }.to_string(); }
    let a = f.abs();
    if a != 0.0 && (a >= 1e16 || a < 1e-4) {
        if let Some((m, e)) = format!("{:e}", f).split_once('e') {
            return format!("{}e{:+03}", m, e.parse::<i32>().unwrap_or(0));
        }
    }
    let s = format!("{}", f);
    if s.contains('.') || s.contains('e') { s } else { format!("{}.0", s) }
}
fn pano_str_seen(v: &Val, seen: &mut Vec<usize>) -> String {
    match v {
        Val::Null => "null".to_string(),
        Val::Bool(b) => if *b { "true" } else { "false" }.to_string(),
        Val::Int(i) => i.to_string(),
        Val::Float(f) => pano_fmt_float(*f),
        Val::Str(s) => s.clone(),
        Val::List(xs) => {
            let id = Rc::as_ptr(xs) as usize;
            if seen.contains(&id) { return "[...]".to_string(); }
            seen.push(id);
            let parts: Vec<String> = xs.borrow().iter().map(|x| pano_str_seen(x, seen)).collect();
            seen.pop();
            format!("[{}]", parts.join(", "))
        }
        Val::Dict(d) => {
            let id = Rc::as_ptr(d) as usize;
            if seen.contains(&id) { return "{...}".to_string(); }
            seen.push(id);
            let parts: Vec<String> = d.borrow().iter().map(|(k, v)| format!("{}: {}", pano_str_seen(k, seen), pano_str_seen(v, seen))).collect();
            seen.pop();
            format!("{{{}}}", parts.join(", "))
        }
    }
}
fn pano_to_str(v: &Val) -> String { let mut seen = Vec::new(); pano_str_seen(v, &mut seen) }
fn pano_say(args: &[Val]) { println!("{}", args.iter().map(pano_to_str).collect::<Vec<_>>().join(" ")); }
fn pano_print(args: &[Val]) -> Val { pano_say(args); Val::Null }
fn pano_type_of(v: &Val) -> Val {
    Val::Str(match v {
        Val::Null => "null", Val::Bool(_) => "bool", Val::Int(_) => "int", Val::Float(_) => "float",
        Val::Str(_) => "string", Val::List(_) => "array", Val::Dict(_) => "dict",
    }.to_string())
}
fn pano_num(v: &Val) -> f64 {
    match v { Val::Int(i) => *i as f64, Val::Float(f) => *f, _ => panic!("expected number") }
}
fn pano_eq(a: &Val, b: &Val) -> bool {
    match (a, b) {
        (Val::Null, Val::Null) => true,
        (Val::Bool(x), Val::Bool(y)) => x == y,
        (Val::Int(x), Val::Int(y)) => x == y,
        (Val::Float(x), Val::Float(y)) => x == y,
        (Val::Int(x), Val::Float(y)) => (*x as f64) == *y,
        (Val::Float(x), Val::Int(y)) => *x == (*y as f64),
        (Val::Str(x), Val::Str(y)) => x == y,
        (Val::List(x), Val::List(y)) => Rc::ptr_eq(x, y) || {
            let (x, y) = (x.borrow(), y.borrow());
            x.len() == y.len() && x.iter().zip(y.iter()).all(|(p, q)| pano_eq(p, q))
        },
        (Val::Dict(x), Val::Dict(y)) => Rc::ptr_eq(x, y) || {
            let (x, y) = (x.borrow(), y.borrow());
            x.len() == y.len() && x.iter().all(|(k, v)| y.iter().any(|(yk, yv)| pano_eq(k, yk) && pano_eq(v, yv)))
        },
        _ => false,
    }
}
fn pano_cmp(a: &Val, b: &Val) -> Option<Ordering> {
    match (a, b) {
        (Val::Int(x), Val::Int(y)) => Some(x.cmp(y)),
        (Val::Str(x), Val::Str(y)) => Some(x.cmp(y)),
        _ => pano_num(a).partial_cmp(&pano_num(b)),
    }
}
fn pano_add(a: &Val, b: &Val) -> Val {
    match (a, b) {
        (Val::Int(x), Val::Int(y)) => Val::Int(x.checked_add(*y).expect("integer overflow")),
        (Val::Str(x), y) => Val::Str(format!("{}{}", x, pano_to_str(y))),
        (x, Val::Str(y)) => Val::Str(format!("{}{}", pano_to_str(x), y)),
        (Val::List(x), Val::List(y)) => { let mut o = x.borrow().clone(); o.extend(y.borrow().iter().cloned()); pano_list(o) }
        _ => Val::Float(pano_num(a) + pano_num(b)),
    }
}
fn pano_sub(a: &Val, b: &Val) -> Val {
    match (a, b) { (Val::Int(x), Val::Int(y)) => Val::Int(x.checked_sub(*y).expect("integer overflow")), _ => Val::Float(pano_num(a) - pano_num(b)) }
}
fn pano_neg(v: &Val) -> Val {
    match v { Val::Int(x) => Val::Int(x.checked_neg().expect("integer overflow")), Val::Float(f) => Val::Float(-f), _ => panic!("expected number") }
}
fn pano_abs(v: &Val) -> Val {
    match v { Val::Int(x) => Val::Int(x.checked_abs().expect("integer overflow")), Val::Float(f) => Val::Float(f.abs()), _ => panic!("abs() expects a number") }
}
fn pano_mul(a: &Val, b: &Val) -> Val {
    match (a, b) {
        (Val::Int(x), Val::Int(y)) => Val::Int(x.checked_mul(*y).expect("integer overflow")),
        (Val::Str(s), Val::Int(n)) | (Val::Int(n), Val::Str(s)) => { if *n < 0 { panic!("string repeat count is negative"); } Val::Str(s.repeat(*n as usize)) }
        _ => Val::Float(pano_num(a) * pano_num(b)),
    }
}
fn pano_div(a: &Val, b: &Val) -> Val {
    match (a, b) {
        (Val::Int(x), Val::Int(y)) => {
            let q = x.checked_div(*y).expect("division overflow or by zero");
            let r = x.wrapping_rem(*y);
            Val::Int(if r != 0 && (r < 0) != (*y < 0) { q - 1 } else { q })
        }
        _ => { let y = pano_num(b); if y == 0.0 { panic!("division by zero"); } Val::Float(pano_num(a) / y) }
    }
}
fn pano_truediv(a: &Val, b: &Val) -> Val {
    let y = pano_num(b); if y == 0.0 { panic!("division by zero"); } Val::Float(pano_num(a) / y)
}
fn pano_mod(a: &Val, b: &Val) -> Val {
    match (a, b) {
        (Val::Int(x), Val::Int(y)) => {
            if *y == 0 { panic!("modulo by zero"); }
            let r = x.wrapping_rem(*y);
            Val::Int(if r != 0 && (r < 0) != (*y < 0) { r + y } else { r })
        }
        _ => {
            let (x, y) = (pano_num(a), pano_num(b));
            if y == 0.0 { panic!("modulo by zero"); }
            let r = x % y;
            Val::Float(if r != 0.0 && (r < 0.0) != (y < 0.0) { r + y } else { r })
        }
    }
}
fn pano_pow(a: &Val, b: &Val) -> Val {
    match (a, b) {
        (Val::Int(x), Val::Int(y)) if *y >= 0 => Val::Int(x.checked_pow(u32::try_from(*y).expect("integer overflow")).expect("integer overflow")),
        _ => Val::Float(pano_num(a).powf(pano_num(b))),
    }
}
fn pano_int(args: &[Val]) -> Val {
    let base = match args.get(1) { None => 10u32, Some(Val::Int(b)) if (2..=36).contains(b) => *b as u32, _ => panic!("int() base must be 2..=36") };
    match args.first().expect("int() expects 1 or 2 arguments") {
        Val::Bool(b) => Val::Int(if *b { 1 } else { 0 }),
        Val::Int(i) => Val::Int(*i),
        Val::Float(f) if f.is_finite() => Val::Int(*f as i64),
        Val::Str(s) => Val::Int(i64::from_str_radix(s.trim(), base).expect("cannot convert string to int")),
        _ => panic!("cannot convert value to int"),
    }
}
fn pano_float(v: &Val) -> Val {
    match v {
        Val::Bool(b) => Val::Float(if *b { 1.0 } else { 0.0 }),
        Val::Int(i) => Val::Float(*i as f64),
        Val::Float(f) => Val::Float(*f),
        Val::Str(s) => Val::Float(s.trim().parse::<f64>().expect("cannot convert string to float")),
        _ => panic!("cannot convert value to float"),
    }
}
fn pano_chr(v: &Val) -> Val {
    match v {
        Val::Int(i) => Val::Str(u32::try_from(*i).ok().and_then(char::from_u32).expect("chr() argument out of range").to_string()),
        _ => panic!("chr() expects an int"),
    }
}
fn pano_ord(v: &Val) -> Val {
    match v {
        Val::Str(s) => { let mut it = s.chars(); match (it.next(), it.next()) { (Some(c), None) => Val::Int(c as i64), _ => panic!("ord() expects 1 char") } }
        _ => panic!("ord() expects a string"),
    }
}
fn pano_round(args: &[Val]) -> Val {
    match args {
        [Val::Int(i)] => Val::Int(*i),
        [Val::Float(f)] if f.is_finite() => Val::Int(f.round_ties_even() as i64),
        [v, Val::Int(nd)] => { let p = 10f64.powi(*nd as i32); Val::Float((pano_num(v) * p).round_ties_even() / p) }
        _ => panic!("round() expects 1 or 2 arguments"),
    }
}
fn pano_sum(v: &Val) -> Val {
    let Val::List(xs) = v else { panic!("sum() expects a list"); };
    let mut total = Val::Int(0);
    for item in xs.borrow().iter() {
        match item { Val::Int(_) | Val::Float(_) => total = pano_add(&total, item), _ => panic!("sum() expects numbers") }
    }
    total
}
fn pano_any(v: &Val) -> Val { let Val::List(xs) = v else { panic!("any() expects a list"); }; Val::Bool(xs.borrow().iter().any(pano_truthy)) }
fn pano_all(v: &Val) -> Val { let Val::List(xs) = v else { panic!("all() expects a list"); }; Val::Bool(xs.borrow().iter().all(pano_truthy)) }
fn pano_extremum(args: &[Val], pick_max: bool) -> Val {
    let pick = |xs: &[Val]| -> Val {
        if xs.is_empty() { panic!("min()/max() expects a non-empty list"); }
        let mut best = xs[0].clone();
        for item in &xs[1..] {
            let ord = pano_cmp(item, &best).unwrap_or(Ordering::Equal);
            if (pick_max && ord == Ordering::Greater) || (!pick_max && ord == Ordering::Less) { best = item.clone(); }
        }
        best
    };
    if args.len() == 1 { if let Val::List(xs) = &args[0] { return pick(&xs.borrow()); } }
    pick(args)
}
fn pano_len(v: &Val) -> Val {
    match v { Val::Str(s) => Val::Int(s.chars().count() as i64), Val::List(xs) => Val::Int(xs.borrow().len() as i64), Val::Dict(d) => Val::Int(d.borrow().len() as i64), _ => panic!("len() unsupported") }
}
fn pano_get(obj: &Val, idx: &Val) -> Val {
    match (obj, idx) {
        (Val::List(xs), Val::Int(i)) => { let xs = xs.borrow(); if *i < 0 || (*i as usize) >= xs.len() { panic!("index {} out of range", i); } xs[*i as usize].clone() }
        (Val::Str(s), Val::Int(i)) => { if *i < 0 { panic!("index {} out of range", i); } Val::Str(s.chars().nth(*i as usize).expect("index out of range").to_string()) }
        (Val::Dict(d), k) => d.borrow().iter().find(|(dk, _)| pano_eq(dk, k)).map(|(_, v)| v.clone()).unwrap_or(Val::Null),
        _ => Val::Null,
    }
}
fn pano_set(obj: &Val, idx: &Val, val: Val) {
    match (obj, idx) {
        (Val::List(xs), Val::Int(i)) => { let mut xs = xs.borrow_mut(); if *i < 0 || (*i as usize) >= xs.len() { panic!("index {} out of range", i); } xs[*i as usize] = val; }
        (Val::Dict(d), k) => { let mut d = d.borrow_mut(); if let Some((_, slot)) = d.iter_mut().find(|(dk, _)| pano_eq(dk, k)) { *slot = val; } else { d.push((k.clone(), val)); } }
        _ => {}
    }
}
fn pano_range(args: &[Val]) -> Val {
    let (start, stop, step) = match args {
        [Val::Int(n)] => (0i64, *n, 1i64), [Val::Int(a), Val::Int(b)] => (*a, *b, 1i64),
        [Val::Int(a), Val::Int(b), Val::Int(s)] => (*a, *b, *s), _ => panic!("range() expects 1-3 ints"),
    };
    if step == 0 { panic!("range() step must not be zero"); }
    let (mut out, mut i) = (Vec::new(), start);
    while (step > 0 && i < stop) || (step < 0 && i > stop) { out.push(Val::Int(i)); i += step; }
    pano_list(out)
}
fn pano_items(v: &Val) -> Vec<Val> {
    match v { Val::List(xs) => xs.borrow().clone(), Val::Str(s) => s.chars().map(|c| Val::Str(c.to_string())).collect(), Val::Dict(d) => d.borrow().iter().map(|(k, _)| k.clone()).collect(), _ => panic!("not iterable") }
}
fn pano_push(obj: &Val, val: Val) -> Val { let Val::List(xs) = obj else { panic!("push() expects a list"); }; xs.borrow_mut().push(val); Val::Null }
fn pano_pop(obj: &Val, args: &[Val]) -> Val {
    let Val::List(xs) = obj else { panic!("pop() expects a list"); };
    let mut xs = xs.borrow_mut();
    match args {
        [] => xs.pop().expect("'pop' on an empty list"),
        [Val::Int(i)] => { if *i < 0 || (*i as usize) >= xs.len() { panic!("index {} out of range", i); } xs.remove(*i as usize) }
        _ => panic!("pop() expects 0 or 1 argument"),
    }
}
fn pano_clamp(i: i64, n: usize) -> usize { let len = n as i64; (if i < 0 { len + i } else { i }).clamp(0, len) as usize }
fn pano_slice(obj: &Val, args: &[Val]) -> Val {
    let start = match args.first() { Some(Val::Int(i)) => *i, _ => panic!("slice() expects int start") };
    let stop = match args.get(1) { None => None, Some(Val::Int(i)) => Some(*i), _ => panic!("slice() expects int stop") };
    match obj {
        Val::List(xs) => { let xs = xs.borrow(); let (s, e) = (pano_clamp(start, xs.len()), stop.map(|i| pano_clamp(i, xs.len())).unwrap_or(xs.len())); pano_list(if s < e { xs[s..e].to_vec() } else { Vec::new() }) }
        Val::Str(t) => { let c: Vec<char> = t.chars().collect(); let (s, e) = (pano_clamp(start, c.len()), stop.map(|i| pano_clamp(i, c.len())).unwrap_or(c.len())); Val::Str(if s < e { c[s..e].iter().collect() } else { String::new() }) }
        _ => panic!("slice() expects a list or string"),
    }
}
fn pano_split(obj: &Val, args: &[Val]) -> Val {
    let s = pano_to_str(obj);
    match args {
        [] => pano_list(s.split_whitespace().map(|p| Val::Str(p.to_string())).collect()),
        [sep] => { let sep = pano_to_str(sep); if sep.is_empty() { panic!("'split' expects a non-empty separator"); } pano_list(s.split(&sep).map(|p| Val::Str(p.to_string())).collect()) }
        _ => panic!("split() expects 0 or 1 argument"),
    }
}
fn pano_join(obj: &Val, sep: &Val) -> Val {
    let Val::List(xs) = obj else { panic!("join() expects a list"); };
    Val::Str(xs.borrow().iter().map(pano_to_str).collect::<Vec<_>>().join(&pano_to_str(sep)))
}
fn pano_index_of(obj: &Val, args: &[Val]) -> Val {
    let start = match args.get(1) { None => 0usize, Some(Val::Int(i)) => (*i).max(0) as usize, _ => panic!("index_of() expects int start") };
    let needle = args.first().expect("index_of() expects 1 or 2 arguments");
    match obj {
        Val::Str(s) => {
            if start > s.chars().count() { return Val::Int(-1); }
            let off = s.char_indices().nth(start).map(|(i, _)| i).unwrap_or(s.len());
            s[off..].find(&pano_to_str(needle)).map(|p| Val::Int(s[..off + p].chars().count() as i64)).unwrap_or(Val::Int(-1))
        }
        Val::List(xs) => xs.borrow().iter().skip(start).position(|x| pano_eq(x, needle)).map(|p| Val::Int((start + p) as i64)).unwrap_or(Val::Int(-1)),
        _ => panic!("index_of() expects a string or list"),
    }
}
fn pano_contains(obj: &Val, needle: &Val) -> Val {
    match obj { Val::Str(s) => Val::Bool(s.contains(&pano_to_str(needle))), Val::List(xs) => Val::Bool(xs.borrow().iter().any(|x| pano_eq(x, needle))), Val::Dict(d) => Val::Bool(d.borrow().iter().any(|(k, _)| pano_eq(k, needle))), _ => panic!("contains() unsupported") }
}
fn pano_remove(obj: &Val, key: &Val) -> Val {
    match obj {
        Val::Dict(d) => { let mut d = d.borrow_mut(); let p = d.iter().position(|(k, _)| pano_eq(k, key)).expect("key not found"); d.remove(p); }
        Val::List(xs) => { let mut xs = xs.borrow_mut(); let p = xs.iter().position(|x| pano_eq(x, key)).expect("value not found"); xs.remove(p); }
        _ => panic!("remove() expects a dict or list"),
    }
    Val::Null
}
fn pano_reverse(obj: &Val) -> Val { let Val::List(xs) = obj else { panic!("reverse() expects a list"); }; let mut o = xs.borrow().clone(); o.reverse(); pano_list(o) }
fn pano_sort(obj: &Val) -> Val {
    let Val::List(xs) = obj else { panic!("sort() expects a list"); };
    let mut xs = xs.borrow_mut();
    let (mut nums, mut strs) = (false, false);
    for item in xs.iter() { match item { Val::Int(_) | Val::Float(_) => nums = true, Val::Str(_) => strs = true, _ => panic!("cannot sort list with mixed types") } }
    if nums && strs { panic!("cannot sort list with mixed types"); }
    xs.sort_by(|a, b| pano_cmp(a, b).unwrap_or(Ordering::Equal));
    Val::Null
}
fn pano_clear(obj: &Val) -> Val {
    match obj { Val::List(xs) => xs.borrow_mut().clear(), Val::Dict(d) => d.borrow_mut().clear(), _ => panic!("clear() expects a list or dict") }
    Val::Null
}
'''


class RustBackend(Backend):
    name = "rust"
    extension = ".rs"
    label = "Rust"
    notes = "uses a boxed `Val` enum keeping Pano division, remainder, truthiness and display"

    def emit(self, program, options=None):
        options = options or {}
        self.aliases = import_aliases(program)
        writer = Writer()
        if options.get("header", True):
            writer.line("// Ported to Rust by `pano port`.")
            writer.line()
        writer.line("#![allow(dead_code, unused_mut, unused_variables, unused_parens, non_snake_case, unreachable_code)]")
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
            writer.line("while pano_truthy(&(%s)) {" % self.expr(node["cond"]))
            writer.push()
            for s in node["body"]:
                self.stmt(writer, s)
            writer.pop()
            writer.line("}")
        elif kind == "for":
            writer.line("for %s in pano_items(&(%s)) {" % (_name(node["var"]), self.expr(node["iter"])))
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
            writer.line("pano_say(&[%s]);" % args)
        elif kind == "import":
            writer.line("// import %s" % node.get("path", ""))
        else:
            raise PortError("the Rust backend does not know %r" % kind, construct=kind)

    def assign(self, writer, target, value_expr):
        if target["k"] == "var":
            writer.line("%s = %s;" % (_name(target["name"]), value_expr))
        elif target["k"] == "index":
            writer.line("pano_set(&(%s), &(%s), %s);" % (
                self.expr(target["obj"]), self.expr(target["idx"]), value_expr))
        else:
            raise PortError("Rust backend cannot assign to %r" % target["k"], construct="assign")

    def if_chain(self, writer, node):
        writer.line("if pano_truthy(&(%s)) {" % self.expr(node["cond"]))
        writer.push()
        for s in node["then"]:
            self.stmt(writer, s)
        writer.pop()
        branch = node.get("else")
        while branch:
            if len(branch) == 1 and branch[0]["k"] == "if":
                inner = branch[0]
                writer.line("} else if pano_truthy(&(%s)) {" % self.expr(inner["cond"]))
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
        if not node["body"] or node["body"][-1]["k"] != "return":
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
            return "pano_list(vec![%s])" % items
        if kind == "dict":
            pairs = ", ".join("(%s, %s)" % (self.expr(k), self.expr(v))
                              for k, v in node["entries"])
            return "pano_dict(vec![%s])" % pairs
        if kind == "bin":
            return self.binary(node)
        if kind == "un":
            inner = self.expr(node["e"])
            if node["op"] in ("not", "!"):
                return "Val::Bool(!pano_truthy(&(%s)))" % inner
            return "pano_neg(&(%s))" % inner
        if kind == "index":
            return "pano_get(&(%s), &(%s))" % (self.expr(node["obj"]), self.expr(node["idx"]))
        if kind == "attr":
            return "pano_get(&(%s), &Val::Str(%s.to_string()))" % (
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
                    parts.append("Val::Str(pano_to_str(&(%s)))" % self.expr(p["expr"]))
            if not parts:
                return 'Val::Str("".to_string())'
            expr = parts[0]
            for part in parts[1:]:
                expr = "pano_add(&(%s), &(%s))" % (expr, part)
            return expr
        if kind == "cond":
            return "(if pano_truthy(&(%s)) { %s } else { %s })" % (
                self.expr(node["cond"]), self.expr(node["a"]), self.expr(node["b"]))
        raise PortError("the Rust backend does not know %r" % kind, construct=kind)

    def binary(self, node):
        op = node["op"]
        left = self.expr(node["l"])
        right = self.expr(node["r"])
        if op == "and":
            return "{ let _a = %s; if pano_truthy(&_a) { %s } else { _a } }" % (left, right)
        if op == "or":
            return "{ let _a = %s; if pano_truthy(&_a) { _a } else { %s } }" % (left, right)
        if op == "==":
            return "Val::Bool(pano_eq(&(%s), &(%s)))" % (left, right)
        if op == "!=":
            return "Val::Bool(!pano_eq(&(%s), &(%s)))" % (left, right)
        if op in ("<", "<=", ">", ">="):
            ord_expr = "pano_cmp(&(%s), &(%s))" % (left, right)
            pred = {"<": "is_lt()", "<=": "is_le()", ">": "is_gt()", ">=": "is_ge()"}[op]
            return "Val::Bool(%s.map(|o| o.%s).unwrap_or(false))" % (ord_expr, pred)
        table = {"+": "pano_add", "-": "pano_sub", "*": "pano_mul",
                 "/": "pano_div", "truediv": "pano_truediv",
                 "%": "pano_mod", "**": "pano_pow"}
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
                return "pano_len(&(%s))" % args[0]
            if fn_name == "str":
                return "Val::Str(pano_to_str(&(%s)))" % args[0]
            if fn_name == "range":
                return "pano_range(&[%s])" % ", ".join(args)
            if fn_name == "abs":
                return "pano_abs(&(%s))" % args[0]
            if fn_name == "int":
                return "pano_int(&[%s])" % ", ".join(args)
            if fn_name == "float":
                return "pano_float(&(%s))" % args[0]
            if fn_name == "bool":
                return "Val::Bool(pano_truthy(&(%s)))" % args[0]
            if fn_name == "type_of":
                return "pano_type_of(&(%s))" % args[0]
            if fn_name == "chr":
                return "pano_chr(&(%s))" % args[0]
            if fn_name == "ord":
                return "pano_ord(&(%s))" % args[0]
            if fn_name == "round":
                return "pano_round(&[%s])" % ", ".join(args)
            if fn_name == "min":
                return "pano_extremum(&[%s], false)" % ", ".join(args)
            if fn_name == "max":
                return "pano_extremum(&[%s], true)" % ", ".join(args)
            if fn_name == "sum":
                return "pano_sum(&(%s))" % args[0]
            if fn_name == "any":
                return "pano_any(&(%s))" % args[0]
            if fn_name == "all":
                return "pano_all(&(%s))" % args[0]
            if fn_name == "print":
                return "pano_print(&[%s])" % ", ".join(args)
            return "%s(%s)" % (_name(fn_name), ", ".join(args))
        raise PortError("Rust backend cannot call expression %r" % callee["k"], construct="call")

    def method(self, node):
        obj = self.expr(node["obj"])
        args = [self.expr(a) for a in node["args"]]
        name = node["name"]
        if name == "len":
            return "pano_len(&(%s))" % obj
        if name == "upper":
            return "Val::Str(pano_to_str(&(%s)).to_uppercase())" % obj
        if name == "lower":
            return "Val::Str(pano_to_str(&(%s)).to_lowercase())" % obj
        if name == "trim":
            return "Val::Str(pano_to_str(&(%s)).trim().to_string())" % obj
        if name == "starts_with":
            return "Val::Bool(pano_to_str(&(%s)).starts_with(&pano_to_str(&(%s))))" % (obj, args[0])
        if name == "ends_with":
            return "Val::Bool(pano_to_str(&(%s)).ends_with(&pano_to_str(&(%s))))" % (obj, args[0])
        if name == "contains":
            return "pano_contains(&(%s), &(%s))" % (obj, args[0])
        if name == "has":
            return "match &(%s) { Val::Dict(d) => Val::Bool(d.borrow().iter().any(|(k, _)| pano_eq(k, &(%s)))), _ => panic!(\"has() expects dict\") }" % (obj, args[0])
        if name == "get" and len(args) == 1:
            return "pano_get(&(%s), &(%s))" % (obj, args[0])
        if name == "get" and len(args) == 2:
            return "match &(%s) { Val::Dict(d) => d.borrow().iter().find(|(k, _)| pano_eq(k, &(%s))).map(|(_, v)| v.clone()).unwrap_or_else(|| %s), _ => panic!(\"get() expects dict\") }" % (obj, args[0], args[1])
        if name == "set" and len(args) == 2:
            return "{ let _o = %s; pano_set(&_o, &(%s), %s); _o }" % (obj, args[0], args[1])
        if name == "keys":
            return "match &(%s) { Val::Dict(d) => pano_list(d.borrow().iter().map(|(k, _)| k.clone()).collect()), _ => panic!(\"keys() expects dict\") }" % obj
        if name == "values":
            return "match &(%s) { Val::Dict(d) => pano_list(d.borrow().iter().map(|(_, v)| v.clone()).collect()), _ => panic!(\"values() expects dict\") }" % obj
        if name == "items":
            return "match &(%s) { Val::Dict(d) => pano_list(d.borrow().iter().map(|(k, v)| pano_list(vec![k.clone(), v.clone()])).collect()), _ => panic!(\"items() expects dict\") }" % obj
        if name in ("push", "append") and len(args) == 1:
            return "pano_push(&(%s), %s)" % (obj, args[0])
        if name == "pop":
            return "pano_pop(&(%s), &[%s])" % (obj, ", ".join(args))
        if name == "slice":
            return "pano_slice(&(%s), &[%s])" % (obj, ", ".join(args))
        if name == "split":
            return "pano_split(&(%s), &[%s])" % (obj, ", ".join(args))
        if name == "join":
            return "pano_join(&(%s), &(%s))" % (obj, args[0] if args else 'Val::Str("".to_string())')
        if name == "replace" and len(args) == 2:
            return "Val::Str(pano_to_str(&(%s)).replace(&pano_to_str(&(%s)), &pano_to_str(&(%s))))" % (obj, args[0], args[1])
        if name == "index_of":
            return "pano_index_of(&(%s), &[%s])" % (obj, ", ".join(args))
        if name == "remove" and len(args) == 1:
            return "pano_remove(&(%s), &(%s))" % (obj, args[0])
        if name == "reverse" and not args:
            return "pano_reverse(&(%s))" % obj
        if name == "sort" and not args:
            return "pano_sort(&(%s))" % obj
        if name == "clear" and not args:
            return "pano_clear(&(%s))" % obj
        raise PortError("Rust has no mapping for the method `%s`" % name, construct="method call")


BACKEND = RustBackend()
