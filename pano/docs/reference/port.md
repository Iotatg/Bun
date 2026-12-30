# Setu — porting a program between languages

Status: normative for `pano port`. The executable form is
`pano/port/` (one module per language, `ir.py` in the middle) and
`tests/test_port.py` enforces every claim on this page by running the
output of each backend in its own toolchain.

## 1. The problem, stated plainly

A language that cannot leave its own ecosystem is a language a team cannot
adopt: the code they already have is the cost of switching. And a language
that cannot be read *into* is a language nobody can try without rewriting
something first. `pano port` answers both directions with one representation
in the middle, so *n* languages cost *n* files, not *n × n* translators.

```console
$ pano port to python examples/hello.pn -o hello.py
examples/hello.pn -> hello.py (34 lines)

$ pano port from go examples/port/fib.go -o fib.pn
examples/port/fib.go -> fib.pn (16 lines)

$ pano port check examples/port/fib.pn --run
target        lines      toolchain       result
------------  ---------  --------------  --------------------
pano           11         pano             reference
python        21         python3         same output
javascript    26         node            same output
typescript    26         node            same output
ruby          ...
```

The third command is the one that matters: it translates the program into
every target, runs each one with its own toolchain, and compares the
output with Pano's. A translator that is not executed is a translator that
is wrong in a way nobody notices until a user does.

## 2. One representation, two translations

`pano/port/ir.py` is the whole contract. It holds values, bindings,
arithmetic, the three control-flow forms, functions and the function
values, calls, indexing, a formatted string, a choice (`cond`), a type
with methods (`class`), and the two exception forms (`try`, `throw`) —
and nothing else.

```
   Python ─┐                      ┌─→ Python
JavaScript ┼─→ IR (JSON nodes) ───┼─→ JavaScript, TypeScript
      Go ─┤                      ├─→ Ruby, PHP, Lua
     Pano ─┤                      ├─→ Go, Java
   JSON ─┤                       └─→ Pano
    CSV ─┘
```

A node is a dictionary with a `k`, which is why the representation
survives `json.dumps` unchanged and why `pano port ir app.pn` can print it:

```json
{"k": "fn", "name": "fib", "params": [{"name": "n", "default": null}],
 "body": [{"k": "if", "cond": {"k": "bin", "op": "<", ...}}]}
```

**A refusal is data.** A construct the core cannot hold raises
`PortError` with the line, the construct and the file, and the tree porter
records it rather than dropping the statement:

```
lib/unsupported.pn  refused  -  -  line 2: a `TryStmt` statement is not in the port core
```

## 3. What each side reads and writes

| Direction | Language | How it is read |
|---|---|---|
| from | `pano` | Pano's own parser — the port is of the program, not of its text |
| from | `python` | the `ast` module |
| from | `javascript` | a tokenizer and a precedence-climbing parser |
| from | `typescript` | the same, after the annotations are dropped; modules, classes, `try`/`throw`, `switch`, `do`, arrow functions and conditional expressions are read as their own nodes |
| from | `go` | a hand-written reader for `func`, `var`/`:=`, `if`, `for`, `fmt.Println` |
| from | `json` | `json.loads`, as one exported binding |
| from | `csv` | `csv.reader`, as a list of dictionaries |

| To | Extension | Runtime used by `pano port check --run` |
|---|---|---|
| `pano` | `.pn` | `pano` (the reference) |
| `python` | `.py` | `python3` |
| `javascript` | `.js` | `node` |
| `typescript` | `.ts` | `node --experimental-strip-types` |
| `ruby` | `.rb` | `ruby` |
| `php` | `.php` | `php` |
| `lua` | `.lua` | `lua` |
| `go` | `.go` | `go run` |
| `java` | `.java` | `java` (single-file source launch) |

C is not in the table because Pano already compiles itself to C: `pano
--engine c app.pn` is the C backend, and it is held to the same golden
corpus as the other engines. Rust is not in the table yet; §7 says what
adding it costs.

## 4. The five places the languages disagree

Every backend answers these five questions the way Pano answers them, and
the prelude of that backend is the answer written in that language.

| Question | Pano | Who differs | What the port does |
|---|---|---|---|
| `7 / 2`, `-7 / 2` | `3`, `-4` (floor) | JavaScript, PHP, Lua divide in floating point; Go and Java truncate | a `div` helper in every target |
| `-7 % 3` | `2` (sign of the divisor) | JavaScript, PHP take the sign of the dividend | a `mod` helper |
| `if []`, `if ""`, `if 0` | false, false, false | JavaScript: `[]` is true. Ruby: `0` and `""` are true. Lua: `0` is true | a `truthy` helper |
| `[1,2] == [1,2]` | true (structural) | JavaScript, Lua compare identity | an `eq` helper |
| `print([1, "a"])` | `[1, a]` | Python quotes strings inside a list; JavaScript prints `1,a` | a `to_str` helper in every target |

Two more, without a helper because no target can be fooled:

- **Lua indexes from 1.** A list is a table behind a metatable that adds
  one on the way in and out, so `xs[0]` in the port is `xs[0]` in the
  source.
- **PHP concatenates with `.`.** `+` goes through `__add`, which adds two
  numbers and concatenates anything else.

**One thing cannot be fixed.** JavaScript has a single number type, so a
Pano `float` that happens to be integral (`2.0`) prints as `2` in
JavaScript and TypeScript. The porter narrows it where it can — a float
literal on either side of `/` makes the division a real division — and the
rest is in §6.

## 5. What is refused, and why refusing is the feature

The core is deliberately small. These are refused by name, with a line:

| Refused | Why it is not in the core |
|---|---|
| `try`/`catch` **in a target that has no exception** | the exception model is not one model across the targets |
| `struct`, `impl`, `protocol`, inheritance | a type system does not survive a translation to a language without one; a `class` that only Pano-shaped targets can hold is refused in the others by name |
| comprehensions, generators | they hide a loop; a port that guesses where it ends is worse than one that says no |
| `match` | pattern semantics differ in every language that has it |
| `with`, `defer`, `go`, `select` | resource and concurrency models are the language, not a detail |
| keyword arguments, default-by-name | call conventions are not shared |
| `assert` | the failure mode (which exception, which exit code) differs |
| bitwise operators | `int` width differs (Pano is 64-bit signed, JavaScript 32-bit) |

A refusal is not a failure of the port; it is the port telling the truth.
The alternative — translating `try` into something that almost works — is
how a migration loses a day per file.

## 6. The honest limits

- **Idiom.** The output is a faithful first draft, not idiomatic code. Go
  and Java get one boxed type (`any` / `Object`) and a prelude, because
  inferring types across a dynamic program is a different project.
- **JavaScript numbers.** §4, last paragraph.
- **Lua dictionaries** print in sorted key order, because a Lua table has
  no order to preserve. Pano prints insertion order.
- **Modules.** `import "pano:kit/json" as json` becomes `import json` in
  Python and `JSON` in JavaScript for the ten modules in
  `pano/port/mapping.py`; `json.encode` and `json.decode` become
  `json.dumps` / `json.loads`. Anything else is a comment and a line in
  the report.
- **Java is one class named `Main`.** Run it with `java File.java` (the
  single-file source launcher), or rename the class to match the file
  before `javac`.
- **A project is not a build system.** `pano port repo` writes files and a
  report; it does not write a `package.json`, a `go.mod` or a `Makefile`.
- **A package is not a module.** Pano has no `npm` and no promise. An import
  of `effect`, `react`, `node:fs` or `bun:test` is refused by name, because
  there is nothing on the other side to import; a workspace package
  (`@scope/name`) is the one exception, and becomes the relative path of
  the ported file that holds it.
- **A class is a struct, and a struct is not a map.** `this.x` becomes
  `self.x` because Pano's struct has fields; `obj.x` stays `obj["x"]`
  because the reader does not know whether `obj` is a struct or a
  dictionary, and a dictionary has no fields. A class that is exported to
  another module is refused: Pano's `export` precedes only `fn`, `let` and
  `var`.
- **A numeric key is not a string key.** `slate[900]` in JavaScript reads
  the property `"900"`; in Pano a dictionary is keyed by strings. A literal
  numeric index is written as `__pano_index(obj, 900)`, which indexes an
  array, string or bytes by position and a dictionary by `str(900)`; a
  computed numeric index is still written as it was written.
- **A dictionary can carry its own methods.** A function stored under a
  key is called by `obj.key(...)` before the dictionary's built-in method
  of that name. An object-literal method (`{ set(k, v) { ... } }`) is
  written as `__method(fn (self, k, v) { ... })`, so `this` inside the body
  reads and writes the dictionary's keys. The runtime implements the
  `effect` namespace as such objects. A JavaScript object whose behaviour
  lives behind a builtin class still needs a Pano `struct` and `impl`; the
  compatibility module provides the ones a project calls (`Schema`,
  `Effect`, `Context`, `Ref`, ...).
- **`async` is a concurrency model, not a keyword.** `await f()` has no
  meaning where there is no promise, so the lowering to `f()` is off by
  default and `--lower-async` turns it on for a migration that has decided
  the order of effects does not matter.

## 7. Adding a language

A target is one file, `pano/port/backends/<name>.py`, with a class that
says what the language's syntax is and a prelude that says what Pano's
semantics are in it. The eight existing backends are 150–700 lines each,
prelude included; `test_a_target_is_one_file_of_a_reasonable_size` fails
if one grows past 750.

```python
class MyBackend(Backend):
    name = "mylang"
    extension = ".my"
    label = "My Language"

    def emit(self, program, options=None): ...
    def stmt(self, writer, node): ...     # one branch per statement kind
    def expr(self, node, parent=0): ...   # one branch per expression kind
```

A source language is one file, `pano/port/frontends/<name>_front.py`, with
`read(text, filename) -> [statement]`. Then add the name to
`backends/__init__.py` or `frontends/__init__.py`, add a runner to
`pano/port/cli.py` if the toolchain can be executed here, and
`pano port check --run` will start holding it to the same output as Pano.

## 8. What is verified

`tests/test_port.py` runs 52 checks, and the ones that matter execute
code:

- four source languages (`pano`, `python`, `javascript`, `go`) produce one
  program whose output is compared with Pano's, byte for byte;
- one program is translated into all eight targets, each is run in its own
  toolchain, and every output is compared with Pano's;
- `-7 / 2`, `-7 % 3`, `7 % 3`, `7 / 2` are checked in seven languages;
- a refused construct names itself and its line, and does not stop the
  tree;
- a ported project (`tests/fixtures/port_project`) is run with `python3`
  and prints what the Pano original prints;
- the representation survives JSON unchanged, and Pano → IR → Pano → IR is
  the same IR;
- a TypeScript module imports what another exports, and the pair runs;
- a class becomes a `struct` and an `impl`, and its methods run;
- `try`/`throw`/`finally`, a conditional expression, a `switch` over
  literals, an arrow function and a name that is a Pano word are each
  translated and run;
- a string that contains `as` or `:` is not mistaken for a type, a numeric
  key reads a string-keyed object, `slice` and `indexOf` keep the
  JavaScript arity, a generic mapped type and a nested declaration strip,
  a `Set` becomes a Pano set, a `return` at end of line returns nothing,
  and `toLocaleString` groups digits;
- an object literal method becomes `__method(fn (self, ...) ...)` and its
  `this` fields work when the method is called through the dictionary;
- an exported class is a constructor function another module imports and
  constructs, and named and wildcard re-exports carry names across three
  files;
- a TypeScript module imports `Effect`, `Schema` and `pipe` from `effect`,
  runs `Effect.gen` with `yield*`, pipes a `map`, catches a failure and
  decodes a `Schema.Struct` with the compatibility runtime;
- `Symbol.for("name")` is a stable key, and `Number.isInteger` and
  `Number.MAX_SAFE_INTEGER` keep their meanings.

## 9. At the scale of the toolkit

The toolkit from 0.11.0 is the largest thing in the repository, so it is
the honest test of the tree porter:

```console
$ time pano port repo lib/pano/kit --to python
1016 files: 360 ported, 656 refused, 0 skipped
2449 statements, 29396 nodes in the files that ported
real    0m2.0s
```

Two seconds for 1016 files, and the 360 that ported are real modules: the
`geom` family ports 12 of 15 files, and `python3 -c "import point;
point.distance(0, 0, 3, 4)"` answers `5.0`, the same as Pano.

The 656 refusals are dominated by three calls, not by three hundred
problems: `g.need_number` (325 files), `g.fail` (113) and `g.need_int`
(90) — the guard module every generated module opens with. Teaching the
mapping table those three names is one file and would move the number
past 800; leaving them refused is what the report is for.

## 10. At the scale of a real project: magnitude

The toolkit is written in Pano, so it is the easy case: every construct in
it is one the core was built from. The hard case is a project written for
another ecosystem, and the one this section measures is
[`magnitudedev/magnitude`](https://github.com/magnitudedev/magnitude) — a
TypeScript monorepo of 1,878 `.ts`/`.tsx` files across 37 packages, a CLI,
a desktop app and a web app, with a 1,573-file Rust inference server beside
it.

```console
$ pano port repo ~/work/magnitude --from typescript --to pano \
      --out magnitude-pano --lower-async
1878 files: 188 ported, 1690 refused, 0 skipped
829 statements, 12091 nodes in the files that ported
```

| 0.13.1 | 0.14.0 |
|---:|---:|
| 80 ported | **188** |
| 35 modules load | **93** |
| 35 non-empty modules run | **65** |
| 0 self errors | **0** |

Of the 188, 28 are modules that hold only types: their correct port is an
empty file, and counting them as coverage would be flattery. 160 carry
statements. 93 of the 188 load under Pano; 65 of the 160 non-empty modules
load and run, the other 95 fail at load only because a module they import
(`./helpers`, `../sdk`, a package outside the compatibility layer) was
itself refused. **0 fail on their own text.** The gain from 80 to 188 is
the compatibility layer: `effect` imports no longer refuse a file, and
the runtime supplies the names those files call.

The 1,690 refusals are still a handful of causes, not 1,690 problems:

| Refusal | Files | What it means |
|---|---:|---|
| a package import | 752 | `vitest` (267), `@effect/platform` (85), `bun:test` (46), `@effect/platform-bun` (35), `node:*`, React and other packages — runtimes outside `pano:compat/effect` |
| a regular expression | 322 | `/…/` has no Pano literal; the core has no pattern node |
| class inheritance | 81 | `class X extends Y` is not in the core |
| `\|` in a type, `>` / `...` tokens, other syntax | ~180 | syntax the line-based TypeScript reader does not cover yet |
| a spread property | 47 | `{ ...a, b: 1 }` has no node |
| a destructured parameter or pattern | 54 | `const { a, b } = x` and `({ a }) => …` have no node |
| `??` / `?.` | 43 | nullish coalescing and optional chaining are refused by name |
| `typeof`, `process.platform`, other host objects | ~40 | Pano has no host table to ask |
| a default import | 15 | `import x from "./y"` is refused by name |
| the rest | ~180 | an exported declaration, a computed key, a `new` over an expression, a wildcard re-export whose module did not port |

Two numbers bound the work, and both moved:

- **188** files port as they stand, and **93** load. The remaining distance
  is mostly packages that are not a runtime Pano has (`vitest`, React,
  `@effect/platform`) and syntax the reader has not learned (regular
  expressions, destructuring, spread).
- The `effect` runtime is now a real implementation in Pano, not a stub:
  values, failure, `Effect.gen` over Pano generators, `Schema` constructors
  and decoders, `Option`, `Either`, `Context`, `Layer`, `Ref`, `Queue`,
  `PubSub`, `HashMap`, `Chunk`, `Duration`, `Data` and the rest of the
  names a module imports. Concurrency is synchronous and schedules are
  eager; §11 says what that means.

What the run did prove is that the constructs a real project is written
from — modules, classes, `try`, `switch`, arrow functions, template
strings, optional parameters, `Math`, `JSON`, `Date.now`, `process.env` —
now cross the boundary, and that each crossing is executed by a test.


## 11. The compatibility layer

A port carries syntax across a language boundary. It cannot carry a
runtime: a TypeScript project that imports `effect` is asking for 554
files' worth of a library that has no Pano equivalent. 0.14.0 answers that
with a layer in two halves.

**In the language.** A dictionary can carry its own methods: a function
under a key is called by `obj.key(...)` before the dictionary's built-in
method of that name, and a function marked with `__method` receives the
dictionary as `self`, which is what a JavaScript method's `this` becomes.
An object literal method is written as `__method(fn (self, ...) ...)`; a
`this.field` inside it is a dictionary key. Pano's generators gain
`generator_result`, so a generator's return value is reachable after its
last `yield`, which is what `Effect.gen` needs to return a value.

**In `pano:compat/effect`.** `import { Effect, Schema } from "effect"`
becomes `import { Effect, Schema } from "pano:compat/effect"`. The module
is written in Pano and implements the part of the runtime a ported module
calls:

- `Effect`: `succeed`, `fail`, `die`, `sync`, `suspend`, `map`, `flatMap`,
  `tap`, `catchAll`, `mapError`, `either`, `exit`, `option`, `all`,
  `forEach`, `zip`, `zipRight`, `provide`, `provideService`, `scoped`,
  `acquireRelease`, `ensuring`, `gen`, `runSync`, `runPromise` and the
  `pipe`-style data-last calls (`Effect.map(f)`, `Effect.catchAll(f)`).
  Every effect carries a `pipe` method, so `effect.pipe(...)` works.
- `Schema`: `String`, `Number`, `Boolean`, `Struct`, `TaggedStruct`,
  `Literal`, `Union`, `Array`, `NullOr`, `Record`, `Tuple`, `optional`,
  `optionalWith`, `parseJson`, `decodeUnknownSync`, `decodeSync`,
  `encodeSync`, `is`, `Class`, `TaggedError` and the refinement functions
  (`int`, `positive`, `nonNegative`, `finite`, `minLength`, `maxLength`,
  `pattern`, `between`, `filter`, `brand`, `annotations`), including
  schema values' own `.pipe(...)` and `.make(...)`.
- `Option`, `Either`, `Context`, `Layer`, `Logger`, `Console`, `Duration`,
  `Ref`, `Deferred`, `Queue`, `PubSub`, `Chunk`, `HashMap`, `HashSet`,
  `DateTime`, `Exit`, `Cause`, `Fiber`, `Scope`, `SubscriptionRef`,
  `Schedule`, `Clock`, `Random`, `Data`, `Redacted`, `Equal`, `Config`,
  `Runtime`, `Stream` and the other names a module imports. Operations
  with a clear synchronous meaning are implemented; streams, queues and
  fibers are eager and single-threaded.

**The honest limit.** This is a subset, not Effect. `Effect.gen` is a Pano
generator driven by the runtime, not a fiber; `fork` runs inline; `timeout`
does not interrupt; `Stream` is a list; a schedule does not wait. A
module that uses those to coordinate concurrent work will load and may
run, but its concurrency is not Effect's. The names outside the subset
fail by name at the call, not silently. That is enough to make schema
modules, pure helpers and synchronous effects run and be compared, and it
is not a claim that an Effect program has become a Pano program.
