# Bun

Bun is a dynamically-typed programming language with its own grammar and its
own rules. Its keywords can be written in 118 human languages, its front end
is also written in Bun, and its engines are checked against one golden
corpus. Some surface forms are familiar from other languages; they are
recorded with attribution in `docs/reference/bun-identity.md`, and they are
not the definition of the language.

This repository contains the 0.10 implementation, written in Python: a
bytecode compiler and stack VM execute programs by default, with the
tree-walking interpreter retained as the differential oracle, and a
native backend that turns a program into one binary.

## Nirman — one binary (0.10.0)

`bun build` compiles a program into a single native executable that needs
no Bun, no Python and no source file at run time:

```bash
python3 -m bun build app.bun -o app
./app
```

A 300-line program is about 95 KB and starts in 2 ms. On the workload
benchmark the native path is 54x the virtual machine and 2.4x CPython.
What it guarantees, and the four things it does not, are written down in
[`docs/reference/production.md`](docs/reference/production.md).

## The language is its own

`bun:identity` is the executable record of what Bun took from other
languages, what it built itself, and what it deliberately refuses. It is
written in Bun and runs on every engine:

```bash
bun tools/identity_lab.bun
bun examples/identity_hi.bun     # the same program in Hindi keywords
```

The rule, the origin ledger and the checklist for adding a construct are in
[`docs/reference/bun-identity.md`](docs/reference/bun-identity.md). The
guard test derives the real keyword set from `bun/lexer.py`, so a new
keyword without an attributed origin fails the suite. Bun did not invent
everything; the ledger says exactly which nine of seventeen families are
Bun's own.

## Raksha — static safety (0.7.0)

`bun:raksha` is the safety wave: a static pass over ownership, moves,
shared/exclusive loans, regions and deterministic release, plus a runtime
library written in Bun. It borrows Rust's *principles* and none of its
syntax — **原理借用、语法未借用** — so no keyword was added and all 118
language packs can use it immediately.

```bash
python3 -m bun raksha examples/raksha.bun --verify
python3 -m bun raksha examples/raksha.bun --json
python3 -m bun check --raksha examples/raksha.bun
python3 -m bun examples/raksha.bun       # RAKSHA LEDGER CERTIFIED
```

The vocabulary, the 14 error codes, the `with`/`__exit__` RAII protocol,
`kaal`/region inference and the boundary with `antar` are in
[`docs/reference/raksha.md`](docs/reference/raksha.md).

## Samanvay — deterministic concurrency (0.8.0)

`bun:samanvay` is the coordination wave: one baton, one running task, one
seeded choice per scheduling point. A seed is a replay token — the same
program and the same seed produce the same interleaving, byte for byte, on
every engine — and a race is a missing happens-before edge, not a timing
accident.

```bash
python3 -m bun examples/samanvay.bun                 # SAMANVAY PIPELINE OK
python3 -m bun examples/samanvay_hi.bun              # byte-identical (Hindi)
python3 -m bun samanvay examples/samanvay.bun        # static report
python3 -m bun samanvay --run --seed=3 examples/samanvay_race.bun
python3 -m bun samanvay --seeds=0:8 examples/samanvay_race.bun
```

Cells, channels, locks, the eight codes (SV01–SV08), the scheduler's
guarantees and the boundaries are in
[`docs/reference/samanvay.md`](docs/reference/samanvay.md).

## Palan — resilience on a virtual clock (0.9.0)

`bun:palan` is the resilience wave. Time is a counter — one tick per
scheduling point — so a sleep parks a task on a timer the scheduler owns and
an hour of backoff costs microseconds. A failure is a seeded roll, so a
chaos run is a function of one integer. On top of those, supervisors (three
OTP strategies and a sliding restart budget), retry with deterministic
jitter, and a circuit breaker whose cooldown is measured in ticks.

```bash
python3 -m bun examples/palan.bun                    # one world
python3 -m bun examples/palan_hi.bun                 # byte-identical (Hindi)
python3 -m bun palan examples/palan.bun              # static report
python3 -m bun palan --run --seed=7 examples/palan.bun
python3 -m bun palan --chaos=0:15 examples/palan.bun # 16 worlds, one table
```

Over 16 seeds the example — a service with a 35%-failing disk, three
attempts, a breaker at four failures and a supervisor at three restarts —
degrades in 6 worlds and survives in 10, with the clock running from 2 to 45
ticks. The eight codes (PL01–PL08), the clock's guarantees and the
boundaries are in [`docs/reference/palan.md`](docs/reference/palan.md).

## Requirements

- Python 3.8 or newer

## Run a program

```bash
python3 -m bun examples/hello.bun
```

A program may also come from the standard input:

```bash
echo 'print("hello")' | python3 -m bun -
```

## Start the REPL

```bash
python3 -m bun
```

Or use the launcher:

```bash
./bin/bun examples/hello.bun
```

## Performance

The startup of the language is published and measured by
`python3 tools/bench.py`:

| Metric | Budget | Measured |
|--------|--------|----------|
| `bun` hello program, tree engine | 120 ms | ~55 ms |
| `bun` hello program, VM engine | 140 ms | ~55 ms |
| import of the language | 120 ms | ~35 ms |

The numbers are the fastest of seven runs on a warm cache.
`tests/test_startup.py` keeps the budget honest.

Inside a program the VM is the fast path. The method dispatch is cached per
receiver type, and the dispatch loop keeps the instruction pointer, the code
array and the operand stack in local variables instead of looking them up on
the frame for every instruction.

`bun compile --profile <file.bun>` runs a program with the instruction
profiler and reports the hot instructions. The counts are the measurement
the register VM design needs.

```
$ bun compile --profile hot.bun
instruction profile: 26013 instructions
 15.39%       4003  LOAD_NAME
 15.38%       4000  ENTER_SCOPE
 ...
```

## Language tour

```bun
// line comment
# also a comment

let x = 10          // immutable
var count = 0       // mutable
let name = "Bun"

fn add(a, b) {
    return a + b
}

if x > 5 { print("big") } else { print("small") }

while count < 3 { count = count + 1 }

for i in range(0, 5) { print(i) }

let nums = [1, 2, 3]
nums[0] = 99
print(len(nums))
```

Built-in functions: `print`, `len`, `range`, `str`, `int`, `float`.

## Methods, dicts, and files (Phase 1.5)

Bun uses method-call syntax, so text processing reads left to right:

```bun
let names = " bob , alice , carol ".split(",")
let trimmed = []
for n in names {
    trimmed.push(n.trim())
}
print(trimmed.join(", "))
```

Dictionaries are literals with `[]` access:

```bun
let counts = {}
counts["apple"] = 2
counts["banana"] = 1
print(counts.len())
print(counts.keys())
```

String methods: `trim`, `lower`, `upper`, `split`, `contains`, `starts_with`,
`ends_with`, `replace`, `repeat`, `slice`, `index_of`, `len`.
List methods: `push`, `pop`, `shift`, `len`, `join`, `contains`, `reverse`,
`slice`, `sort`, `sort_by`, `splice`, `insert`, `map`, `filter`, `reduce`,
`find`, `any`, `all`, `each`.
Dict methods: `len`, `has`, `get`, `set`, `update`, `keys`, `values`, `items`,
`remove`.

The methods that take a function take it as an argument, because Bun has
no keyword arguments in a call:

```bun
fn double(n) { return n * 2 }
fn is_even(n) { return n % 2 == 0 }
fn add_to(acc, value) { return acc + value }

print([1, 2, 3].map(double))      // [2, 4, 6]
print([1, 2, 3].filter(is_even))  // [2]
print([1, 2, 3].reduce(0, add_to)) // the fold, the accumulator first
print([1, 2, 3].find(is_even))    // the first value the predicate keeps
print([1, 2, 3].any(is_even))     // true
print([1, 2, 3].all(is_even))     // false
```

`sort` keeps its old meaning when it has no argument, so the old code
keeps its meaning. With a comparator it sorts the way the comparator
says, and `sort_by` sorts by the key of every value.

File I/O built-ins: `read_file(path)`, `write_file(path, text)`,
`append_file(path, text)`, `file_exists(path)`.

## Modules (Phase 1.6)

Any Bun file can be imported as a module. Mark declarations with `export` and
import them by relative path:

```bun
// greeting.bun
export fn hello(name) {
    return "Hello, " + name
}

export let punctuation = "!"
```

```bun
import { hello, punctuation } from "./greeting"

print(hello("Bun") + punctuation)
```

A module can also be imported as a whole under one name. The exports are
then reached through the namespace, and nothing is flattened into the
importing scope:

```bun
import "./greeting" as greet

print(greet.hello("Bun") + greet.punctuation)
print(greet.punctuation)
```

Rules:
- `export` marks module-level `fn`, `let`, or `var` declarations; it is only
  allowed while a module is loading, not in the file you run.
- Module paths are relative to the importing file (`./` or `../`); the `.bun`
  suffix is optional.
- `import { a, b } from "path"` binds the named exports directly;
  `import "path" as ns` binds one namespace instead, so exports are
  read as `ns.name` and called as `ns.name(...)`. Both forms work with a
  relative path and with a `bun:` module.
- `import "path" as ns` is Bun's own form: the path comes first because a
  path is always a string naming a file, and only `import` and `as` are
  used, so every language pack can write it. `import * as ns from "path"`
  (ECMAScript's form) is refused by the parser with a message that points
  at the Bun form; see `docs/reference/bun-identity.md`.
- Namespaces keep exports separate: two modules that export the same name
  can be imported under two aliases without colliding, and the exports are
  not added to the importing scope.
- Each module runs once per program; importers share its state.
- Imported bindings and namespace fields cannot be reassigned.
- Both front ends reject an unknown namespace field or method, a call with
  the wrong number of arguments, and an assignment to a namespace field,
  before the program runs — with the same message.
- Namespace imports run on the tree, vm, register (both tiers) and
  self-hosted front ends; the C backend refuses them by name (see below).
- Circular imports are an error.

Anonymous functions are expressions, so they can be stored in dicts or passed
around:

```bun
var ctx = {}
ctx["get"] = fn(x) {
    return x * 2
}
print(ctx["get"](21))
```

See `tools/unicode/` for a real conversion: the table generator from the Bun
runtime's own tooling, ported from TypeScript.

## Static types (Phase 2)

Type annotations are optional. Anything unannotated is dynamic (`any`), so old
programs run unchanged:

```bun
let x: int = 5
var count: float = 0

fn add(a: int, b: int) -> int {
    return a + b
}

let ok: bool = add(1, 2) == 3
```

The checker runs before your program and blocks type errors. Rules:

- Types: `int`, `float`, `string`, `bool`, `null`, `any`, `list`, `dict`, `fn`.
- `any` is assignable both directions; `int` widens to `float`; `null` fits
  any type.
- Checked: annotated declarations and assignments, function returns, and
  direct calls (argument types and arity).
- Unchecked: operators, method calls, indexing, and unannotated code.

Skip the checker with `--no-check`:

```bash
python3 -m bun --no-check program.bun
```

Choose the execution engine with `--engine tree|vm|register|c|wasm|jit|antar`
(default: `vm`):

```bash
python3 -m bun --engine vm program.bun
python3 -m bun --engine tree program.bun
python3 -m bun --engine register program.bun
python3 -m bun --engine c program.bun
python3 -m bun --engine wasm tools/maturity/engine_core.bun
python3 -m bun --engine jit tools/maturity/engine_core.bun
python3 -m bun --engine antar tools/maturity/antar_core.bun
```

The `c` engine is the native backend of Phase 13: it turns the program into
C and lets the compiler of the system do the work. It refuses the constructs
it cannot translate, by name, at compile time.

`wasm` and `jit` are integer-core engines: `wasm.py` emits a **binary**
WebAssembly module (not WAT text) and `wasmvm.py` decodes and runs it on a
machine Bun owns; `jit.py` emits x86-64 machine code into an executable
`mmap` region and calls it through `ctypes`. Both share `bun/intcore.py` for
`range`, expression types and the named `Unsupported` refusal, so they agree
with each other and with the stack VM on the core. A program outside that
core is refused by name instead of being silently miscompiled. See
[`docs/reference/engines.md`](docs/reference/engines.md).

`antar` is the graph engine. `bun/antar.py` lowers a program to one
control-flow graph per function — `khand` (straight-line blocks) ending in
exactly one `nirnaya` (terminator) — and runs that graph. The same graph is
what `bun antar` prints and verifies, so the engine is not a private
lowering: it is one consumer of a structure that can also be dumped as
JSON or Graphviz, checked before it runs, and analysed for predecessors,
reverse postorder, dominators and loops. See
[`docs/reference/antar.md`](docs/reference/antar.md).

The register engine runs the same program with the values of an expression
in the registers of a frame instead of on an operand stack. It has the same
environments, the same builtins, the same errors and the same messages as
the stack VM — it is the same language, run by a different machine. The
flag `--tier` adds the superinstructions on top of it, the pairs of loads
that the code holds fused into one instruction:

```bash
python3 -m bun --engine register --tier program.bun
```

The default stays the stack VM: it is the reference semantics of the
language, and the lowering of the register tier costs more time than the
tier saves on a small program.

The front end can also be self-hosted: `--front-end bun` tokenizes, parses, type-checks, and compiles the program with Bun code in `selfhost/`, then runs the resulting code object on the VM. The Python front end stays the default:

```bash
python3 -m bun --front-end bun program.bun
```

`--front-end bun` requires `--engine vm`. Type errors come from `selfhost/checker.bun` and match the Python checker message-for-message. Imported modules are still compiled by the Python compiler; self-hosting covers the entry program and module type checking.

Language packs work here too: a `#lang: hi` program is tokenized by `selfhost/lexer.bun` with the same keyword table the Python lexer used, including keywords glued to names in scripts that do not write spaces. The CLI `--lang` flag reaches this front end as well. The Bun lexer owns the word-splitting logic; the host supplies only the pack dictionary, the same way it supplies module resolution (see `docs/reference/bun-identity.md` §4.1). An imported module carrying its own directive is not yet covered by this front end — the boundary is recorded there, not hidden. `tests/test_selfhost_langpacks.py` compares tokens, AST, bytecode, static errors and execution on both front ends.

## Pythonic surface (Phase 6)

Phase 6 closes the gap between Bun and the surface language of Python.

### f-strings

```bun
let name = "Bun"
let version = 1.0
print(f"hello {name} in {version:.1f}")
```

### Slices

```bun
let xs = [1, 2, 3, 4, 5]
print(xs[1:3])     // [2, 3]
print(xs[::2])     // [1, 3, 5]
print(xs[::-1])    // [5, 4, 3, 2, 1]
```

### Comprehensions

```bun
let squares = [x * x for x in range(0, 5) if x % 2 == 0]
let lengths = { word: len(word) for word in ["a", "bb"] }
```

### Function parameters

```bun
fn greet(name, greeting = "hello") {
    return greeting + ", " + name
}

fn total(base, *extra, factor = 1) {
    var result = base
    for value in extra {
        result = result + value
    }
    return result * factor
}

greet("bun")
greet("bun", greeting = "hi")
total(1, 2, 3)
```

- Defaults, `*args`, keyword-only parameters and `**kwargs` are supported.
- A call may pass arguments by name: `greet(greeting = "hi")`.

### Unpacking

```bun
let first, *rest = [1, 2, 3]
let [x, y] = [7, 8]
let [[a, b], [c, d]] = [[1, 2], [3, 4]]
```

### `finally` and exception chaining

```bun
try {
    throw "boom"
} catch err {
    print(err)
} finally {
    print("always")
}

try {
    risky()
} catch err {
    throw "wrapped" from err
}
```

### `with`

```bun
fn reader(text) {
    return {
        "__enter__": fn() { return text },
        "__exit__": fn(err) { return null }
    }
}

with reader("hello") as handle {
    print(handle)
}
```

A context manager is a dict with an `__enter__` and an `__exit__` function.

### The `Secret` type

```bun
let token = secret("s3cr3t")
print(type_of(token))   // secret
```

A secret never shows up in `dump` and never in an error message.

### Undefined names are a static error

The checker reports a name that is not bound anywhere, before the program
starts:

```bun
print(not_defined)
// error: undefined variable 'not_defined'
```

The name of a function is known even when the function is defined further
down, so a program may call a helper that is written at the end of the file.

### The documentation registry

```bash
bun <file.bun>                  run a Bun program
bun -                           run a Bun program from the standard input
bun --no-check <file.bun>       run without type checking
bun --engine tree|vm|register|c|wasm|jit|antar <file.bun> choose the execution engine (default: vm)
bun antar <file.bun> [--json|--dot|--verify|--stats]  show the control-flow graph
bun raksha <file.bun> [--json|--dot|--verify|--stats|--explain]  static safety analysis
bun check --raksha <file.bun>   type check plus the Raksha safety pass
bun --engine register --tier <file.bun> run with the superinstructions
bun --front-end python|bun <file.bun> choose the front end (default: python)
bun api [--json]                list the builtin signatures
bun doc [<symbol>] [--json]     show the documentation
bun test --doc [<symbol>]       run the documentation examples
bun check [--json] <file.bun>   type check a file without running it
bun compile [--profile] <file>  show the bytecode, or profile the run
bun build <file.bun> [-o out]   compile a program into one native binary
bun                             start the interactive REPL
bun -h | --help                 show this help
```

The examples of the registry never touch the network or the filesystem, so
`bun test --doc` is hermetic.

`bun check --json` reports the diagnostics as data:

```json
{"ok": false,
 "diagnostics": [{"file": "a.bun", "severity": "error", "kind": "type",
                  "message": "cannot assign value of type 'string' to
                              variable 'n' of type 'int'",
                  "line": 1, "col": 1}]}
```

The `kind` is `type`, `syntax` or `lex`, so a tool can tell a type error
from a syntax error without reading the message.

### New builtins

| Builtin | Purpose |
|---------|---------|
| `bool(value)` | the truth of a value |
| `abs(value)` | the size of a number, without its sign |
| `sum(values)` | the total of a list of numbers |
| `any(values)` / `all(values)` | the truth of the values of a list |
| `min(values)` / `max(values)` | the smallest or the largest value of a list |
| `zip(left, right)` | the pairs of two lists |
| `enumerate(values)` | the pairs of a list and the numbers of its values |
| `sorted(values)` | a new list, in order |
| `reversed(values)` | a new list, backwards |
| `input(prompt)` | read one line from the standard input |
| `random()` | a random number between zero and one |
| `random_int(low, high)` | a random integer between two bounds |
| `eval(source)` | run a piece of Bun source, return the value of its last expression |
| `exec(command, timeout)` | run a command, with an optional timeout |
| `http_get_bytes(url, headers, timeout)` | download the bytes of a resource |
| `write_bytes(path, data)` / `read_bytes(path)` | binary files |
| `sha256(data)` / `sha1(data)` | digests as lists of bytes |
| `md5(data)` | the digest of MD5, as marks of numbers |
| `aes_ige_encrypt(data, key, iv)` / `aes_ige_decrypt(...)` | AES in IGE mode |
| `aes_ctr_crypt(data, key, iv)` | AES in counter mode |
| `bytes_slice(data, start, end)` / `bytes_append(data, payload)` | the bytes of a list, moved fast |
| `rsa_encrypt(data, modulus, exponent)` | RSA without padding |
| `utf8_bytes(text)` / `utf8_string(data)` | UTF-8 encoding |
| `bigint_*` | arbitrary precision integers over byte lists |
| `h2_connect` / `h2_request` / `h2_close` | HTTP/2 with HPACK |
| `tcp_connect` / `tcp_tls_connect` / `tcp_write` / `tcp_read` | raw sockets |
| `task_*`, `mutex`, `lock`, `unlock` | threads and locks |
| `ffi_load(module)` | a call into a native library (allow-list) |

The cipher of the runtime takes its blocks from the library of OpenSSL when
the system has it, because that library works in the language of the machine.
The tables of the cipher stay the way of it when the library is not there,
and both ways give the same bytes.

### `eval`

```bun
print(eval("1 + 1"))          // 2
print(eval("let a = 5\na * 2")) // 10
```

The source is checked before it runs, so a name that does not exist is an
error and not a surprise at runtime. The source runs in a fresh scope with
the builtins available; the variables of the caller are not visible. A
syntax error of the evaluated source is a runtime error and can be caught.

```bun
try {
    eval("1 +")
} catch err {
    print(err)    // eval() failed: unexpected token EOF
}
```

## Structured concurrency (Phase 7)

A `scope` statement runs its body inside a task group. Every task that the
body spawns belongs to that group, and the scope joins all of them before it
ends — on the normal path and on the error path.

```bun
scope {
    let a = spawn { return 21 * 2 }
    let b = spawn { return 7 }
    print(task_join(a))   // 42
    print(task_join(b))   // 7
}
print("after scope")
```

`spawn` takes a block directly; `spawn(fn() { ... })` still works. A task
that fails raises its error in the parent when the scope ends:

```bun
try {
    scope {
        let bad = spawn { throw "child failed" }
    }
} catch err {
    print(err)   // child failed
}
```

The error of the body wins over the error of a child, because the body is
the code that asked for the work. An error of the body never leaves tasks
running behind it: the group is joined first, then the error is raised.

Cancellation is cooperative, because a thread cannot be killed safely:

```bun
scope {
    let t = spawn {
        while !task_cancelled() {
            sleep(0.01)
        }
        return "stopped"
    }
    sleep(0.05)
    cancel(t)
    print(task_join(t))   // stopped
}
```

- `task_cancelled()` reports whether the running task was asked to stop.
- `task_cancelled(handle)` reports it for another task.
- `cancel(handle)` asks a task to stop; the task decides when to notice.

`scope` is a soft keyword: it only starts a scope when a block follows it
on the same line, so `let scope = 3` is still a valid program.

## Error handling (Phase 3)

`try`/`catch`/`throw` handle runtime errors, JavaScript-style:

```bun
fn parse_age(text) {
    try {
        return int(text)
    } catch e {
        return -1
    }
}

print(parse_age("42"))
print(parse_age("abc"))
```

- One `catch` per `try`; the parameter is optional (`catch (e)` or `catch {}`).
- `throw` takes any value; the catch parameter receives its message string.
- Catchable: runtime errors (undefined variables, bad indexes, division by
  zero, ...).
- Not catchable: lexer, parser, and type errors — they run before your code.

Lists also sort in place:

```bun
var names = ["cherry", "apple", "banana"]
names.sort()
print(names.join(", "))
```

### Errors say what to do next

Every error that the runtime raises carries a hint: a second line under
the message that says what to do about it. The message never changes —
it is the contract of the language — and the hint is the advice.

```console
$ bun program.bun
error: index 3 out of range
  --> program.bun:2:12
   |
 2 | let item = xs[3]
   |            ^
  hint: the index is past the end of the container; the first index is 0 and the last one is len(container) - 1
```

The hints live in `bun/errors.py` (`HINTS`), and they are matched in order:
the first pattern that is in the message wins. The same hint is in the data
of a protocol error, so a tool that speaks the machine surface (§ "The
machine surface") gets the advice as well.

## Native stacks (Phase 9)

Bun ships six stacks that are written in Bun itself. They are ordinary
modules in `lib/bun/`, and the `bun:` prefix finds them:

```bun
import { tensor, matmul, softmax } from "bun:tensor"
import { capability, sandbox, redact } from "bun:sec"
import { Game, vec2, on_update, advance } from "bun:game"
import { Router, get, serve, serve_forever, html } from "bun:web"
import { model, train, word_tokenizer } from "bun:ai"
import { sqrt, exp, log, sin, cos, pi } from "bun:math"
```

| Stack | What it gives |
|-------|---------------|
| `bun:tensor` | tensors, `matmul`, `softmax`, the reductions, `adam` and a reverse-mode tape for the gradients |
| `bun:sec` | the capability manifest, the sandbox that the runtime enforces, and the redaction of secrets |
| `bun:game` | vectors and quaternions, the shapes and their tests, the entity store, the broadphase grid and the fixed timestep loop |
| `bun:web` | the router with path names, the templates that escape every value, the HTTP server and the websocket frames |
| `bun:ai` | the layers, the attention, the block of a transformer, the model, the format, the losses, the optimisers, the training loop, the tokenisers and the sampler |
| `bun:math` | the square root, the exponential, the logarithm, the circle, the angles, the powers and the rounding |

A stack is a library, not a language feature. The user can read it, change
it and write a stack of their own. The tensors are plain dictionaries, the
entities are plain dictionaries, and the routes are plain dictionaries:
Bun has no classes, so the shape of the data is the shape of the code.

The web stack needed three new builtins: `tcp_listen`, `tcp_accept` and
`tcp_close`. The runtime also gained `base64_encode` and `base64_decode`,
which the websocket handshake uses.

```bun
import { Router, get, serve, serve_forever, html } from "bun:web"

let app = Router()
get(app, "/users/:id", fn (req) {
    return html("<p>{{ name }}</p>", { "name": req["params"]["id"] })
})
let server = serve(app, 3000, "0.0.0.0")
serve_forever(server)
```

The value of a template is escaped, so a value that comes from a user can
never become markup. A fragment that is already markup is marked with
`raw(...)`.

### The HTTP/1.1 server

The server speaks HTTP/1.1 and keeps the connection open for the next
request. The connection closes when the client asks for the close, when the
answer asks for the close, or when the client speaks HTTP/1.0 without
asking to keep the connection open. Two requests that arrive in one write
are both served, and the answer of the first one does not disturb the
second.

An answer that streams sends its pieces instead of a body, and the server
writes them with the chunked encoding of HTTP/1.1:

```bun
import { Router, get, serve, serve_forever, chunked } from "bun:web"

let app = Router()
get(app, "/stream", fn (req) {
    return chunked(["first ", "second ", "third"])
})
```

```http
HTTP/1.1 200 OK
Transfer-Encoding: chunked
Connection: keep-alive

10\r\nfirst second \r\n
6\r\nthird\r\n
0\r\n
```

## The model stack (Phase 12)

`bun:ai` gives a Bun program the whole model loop without leaving the
language: build a model, train it, save it, load it, run it.

A model is data. It is a dictionary with the weights, the list of the
layers and the seed it was trained with, so a model can be printed,
compared and written to a file without anything that has to know about
it. The layers are functions, the way they are in the other stacks.

```bun
import { word_tokenizer, train_language_model, generate } from "bun:ai"

let tokenizer = word_tokenizer("the cat sat on the mat the cat sat on the mat")
let model = train_language_model(tokenizer, 8, 0.05, 30)
print(generate(model, tokenizer, 8, 42))
```

```
the mat the cat sat on the mat
```

The gradient is the reverse-mode tape of `bun:tensor`, and every layer of
the stack records its rule on that one tape, so a model made of these
layers trains with one backward pass. The random generator is explicit and
seeded: a draw is a function of the seed and the counter, never of the
clock. Two runs with the same seed give the same numbers, down to the
last digit, and that is what makes a training run a test.

A classifier is a model with a linear layer and a loss:

```bun
import { model, train, forward } from "bun:ai"
import { from_list, zeros } from "bun:tensor"

let x = from_list([0.0, 0.0, 0.0, 1.0, 1.0, 0.0, 1.0, 1.0], [4, 2])
let w = from_list([0.3, 0.4, 0.5, 0.6], [2, 2])
let b = zeros([2])
let m = model({ "w": w, "b": b },
              [{ "op": "linear", "w": "w", "b": "b" }])
let history = train(m, x, [0, 1, 1, 0], {
    "epochs": 120, "batch_size": 4, "rate": 0.05,
    "loss": "cross_entropy", "optimizer": "adam", "seed": 7
})
print(history["loss"][0])
print(history["loss"][119])
```

The file of a model is the model itself: a JSON object whose tensors are
in their own shape, so a binary format is a walk over that shape and not
a new format.

```bun
import { save_model, load_model } from "bun:ai"

save_model(m, "model.json")
let same = load_model("model.json")
```

The stack has the attention and the block of a transformer too. The
attention is one operation with one rule on the tape, and its loops are
written by hand, because the matrix multiply of the runtime is
interpreted and a wide model would take minutes per step. The block is
the layer of a transformer: the attention, the residual around it, the
normalisation, the feed-forward network, the residual around that and
the normalisation again.

```bun
import { model, forward, train } from "bun:ai"
import { from_list, ones } from "bun:tensor"

let params = {
    "wq": from_list([0.5, -0.3, 0.2, 0.4, 0.1, 0.6, -0.2, 0.3,
                     0.7, 0.2, -0.4, 0.9, 0.3, -0.1, 0.5, 0.2], [4, 4]),
    "wk": from_list([0.1, -0.2, 0.4, 0.5, 0.3, 0.1, -0.5, 0.2,
                     0.2, 0.7, 0.1, -0.3, 0.6, 0.4, -0.1, 0.2], [4, 4]),
    "wv": from_list([0.4, 0.1, -0.2, 0.6, 0.2, 0.3, 0.5, -0.1,
                     -0.3, 0.2, 0.7, 0.4, 0.5, -0.2, 0.3, 0.1], [4, 4]),
    "ln1g": ones([4]), "ln1b": ones([4]),
    "ff1w": from_list([0.2, -0.1, 0.4, 0.3, -0.2, 0.5, 0.1, 0.2,
                      0.3, 0.1, -0.4, 0.2, 0.1, 0.3, 0.2, -0.1], [4, 4]),
    "ff1b": ones([4]),
    "ff2w": from_list([0.1, 0.3, -0.2, 0.4, 0.2, -0.1, 0.5, 0.3,
                      -0.3, 0.2, 0.1, 0.6, 0.4, 0.1, -0.2, 0.3], [4, 4]),
    "ff2b": ones([4]),
    "ln2g": ones([4]), "ln2b": ones([4])
}
let layers = [{ "op": "block", "wq": "wq", "wk": "wk", "wv": "wv",
                "ln1g": "ln1g", "ln1b": "ln1b",
                "ff1w": "ff1w", "ff1b": "ff1b",
                "ff2w": "ff2w", "ff2b": "ff2b",
                "ln2g": "ln2g", "ln2b": "ln2b",
                "heads": 2, "causal": true }]
let m = model(params, layers)
let x = from_list([0.3, -0.2, 0.7, 0.1, 0.4, 0.2, -0.1, 0.3], [2, 4])
let history = train(m, x, ones([2, 4]), { "epochs": 20, "rate": 0.05 })
print(history["loss"][0])
print(history["loss"][19])
```

The gradient of the attention is checked against the difference of the
numbers, in the tests: the rule of the layer has to be the derivative
and not an approximation of it.

## The language surface (Phase 10)

Phase 10 closes the last gaps between Bun and the surface language of
Python: the operators that work on bits, a loop over pairs, a loop over a
dict, an assertion, and a dispatch on the shape of a value.

The set and the type aliases came later: a set is the container the
language was missing, and `number` and `text` are the names the type
system was missing. The decorators came with them: they are the way a
function is wrapped in another function without a name for the wrapper.

### The bit operators

The spelling and the precedence are Python's, and the operands are
integers:

```bun
print(12 & 10)    // 8
print(12 | 10)    // 14
print(12 ^ 10)    // 6
print(~12)        // -13
print(1 << 4)     // 16
print(16 >> 2)    // 4
```

A float or a string is an error, in the same way it is an error for `+`.

### The power

The operator `**` raises a number to the power of another number, with the
precedence of Python.

```bun
print(2 ** 3)      // 8
print(2 ** 0.5)    // 1.4142135623730951
print(2 ** -1)     // 0.5
```

Two integers give an integer, and an integer that leaves the 64 bit range
is an error. A negative base with a fractional exponent is an error as
well, because Bun has no complex numbers.

The mathematics of the language is a stack of its own, `bun:math`, and it
is written in Bun, so a program that uses it needs nothing but the
language.

```bun
import { sqrt, exp, log, sin, cos, pi } from "bun:math"

print(sqrt(2.0))     // 1.4142135623730951
print(exp(1.0))      // 2.7182818284590455
print(log(2.0))      // 0.6931471805599456
print(sin(pi / 2.0)) // 1.0000000000000002
```

### The word `not`

The negation has two spellings: the mark `!` and the word `not`, which is
Python's spelling.

```bun
print(not true)      // false
print(!true)         // false
print(not 1 == 2)    // true
```

The word binds looser than a comparison and tighter than `and`, exactly as
in Python, so `not a == b` means `not (a == b)`.

### A loop over pairs, and a loop over a dict

```bun
for name, value in pairs {
    print(name + " is " + str(value))
}

for key in data {
    print(key + " = " + str(data[key]))
}
```

A dict is walked by its keys, in the order the keys were put in. A list
that is walked with more than one name must have that many items, and the
rule is the rule of the unpacking in an assignment.

### The `else` of a loop

A loop may have an `else`: the block that runs when the loop ends
without a `break`.

```bun
for track in tracks {
    if track is broken {
        break
    }
    play(track)
} else {
    print("the queue is empty")
}
```

A loop has a scope of its own, so the name of the loop is gone when the
`else` runs.

### A named loop

A loop may carry a name in its header. `break` and `continue` may name it,
so a nested loop can leave more than the nearest loop.

```bun
for row in grid as rows {
    for cell in row {
        if cell == blocked {
            continue rows
        }
        visit(cell)
    }
}
```

The name uses the word `as`, which every language pack already translates.
The older prefix form `rows: for row in grid { ... }` is still accepted and
builds the same tree.

### Leaving a block: `on leave`

`on leave { ... }` runs a block when control leaves the enclosing block: at
the normal end, on a `return`, on a `break`, or on a `throw`. Handlers run in
the reverse order of their registration, so the last thing registered is the
first thing cleaned up.

```bun
fn read(path: string) -> string {
    let text = read_file(path)
    on leave { print("finished " + path) }
    return text
}
```

The block is where a resource is released; it runs even when the `return`
is taken.

The parser lowers the form to `try`/`finally`, so every engine runs the same
semantics and no new instruction exists. The block is for effect: it is not
a second place to return a value.

### `assert`

```bun
assert count > 0, "the count must be positive"
```

The message is optional. A failed assertion raises `assertion failed` or
`assertion failed: <message>`, and it can be caught like any other error.

### `match`

```bun
match response {
    200 => print("ok"),
    404 => print("not there"),
    _ => print("something else"),
}
```

The first case that matches wins, and the cases are tried in the order
they are written. A `match` without a matching case is an error that says
what was matched against.

| Pattern | Matches |
|---------|---------|
| `200`, `"text"`, `true`, `null` | the value equals the pattern |
| `x` | anything, and `x` is bound to the value |
| `_` | anything, and nothing is bound |
| `int`, `float`, `string`, `bool`, `list`, `dict`, `null`, `fn` | the type of the value |
| `1 to 9` | the value is in the range |
| `[a, b]` | a list of two items, and the items are bound |
| `[a, *rest]` | a list of two or more items, and the rest is bound |
| `{"id": id}` | a dict with the key, and the value is bound |
| `301, 302` | one of the patterns, the first one that matches |

A case may name more than one pattern. The alternatives are tried in the
order they are written, and the names of the one that matches are the
names of the case:

```bun
match status {
    301, 302 => print("moved"),
    404 => print("not there"),
    _ => print("something else"),
}
```

A case may also have a guard: a condition that has to hold for the case
to match. A guard that does not hold sends the case on to the next one,
and it sees the names the pattern binds:

```bun
match size {
    n if n > 100 => print("big"),
    n if n > 10 => print("medium"),
    _ => print("small"),
}
```

A list pattern may have a tail: the rest of the list, bound to a name.

```bun
match [1, 2, 3] {
    [first, *rest] => print(str(first) + " and " + str(len(rest))),
    _ => print("no match"),
}
```

The body of a case is one statement, or a block of statements:

```bun
match value {
    [x, y] => {
        print(x)
        print(y)
    },
    _ => print("not a pair"),
}
```

A dict literal as the body of a case needs parentheses, because a `{`
after `=>` always starts a block.

`match` is a soft keyword: it only starts a match statement when a
subject and a block follow it, so `let match = 3` is still a valid
program. A match is also an expression: every arm answers a value of
the same type.

```bun
var label = match kind {
    1 => "one"
    2 => "two"
    _ => "many"
}
```

The compound assignment (`+=`, `-=`, `*=`, `/=` and the rest) reads the
target once, applies the operator and stores the result. The increment
and the decrement (`x++`, `++x`) are statements, not expressions. The
null coalescing `a ?? b` answers `a` when it is not null, and `b` when
it is.

### The set

A set holds the values that are not equal to each other. The values of a
set are numbers, strings and null, the values a dict can use as a key.

```bun
let s = set([1, 2, 3, 2])
print(s.len())              // 3
print(s.contains(2))        // true
s.add(4)
s.remove(1)
print(s.values().join(",")) // 2,3,4
```

Two sets are joined with the operators of Python: `|` is the union, `&` is
the intersection and `-` is the difference.

```bun
let a = set([1, 2])
let b = set([2, 3])
print((a | b).len())   // 3
print((a & b).len())   // 1
print((a - b).len())   // 1
```

A set is a value like a list and a dict: it can be walked, printed and
compared, and the checker knows its type.

```bun
for value in s {
    print(value)
}
print(type_of(s))    // set
```

### The names `number` and `text`

A program may say `number` where it means `float`, and `text` where it
means `string`.

```bun
let price: number = 1.5
let name: text = "bun"
```

An alias is kept in the message of an error, so a program that says
`number` is told about a `number`.

```bash
$ bun program.bun
error: cannot assign value of type 'string' to variable 'price' of type 'number'
```

### The integers are 64 bits wide

The integers of Bun are 64 bits wide, in every engine. A program that
leaves the range is an error and not a number that wraps around.

```bun
print(9223372036854775807)   // 9223372036854775807
print(9223372036854775807 + 1)
```

```bash
$ bun program.bun
error: integer overflow
  --> program.bun:1:26
   |
 1 | print(9223372036854775807 + 1)
   |                          ^
  hint: the integers of Bun are 64 bits wide, and the operation left the range
```

A literal that does not fit is refused by the lexer, before the program
runs.

```bash
$ bun program.bun
error: integer literal out of range
```

The width is a promise of the language and not a detail of the native
backend: the machine, the tree, the register tier and the native backend
all draw the same picture for the same program.

### The decorators

A function may have decorators in front of it. A decorator is a function
that receives the function and returns the value that the name of the
function holds afterwards.

```bun
fn tagged(f) {
    return fn (a, b) {
        return f(a, b) + 1
    }
}

@tagged
fn add(a, b) {
    return a + b
}

print(add(1, 2))    // 4
```

The decorator that is written last is the one that is called first, so
the decorators run from the function outwards:

```bun
@logged
@tagged
fn add(a, b) {
    return a + b
}
```

Here `tagged` is applied to the function first, and `logged` receives the
result of `tagged`.

The name of the function is bound before the decorators run, so a
decorator may call the function it decorates:

```bun
fn again(f) {
    return fn (a) {
        return f(f(a))
    }
}

@again
fn add_one(a) {
    return a + 1
}
```

A decorator is written as a name, so the checker knows the name before
the program runs. A name that is not bound is an error that says which
decorator is missing, and a name that is not a function is an error that
says so.

```bash
$ bun program.bun
error: undefined decorator 'missing'
  --> program.bun:1:2
   |
 1 | @missing
   |  ^
```

A decorated function may be exported, and the `export` may be written
before the decorators or after them.

```bun
@tagged
export fn add(a, b) {
    return a + b
}
```

### `del`

`del` removes a name from the scope that holds it.

```bun
var x = 1
print(x)      // 1
del x
try {
    print(x)
} catch err {
    print(err) // undefined variable 'x'
}
```

A name that is not bound is an error before the program runs, like any
other use of a name that does not exist.

`del` also removes an item from a dict or a list.

```bun
let d = {"a": 1, "b": 2}
del d["a"]
print(d.keys().join(","))   // b

var items = [1, 2, 3]
del items[1]
print(items.join(","))      // 1,3
```

The native backend has `del` too: the removal of a name, of a key of a dict
and of an item of a list all work, and the failures read like the failures
of the machine.

### The generators

A function that gives a value with `yield` is a generator. It gives its
values one at a time, and the program asks for the next one.

```bun
fn counter(start) {
    var value = start
    while true {
        yield value
        value = value + 1
    }
}

let g = counter(1)
print(next(g))    // 1
print(next(g))    // 2
```

A generator works in a `for` loop as well, and the loop ends when the
generator is over.

```bun
fn steps() {
    yield 1
    yield 2
}

for value in steps() {
    print(value)
}
```

The body of a generator does not run until the program asks for the first
value, and it never runs ahead of the program that reads it: the value of
a `yield` is the value that the program sends back into the generator.

```bun
fn echo() {
    let answer = yield 1
    yield answer
}

let g = echo()
print(next(g))       // 1
print(send(g, 7))    // 7
```

`next(generator)` gives the next value of a generator, and
`next(generator, default)` gives the default value when the generator is
over. `send(generator, value)` sends a value into the generator and
gives its next value.

The native backend does not have generators yet and refuses a program
that uses them, by name.

## Structs and methods (Phase 17)

A `struct` is a type of value that holds named fields. It is the first
half of the type-system spine of the language: the pieces a program
builds its own types with.

```bun
struct Point {
    var x: int,
    var y: int
}

impl Point {
    fn sum(self) -> int {
        return self.x + self.y
    }

    fn bump(self, by: int) {
        self.x = self.x + by
        self.y = self.y + by
    }
}

var p = Point(3, 4)
print(p.x)       // 3
print(p.sum())   // 7
p.bump(1)
print(p.y)       // 5
```

The rules of the language:

- A field is written `let` (read-only), `var` (writable), or with neither
  (writable). A field may carry a type and a default value:
  `var count: int = 0`.
- The constructor is the name of the struct: `Point(3, 4)`. The arguments
  are positional and follow the order of the fields. A field with a default
  may be left out.
- A struct is a **value**: an assignment or an argument copies it, and the
  copy does not share its fields with the original.
- A method call **borrows** the receiver: `p.bump(1)` changes `p` itself.
  The receiver is the first parameter of the method, and it is named `self`.
- A method that writes to `self.<field>` is a mutating method, and it may
  only be called on a `var` name. A `let` name cannot be changed, through a
  method or otherwise.
- Two structs with the same fields are two different types.
- An `impl` block may come after the `struct` it names, and several `impl`
  blocks for one struct are merged.

The checker knows the fields of a struct, the methods of an `impl`, and the
types of their arguments, so a wrong field, a wrong argument, or a write to
a read-only field is an error before the program runs:

```bun
struct Point {
    let x: int
}

var p = Point(1)
p.x = 2        // error: cannot assign to immutable field 'x'
```

Every engine of the language runs the same program the same way: the tree
walker, the stack VM, the register VM, the native backend, and the
self-hosted front end.

## Protocols (Phase 18)

A `protocol` names the methods a value must have. It is how a program says
"any value of this shape" without saying what the shape is made of.

```bun
protocol Shape {
    fn area(self) -> float
    fn name(self) -> string
}

struct Circle {
    var r: float
}

impl Circle {
    fn area(self) -> float {
        return 3.0 * self.r * self.r
    }

    fn name(self) -> string {
        return "circle"
    }
}

fn show(shape: Shape) {
    print(shape.name())
    print(shape.area())
}

show(Circle(2.0))
```

The rules of the language:

- A protocol holds method signatures without a body. The first parameter of a
  signature is the receiver, and it is named `self`.
- A type satisfies a protocol when it has **every** method of the protocol.
  The check is structural: there is no `impl Shape for Circle`, and a type
  does not say that it satisfies a protocol.
- A protocol may be written as the type of a parameter, of a field, or of a
  variable. The value is then checked against the methods of the protocol.
- A protocol is a type, so it is not a value: `let s = Shape` is an error.
- A method call on a protocol is checked against the signature of the
  protocol: the number of the arguments and their types.

The checker names the method that is missing, because that is the part the
program has to add:

```bun
protocol Shape {
    fn area(self) -> float
}

struct Point {
    var x: int
}

fn show(shape: Shape) {
    print(shape.area())
}

show(Point(1))
// error: type 'Point' does not satisfy protocol 'Shape': missing method 'area'
```

## Generics (Phase 19)

A type parameter stands for a type that is not known yet. The checker finds
the type from the arguments of the call, and the type of the call is the
return type with the type arguments in place of the type parameters.

```bun
fn first<T>(xs: list<T>) -> T {
    return xs[0]
}

fn total<T: Num>(xs: list<T>) -> T {
    var sum = 0
    for x in xs {
        sum = sum + x
    }
    return sum
}

print(first([1, 2]))
print(first(["a", "b"]))
print(total([1, 2, 3]))
```

The rules of the language:

- A name between angle brackets after the name of the function is a type
  parameter: `fn first<T>(...)`. It is a type inside the function, so it may
  be written as the type of a parameter, of a variable or of the result.
- The body of a function with type parameters is checked **once**, on its
  own: the checker does not walk the program once per type.
- A bound says which types the type parameter may not leave: `fn total<T: Num>`.
  The bounds are `Num` (the numbers), `Ord` (the numbers and the strings),
  `Eq` and `Hash` (the types that can be compared or used as a key) and
  `Show` (every type). A bound that the argument does not satisfy is an error
  at the call.
- A type parameter may stand for the type of the elements of a list:
  `list<T>`. The checker keeps the type of a list, so `first([1, 2])` is an
  `int` and `first(["a"])` is a `string`.
- The types are **erased** when the program runs. There is one function for
  every type parameter, not one copy per type: the register code and the C
  backend carry no type information, so a generic function is the same code
  for every type and the phase adds no opcode.
- A type parameter outside a function is an unknown type: `let x: T = 1` is an
  error.
- A type argument may itself be a type with arguments: `list<list<int>>`, or
  in Bun's word form `list of list of int`. A function type is a type too, so
  `fn apply(f: fn(int) -> int, x: int) -> int` is checked and the call
  `f(x)` is checked against the signature. `dict of string to list of int`
  is the word form of a dictionary with a nested value type.

The checker names the type that does not fit and the bound it does not
satisfy, because that is the part the program has to change:

```bun
fn total<T: Num>(xs: list<T>) -> T {
    var sum = 0
    for x in xs {
        sum = sum + x
    }
    return sum
}

print(total(["a"]))
// error: type 'string' does not satisfy the bound 'Num' of type parameter 'T'
```

## Results and the `?` operator (Phase 20)

A result is a value that holds either a success or a failure. `Ok(value)`
makes a success and `Err(error)` makes a failure. A result is data, so it
may sit in a list, in a field or in a dict.

```bun
fn parse(s: string) -> result {
    if s == "" {
        return Err("the text is empty")
    }
    return Ok(len(s))
}
```

The `?` operator takes the value out of a success and passes a failure
along. The value of `parse(s)?` is the number of characters when the text
is not empty, and the enclosing function returns the failure unchanged
when it is.

```bun
fn twice(s: string) -> result {
    let n = parse(s)?
    return Ok(n * 2)
}

print(twice("bun")["ok"])
print(twice("")["err"])
```

The rules of the language:

- `result` is the name of the type. A function that returns a result says
  `-> result`.
- `Ok` and `Err` take one argument each and make a result. The value of a
  success sits under the key `ok`, and the error of a failure under `err`.
- `is_ok(value)` and `is_err(value)` are **functions**, not methods, so
  they do not collide with the methods of a program. A value is a success
  when it is a dict with the key `ok`, and a failure when it is a dict with
  the key `err` and without the key `ok`.
- The `?` is only allowed **inside a function**, and the function has to
  return a result. The checker says so when it does not.
- A value whose type is known and is not a result cannot carry a `?`: the
  checker names the type that is wrong.
- A value whose type is not known yet (`any` or `dict`) is left to the
  runtime. A value that is not a result at all is a runtime error.

The checker names the part of the program that has to change:

```bun
fn f() -> int {
    return Ok(1)?
}
// error: the '?' operator needs a function that returns 'result'
```

Every engine of the language runs the same program: the tree, the stack VM,
the register VM, the C backend and the self-hosted front end.

## Enums (Phase 21)

An enum is a named choice: one value of a set of variants. A variant holds
no fields or a fixed number of fields, the way a struct holds its fields.

```bun
enum Color {
    Red
    Green
    Blue
}

enum Shape {
    Circle(float)
    Rect(float, float)
}
```

The name of the enum is not a value: a variant picks its fields, and the
variant is the value. A variant without fields is written on its own, and a
variant with fields is a call.

```bun
let color = Color.Green
let shape = Shape.Rect(3.0, 4.0)
```

A `match` answers for one variant, and its pattern binds the fields of the
variant as names. A case that names the variant alone answers for the
variant that holds no fields.

```bun
fn area(s: Shape) -> float {
    match s {
        Shape.Circle(r) => return 3.14159 * r * r
        Shape.Rect(w, h) => return w * h
    }
    return 0.0
}

match color {
    Color.Red => print("red")
    Color.Green => print("green")
    Color.Blue => print("blue")
}
```

The rules of the language:

- `enum` is the name of the type. A function that returns an enum says
  `-> Shape`.
- The fields of a variant have the types of the fields of a struct. A
  variant may be a plain name: `Shape` with the fields of no variant is
  not a value.
- The name of the enum is not a value, like the name of a protocol: a
  program that writes `Shape` alone is told that the name is not a value.
- The checker counts the fields of a variant: a call with the wrong number
  of arguments, a variant that is not declared and an enum that is not
  declared are all errors before the program runs.
- Every engine builds the same value, the same way it builds a dict: the
  answer of `type_of(Color.Green)` is `"dict"` and the value holds its
  fields under the name of the variant.

```bun
print(type_of(Color.Green))
print(Color.Green)
```

prints

```text
dict
{type: Color, kind: Green, fields: []}
```

## Options and the `?` operator (Phase 22)

An option is a value that may be missing. `some(value)` holds a value and
`none()` holds the missing one.

```bun
fn find(table: dict, key: string) -> option {
    if table.has(key) {
        return some(table[key])
    }
    return none()
}

print(is_some(find({"a": 1}, "a")))
print(is_none(find({"a": 1}, "b")))
```

The `?` of an option gives its value in a function that answers an option,
and a `none` is passed along the way a failure is passed along: the value
of `find(table, "a")?` is the value under the key when it is there, and the
enclosing function answers `none()` when it is not.

```bun
fn first(table: dict) -> option {
    let value = find(table, "a")?
    return some(value * 2)
}
```

The rules of the language:

- `option` is the name of the type. A function that returns an option says
  `-> option`.
- `some` takes one argument and `none` takes none, like `Ok` and `Err`.
- The `?` of an option is only allowed inside a function, and the function
  has to return an option: the checker says so when it does not, and the
  same way it does for a result.
- An option may not walk a `for`: an option is a value, not a sequence.
- An option is data: the answer of `type_of(none())` is `"dict"`.

## The iterator protocol (Phase 23)

A `for` walks a list, a string, a dict or a set, and it walks any struct
that answers `next`. The method answers `some(item)` for the next item and
`none()` for the end of the sequence.

```bun
struct Counter {
    var count: int
    var limit: int
}

impl Counter {
    fn next(self) -> option {
        if self.count >= self.limit {
            return none()
        }
        self.count = self.count + 1
        return some(self.count)
    }
}

for n in Counter(1, 4) {
    print(n)
}
```

prints

```text
2
3
4
```

The rules of the language:

- The receiver of `next` is borrowed across the loop, the way a method
  call borrows it: a `next` that writes to a field keeps walking, and the
  value keeps its place after the loop ends.
- `next` has to answer with an option: a value of another kind is a
  runtime error, and so is a struct that has no `next`.
- A loop may stop with `break`, and the value keeps its place: the `count`
  of a counter that stopped at 3 is 3.
- The engines call the `next` of a value their own way, the way they call
  any method: the tree, both VMs and the C backend run the same program.

## Struct patterns (Phase 24)

A case of a `match` names a struct and the fields it wants to test. The
subject has to be a value of that struct, and a field pattern tests its
value or binds it. A struct of another type, a dict or a list never
answers a struct pattern.

```bun
struct Point {
    var x: int
    var y: int
}

fn where(p: Point) -> string {
    match p {
        Point(x: 0, y: 0) => return "origin"
        Point(x: 0, y) => return "axis"
        Point(x, y) => return "field"
    }
    return "none"
}

print(where(Point(0, 5)))
print(where(Point(2, 7)))
```

prints

```text
axis
field
```

A field pattern is any pattern: a literal, a name, a list, a dict, even
another struct. The inner struct fields are tested in their turn.

```bun
struct Point {
    var x: int
    var y: int
}

struct Line {
    var start: Point
    var end: Point
}

match Line(Point(0, 0), Point(0, 4)) {
    Line(start: Point(x: 0, y: 0), end) => print(end.y)
    Line(start, end) => print("flat")
}
```

prints

```text
4
```

The checker reads the shape of the program before it runs, so a name
that is not a struct, or a field the struct does not have, is an error
and not a failed match.

```text
error: unknown field 'z' on struct 'Point' in a pattern
```

```text
error: unknown struct 'Nope' in a pattern
```

The rules of the language:

- A struct pattern answers for a value of the named struct alone: a
  dict, a list or a struct of another type never answers it.
- A field pattern is any pattern: a literal, a name, a list, a dict, an
  `or` or another struct.
- A name that binds a field binds the value of that field, the way a
  name of a list pattern binds the value of its item.
- The checker reads the shape of the program before it runs: an unknown
  struct or an unknown field is an error and not a failed match.
- The engines test the fields the same way: the tree, both VMs and the C
  backend run the same program.

## The `with` and the `scope` under the C backend (Phase 25)

The C backend turns the register code of a program into C. The `with`
statement and the `scope` statement run under it now, so every engine of
the language runs the same program.

A `with` runs its body between the `__enter__` and the `__exit__` of its
targets, and the answer of the `__exit__` decides whether a failure goes
on. A `scope` runs its body in a task group: the tasks it spawned are
joined before the scope ends, and the first failure of a child is the
failure of the scope.

```bun
scope {
    let a = spawn { return 1 + 1 }
    let b = spawn { return 2 + 2 }
    print(task_join(a))
    print(task_join(b))
}
print("after scope")
```

prints

```text
2
4
after scope
```

A child that fails makes the scope fail, and the failure of the body wins
over the failure of a child.

```bun
try {
    scope {
        let bad = spawn { throw "child failed" }
    }
    print("no error")
} catch e {
    print("caught " + e)
}
```

prints

```text
caught child failed
```

The rules of the language:

- A task runs on a thread of its own, and the values it makes stay alive
  for the task that joins it.
- A task of a group is joined before the group ends, in the order the
  tasks were spawned.
- A `cancel` is a flag: the task sees it when it asks, and the task that
  asked for the cancel does not stop it.
- The backend refuses nothing of the two statements any more: a program
  that uses them runs under every engine.

## The native tier (Phase 11)

The stack VM is the reference semantics of the language. The register VM is
a second machine that runs the same programs: the values of an expression
live in the registers of a frame instead of on an operand stack, and every
instruction names its operands.

```
source ──> stack bytecode ──> registerizer ──> register code ──> register VM
                │                                        │
                └──────── the golden corpus ───────────┘
```

The register code is verified before it runs. The verifier proves that the
registers are inside the file, that the jumps land on an instruction of the
same function, that the depth of the expression is the same on every path
that reaches an instruction, and that every function ends with a return or
a halt. A program that does not pass the verifier is a runtime error that
says which function and which instruction are wrong.

The superinstruction tier fuses the pairs of loads that sit next to each
other, so the program pays for one dispatch instead of two. The fusion
happens at load time, on the code that the verifier has already checked,
and the fused code goes through the verifier a second time.

```bash
bun --engine register program.bun          # the register tier
bun --engine register --tier program.bun   # with the superinstructions
```

The rule of the phase: a program that prints something different under
another engine is a bug in the tier, never a difference in the language.
The golden corpus of the test suite runs under every engine, and
`tests/test_tiers.py` runs the same program under every tier and compares
the output byte for byte.

## The native backend (Phase 13)

The backend reads the register code of the native tier and emits C. One C
function per Bun function, one label per instruction, and the jumps become
`goto`, so the shape of the code on the page is the shape of the code in the
register file.

```
source ──> stack bytecode ──> registerizer ──> register code ──> C ──> binary
```

The system compiler does the work of the optimisation, because the work of
the optimisation is the one thing a language should not write twice.

```bash
bun --engine c program.bun
```

The backend never changes the language. The stack VM stays the reference and
the default engine; the backend is opt-in, and it is measured against it.

```
a program with a loop and a recursion (the fastest of 3 runs)
  vm              8169.9 ms
  c (the run)      777.5 ms
  c (the build)   3892.9 ms
  the native backend is 10.5 times faster
```

The number comes from `python3 tools/bench_c.py`, and it is the run time and
the build time apart, because the build is a price of the backend and not a
part of the run. The run of the backend is about ten times faster than the
run of the stack VM on the machine of the phase.

The binary of a program is kept under `~/.cache/bun/c`, so the second run of
the same program starts at once instead of paying for the compiler again.

The backend says no rather than guessing. A construct it cannot translate is
refused at compile time, with the name of the construct:

```bash
$ bun --engine c program.bun
error: the C backend does not support the scope statement
```

The `scope` and the `yield` are refused that way, and so is a builtin the
backend does not have:

```bash
$ bun --engine c program.bun
error: the C backend does not support the builtin 'ffi_load'
```

The oracle is the golden corpus, the same as everywhere else: 33 programs
print the same bytes under the backend, 4 are refused by name, and none of
them prints something else.

### The backend links its modules

The backend links the modules of a program into the program itself. A module
is compiled with the compiler of the language, its body becomes functions of
the C program, and the values it exports live in a table that the import
fills. A module is run once, the first time it is imported, and the second
import finds the table of the first run, like the machine does.

```bun
import { add } from "./math.bun"
print(add(2, 3))
```

```bash
$ bun --engine c program.bun
5
```

A module that the backend cannot translate is refused by name, with the
name of the builtin or of the construct it does not have:

```bash
$ bun --engine c program.bun
error: the C backend does not support the builtin 'ffi_load'
```

A plain `import { a } from "..."` is translated. A namespace import is a
construct the backend does not have yet, so it is refused by name rather
than silently miscompiled:

```bash
$ bun --engine c program.bun
error: the C backend does not support namespace imports ('import "path" as ns')
```

The `match` of the language is a pattern of the backend too. A case is a
plan, the plan is filled when the program starts, and the matcher of the
runtime walks it. The bindings of a case are collected first and applied
after, so a case that does not match leaves nothing behind. A case has a
scope of its own, so the names that its pattern binds leave the program when
the case ends, and a name of a pattern hides the name of the module for the
case, the same way the machine hides it.

The files of a program are the files of the machine: `read_file`,
`write_file`, `append_file`, `file_exists` and `getenv` work under the
backend, and their failures say the same words as the failures of the
machine.

The set of the language is a set of the backend too. The values of a set,
the order of the values, the methods of a set and the operators of two sets
are the same under the backend and under the machine, and the builtin
`set` is a call of the C function of the runtime.

```bun
let a = set([1, 2, 3])
let b = set([2, 3, 4])
print(a | b)     // {1, 2, 3, 4}
print(a & b)     // {2, 3}
print(a - b)     // {1}
print(a.values()) // [1, 2, 3]
```

The `with` of the language is a `with` of the backend too. The target of the
statement is a dictionary that holds `__enter__` and `__exit__`, the target is
entered, the body runs, and the target is left. A target that fails is left
with the message of the failure, and a target that swallows the failure
swallows it.

```bun
with target("a") as value {
    print(value)
}
```

The name of the statement lives in the environment of the scope that holds
it, because the statement defines the name there, and the name leaves the
scope when the scope ends. The targets of the statements of a function wait
on a stack of their own, and the counters of a function that catches an
error live in the memory: an error jumps into the frame of the function, and
a counter that the compiler of the system keeps in a register would have a
value that nobody knows.

The secret and the dump of the language are the secret and the dump of the
backend too. A secret is a value of its own kind, every rendering of it is
`***`, and only the method `reveal` gives the value back. The dump of a value
is the dump of the machine: the keys of a dictionary are in order, the values
of a set are in the order of the set, and a secret inside a dump is `"***"`.

```bun
let token = secret("hunter2")
print(token)            // ***
print(dump({"key": token}))  // {"key": "***"}
print(token.reveal())   // hunter2
```

### The names live in the frame

The first version of the backend kept every name in a table of strings and
built a new table for every call and for every turn of a loop. A loop of ten
million turns paid ten million tables, and the memory of the run grew to
gigabytes.

The backend reads the register code and works out, for every name, whether a
closure ever needs it. A name that no closure takes lives in a slot of the
frame of the function that owns it, like a local variable of C. A name that a
closure takes, or a name that a jump may skip, stays in the table of the
scope, because a closure may look it up later. The table of a scope is built
only when the scope holds such a name, and a function that has no closure
builds no table at all.

The measurement of the change, on the machine of the phase:

```
a loop of ten million turns
  plain c         4.3 ms   peak     10.3 MB   10000000
  bun c         130.1 ms   peak     10.3 MB   10000000
  bun vm      102396.4 ms   peak     12.0 MB   10000000

the recursion of fib(30)
  plain c         6.0 ms   peak     10.4 MB   832040
  bun c         197.9 ms   peak     10.4 MB   832040
```

Before the change the loop took 56.9 seconds and 4.7 gigabytes of memory,
and the recursion of `fib(30)` took about 96 seconds. The loop is now 440
times faster and the memory of the run is the memory of the program, and the
recursion is 490 times faster.

The numbers come from `python3 tools/bench_c.py` and from the benchmark of
the frame, `/tmp/opencode/work/bench10m.py`, which measures the wall time and
the peak memory of every engine.

### The registers are variables

The registers of the expression were an array of the frame of the function.
An array lives in the memory, so a loop wrote every register to the memory
on every step, and the compiler could not keep a value in a register of the
machine.

The backend now gives every register of a function a variable of its own.
The compiler keeps the variables in the registers of the machine, and the
loop writes nothing to the memory but the name of the loop.

A function that catches an error is the exception: the error jumps into the
frame of the function, and the values of an automatic object would be lost
by the jump, so the frame of such a function lives in the memory.

### The names that never change are static

The lookup of a name in the table of the scope was the most expensive part
of a call: the recursion of `fib(30)` looks the name of the function up
twice per call, and the lookup is a hash and a comparison of the names.

The backend reads the program and finds the names that never change: a name
of a module that the program defines once, with a function, and never
assigns and never removes. Such a name is read from a static variable, and
the variable holds the function from the moment it is defined. A name that
an enclosing function binds, a name that is defined twice and a name that
the program assigns are looked up every time, as before.

### The calls of a known name are direct

A call of a name that never changes does not have to look the function up
either. The backend knows the function, so it writes the call of the C
function of the name, and the compiler of the system sees which function is
called: it can inline the call and keep the arguments in the registers of
the machine.

The environment of the function is a static variable too, so the call does
not look the environment of the closure up either.

### The strings of the program are built once

A string of the program is a string, and not one string for every use of
it. The backend writes the strings of the pool of the program into
variables, builds them when the program starts, and every use reads the
variable.

The difference is large: a loop of ten million turns that uses a string
took 6.7 seconds when the string was built at every use, and takes 0.77
seconds now.

### The calls of a builtin are direct

A name of the language that the program never defines and never changes
always holds the builtin of the language. The call of such a name does not
look the builtin up in the environment, and the compiler of the system sees
which builtin is called.

```c
BunValue call_args[1];
call_args[0] = r1;
BunValue result = bun_builtin_len(call_args, 1);
```

A loop of ten million calls of a builtin went from 765.8 ms to 509.7 ms
with this change alone.

### The builtins of the program are static

A builtin of the language lives in the table of the globals, and the lookup
of a name in that table is the most expensive part of a read. A builtin that
the program reads is therefore copied into a static variable once, when the
program starts, and a read of the name reads the variable.

```c
static BunValue bun_builtin_static_0;
...
bun_builtin_static_0 = bun_env_get(globals, "len");
...
r0 = bun_builtin_static_0;
if (r0.tag == BUN_NULL) {
    r0 = bun_env_get(env, "len");
}
```

The static holds nothing until the program starts, and the check of the
fallback keeps the read correct when the program runs before the setup.

Only a builtin that the program never defines and never changes is kept in a
static. A program that binds the name of a builtin, that changes it, that
removes it, or that a pattern of a `match` binds, reads the table of the
globals as before.

A loop of ten million calls of a builtin went from 509.7 ms to 286.7 ms
with this change alone.

### The keys of a dictionary are in a table

A dictionary of the machine is a table of the keys, and a lookup of a key is a
hash and a probe. The first version of the backend walked the keys of the
dictionary for every read, and a program that filled a dictionary of a hundred
thousand keys paid five billion comparisons.

The backend keeps the keys of a dictionary in a table of its own, and the
values of a set in the same way. The size of the table is always a power of
two, so the slot of a key is a mask and not a division, and a division costs
more than the rest of the lookup.

```
a dictionary of a hundred thousand keys, filled and read back
  bun c       291.2 ms
  bun vm      5202.0 ms
```

The same program took more than two minutes under the backend before the
table, and the machine never walked the keys.

### The methods of a type are found by their first letter

A call of a method looks the name of the method up in the list of the methods
of the type. The first version of the backend compared the name with the name
of every method of every type, one after the other, and a method of a string
was compared with thirty names before it was found.

The backend looks the first letter of the name up first, and compares the
name with the names that begin with that letter only.

```c
switch (method[0]) {
case 'p':
    if (strcmp(method, "push") == 0) {
        ...
    }
    break;
...
}
```

A million calls of a method went from 58.4 ms to 7.9 ms with this change
alone, and the call of a method of a list is now as cheap as the call of a
builtin.

### The flags of the compiler of the system

The backend builds the program with `-O3` and with two flags of its own.

`-falign-loops=32` puts the head of a loop on a boundary of 32 bytes. A
loop of a program is the place where the speed matters most, and an aligned
loop runs faster.

`-fno-guess-branch-probability` tells the compiler of the system not to
guess the way a branch goes. A guess makes the compiler lay the blocks of
the program out for the guess, and the guess is wrong for the loops of a
program often enough that the value of a loop stays in the memory instead
of the registers of the machine. Without the guess, every loop of a program
runs at the same speed: the loop of ten million turns took 12.1 ms with the
flag, and took between 4.6 ms and 21.0 ms without it, according to the
shape the compiler of the system happened to give it.

The measurement of the changes, on the machine of the phase:

```
a loop of ten million turns
  plain c         4.8 ms   peak     10.9 MB   10000000
  bun c          10.2 ms   peak     10.9 MB   10000000
  bun vm      109390.4 ms   peak     12.2 MB   10000000

the recursion of fib(30)
  plain c         6.6 ms   peak     11.0 MB   832040
  bun c          25.0 ms   peak     11.0 MB   832040

ten million calls of a builtin
  bun c         286.7 ms   peak    153.9 MB   30000000
  bun vm      192450.5 ms   peak    395.0 MB   30000000
```

The loop went from 130.1 ms to 10.2 ms, the recursion from 197.9 ms to
25.0 ms, and the calls of a builtin from 765.8 ms to 286.7 ms. The numbers
come from the same benchmark as the ones above.

Most of the time of the last case is the list of ten million numbers that
`range` builds: the list holds 160 MB, and the pages of that memory cost
more than the calls themselves. A loop of ten million calls of a builtin
that does not build a list takes 11 ms.

The measurement of the backend today, after the `with`, the secret and the
dump arrived, is the same:

```
a loop of ten million turns
  plain c         5.4 ms   peak     10.8 MB   10000000
  bun c          15.2 ms   peak     10.8 MB   10000000
  bun vm      111227.8 ms   peak     12.4 MB   10000000

the recursion of fib(30)
  plain c         6.4 ms   peak     10.9 MB   832040
  bun c          25.3 ms   peak     10.9 MB   832040

ten million calls of a builtin
  bun c         263.4 ms   peak    153.9 MB   30000000
  bun vm      203289.1 ms   peak    395.0 MB   30000000
```

### A failure of the backend has a picture

The backend writes the position of the source before the instructions that
can fail, and the program carries the lines of the source and the table of
the advice of the machine. A failure of the backend therefore reads like a
failure of the machine, down to the caret and the hint:

```
$ bun --engine c program.bun
error: index 7 out of range
  --> program.bun:2:7
   |
 2 | print(xs[7])
   |       ^
  hint: the index is past the end of the container; the first index is 0 and the last one is len(container) - 1
```

The table of the advice is the table of `bun/errors.py`, so the two never
drift apart.

## The machine surface (Phase 14)

The language is queryable, not just readable. An assistant drives a session
of Bun over JSON-RPC 2.0, one object per line, on the standard input and
the standard output.

```bash
bun repl --json
```

```json
{"jsonrpc": "2.0", "id": 1, "method": "eval", "params": {"source": "1 + 1"}}
{"jsonrpc": "2.0", "id": 1, "result": {"value": 2, "type": "int", "printed": "2"}}
```

The answer is a value, not a text: the caller asks for a number and gets a
number. The text of the value is there as well, because a human reads the
text.

| Method | What it does |
|--------|--------------|
| `eval` | run the source in the session and return the value |
| `check` | check the source and return the diagnostics |
| `compile` | return the bytecode of the source |
| `symbols` | return the names the session holds |
| `docs` | return the documentation of a symbol |
| `api` | return the table of the builtins |
| `reset` | empty the session |
| `shutdown` | end the session |

The session is a session: a name defined by one call is there for the next
one.

```json
{"jsonrpc": "2.0", "id": 1, "method": "eval", "params": {"source": "let x = 41"}}
{"jsonrpc": "2.0", "id": 2, "method": "eval", "params": {"source": "x + 1"}}
{"jsonrpc": "2.0", "id": 2, "result": {"value": 42, "type": "int", "printed": "42"}}
```

A failure is a failure of the protocol, and it keeps the two channels of the
language: the kind of the error is `lex`, `parse`, `type` or `runtime`, and
the data carries the message, the line and the column.

```json
{"jsonrpc": "2.0", "id": 3, "method": "eval", "params": {"source": "1 +"}}
{"jsonrpc": "2.0", "id": 3, "error": {"code": -32000, "message": "unexpected token EOF", "data": {"kind": "parse", "line": 1, "col": 4}}}
```

## The Ankita Music Bot

`ankita-music/` is the reference application of the language: a music bot
for Telegram, written in Bun, with the commands, the queue, the playlists,
the persistence layer and the playback of the tracks.

```bash
BOT_TOKEN=... API_ID=... API_HASH=... OWNER_ID=... \
    python3 -m bun ankita-music/bot/main.bun
```

The bot runs on the Bot API alone, and it needs two programs of the system
for the playback:

| Program | What it does | Without it |
|---------|--------------|------------|
| `yt-dlp` | fetches the audio of a track, and deciphers the protected formats | the bot cannot download a track |
| `ffmpeg` | turns the track into the voice message of Telegram | the bot cannot send a voice message |

Both are optional: the bot starts without them, and it says what it cannot
do. With them, a `/play` in a chat resolves the track, downloads it,
converts it and sends it as a voice message of the chat.

```bash
pip install --break-system-packages yt-dlp
apt-get install -y ffmpeg
```

The voice *chat* of a group is a different thing: it needs the user side
of the protocol, a phone number and the group call itself. That part
lives in `ankita-music/bot/mtproto/` and it waits for the credentials of
an account:

```bash
BOT_TOKEN=... PHONE_NUMBER=... API_ID=... API_HASH=... \
    python3 -m bun ankita-music/bot/mtproto_login.bun
```

## Tests

The golden corpus is the normative specification of the language: every
program of `tests/golden/` prints the bytes of its `.out` file, under
every engine.

```bash
bun test                 # the golden corpus
bun test --json          # the same, as a JSON report
bun test --doc           # the examples of the documentation
```

The suite of the language itself runs under pytest:

```bash
pip install --break-system-packages pytest
python3 -m pytest -v
```

## Roadmap

- Phase 1: tree-walking interpreter — DONE
- Phase 1.5: methods, dicts, file I/O — DONE
- Phase 1.6: module system (`import`/`export`) and converted tools — DONE
- Phase 2: static type checker — DONE
- Phase 3: error handling (`try`/`catch`/`throw`), `list.sort()`, mime tool conversion — DONE
- Phase 3.5: bytecode compiler + stack VM; tree-walker retained as the differential oracle; `--engine tree|vm` to select — DONE
- Phase 4: front-end self-hosting (lexer, parser, compiler in Bun; `--front-end bun`) — DONE
- Phase 5: self-hosted type checker (`selfhost/checker.bun`) with error parity — DONE
- Phase 6: Pythonic surface — f-strings, slices, comprehensions, defaults and variadic parameters, unpacking, `finally` and exception chaining, `with`, the `Secret` type, undefined-name detection, the documentation registry (`bun doc`, `bun test --doc`, `bun api --json`) — DONE
  - Deferred to a later phase: Bun-written VM, serialized bytecode, default front end, self-hosted REPL and runtime module loading
- Phase 7: performance and structured concurrency — the `scope` statement (task groups, cooperative cancellation, `spawn { ... }`), a cached method dispatch, a leaner VM dispatch loop, a published startup budget, an instruction profiler (`bun compile --profile`) — DONE
  - Deferred to a later phase: a Bun-written VM, serialized bytecode, shape-based inline caches
- Phase 9: the native stacks — `bun:tensor`, `bun:sec`, `bun:game` and `bun:web`, all written in Bun — DONE
  - Deferred to a later phase: the GPU backend of the game stack
- Phase 10: the language surface — the bit operators, a loop over pairs, a loop over a dict, `assert` and `match` (with the alternatives, the guards and the tails of a case), and the `else` of a loop — DONE
  - Deferred to a later phase: class patterns
- Phase 11: the native tier — the register VM, the verifier, the superinstruction tier — DONE
  - Deferred to a later phase: the WASM backend, a counted fusion, a full optimising JIT
- Phase 12: the model stack — `bun:ai`, with the layers, the attention, the block of a transformer, the model, the format, the losses, the optimisers, the training loop, the tokenisers and the sampler — DONE
  - Deferred to a later phase: attention and the transformer, a binary model format, a subword tokeniser, a compiled backend for the kernels
- Phase 13: the C backend — the register code becomes C, the system compiler does the optimisation, the unsupported constructs are refused by name at compile time, the run of the native backend is about ten times faster than the run of the stack VM — DONE
  - DONE since: the `match` of the language, the linker of the modules, a picture of the failure like the one of the VM, a cache of the compiled programs
  - DONE since: the `with` and the `scope` under the backend
- Phase 14: the machine surface — `bun repl --json`, the session of the language over JSON-RPC 2.0, a value comes back as a value — DONE
  - Deferred to a later phase: the completion of a name in the middle of a line, a picture of the failure in the data of the error
- Phase 16: the everyday language — the set, the type aliases `number` and `text`, the decorators — DONE
  - Deferred to a later phase: the `del` statement, the generators
- Phase 17: the first half of the type-system spine — `struct`, `impl`, the field access, the methods of a struct, and the value semantics of a struct — DONE
- Phase 18: the protocols — a `protocol` names the methods a value must have, the check is structural, and a protocol may be the type of a parameter, of a field or of a variable — DONE
- Phase 19: the generics — a type parameter stands for a type that the checker finds from the arguments, a bound says which types the parameter may not leave, and the types are erased when the program runs — DONE
  - Deferred to a later phase: the function type as a type argument, the nested generics
- Phase 20: the results — `result` names a value that is either a success or a failure, `Ok` and `Err` make one, and the `?` takes the value out of a success and passes a failure along — DONE
  - Deferred to a later phase: the `?` on a value of a type that is not known yet at the checker
- Phase 21: the enums — `enum` names a choice of variants, a variant holds the fields of a struct, a match pattern binds them, and the value of every engine is the same dict — DONE
- Phase 22: the options — `option` names a value that may be missing, `some` and `none` make one, the `?` gives its value and passes a `none` along, and a `for` refuses to walk one — DONE
- Phase 23: the iterator protocol — a `for` walks a struct that answers `next` with `some(item)` and `none()`, the receiver is borrowed across the loop, and the value keeps its place — DONE
- Phase 24: the struct patterns — a case of a `match` names a struct and its fields, a field pattern tests its value or binds it, a struct of another type never answers it, and the checker refuses an unknown struct or an unknown field before the program runs — DONE
- Phase 25: the `with` and the `scope` under the C backend — the `with` runs the body between the `__enter__` and the `__exit__` of its targets, the `scope` runs its body in a task group whose tasks are joined before the scope ends, and a failure of a child is the failure of the scope — DONE
- Phase 26: the everyday syntax — the compound assignment, the `++` and the `--`, the `??` and the match that answers a value — DONE
- Phase 27: the containers speak — `map`, `filter`, `reduce`, `find`, `any`, `all`, `each`, a `sort` with a comparator, a `sort_by`, the `items()` of a dict, the `len` of a dict and a `print` of many values, and the checker refuses a method a container does not have before the program runs — DONE
## The language packs — Bun in 118 human languages

The keywords of Bun are not fixed to English: a pack renames them, and
the same engines compile the program.

```bun
#lang: hi
मानी नाम = "दुनिया"
print("नमस्ते " + नाम)
```

```bun
#lang: zh
让 名字 = "世界"
print("你好 " + 名字)
```

`bun langs` lists the packs, `--lang <code>` picks one and `--lang auto`
detects it from the words of the program. The builtins keep their English
names on purpose. The pack of a language translates all 33 keywords; a
partial pack leaves the missing word in English and stays usable.

## The other languages — from Bun, and to Bun

`run_language(language, code, args?, timeout?)` runs a piece of another
language and answers a dictionary: `ok`, `status`, `stdout`, `stderr`,
`build_failed`, `seconds`.

```bun
let answer = run_language("python", "print(6 * 7)")
print(answer["stdout"])
```

Twenty-three languages are wired: python, javascript, bash, sh, ruby,
perl, php, lua, tcl, r, elixir, dart, julia, haskell, awk, sed, c, cpp,
rust, go, java, fortran, zig. A compiled language is built once and the
build is cached by the SHA-256 of the source.

## The reverse engineer — any binary, any language

`bun reverse <binary> [procedure]` and the `bun:rea` stack put
[REA](https://github.com/morluto/rea) behind Bun: the disassembler reads
the binary, Bun asks the questions.

```bun
import { overview, decompile } from "bun:rea"
print(overview("program")["normalized_result.procedure_count"])
print(decompile("program", "calc"))
```

The language of the binary does not matter: ELF, PE or Mach-O; C, C++,
Rust, Go, Zig or a stripped release build.

## Why seven engines

An interpreter is not a slow compiler. The compiler pays the compile
cost on every change; the interpreter pays the walk cost on every run.
Bun ships both, so a line changes in milliseconds while the program is
being written and the finished program runs on the C backend.
`tools/bench_engines.py` measures the gap on one workload; the numbers
are in `docs/reference/engines.md`.

The seven are `tree`, `vm`, `register` (plus `--tier`), `c`, `wasm`, `jit`
and `antar`. The first four run the whole language; `wasm` and `jit` run the
integer core and refuse the rest by name; `antar` runs the control-flow graph
that `bun antar` prints. All of them agree on the programs the maturity probe
runs, and the probe fails if they do not.

## The science stacks — quantum, physics, chemistry

Three stacks make Bun a workbench for the physical world, all of them
written in Bun and loaded by name:

```bun
import { bell, probabilities } from "bun:quantum"
import { photon_energy } from "bun:physics"
import { molar_mass } from "bun:science"

print(probabilities(bell()))        // [0.5, 0.0, 0.0, 0.5]
print(photon_energy(500e-9))        // 3.97e-19 J, a green photon
print(molar_mass("Ca(OH)2"))        // 74.092 g/mol
```

`bun:quantum` is a statevector simulator: the named gates, controlled
gates, measurement that collapses and renormalizes, the Bell and GHZ and
W states, the quantum Fourier transform and Grover's search. Three
qubits with index 5 marked reach `p = 0.9453125` in two rounds, which is
the number the closed form gives.

`bun:physics` carries the CODATA constants and a unit table with a
dimension vector per unit, so `convert(1.0, "m", "kg")` is refused
instead of silently wrong. Mechanics, gravity, relativity, the quantum,
heat, electricity, waves and a little astronomy are built on top.

`bun:science` parses a chemical formula — `Ca(OH)2`, `Al2(SO4)3`, nested
brackets and all — and builds moles, molarity, pH, buffers, radioactive
decay, DNA complement and transcription, and translation of RNA into a
protein from the standard genetic code.

The reference is in `docs/reference/science.md`; the example is
`examples/science.bun`.

## The discovery stack — experimental mathematics

`bun:discovery` is a laboratory for probing numerical claims in the
[openai/math](https://github.com/openai/math) manuscript collection. It is
written entirely in Bun: an arbitrary-precision fixed-point decimal layer
over the bigint builtins, with no new builtins and no native code.

```bun
import { pi_digits, bbp_hex, machin_search } from "bun:discovery"

print(pi_digits(30))        // 3.141592653589793238462643383279
print(bbp_hex(0, 8))        // 243F6A88
print(machin_search(5, 8, 250, 3).len())
```

The stack computes pi to 100 places with Machin's formula, reproduces the
same hexadecimal digits with the BBP spigot — including at digit 1000, where
the modular spigot and the 1250-decimal Machin value both give `49F1C09B` —
and searches for Machin-like formulas that it then verifies exactly to 50
decimals with zero residual. It also measures the empirical irrationality
exponent of pi (family 017), Liouville two-point correlations (family 007),
the Flint-Hills series spike at `n = 355`, the Mahler volume-product bounds
(family 087), the packing density `pi/(2*sqrt(3))`, and statistics mined
from the corpus itself (373 indexed families, 721 linked preprint PDFs, 245
Lean docs).

These are **measurements and re-derivations, not proofs**. A finite
computation cannot settle a claim about all sufficiently large denominators;
the reference document states the limits of each probe explicitly.

`bun tools/discover.bun [path/to/CONTENTS.md]` runs the nine-probe lab
notebook in about five seconds; without an argument it reads
`BUN_MATH_CORPUS`, then falls back to `openai-math/CONTENTS.md` relative to the
working directory. The reference is `docs/reference/discovery.md`; the short
example is `examples/discovery.bun`; the tests are `tests/test_discovery.py`
(15 tests, identical output on all four engines).

## The SUTRA subject — one subject for every subject

SUTRA is a claim you can test: a problem is hard because of vocabulary, not
structure. Strip the vocabulary and every law is a **shape**, and three shapes
cover almost everything — `power` (`f(Lx)/f(x) = L^k`), `exponential`
(`f(x+d)/f(x) = r`) and `logarithmic` (`f(Lx)-f(x) = c`).

`bun:sutra` makes the claim executable. `classify` reverses an unknown law into
a shape from three evaluations; `certificate` then checks an answer four
independent ways (shape, number, dimension, boundary); `groups` shows which laws
from different subjects share a skeleton.

```bun
import { classify, num, catalog, certificate } from "bun:sutra"

fn mystery(x) { return 3.0 * x * x * x }
print(classify(mystery, 2.0, 4.0)["shape"])   // power

let c = certificate(catalog()[0])
print(c["verdict"], c["passed"], c["total"])  // CERTIFIED 4 4
```

Fourteen laws from six subjects are in the catalogue, and they collapse into
four groups: free fall, a pendulum, a random walk and diffusion are all
`power 1/2`; gravity, Coulomb and irradiance are all `power -2`; Hooke, Ohm and
Beer-Lambert are all `power 1`; binary search and the harmonic sum are both
logarithmic. Two problems with the same shape have the same solution, so
learning one teaches all of them.

`bun tools/sutra_lab.bun` runs the whole subject in under a second: the
charter, three black boxes being reversed, fourteen certificates, the groups,
two hard-looking questions answered by exponent alone, two deliberately wrong
answers being rejected, and a six-lesson course with exercises and answers. The reference is `docs/reference/sutra.md`; the
short example is `examples/sutra.bun`; the tests are `tests/test_sutra.py`
(28 tests, identical output on all four engines).

SUTRA is a filter, not a solver: it tells you the shape and rejects wrong
answers, but the formula still has to come from somewhere. `CERTIFIED` means
four independent checks agree, not that the law is true.

## SUTRA at school — class 1 to graduation

`bun:sutra_school` answers "what does a six-year-old actually study?" Fifteen
years, fifteen new ideas: four shapes, seven moves, four instruments, one per
year. Class 1 meets `constant` (add marbles, the glass does not change);
class 2 meets `power` (double the pencils, double the price); class 10 meets
`exponential` (compound interest); class 11 meets `logarithmic` (pH, decibels,
binary search); graduation adds the derivative, the differential equation and
finally the certificate.

The syllabus is a program, not a table of contents. `audit()` checks that each
year introduces exactly one new atom, uses only atoms already taught, and that
each year's own law measures — with `classify` — as the shape that year claims
to teach. It currently returns `CERTIFIED 7 7`, with 15/15 sample laws verified
across 2280 hours.

```bun
import { audit, path, teach, place } from "bun:sutra_school"

print(path())
print(audit()["verdict"])          // CERTIFIED
print(teach(1))                    // the first day of class 1
print(place(8, 12)["stage"])       // class 11
```

Reference: `docs/reference/sutra-school.md`; lab: `bun tools/sutra_school_lab.bun`;
example: `examples/sutra_school.bun`; tests: `tests/test_sutra_school.py`
(15 tests, identical output on all four engines).

## One minus sign — SUTRA on a live physics claim

`bun:hawking_page` is SUTRA applied to the Hawking–Page transition, in the only
form a language can honestly check. A large anti-de Sitter universe has a
critical temperature `Tc = 3/(2 pi L)`; below it hot radiation wins, above it a
black hole wins, and because the two branches cross with different slopes the
change is a jump. That much has been known since 1983.

The module builds the two-branch free energy, measures its shape, and then
runs the experiment the news story is really about: **flip one sign and the
answer changes from "jump" to "no jump"**. Four models share the same `Tc` and
the same `T^4`; only signs differ.

```
model      crosses  Tc        order   high-T winner
crossing   yes      0.47746   first   black hole
flipped    no       none      second  black hole
reversed   yes      0.47746   first   radiation
tangent    yes      0.47746   second  black hole
```

```bun
import { certificate, sign_audit, claim_ledger } from "bun:hawking_page"

let c = certificate(1.0, 1.0, 1.0)
print(c["status"], c["passed"], c["total"])   // CERTIFIED 6 6
for row in claim_ledger() { print(row["status"], row["claim"]) }
```

Six checks, and the fourth is the one that matters: **direction**. `classify`
measures how the output moves when the input moves, and `+T^4` and `-T^4` move
identically — a shape classifier cannot see a sign. The sign shows up only in a
limit, which is why a shape-only argument about a phase transition proves
nothing about the transition. The certificate refuses a negative coupling even
though five of its six checks still pass.

The ledger stays honest: the 1983 results are `KNOWN`, the 2003 small-universe
question is `UNRESOLVED` (a two-branch model has no small-black-hole saddle and
cannot answer it), and the 2026 preprint is `UNVERIFIED` here. The module checks
the *structure* of the claim, not its number.

Reference: `docs/reference/hawking-page.md`; example:
`examples/hawking_page.bun`; tests: `tests/test_hawking_page.py` (24 cases,
identical numbers on `tree`, `vm` and `register`).

## ETH, handled with SUTRA

`bun:eth` takes a claim like "an AI has disproved the Exponential Time
Hypothesis" and asks what shape it is. ETH says 3SAT's growth is not
`power(k)` for any fixed `k`. The module measures a runtime table's **local
exponent** and the slope of that exponent (`alpha` — the exponent of the
exponent): `alpha = 0` polynomial, `0 < alpha < 1` subexponential,
`alpha = 1` exponential. Both of the first two would refute ETH; the third
would not, no matter how small its base. **Correction (2026-11-05):** that last
sentence is wrong. `alpha` is not the invariant ETH is about — see the
`bun:pramana` section below. The DPLL measurements and `UNDETERMINED` result
in this section remain valid; only the interpretation of `alpha` as an ETH
decision rule was mistaken.

A real DPLL measurement on random 3SAT at the satisfiability threshold is
included, plus an exhaustive-oracle correctness check (25/25). On the
reachable window `n = 12…32`, `fit_compare` reports `UNDETERMINED`: polynomial
`k = 2.384` and exponential `d = 0.168` fit the same data equally well (rms
0.2965 vs 0.2953). That is the numerical reason ETH is a theorem and not an
experiment.

Five claims from the discussion get five verdicts from a five-check
certificate (SUTRA's four plus `quantifier`): `CERTIFIED`, `OUT_OF_REACH`, and
three `REJECTED`. `OUT_OF_REACH` is the interesting one — a claim about *all*
algorithms cannot be settled by any number of runs. The module also computes
when a subexponential algorithm would actually win: `n* = 1/d²`, so a 1%
saving only bites after 10 000 variables and a 0.1% saving after a million.

```bun
import { growth, synthetic, crossover, claims, certificate_growth } from "bun:eth"

print(growth(synthetic([8.0, 16.0, 32.0, 64.0], "subexponential", 0.5))["alpha"])
print(crossover(0.01, 0.5, 1.0))   // 10000
print(certificate_growth(claims()[0])["verdict"])   // CERTIFIED
```

Reference: `docs/reference/eth.md`; lab: `bun tools/eth_lab.bun`; example:
`examples/eth.bun`; tests: `tests/test_eth.py` (16 tests, identical output on
all four engines). The lab takes about 24 seconds because of the DPLL sweep.

## SUTRA level 2: `bun:pramana` — the evidence layer

> **ETH: UNRESOLVED.** Level 1 asked *what shape is this law?* Level 2 asks
> *what kind of evidence can settle this claim?* It does not prove or refute
> ETH; it explains exactly why no benchmark can, and what would.

Six executable **pramanas** (प्रमाण) — `pratyaksha` measurement, `anumana`
proof, `upamana` restricted-model theorem, `shabda` testimony, `arthapatti`
reduction, `anupalabdhi` barrier — are crossed against seven claim types in
`lattice()`. ETH is a `universal-algorithm` claim; `pratyaksha` reaches only
the runs performed, so `can_settle("pratyaksha", "universal-algorithm")`
returns `false`. That is a theorem about the *logical type* of the claim, not a
complaint about small datasets.

The module also **fixes a real error in `bun:eth`**. ETH is decided by
`s = log₂(T)/n`, not by `alpha`. For the runtime reported in October 2026,
`exp(O(n/√log n))`, `alpha = 0.9295` says "exponential, ETH survives" while
`s → 0` says `2^o(n)`, which refutes ETH. `alpha_blindspot()` reproduces this
contradiction in log space (building `T` itself overflows a float by `n=2048`).
So the video's "only slightly better than exponential ⇒ the barrier remains"
is wrong: `2^(0.99n)` has `s = 0.99` and ETH survives, but
`2^(n/√log n)` has `s → 0` and ETH falls.

A dated 2026 ledger (10 events, 5 sourced URLs, 13 adjudicated claims), a
Grover/BBBV quantum certificate (`s = 0.5`, proved only in the black-box
model), and the three classic barriers (relativization, natural proofs,
algebrization) complete the record. `audit()` self-checks all ten instruments
and returns `CERTIFIED 10/10`.

```bun
import { audit, can_settle, mystery_verdict } from "bun:pramana"

print(can_settle("pratyaksha", "universal-algorithm"))  // false
print(mystery_verdict()["eth"])                        // UNRESOLVED
print(mystery_verdict()["mystery"])                    // SOLVED
print(audit()["verdict"])                             // CERTIFIED
```

Reference: [`docs/reference/pramana.md`](docs/reference/pramana.md); lab:
`bun tools/eth_mystery_lab.bun` (305-line end-to-end record); example:
`examples/pramana.bun`; tests: `tests/test_pramana.py` (25 tests, identical
output on all four engines). ETH status is unchanged — the user's correction,
"SUTRA analysed and tested ETH-related claims; it did not solve ETH", is
honoured verbatim in `mystery_verdict()`.

### SUTRA Level 3 — `bun:nyaya` (the verifier that challenges itself)

An external code review of public commit `d43dec0` found a real error in the
Level 2 theorem **statement**: `ETH ⟺ ∀A, liminf s(n) > 0` is strictly
stronger than ETH, and is not the logical complement of `s(n) → 0`. ETH
constrains the **limsup** of `s = log₂T/n`; an algorithm may be fast on a
sparse set of input lengths without refuting it. The uniform `∃eps>0 ∀A` form
additionally needs triangular diagonalisation, which `bun:nyaya` records as an
explicit assumption rather than smuggling it in.

`bun:nyaya` encodes each statement as a quantifier prefix over `(eps, N, n≥N)`
and computes De Morgan negation by flipping quantifiers — so the Level 2 bug
is *found by code*, not described in prose. It also verifies asymptotic bounds
with six witness sequences (the `sparse-dips` counterexample breaks the
`liminf` rule while the `limsup` rule survives), checks seven properties of
each reduction (sparsification VALID; BBBV→3SAT INVALID on model restriction),
records the formal-proof ↔ natural-language gap table, and adjudicates 11
certificates — **rejecting 10 false positives including two issued by Level 2
and one by nyaya itself**.

```bun
import { complement_check, challenge_rules, false_positive_scan,
         self_challenge, audit, nyaya_verdict } from "bun:nyaya"

print(complement_check("liminf-positive", "s-to-zero")["verdict"])
print(challenge_rules()["breaking_witness"])
print(false_positive_scan()["verdict"])
print(self_challenge()["verdict"])
print(audit()["verdict"], audit()["passed"])
print(nyaya_verdict()["eth"])
```

```
NOT_COMPLEMENTARY
sparse-dips
ALL_FALSE_POSITIVES_CAUGHT
SELF_CHALLENGE_PASSED
CERTIFIED 13
UNRESOLVED
```

`audit()` is `CERTIFIED 13/13` — thirteen **module self-checks**, not a proof
of ETH. `execution_receipt()["self_verifiable"]` is `false`: tests written in a
diff and tests actually executed are different things, so the delivered
`NYAYA_LAB_OUTPUT.txt` appends the real external pytest output.

Reference: [`docs/reference/nyaya.md`](docs/reference/nyaya.md); lab:
`bun tools/nyaya_lab.bun` (345-line record); example: `examples/nyaya.bun`;
tests: `tests/test_nyaya.py` (28 four-engine parity tests). Corrected:
`lib/bun/eth.bun`, `docs/reference/eth.md`, `docs/reference/pramana.md`.
ETH remains **UNRESOLVED**; what got solved is our own theorem statement.

### SUTRA Level 4 — `bun:sutra_sarva` (one easy recipe, whole catalogue)

Asked to "solve ALL of openai/math with SUTRA, the easiest way", Level 4 does
three things and is explicit about the one thing it does **not** do.

`openai/math` is not a book of exercises: the clone measures **373 result
families, 721 manuscripts, 245 families with a Lean link, 418 comparator
challenges**, and its README says only ~42% of top-line results are formalized.
Those are two different measurements and must not be added together.

**1. The recipe.** The five letters of SUTRA *are* the five steps —
**S**aaf karo (strip), **U**ska roop (shape), **T**areeka (move),
**R**akh-jaanch (4 checks), **A**nswer + admit scope. Five shapes, seven moves
(inherited from Level 1), four checks. Nothing else to memorise.

**2. A real solver for a defined easy class.** `ask()` takes one line and
returns an exact answer plus a `CERTIFIED 4/4` certificate whose `scope`
explicitly says it is not a proof:

```bun
import { ask, audit } from "bun:sutra_sarva"

print(ask("2+3")["answer_text"])          // 5
print(ask("50% of 80")["answer_text"])    // 50% of 80 = 40
print(ask("sum 1..100")["answer_text"])   // 1+2+...+100 = 5050
print(ask("3*x + 7 = 22")["answer_text"])// 3x + 7 = 22  =>  x = 5
print(ask("7/8 vs 11/12")["answer_text"])// 7/8 < 11/12
print(ask("Prove the quasi-Riemann hypothesis")["status"])
// OUT_OF_SCOPE_FOR_SUTRA
print(audit()["verdict"])                 // CERTIFIED
print(audit()["passed"], "/", audit()["total"])          // 34 / 34
```

`calc()` and `calc_alt()` are two independent pure-Bun evaluators
(shunting-yard and recursive-descent) fed by one strict tokenizer: `+ - * / ^
( )`, decimals, unary `±`, right-associative `^`, implicit multiplication, and
controlled error dicts instead of crashes. An independent Python oracle in
`tests/test_sutra_sarva_correctness.py` checks both. `course()` walks the
*same five steps* from class 1 to a research theorem: 9 of 10 are `SOLVED`,
the tenth is honestly `OUT_OF_SCOPE`.

**3. The whole catalogue.** `tools/sutra_sarva_lab.bun` reads the real
`CONTENTS.md` and emits a card for **every one of the 373 families**:
shape, move, Lean-link, manuscript count, status. Real distribution:
power 119, structural 101, constant 75, logarithmic 50, exponential 28;
`FORMALIZED_IN_LEAN` 244, `MANUSCRIPT_ONLY` 128, `CLAIM_UNDER_REVIEW` 1.
Mapped 373/373; **proved by SUTRA: 0**. Every card carries
`sutra_can_prove: false`.

**The ETH claim inside that very repo.** `history.md` (26 Oct 2026) adds
*"The Exponential Time Hypothesis is False"* and names the Impagliazzo /
Paturi / Williams independent review group. `eth_evidence()` measures from the
clone: the `SubexponentialSAT` **challenge stub contains `sorry`**, the
`OAI/.../SqrtLogSpace/Final.lean` solution contains **zero `sorry`** and does
contain `exact_count_eth` — a translation gap, not a defect. `eth_bound_check()`
then verifies the *shape* of the claimed runtime using Level 3's corrected
`s = log2(T)/n`: the bound is `2^o(n)` in the limit (s falls to 1.63 by
`n = 10^300`), so **if the theorem is accepted, ETH is false**. SUTRA checked
the bound's shape, **not** the proof's correctness. Status is
**`UNDER_REVIEW`**, never `SOLVED_BY_SUTRA`.

> Level 1's rule still holds: *SUTRA is a filter, not a solver.* Level 4 adds a
> genuine solver for the elementary layer and an honest machine-generated map
> for the research layer. `CERTIFIED 34/34` means 34 module self-checks, not a
> proof of any theorem.

Reference: [`docs/reference/sutra-sarva.md`](docs/reference/sutra-sarva.md);
labs: `bun tools/sutra_sarva_lab.bun` (373 cards) and
`bun tools/sutra_sarva_review_lab.bun` (review corrections); example:
`examples/sutra_sarva.bun`; tests: `tests/test_sutra_sarva.py` (34 four-engine
parity tests) and `tests/test_sutra_sarva_correctness.py` (24 regression tests
against an independent Python oracle).

**External code review — verified, fixed, re-run (not blindly accepted).** A
pasted external review of `Bun-Main.zip` reported 6 runtime bugs, a
"certificates are vacuous" problem, a development priority order, and a 12–18
month roadmap. Every claim was reproduced live **before** being believed:
B1–B6 confirmed, and probing found 5 more defects (X1–X5), the worst being
`2x-5=9` returning `x=2` instead of `x=7`. One review sentence needed
correction: `0*x+7=7` did not merely mishandle infinite solutions — it
**crashed** with division by zero. Fixes: a strict tokenizer, two independent
evaluators (both right-associative `^`, unary `±`, implicit multiplication,
controlled errors), signed-coefficient linear solving with
`INFINITE_SOLUTIONS` / `NO_SOLUTION` / `INVALID_INPUT`, and a redesigned
certificate where every check declares a `method` and `detects_wrong_answer`.
`certificate_probe()` injects wrong answers and reports
`ALL_WRONG_ANSWERS_REJECTED 7/7`; `check_answer(sum n=10, 999.0)` now says
`REJECTED 2/4`. `review_ledger()` records all 11 claims and their verdicts.

**The roadmap answered honestly.** `verification_levels()` implements only
Level 1 `COMPUTED` and Level 2 `INDEPENDENTLY_CHECKED`; Levels 3–5
(`SYMBOLICALLY_VERIFIED`, `FORMALLY_VERIFIED`, `RESEARCH_REVIEWED`) are
`NOT_IMPLEMENTED`. `roadmap()` marks Phase 0 correctness work `DONE` and
Phases 1–9 `NOT_IMPLEMENTED` — a 12–18 month delivery claim is **not** made.
`audit()` is `CERTIFIED 34/34`, explicitly scoped as module self-checks only.
Research theorems solved by SUTRA: **0**. ETH: **`UNDER_REVIEW`**.

`tools/sutra_sarva_review_lab.bun` re-runs every fixed case; its 142-line
output is byte-identical on all four engines. Following the `bun:nyaya`
review point, tests written ≠ tests executed: the real external pytest receipt
for this commit is appended to `SUTRA_SARVA_REVIEW_LAB_OUTPUT.txt` and the
whole story is in `SUTRA_SARVA_CORRECTION_REPORT.md`.
