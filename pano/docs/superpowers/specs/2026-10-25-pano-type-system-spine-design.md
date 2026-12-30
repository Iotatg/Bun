# Pano Language — Type-System Spine Design (Phases 17–21)

**Date:** 2026-10-25
**Status:** Approved
**Scope:** Close the type-system gap versus Rust without abandoning Pano's own rules.

This document is the normative specification for Phases 17–21. Every rule has a
golden-corpus test. Every engine (tree, stack VM, register VM, C backend) and
both front ends (Python, `selfhost/*.pn`) must agree byte-for-byte.

---

## 0. Decision table

| Phase | Surface | What it is | What it is not |
|-------|---------|------------|----------------|
| 17 | `struct` + `impl` + field access | Value types with methods | Classes, inheritance, `self` as a keyword outside methods |
| 18 | `protocol` | Structural interface, compile-time when types are known | Rust traits with associated types, coherence, orphan rules |
| 19 | Generics `<T>` + bounds | Monomorphised at known call sites | Boxed trait objects, const generics, GATs |
| 20 | `Result` + `?` | Dict protocol `{"ok":v}` / `{"err":e}` plus early return | Replacing exceptions; exceptions stay |
| 21 | `enum` + match extension | Tagged union, "a model is data" | Class patterns (still deferred) |

Out of this round (Phases 22+): move/borrow checker, `unsafe`, async, channels,
atomics, iterators protocol, formatter/linter/LSP, packaging, WASM/JIT.

---

## 1. Design rules (from Pano itself)

1. One semantic rule per concept, stated once.
2. Every rule has a test in `tests/golden/`.
3. Every deviation is a bug.
4. The tree-walker is the differential oracle. VM, register VM and C backend
   must produce identical bytes and identical errors.
5. The self-hosted front end (`selfhost/*.pn`) must reproduce the Python front
   end's output exactly.
6. The C backend refuses unsupported constructs **by name**.
7. Composition over inheritance. No `class`, no `extends`.
8. `let` is immutable; `var` is mutable. The checker already enforces this.
9. "A model is data": structs, enums and Results are plain values with a
   discriminant, not class instances.
10. Zero-config. No build step. No central registry.

---

## 2. Phase 17 — `struct` + `impl` + field access

### 2.1 Syntax

```pano
struct Point {
    var x: float
    var y: float
}

impl Point {
    fn new(x: float, y: float) -> Point {
        return Point(x, y)
    }
    fn norm(self) -> float {
        return (self.x * self.x + self.y * self.y)
    }
    fn bump(self, by: float) {
        self.x = self.x + by
    }
}

var p = Point(3.0, 4.0)
print(p.x)
print(p.norm())
p.bump(1.0)
```

Field declarations follow the `let`/`var` rule of the language: `var` fields
are writable, `let` fields are not. A field without `let`/`var` defaults to
`var`. Type annotations are optional (gradual typing). Default values are
allowed: `var x: float = 0.0`.

Constructor: `Point(3.0, 4.0)` is a call whose callee is the struct name.
Arguments are positional, in field-declaration order. Keyword arguments are
not supported in this phase.

### 2.2 Semantics

1. **Value type.** Assignment and argument passing **copy** a struct
   (recursive copy of nested structs; other values are shared as today).
2. **Method call borrows the receiver.** `p.bump(1.0)` passes `p` by
   reference, so mutations are visible on `p`. A plain function call
   `f(p)` copies.
3. **`self` is the first parameter** of an impl method. It is bound to the
   receiver. Its type is the impl's struct. `self` is not a keyword outside
   methods; using it as an identifier elsewhere is allowed.
4. **`let` bindings cannot be mutated through methods.** If a method assigns
   to `self.<field>`, the checker marks it mutating. A mutating method call
   on a `let` binding is an error. This reuses the existing `let`/`var`
   immutability rule; there is no `mutating` keyword.
5. **Field access** `p.x` is a new expression form (today `.` only parses a
   method call that requires `(`). Assignment `p.x = 1.0` is an
   `AssignStmt` whose target is an `Attribute`.
6. Unknown fields, unknown methods, and assigning to a `let` field are
   checker errors when the receiver's type is known; otherwise they are
   runtime errors.
7. Two structs with the same field names are distinct types.
8. `impl` may appear after the `struct` it names, including in a later
   statement of the same module. Multiple `impl` blocks for one struct
   merge. An `impl` for an unknown type is a checker error.
9. Static methods (no `self` parameter) are called as `Point.new(1.0, 2.0)`
   — a method call whose receiver is the struct type itself, represented as
   a type value. In this phase, the constructor `Point(...)` is the only
   static call form required; named static methods are called as
   `Point.new(...)` where `Point` in expression position evaluates to a
   type object.

### 2.3 AST

New nodes in `pano/ast.py`:

```
StructField  name, type_ann, mutable, default, line, col
StructDecl   name, fields, line, col
ImplDecl     type_name, methods (list of FnDecl), line, col
Attribute    object, name, line, col
```

`AssignStmt.target` may be an `Attribute`. `FnDecl` is reused for impl
methods; the first parameter named `self` is the receiver.

### 2.4 Lexer / tokens

New keywords in `pano/lexer.py` `KEYWORDS` and `pano/tokens.py` `TokenType`:

- `STRUCT = "STRUCT"`
- `IMPL = "IMPL"`

Mirrored in `selfhost/lexer.pn`.

`DOT` already exists. Parser change: after `.` + `IDENT`, if the next token
is `LPAREN` emit `MethodCall`; otherwise emit `Attribute`.

### 2.5 Parser

- `_statement` dispatches `STRUCT` → `_struct_decl`, `IMPL` → `_impl_decl`.
- `_struct_decl`: `struct Name { (let|var)? name (: type)? (= expr)? ,? }*`
- `_impl_decl`: `impl Name { fn ... }*`
- Postfix `.`: look ahead one token after the identifier.

### 2.6 Checker

- `_collect_functions` also collects `StructDecl` names into the scope as
  type `struct` (the type of the constructor) and records the field table
  on the checker (`self.structs[name] = fields`).
- `ImplDecl` methods are recorded in `self.impls[type_name][method] = FnDecl`.
  A method that contains an `AssignStmt` whose target is `self.<field>` is
  marked `mutating = True`.
- `Attribute` expression: if the object's type is a known struct, the field
  must exist; the expression's type is the field's `type_ann` or `any`.
- `AssignStmt` to an `Attribute`: the field must exist and be `mutable`;
  the object's binding, if it is an identifier, must itself be mutable.
- `MethodCall` on a known struct: look up the method in `self.impls`; check
  arity and argument types as for a function; if the method is mutating,
  the receiver binding must be mutable.
- Constructor call `Point(...)`: if the callee is a known struct name,
  check arity against field count and argument types against field types.

### 2.7 Runtime value

`pano/values.py`:

```
class PanoStruct:
    type_name: str
    fields: dict          # name -> value
    field_order: list     # declaration order
```

`copy_struct(value)` recursively copies nested `PanoStruct`s and returns a
new `PanoStruct`. Other values are shared (Pano's existing sharing model).

`ops.type_name` reports the struct's `type_name` (not `"PanoStruct"`).

`ops._resolve_method` grows a branch:

```
elif isinstance(receiver, PanoStruct):
    table = STRUCT_METHODS.get(receiver.type_name, {})
    name = receiver.type_name
```

`STRUCT_METHODS` is a module-level dict `{type_name: {method: handler}}`
populated when an `impl` is executed. A handler is a `PanoFunction` whose
first parameter is the receiver.

The dispatch cache key for structs is `(receiver.type_name, method)`, not
`(type(receiver), method)`, so distinct struct types do not collide.

### 2.8 Copying

Copy on:

- `DEFINE_NAME` / `STORE_NAME` of a `PanoStruct`
- argument passing into a non-method call
- `return` of a `PanoStruct`

Do **not** copy on:

- method-call receiver
- field read (`GET_FIELD` returns the field value as-is; nested structs
  are shared until assigned)

### 2.9 Stack opcodes

New opcodes, following the existing `(op, arg, line, col)` convention:

| Opcode | Arg | Stack effect |
|--------|-----|--------------|
| `MAKE_STRUCT` | `(type_name, field_names)` | pops `len(field_names)` values, pushes struct |
| `GET_FIELD` | `field_name` | pops object, pushes field |
| `SET_FIELD` | `field_name` | pops value, pops object, stores, pushes nothing |
| `REGISTER_IMPL` | `(type_name, method_name, code_object)` | records the method |

`OP_METHOD_CALL` is unchanged. The receiver of a method call is not copied.

`AssignStmt` whose target is `Attribute` compiles to: compile object,
compile value, `SET_FIELD`.

Constructor `Point(a, b)` compiles to: compile args in field order,
`MAKE_STRUCT ("Point", ["x", "y"])`.

### 2.10 Register IR (`pano/regcode.py`)

```
MAKE_STRUCT   ("slot", "pool", "count")   # dest, type_name, N fields
GET_FIELD     ("slot", "slot", "pool")    # dest, object, field_name
SET_FIELD     ("slot", "slot", "pool")    # object, value, field_name
REGISTER_IMPL ("pool", "pool", "pool")    # type, method, code (executed at load)
```

Verifier: pool indices in range; slots non-negative; `count` ≤ 64.

### 2.11 C backend + `c_runtime.h`

New tag `PANO_STRUCT`. `PanoObj` reuses `name` (the type name), `keys` (field
names as interned strings), `values` (field values), `count`.

```
PanoValue pano_struct_new(const char *type, const char **names, PanoValue *vals, int n);
PanoValue pano_get_field(PanoValue obj, const char *name);
void     pano_set_field(PanoValue obj, const char *name, PanoValue value);
PanoValue pano_copy_struct(PanoValue obj);
```

Method dispatch in `pano_method_call`: if `tag == PANO_STRUCT`, look up
`(obj->name, method)` in a static table the emitter writes per `impl`.
Each impl method is emitted as a `PanoFn`. The receiver is `args[0]`.

Copying: `pano_env_set` / argument binding copy a `PANO_STRUCT`. Method
dispatch does not.

Unsupported in this phase under the C backend: none of the new opcodes.
`REGISTER_IMPL` is a compile-time action of the emitter, not a runtime
opcode in C (the table is static).

### 2.12 Self-hosted front end

`selfhost/lexer.pn`: add `struct`, `impl` to the keyword table.
`selfhost/parser.pn`: `_struct_decl`, `_impl_decl`, attribute vs method
call on `.`.
`selfhost/checker.pn`: same rules as the Python checker, including
mutating-method-on-`let`.
`selfhost/compiler.pn`: emit `MAKE_STRUCT`, `GET_FIELD`, `SET_FIELD`,
`REGISTER_IMPL`.

Parity tests in `tests/test_selfhost.py` cover the new golden programs.

### 2.13 Tests

Golden corpus:

- `tests/golden/struct_basic.pn` — construct, field read, print
- `tests/golden/struct_method.pn` — impl method, `self` field read
- `tests/golden/struct_mutate.pn` — mutating method on `var`
- `tests/golden/struct_copy.pn` — assignment copies; mutation of copy
  does not affect original
- `tests/golden/struct_static.pn` — `Point.new(...)` if implemented;
  otherwise constructor only

Checker tests (`tests/test_struct.py`):

- mutating method on `let` → error
- unknown field → error
- assign to `let` field → error
- wrong constructor arity → error
- `impl` of unknown type → error

All four engines plus `--front-end pano` must agree.

### 2.14 Documentation

`pano/docs.py` entries for `struct`, `impl`, field access, constructor.
Regenerate `selfhost/docs.pn` with `python3 tools/gen_docs.py`.
README roadmap: Phase 17 DONE.

---

## 3. Phase 18 — `protocol`

```pano
protocol Shape {
    fn area(self) -> float
}

impl Circle {
    fn area(self) -> float { return 3.14159 * self.r * self.r }
}

fn show(s: Shape) {
    print(s.area())
}
```

A protocol is a set of method signatures. A value satisfies it if it has
every listed method. Satisfaction is structural (no `impl Shape for T`).

Checker: a parameter annotated `Shape` accepts any known struct whose
`impl` provides those methods, and `any`. At a call site with a known
struct type, missing methods are a compile-time error. At a call site
with `any`, the existing runtime `unknown method` error applies.

A protocol is not a value. Using a protocol name as an expression is a
checker error.

New AST: `ProtocolDecl` (name, methods: list of signatures). A signature
is a `FnDecl` with an empty body.

Lexer keyword: `protocol`.

No new opcodes. The checker is the whole feature. Runtime is unchanged.

Tests: a golden program that calls `show(Circle(1.0))`; a checker test
that `show(Point(1.0, 2.0))` fails if `Point` has no `area`.

---

## 4. Phase 19 — generics

```pano
fn identity<T>(value: T) -> T {
    return value
}

fn map<T>(xs: list<T>, f: fn) -> list<T> {
    var out = []
    for x in xs { out.push(f(x)) }
    return out
}

fn sum<T: Num>(xs: list<T>) -> T {
    var total = 0
    for x in xs { total = total + x }
    return total
}
```

Type parameters live on `FnDecl` (`type_params: list[TypeParam]`) and,
later, on `StructDecl`. A `TypeParam` is `{name, bound}` where `bound` is
one of `Num`, `Ord`, `Eq`, `Hash`, `Show`, or none.

**Erasure, not monomorphisation.** The type parameters live in the checker
only. The register code and the C backend carry no type information, so a
clone per type would be byte for byte the same code; the copies would cost
time and size and would buy nothing. Instead the runtime keeps one shared
function and the checker gives the call its concrete type. The phase adds no
opcode and leaves the tree engine, the stack VM, the register VM and the C
backend unchanged.

The body of a function with type parameters is checked **once**, on its own:
the checker does not walk the program once per type. A type parameter is a
type inside the function, and a value of a type parameter is assignable to a
type parameter target when the source satisfies the bound.

**The surface of the type arguments.** A type argument is a plain type, a
type variable, or `list<T>`. One level only: `fn(T) -> U` as a type
argument and the nested generics (`list<list<T>>`) are deferred to a later
phase. One level also keeps the `>>` of the nested generics out of the
lexer, so the lexer does not change.

Bounds: `T: Num` means the concrete type must be `int` or `float`. `Ord`
means `int`, `float` or `string`. `Eq` means any type that `==` accepts.
`Hash` means `int`, `float`, `string`, `bool`. `Show` means anything
`str()` accepts (everything). A failed bound is a checker error.

No lifetime parameters. No const generics.

Tests: `identity(1)` prints `1`; `map([1, 2], fn(x) { return x * 2 })`
prints `[2, 4]`; `sum(["a"])` is a checker error (`string` is not `Num`).

---

## 5. Phase 20 — `Result` + `?`

`result` is a **named type**, so the checker knows it and the program may
write it as the type of a parameter, of a field or of a variable. It is
still a dict under the hood, consistent with "a model is data":

```
Ok(value)  => {"ok": value}
Err(error) => {"err": error}
```

Builtins `Ok` and `Err`. `is_ok(r)` / `is_err(r)` are functions, not
methods, so they do not collide with user methods. The `ok` key wins when
both keys are there.

The postfix operator `?`:

```pano
fn parse(s: string) -> result {
    let n = int_or_err(s)?
    return Ok(n * 2)
}
```

`expr?` evaluates `expr`. If the value has an `"ok"` key, the expression
yields that value. If it has an `"err"` key, the enclosing function
returns the Result unchanged. If it has neither, a runtime error.

Checker (the design was tightened against the first sketch, which left
the return type alone):

- `?` is only legal inside a function: `the '?' operator is only allowed
  inside a function`.
- The enclosing function has to return a `result` (or leave the type
  unknown): `the '?' operator needs a function that returns 'result'`.
- A value whose type is known and is not a `result` is an error:
  `cannot use '?' on a value of type '<type>'`. A value of type `any` or
  `dict` is left to the runtime.

Lexer: `?` after an expression. Token: reuse `BANG` is wrong; the token is
`QUESTION = "QUESTION"`, parsed as a postfix in the parser.

Stack opcode: `UNWRAP_OR_RETURN` (pops a Result, pushes the `ok` value
or returns the Result from the current function). The tree engine raises
a `ReturnSignal` with the Result instead. The register machine has the
same instruction, and the C backend emits `pano_unwrap_result`.

Tests: a successful `?` chain; an `Err` that propagates; `?` on a non-Result
is a runtime error.

| file | change |
|------|--------|
| `pano/tokens.py`, `pano/lexer.py` | `QUESTION` |
| `pano/ast.py`, `pano/parser.py` | the `Unwrap` node |
| `pano/types.py` | `RESULT`, the signatures of `Ok`, `Err`, `is_ok`, `is_err` |
| `pano/checker.py` | `check_unwrap` |
| `pano/ops.py` | `unwrap_result` |
| `pano/builtins.py` | `Ok`, `Err`, `is_ok`, `is_err` |
| `pano/interpreter.py` | the tree walker |
| `pano/compiler.py`, `pano/vm.py` | `UNWRAP_OR_RETURN` |
| `pano/regcode.py`, `pano/regcompile.py`, `pano/regvm.py` | the register instruction |
| `pano/cbackend.py`, `lib/pano/c_runtime.h` | the C emission and the runtime |
| `selfhost/lexer.pn`, `selfhost/parser.pn` | the `?` and the `Unwrap` node |
| `selfhost/checker.pn` | `check_unwrap`, the `result` type |
| `selfhost/compiler.pn` | the `UNWRAP_OR_RETURN` instruction |
| `pano/docs.py`, `selfhost/docs.pn` | the entries |
| `tests/golden/result_question.pn` | the corpus |
| `tests/test_result.py` | checker + engine tests |
| `README.md` | the section and the roadmap |

---

## 6. Phase 21 — `enum` + match extension

```pano
enum Color { Red, Green, Blue }
enum Shape { Circle(float), Rect(float, float) }

let c = Color.Red
let s = Shape.Circle(2.0)

match s {
    Shape.Circle(r) => r * r,
    Shape.Rect(w, h) => w * h,
    _ => 0,
}
```

An enum value is a tagged dict: `{"kind": "Circle", "fields": [2.0]}`.
Variant construction `Shape.Circle(2.0)` is a call whose callee is an
attribute of the enum type object.

`match` already supports literal, wildcard, binding, type, range, list,
dict and or-patterns (`pano/patterns.py`). This phase adds:

- enum variant pattern `Shape.Circle(r)` — matches `kind == "Circle"` and
  unpacks `fields` into the bindings
- nested patterns
- `@binding` (`n @ Shape.Circle(_)`)

Class patterns remain deferred.

Lexer keyword: `enum`.

AST: `EnumDecl` (name, variants: list of `EnumVariant(name, types)`).

No new runtime type: an enum value is a dict. The checker knows the
enum's variants so `Color.Yellow` is a compile-time error.

Tests: construct, match a unit variant, match a tuple variant, unknown
variant is a checker error.

---

## 7. File map (Phase 17)

Touched files, in pipeline order:

| File | Change |
|------|--------|
| `pano/tokens.py` | `STRUCT`, `IMPL` |
| `pano/lexer.py` | keywords |
| `pano/ast.py` | `StructField`, `StructDecl`, `ImplDecl`, `Attribute` |
| `pano/parser.py` | `_struct_decl`, `_impl_decl`, attribute vs method |
| `pano/types.py` | `STRUCT = "struct"` in `TYPE_NAMES` |
| `pano/checker.py` | collect structs/impls, field/method/mutability rules |
| `pano/values.py` | `PanoStruct`, `copy_struct` |
| `pano/ops.py` | `_resolve_method` branch, `type_name`, copy on bind |
| `pano/compiler.py` | `MAKE_STRUCT`, `GET_FIELD`, `SET_FIELD`, `REGISTER_IMPL` |
| `pano/interpreter.py` | tree-walker for new nodes |
| `pano/vm.py` | stack VM handlers |
| `pano/regcode.py` | opcodes + `OPERANDS` |
| `pano/regcompile.py` | registerizer |
| `pano/regverify.py` | verifier |
| `pano/regvm.py` | register VM handlers |
| `pano/cbackend.py` | C emission |
| `lib/pano/c_runtime.h` | `PANO_STRUCT`, helpers |
| `selfhost/lexer.pn` | keywords |
| `selfhost/parser.pn` | parse |
| `selfhost/checker.pn` | check |
| `selfhost/compiler.pn` | emit |
| `pano/docs.py` | entries |
| `selfhost/docs.pn` | regenerated |
| `tests/golden/struct_*.pn` | corpus |
| `tests/test_struct.py` | checker + engine tests |
| `README.md` | roadmap |

---

## 8. Verification contract

For every new golden program:

```
python3 -m pano --engine tree   tests/golden/struct_basic.pn
python3 -m pano --engine vm     tests/golden/struct_basic.pn
python3 -m pano --engine register tests/golden/struct_basic.pn
python3 -m pano --engine c      tests/golden/struct_basic.pn
python3 -m pano --front-end pano tests/golden/struct_basic.pn
```

All five print the same bytes as `tests/golden/struct_basic.out`.

`python3 -m pano test` includes the new files.
`python3 -m pytest tests/test_struct.py -v` is green.
`python3 -m pytest tests/test_selfhost.py -k struct -v` is green.

Existing 37 golden programs and the 1,453 pytest tests must still pass.
Startup-budget tests may remain environment-dependent.

---

## 9. Risks

| Risk | Mitigation |
|------|------------|
| Copy-on-assign vs method-borrow is easy to get wrong in the C backend | One golden program (`struct_copy.pn`) is the oracle; the C backend must match it |
| Dispatch-cache collision across struct types | Cache key includes `type_name` |
| Self-hosted front end lag | Parity tests; Python front end ships first, selfhost in the same phase |
| C backend `PanoObj` field packing | Reuse `name`/`keys`/`values`; do not grow the struct in this phase |
| Gradual typing makes constructor arity the only hard check | Document; Phase 19 tightens this via generics |

---

## 10. What would make this fail

- Implementing structs as Python classes with inheritance. Rejected.
- Adding lifetime annotations. Rejected in this round.
- Making `self` a keyword. Rejected; it is an ordinary parameter name.
- Skipping the C backend or the self-hosted front end. The contract forbids it.
- Claiming "Rust-level memory safety" from this spine alone. Phases 17–21
  give types, not a borrow checker. That claim waits for Phase 22.
