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
arithmetic, the three control-flow forms, functions, calls, indexing and
a formatted string — and nothing else.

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
| from | `typescript` | the same, after the annotations are dropped |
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
| `try`/`catch`, `throw` | the exception model is not one model across the targets |
| `class`, `struct`, `impl`, `protocol` | a type system does not survive a translation to a language without one |
| comprehensions, generators, lambdas | they hide a loop or a function; a port that guesses where it ends is worse than one that says no |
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

`tests/test_port.py` runs 28 checks, and the ones that matter execute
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
  the same IR.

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
