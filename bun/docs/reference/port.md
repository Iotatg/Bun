# Setu — porting a program between languages

Status: normative for `bun port`. The executable form is
`bun/port/` (one module per language, `ir.py` in the middle) and
`tests/test_port.py` enforces every claim on this page by running the
output of each backend in its own toolchain.

## 1. The problem, stated plainly

A language that cannot leave its own ecosystem is a language a team cannot
adopt: the code they already have is the cost of switching. And a language
that cannot be read *into* is a language nobody can try without rewriting
something first. `bun port` answers both directions with one representation
in the middle, so *n* languages cost *n* files, not *n × n* translators.

```console
$ bun port to python examples/hello.bun -o hello.py
examples/hello.bun -> hello.py (34 lines)

$ bun port from go examples/port/fib.go -o fib.bun
examples/port/fib.go -> fib.bun (16 lines)

$ bun port check examples/port/fib.bun --run
target        lines      toolchain       result
------------  ---------  --------------  --------------------
bun           11         bun             reference
python        21         python3         same output
javascript    26         node            same output
typescript    26         node            same output
ruby          ...
```

The third command is the one that matters: it translates the program into
every target, runs each one with its own toolchain, and compares the
output with Bun's. A translator that is not executed is a translator that
is wrong in a way nobody notices until a user does.

## 2. One representation, two translations

`bun/port/ir.py` is the whole contract. It holds values, bindings,
arithmetic, the three control-flow forms, functions and the function
values, calls, indexing, a formatted string, a choice (`cond`), a type
with methods (`class`), and the two exception forms (`try`, `throw`) —
and nothing else.

```
   Python ─┐                      ┌─→ Python
JavaScript ┼─→ IR (JSON nodes) ───┼─→ JavaScript, TypeScript
      Go ─┤                      ├─→ Ruby, PHP, Lua
     Bun ─┤                      ├─→ Go, Java
   JSON ─┤                       └─→ Bun
    CSV ─┘
```

A node is a dictionary with a `k`, which is why the representation
survives `json.dumps` unchanged and why `bun port ir app.bun` can print it:

```json
{"k": "fn", "name": "fib", "params": [{"name": "n", "default": null}],
 "body": [{"k": "if", "cond": {"k": "bin", "op": "<", ...}}]}
```

**A refusal is data.** A construct the core cannot hold raises
`PortError` with the line, the construct and the file, and the tree porter
records it rather than dropping the statement:

```
lib/unsupported.bun  refused  -  -  line 2: a `TryStmt` statement is not in the port core
```

## 3. What each side reads and writes

| Direction | Language | How it is read |
|---|---|---|
| from | `bun` | Bun's own parser — the port is of the program, not of its text |
| from | `python` | the `ast` module |
| from | `javascript` | a tokenizer and a precedence-climbing parser |
| from | `typescript` | the same, after the annotations are dropped; modules, classes, `try`/`throw`, `switch`, `do`, arrow functions and conditional expressions are read as their own nodes |
| from | `go` | a hand-written reader for `func`, `var`/`:=`, `if`, `for`, `fmt.Println` |
| from | `json` | `json.loads`, as one exported binding |
| from | `csv` | `csv.reader`, as a list of dictionaries |

| To | Extension | Runtime used by `bun port check --run` |
|---|---|---|
| `bun` | `.bun` | `bun` (the reference) |
| `python` | `.py` | `python3` |
| `javascript` | `.js` | `node` |
| `typescript` | `.ts` | `node --experimental-strip-types` |
| `ruby` | `.rb` | `ruby` |
| `php` | `.php` | `php` |
| `lua` | `.lua` | `lua` |
| `go` | `.go` | `go run` |
| `java` | `.java` | `java` (single-file source launch) |

C is not in the table because Bun already compiles itself to C: `bun
--engine c app.bun` is the C backend, and it is held to the same golden
corpus as the other engines. Rust is not in the table yet; §7 says what
adding it costs.

## 4. The five places the languages disagree

Every backend answers these five questions the way Bun answers them, and
the prelude of that backend is the answer written in that language.

| Question | Bun | Who differs | What the port does |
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
Bun `float` that happens to be integral (`2.0`) prints as `2` in
JavaScript and TypeScript. The porter narrows it where it can — a float
literal on either side of `/` makes the division a real division — and the
rest is in §6.

## 5. What is refused, and why refusing is the feature

The core is deliberately small. These are refused by name, with a line:

| Refused | Why it is not in the core |
|---|---|
| `try`/`catch` **in a target that has no exception** | the exception model is not one model across the targets |
| `struct`, `impl`, `protocol`, inheritance | a type system does not survive a translation to a language without one; a `class` that only Bun-shaped targets can hold is refused in the others by name |
| comprehensions, generators | they hide a loop; a port that guesses where it ends is worse than one that says no |
| `match` | pattern semantics differ in every language that has it |
| `with`, `defer`, `go`, `select` | resource and concurrency models are the language, not a detail |
| keyword arguments, default-by-name | call conventions are not shared |
| `assert` | the failure mode (which exception, which exit code) differs |
| bitwise operators | `int` width differs (Bun is 64-bit signed, JavaScript 32-bit) |

A refusal is not a failure of the port; it is the port telling the truth.
The alternative — translating `try` into something that almost works — is
how a migration loses a day per file.

## 6. The honest limits

- **Idiom.** The output is a faithful first draft, not idiomatic code. Go
  and Java get one boxed type (`any` / `Object`) and a prelude, because
  inferring types across a dynamic program is a different project.
- **JavaScript numbers.** §4, last paragraph.
- **Lua dictionaries** print in sorted key order, because a Lua table has
  no order to preserve. Bun prints insertion order.
- **Modules.** `import "bun:kit/json" as json` becomes `import json` in
  Python and `JSON` in JavaScript for the ten modules in
  `bun/port/mapping.py`; `json.encode` and `json.decode` become
  `json.dumps` / `json.loads`. Anything else is a comment and a line in
  the report.
- **Java is one class named `Main`.** Run it with `java File.java` (the
  single-file source launcher), or rename the class to match the file
  before `javac`.
- **A project is not a build system.** `bun port repo` writes files and a
  report; it does not write a `package.json`, a `go.mod` or a `Makefile`.
- **A package is not a module.** Bun has no `npm` and no promise. An import
  of `effect`, `react`, `node:fs` or `bun:test` is refused by name, because
  there is nothing on the other side to import; a workspace package
  (`@scope/name`) is the one exception, and becomes the relative path of
  the ported file that holds it.
- **A class is a struct, and a struct is not a map.** `this.x` becomes
  `self.x` because Bun's struct has fields; `obj.x` stays `obj["x"]`
  because the reader does not know whether `obj` is a struct or a
  dictionary, and a dictionary has no fields. A class that is exported to
  another module is refused: Bun's `export` precedes only `fn`, `let` and
  `var`.
- **A numeric key is not a string key.** `slate[900]` in JavaScript reads
  the property `"900"`; in Bun a dictionary is keyed by strings. A literal
  numeric index is written as `__bun_index(obj, 900)`, which indexes an
  array, string or bytes by position and a dictionary by `str(900)`; a
  computed numeric index is still written as it was written.
- **A dictionary is not an object with methods.** `headers.set(k, v)` and
  `stream.on("error", cb)` are calls on a JavaScript object that carries
  behaviour. In Bun a dictionary's `.set` is the dictionary's own method
  and a function stored under a key is not called through `.key(...)`;
  such an object has to become a `struct` with an `impl` to keep its
  methods. Pure data objects and modules whose calls are plain functions
  cross unchanged.
- **`async` is a concurrency model, not a keyword.** `await f()` has no
  meaning where there is no promise, so the lowering to `f()` is off by
  default and `--lower-async` turns it on for a migration that has decided
  the order of effects does not matter.

## 7. Adding a language

A target is one file, `bun/port/backends/<name>.py`, with a class that
says what the language's syntax is and a prelude that says what Bun's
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

A source language is one file, `bun/port/frontends/<name>_front.py`, with
`read(text, filename) -> [statement]`. Then add the name to
`backends/__init__.py` or `frontends/__init__.py`, add a runner to
`bun/port/cli.py` if the toolchain can be executed here, and
`bun port check --run` will start holding it to the same output as Bun.

## 8. What is verified

`tests/test_port.py` runs 48 checks, and the ones that matter execute
code:

- four source languages (`bun`, `python`, `javascript`, `go`) produce one
  program whose output is compared with Bun's, byte for byte;
- one program is translated into all eight targets, each is run in its own
  toolchain, and every output is compared with Bun's;
- `-7 / 2`, `-7 % 3`, `7 % 3`, `7 / 2` are checked in seven languages;
- a refused construct names itself and its line, and does not stop the
  tree;
- a ported project (`tests/fixtures/port_project`) is run with `python3`
  and prints what the Bun original prints;
- the representation survives JSON unchanged, and Bun → IR → Bun → IR is
  the same IR;
- a TypeScript module imports what another exports, and the pair runs;
- a class becomes a `struct` and an `impl`, and its methods run;
- `try`/`throw`/`finally`, a conditional expression, a `switch` over
  literals, an arrow function and a name that is a Bun word are each
  translated and run;
- a string that contains `as` or `:` is not mistaken for a type, a numeric
  key reads a string-keyed object, `slice` and `indexOf` keep the
  JavaScript arity, a generic mapped type and a nested declaration strip,
  a `Set` becomes a Bun set, a `return` at end of line returns nothing,
  and `toLocaleString` groups digits.

## 9. At the scale of the toolkit

The toolkit from 0.11.0 is the largest thing in the repository, so it is
the honest test of the tree porter:

```console
$ time bun port repo lib/bun/kit --to python
1016 files: 360 ported, 656 refused, 0 skipped
2449 statements, 29396 nodes in the files that ported
real    0m2.0s
```

Two seconds for 1016 files, and the 360 that ported are real modules: the
`geom` family ports 12 of 15 files, and `python3 -c "import point;
point.distance(0, 0, 3, 4)"` answers `5.0`, the same as Bun.

The 656 refusals are dominated by three calls, not by three hundred
problems: `g.need_number` (325 files), `g.fail` (113) and `g.need_int`
(90) — the guard module every generated module opens with. Teaching the
mapping table those three names is one file and would move the number
past 800; leaving them refused is what the report is for.

## 10. At the scale of a real project: magnitude

The toolkit is written in Bun, so it is the easy case: every construct in
it is one the core was built from. The hard case is a project written for
another ecosystem, and the one this section measures is
[`magnitudedev/magnitude`](https://github.com/magnitudedev/magnitude) — a
TypeScript monorepo of 1,878 `.ts`/`.tsx` files across 37 packages, a CLI,
a desktop app and a web app, with a 1,573-file Rust inference server beside
it.

```console
$ bun port repo ~/work/magnitude --from typescript --to bun \
      --out magnitude-bun --lower-async
1878 files: 80 ported, 1798 refused, 0 skipped
224 statements, 4308 nodes in the files that ported
```

Every one of the 80 outputs is checked with `bun check`: 63 typecheck on
their own, 17 fail only because a module they import was itself refused,
and **0 fail on their own text**. A refusal is a line in the report; a
port that does not compile would be a lie.

Of the 80, 28 are modules that hold only types: their correct port is an
empty file, and counting them as coverage would be flattery. 52 carry
statements. 35 of those 52 load and execute under Bun; the other 17 fail
at load only because a module they import (`./helpers`, `../finalize`,
`../sdk`) was refused. They were run against the original TypeScript
under Node's type-stripping loader: the goal prompt builders, the
Hugging Face account messages, the JSON scalar parser, the environment
flag parser, the changelog reconciler, the kubectl/helm classifier, the
palette, the compaction sizer, the commit-message helpers, the paste
limit, the display-timeline normalizer and the markdown task-list
handlers all produce the same bytes or the same values.

The 1,798 refusals are not 1,798 problems. They are seven:

| Refusal | Files | What it means |
|---|---:|---|
| a package import | 1,098 | the file imports `effect` (554), `vitest` (158), `@effect/platform` (76), `bun:test` (46), `node:*` or React — a runtime Bun does not have |
| a regular expression | 317 | `/…/` has no Bun literal; the core has no pattern node |
| a re-export | 100 | `export { x } from "./y"` — Bun's `export` precedes a declaration, not a list |
| a type the stripper could not reach | 9 | an annotation in a position the line-based stripper does not recognise |
| a destructured binding | 15 | `const { a, b } = x` has no node |
| the host: `process.platform`, `pid`, `arch` | 39 | Bun has no process table to ask |
| the rest | ~220 | `??` (19), `?.` (13), a default import (14), `\|` in a type (27), `repeat`, `new Set` is gone, `pipe`, a syntax the reader does not cover |

That taxonomy is the useful part. Two numbers bound the work:

- **191** files port once the *dependency* is set aside (measured by
  letting every unresolvable import resolve to a stub). So the language
  work that remains is worth about a hundred files, and the ceiling of a
  purely structural port of this repository is ~10%.
- **80** files port as they stand. The difference between 191 and 80 is
  the `effect` runtime: 554 files import it directly, and the packages
  that wrap it (`@magnitudedev/*`) are imported by most of the rest.

This is the finding, and it is not a defect of the porter: a port can
carry syntax across a language boundary, and cannot carry a runtime. A
project that is 30% Effect is 30% a program that has no Bun equivalent —
and saying so, file by file, with the line number, is what makes the other
70% worth attempting.

What the run did prove is that the constructs a real project is written
from — modules, classes, `try`, `switch`, arrow functions, template
strings, optional parameters, `Math`, `JSON`, `Date.now`, `process.env` —
now cross the boundary, and that each crossing is executed by a test.
