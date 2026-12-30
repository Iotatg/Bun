# Changelog

## 0.14.0 — 2026-12-16

The compatibility layer.  0.13.1 showed that the 0.13.0 port of
`magnitudedev/magnitude` was bounded by two things a syntax translation
cannot carry: a dictionary with methods, and a runtime a project imports.
This wave answers both, and links classes and re-exports across files.

- **Method objects.**  A dictionary can carry its own methods: a function
  stored under a key is called by `obj.key(...)` before the dictionary's
  built-in method of that name.  A function marked with `__method` gets
  the dictionary as its first argument, and an object-literal method is
  written as `__method(fn (self, k, v) { ... })` so `this.field` reads
  and writes the dictionary's keys.  `this` is allowed only inside a
  class method or an object method.
- **The `effect` runtime in Pano.**  `lib/pano/compat/effect.pn` is a
  compatibility module for the part of `effect` a ported project calls:
  `Effect` (`gen`, `succeed`, `fail`, `sync`, `map`, `flatMap`,
  `catchAll`, `mapError`, `either`, `exit`, `all`, `forEach`, `zip`,
  `provide`, `provideService`, `scoped`, `acquireRelease`, `ensuring`,
  `runSync`, `runPromise`, and the data-last `pipe` forms), `Schema`
  (`Struct`, `TaggedStruct`, `Literal`, `Union`, `Array`, `NullOr`,
  `Record`, `Tuple`, `optionalWith`, `parseJson`, `decodeUnknownSync`,
  `encodeSync`, `is`, the refinement stages and schema methods `.pipe` /
  `.make`), `Option`, `Either`, `Context`, `Layer`, `Logger`, `Console`,
  `Duration`, `Ref`, `Deferred`, `Queue`, `PubSub`, `Chunk`, `HashMap`,
  `HashSet`, `DateTime`, `Exit`, `Cause`, `Fiber`, `Scope`, `Schedule`,
  `Data`, `Redacted`, `Config`, `Runtime`, `Stream` and the rest of the
  names a module imports.  `import ... from "effect"` maps to it.
- **Generators reach the runtime.**  The TypeScript reader reads
  `function*` and `yield`/`yield*` as generator lambdas and a `yield`
  node; Pano's generators gain `generator_result`, so `Effect.gen` can
  return a value after its last `yield`.  Concurrency in the compat
  runtime is synchronous and single-threaded; that limit is stated in
  `docs/reference/port.md` §11.
- **Cross-file links.**  A class is a struct with an internal name
  (`__cls_Name`) plus a constructor function named after the class, so an
  exported class can be imported and constructed in another module and
  its methods still dispatch.  Named re-exports (`export { a as b } from`)
  become a namespace import and exported bindings; wildcard re-exports
  (`export * from`) are resolved by the tree porter against the target's
  exports.  Type-only specifiers are removed instead of being imported.
  `export "path"` side-effect imports are written with the alias Pano's
  grammar requires.
- **Smaller fixes that a real module needed.**  A colon inside an object
  literal passed as a call argument is no longer stripped as a type
  annotation; `Symbol.for("x")` is a stable string key; `Number.isInteger`,
  `Number.isSafeInteger`, `Number.isFinite`, `Number.isNaN` and
  `Number.MAX_SAFE_INTEGER` keep their meanings; a `match` arm that is a
  dictionary value is parenthesised; reading `dict.field` reads the key.
- **Measured.**  `pano port repo magnitude --from typescript --to pano
  --lower-async` now ports **188** of 1878 files (was 80), **93** load
  under Pano (was 35), and **65** of the 160 non-empty modules run (was
  35 of 52).  The other 95 fail only because a module they import was
  refused; 0 fail on their own text.  28 are type-only modules.
  `tests/test_port.py` has **52** checks (was 48), including object
  methods, `Effect.gen` + `Schema`, exported classes, re-export chains and
  `Symbol.for`.

All notable changes to the Pano language are recorded here.  The version
number is the one `pano version` prints; a release is only made after the
full test suite passes and the maturity probe has written a real receipt.

## 0.13.1 — 2026-12-16

The check.  The 0.13.0 port of `magnitudedev/magnitude` was executed module
by module, and the bugs that only show at runtime were fixed.

- **Strings are not type syntax.**  The TypeScript stripper now masks
  string, template and comment text before it removes annotations, so
  `"Signed in as ${name}"` keeps its words and its `${}` interpolation.
- **A numeric key reads a dictionary.**  A literal numeric index is
  written as `__pano_index(obj, n)`: position for an array or string,
  `str(n)` for a dictionary.  `palette.pn` now derives every colour.
- **JavaScript arity on Pano methods.**  `slice` takes one or two
  arguments, `index_of` takes an optional start, lists gain `find_index`,
  sets gain `has`, and `toLocaleString` groups digits.
- **Type stripping reaches more declarations.**  Generic and mapped types
  strip, a `const x: T` inside a function body strips, and `new Set([...])`
  becomes a Pano `set([...])`.
- **`return` at end of line returns nothing.**  The reader no longer lets
  a bare `return` swallow the next line's `if`.
- **Measured.**  `pano port repo magnitude --from typescript --to pano
  --lower-async` now ports 80 of 1878 files (was 68), with 0 outputs
  failing on their own text.  35 of the 52 non-empty modules load and run
  under Pano and match the original TypeScript under Node; the other 17 are
  blocked only by an imported module that was refused.

## 0.13.0 — 2026-12-16

The TypeScript reader.  `pano port` learns what a real project is written
from: modules, classes, exceptions, conditional expressions, `switch`,
arrow functions and template strings.

- The IR gains `class`, `try`, `throw`, `cond`, `new`, `this` and
  `lambda`; the Pano backend writes them as `struct`+`impl`,
  `try`/`catch`/`finally`, a `match` expression, a constructor call,
  `self`, and an anonymous `fn`.
- The TypeScript reader reads imports and exports (including workspace
  packages), class declarations, `try`/`throw`, `switch`, `do`/`while`,
  arrow and anonymous functions, conditional expressions and object
  shorthand.  Names that are Pano words are written with a trailing
  underscore.
- Presets: `floor`/`ceil`/`round` keep the negative half of the domain,
  `JSON` becomes `json_stringify`/`json_parse`, `Date.now` becomes
  `now_ms`, `process.env` becomes `getenv`.
- `--lower-async` lowers `await`/`async` to the plain call, off by default
  because it lowers a concurrency model rather than a syntax.
- Measured against `magnitudedev/magnitude`: 1878 TypeScript files, 68
  ported, 1810 refused by name, 0 silently dropped.

## 0.12.0 — 2026-12-09

The bridge.  It adds **Setu** (सेतु, "bridge"): `pano port`, which reads a
program in one language, holds it in one small representation, and writes
it in another — **eight targets** (Python, JavaScript, TypeScript, Ruby,
PHP, Lua, Go, Java) and **five source languages** (Pano, Python,
JavaScript/TypeScript, Go, and JSON/CSV as data).  **No keyword was
added**; the whole wave is one package, `pano/port/`, and one command.

- **Two translations, one representation.**  `pano/port/ir.py` is the
  contract: values, bindings, arithmetic, `if`/`while`/`for`, functions,
  calls, indexing, a formatted string.  A language on either side is one
  file, so the ninth language costs one file rather than nine translators.
  The representation is JSON, and `pano port ir app.pn` prints it.
- **Pano is read by Pano's own parser.**  `pano port to python app.pn` is a
  translation of the program, not of its text: the AST the checker already
  built is lowered into the core, so a refusal can point at a line.
- **Python is read by `ast`, JavaScript and Go by hand.**  The Python front
  end is the standard library's; JavaScript/TypeScript and Go have a
  tokenizer and a precedence-climbing parser for the subset a program is
  written in.  TypeScript is read after the annotations are dropped,
  because an annotation does not change what the program computes.
- **The five places the languages disagree are answered, not ignored.**
  `/` floors in Pano and divides in floating point in JavaScript, PHP and
  Lua; `%` takes the divisor's sign in Pano and the dividend's in
  JavaScript and PHP; `[]` is falsy in Pano and truthy in JavaScript; `==`
  is structural in Pano and identity in JavaScript and Lua; a list prints
  `[1, a]` in Pano and `[1, 'a']` in Python.  Each target carries a prelude
  that answers those five questions in that language: ten lines in Ruby,
  four hundred in Go, whose prelude is also its boxed value type.
- **A refusal is data.**  `try`, `class`, `match`, a comprehension, a
  lambda, `with`, `assert` and the bitwise operators are refused by name
  and by line.  `pano port repo` records the refusal in its report and
  keeps going, so a migration knows what is left instead of discovering it
  at runtime.
- **`pano port check --run` executes the claim.**  It translates a program
  into every target, runs each one with its own toolchain, and compares
  the output with Pano's.  On `examples/port/fib.pn` all eight targets
  print the same ten lines; `tests/test_port.py` asserts it, and skips a
  target only when its toolchain is absent.
- **A project, not just a file.**  `pano port repo ./project --to python`
  walks the tree, translates each file, rewrites relative imports
  (`./lib/math.pn` becomes `from lib.math import double`), maps
  `pano:kit/json` to `import json` and `json.encode` to `json.dumps`, and
  prints a table of what ported and what did not.

Found by writing the tests, and fixed: Go's `} else {` must be on one
line; Lua has no `+=`, no `continue`, and indexes from 1; PHP needs `.`
for concatenation and `$` on every name; JavaScript's `__toStr` cannot
tell `2` from `2.0`; Go's `map` iteration order is random, so a dictionary
must print in sorted order or the output is not reproducible.

What the porter deliberately does **not** do — idiomatic output, type
inference, `try`/`catch`, classes, a build system, and the JavaScript
number type — is listed in `docs/reference/port.md` §6 rather than left
for the first user to discover.

## 0.11.0 — 2026-12-08

The toolkit wave.  It adds **Sangrah** (संग्रह, "collection"): `pano:kit`, a
standard library of **1016 modules, 3188 exports, 34,872 lines** and
**4404 cases** that run on the virtual machine in about thirty seconds.
The question it answers is the one every earlier wave left to the user —
*do I have to write the date arithmetic myself?*  **No keyword was added**:
the toolkit is modules, not syntax, so all 118 packs can use it on the day
it ships.

- **Two layers, one import path.**  Eighteen named modules a program
  imports by hand — `path`, `json`, `fs`, `glob`, `server`, `strings`,
  `toml`, `collections`, `test`, `time`, `args`, `env`, `hash`, `inspect`,
  `log`, `semver`, `shell`, `which` — and twenty-four families of
  one-idea-per-file modules below them: `geom`, `finance`, `units` (173
  modules), `time`, `crypto`, `validate`, `colors`, `countries`,
  `elements`, `mime`, `timezones`, `unicode`, `data`, `algo` and the rest.
  `pano:kit/time` is a file and `pano:kit/time/add_days` is a module in a
  directory; the import path decides and the two do not collide.
- **The index is data.**  `lib/pano/kit.pn` lists the modules with one
  sentence each and the number of files in each family, and imports
  nothing: a program that asks what the toolkit holds does not load the
  server, the shell or the test runner.  `pano kit` prints both tables,
  `pano kit geom` lists a family, `pano kit geom/point` shows one module,
  `pano kit test` runs the suite, `pano kit demo` runs the example.
- **996 of the 1016 are generated.**  `tools/kitgen` writes a module, its
  test file, the `all.pn` that imports a directory and the `run.pn` that
  runs it, from seventeen family scripts.  The output is committed, so a
  clone needs no generator; `python3 tools/kitgen/gen.py --check` is what
  keeps the two from drifting.
- **The suite now runs the hand-written tests too.**  Before this wave
  `pano kit test` imported only the generated tree, so the 123 cases for
  `strings`, `json`, `path`, `server`, `fs`, `glob`, `collections` and the
  tools were in the repository and not in the suite.  The aggregator
  imports every top-level `*_test.pn`, so those 123 cases run now, and
  the two modules that had no test at all (`core/guard` and the word
  splitter) got 24 of their own: 4257 cases became 4404.
- **An index test that walks the directory.**  `tests/kit/index_test.pn`
  compares the declared family sizes with the files, checks that every
  directory on disk is a family in the index and that every named module
  has a file.  `tests/test_kit.py` runs the whole suite and then checks
  the things a suite cannot check about itself, including that every
  module opens with `// pano:kit/<path> — <one sentence>`.
- **A real bug, found by writing the tests.**  `margin(125, 100)`
  returned `0`, and so did `roi`, `cagr`, `straight_line` and the loan
  payment at a zero rate: `/` between two integers is integer division in
  Pano, and the finance modules were written as if it were not.  Every one
  of them converts with `float(...)` now, and
  `docs/reference/toolkit.md` §3 states the rule where a module author
  will read it.

What the toolkit deliberately does **not** have — complete country and
element registers, daylight saving, decimal money, locale collation,
constant-time crypto and a package registry — is listed in
`docs/reference/toolkit.md` §5 rather than left for the first user to
discover.

## 0.10.0 — 2026-11-14

The build wave.  It adds **`pano build`**: a program becomes one native
binary that needs no Pano, no Python and no source file at run time.  The
question it answers is the one every earlier wave postponed — *can this
leave my laptop?*  **No keyword was added**: the language is still 37
keywords and 118 packs.

- **One file.**  `pano build app.pn -o app` compiles through the C
  backend, hands the C to the system compiler at `-O3`, and copies the
  result to the path you asked for.  A 300-line program is 95 KB, starts
  in about 2 ms, and runs after its source is deleted.
- **The runtime grew the three builtins a command-line program cannot do
  without**: `exit(status)`, `input(prompt)` and `args()`.  Before this
  release a native binary could compute but not behave like a program.
- **The string builtins exist natively.**  `index_of`, `starts_with`,
  `ends_with`, `trim`, `lower`, `upper`, `replace`, `split`, `substring`
  and `join` were methods or VM-only; they are functions of the native
  runtime now, with the same answers as the machine.
- **The native backend counts characters, not bytes.**  A string is
  stored as UTF-8 and `len`, indexing and slicing walk codepoints, so
  `len("नमस्ते")` is 6 and `t[0]` is `न` on both paths.  For a language
  whose keywords are written in 118 scripts this was not a detail.
- **The virtual machine got 18% faster on calls**: frames carry slots
  instead of a dictionary, the instruction pointer is stored when a frame
  is left rather than after every instruction, and a function whose
  parameters are all positional binds its arguments without building a
  plan.  `fib(27)` went from 2.88 s to 2.35 s.  That is progress, not
  parity; the native path is how a deployment stops caring.
- **A benchmark that says what it measures.**  `tools/bench_workloads.py`
  runs five workloads (recursion, a loop, calls, strings, a dictionary)
  through the three engines and CPython.  On the release machine the
  native path totals 91 ms against 4950 ms for the VM and 213 ms for
  CPython — 54x and 2.4x.
- **A verifier for the deployment path.**  `tools/verify_production.py`
  builds real binaries, deletes the source, and asks the binary to take
  arguments, read a line, keep an exit status, and agree with the machine
  on UTF-8: 23/23.

The four things this release does **not** solve — a public package
registry, a debugger and an LSP, OS threads, and the speed of the VM —
are written down in `docs/reference/production.md` instead of being left
for the first user to discover.

## 0.9.0 — 2026-11-14

The resilience wave.  It adds **Palan** (पालन, "nurture"): a virtual clock,
a seeded die, supervisors with a restart budget, retry with deterministic
jitter, and a circuit breaker.  The question it answers is the one 0.8.0
left open — *a task died; what happens next, and can I make that death
repeatable?*  **No keyword was added**: every new word is a function of
`pano:palan`, so all 118 language packs can write the wave on the day it
ships.

- **Time is a counter.**  One tick per scheduling point.  `pl.sona(n)` parks
  a task on a timer the scheduler owns; when nothing can run the scheduler
  jumps the clock to the earliest wake-up instead of reporting a deadlock.
  An hour of backoff therefore costs microseconds and lands on the same
  tick every run.  `pl.avadhi` + `pl.jaanch` are a deadline that a task
  checks at a point where stopping is safe — Pano will not pretend to
  interrupt a thread between two instructions.
- **The die is seeded.**  `pl.sankat(p)` says the program may fail;
  `pl.jokhim()` rolls.  The roll is derived from `(seed, task, roll index)`,
  so a chaos run is a function of one integer, two tasks rolling at the
  same moment get different answers, and adding a jitter call cannot change
  which read fails (`pl.chunav` draws from a separate stream).
- **Supervisors are values.**  `rakshak(strategy, budget, window)` builds,
  `baccha` fills, `chalau` runs.  Three strategies — `ek`, `sab`, `baad`
  (OTP's `one_for_one`, `one_for_all`, `rest_for_one`) — and a budget of
  N restarts inside W ticks that slides with the clock.  **Pano joins, it
  does not kill**: cancellation here is cooperative, and a supervisor that
  claimed to kill a non-yielding child would be lying.
- **Retry and the breaker.**  `punar(fn, attempts, base, cap)` waits
  `base * 2^n`, capped, plus Equal-Jitter-style jitter from the seeded
  stream; the last failure is re-raised unchanged.  `vyavdhi(threshold,
  cooldown)` / `guzar` implement Fowler's three states, with the cooldown
  on the virtual clock.
- **Eight codes.**  `PL01` empty supervisor, `PL02` a retry that cannot
  retry, `PL03` a deadline nothing checks, `PL04` a budget of zero, `PL05`
  sleeping while holding a lock, `PL06` a breaker that never closes (all
  static); `PL07` budget exhausted, `PL08` call refused (runtime).  Each
  carries a primary span, labelled spans, a hint and notes, rendered by the
  same renderer as Raksha and Samanvay.
- **Three commands in one.**  `pano palan <file>` never runs the program;
  `--run [--seed=N]` runs it on the virtual clock and prints ticks, sleeps,
  rolls, failures and findings; `--chaos=A:B` prints one line per world.
  `--json`, `--dot`, `--stats`, `--verify` and `--explain` answer the five
  questions a tool asks.
- **A measured result.**  `examples/palan.pn` is a service with a bad disk
  (35% failure, 3 attempts, a breaker at 4 failures, a supervisor at 3
  restarts).  Over 16 seeds: **6 worlds degrade, 10 survive**, and the tick
  count ranges from 2 to 45.  Seed 3 and seed 5 differ by one integer and
  by 8 ticks of backoff.
- **Receipts.**  `tests/test_palan.py` (58 tests), an external verifier
  `tools/verify_palan.py` (59 checks, never imports the implementation),
  three-engine byte parity, a Hindi example byte-identical to the English
  one, and `PALAN_LEDGER_CERTIFIED 8/8`.

## 0.8.0 — 2026-11-14

The coordination wave.  It adds **Samanvay** (समन्वय, "coordination"):
one deterministic scheduler, a happens-before race detector, a wait-for
deadlock report, and a seed that is the replay token.  The question it
answers is the one `spawn` left open — *which orders did the program allow,
and can I see that order again tomorrow?*  **No keyword was added**: every
new word is a function of `pano:samanvay`, so all 118 language packs can
write the wave on the day it ships.

- **One baton.**  Exactly one task runs at a time.  At every coordination
  call the scheduler picks the next task with `random.Random(seed)`.  The
  interleaving is therefore a function of `(program, seed)`, not of the OS:
  the same seed reproduces a run byte for byte, and `--seed=3` is a real
  replay token rather than a label.  This is FoundationDB's determinism
  argument applied to a language runtime.
- **Happens-before, not timers.**  Each task carries a vector clock.  A
  spawn, a join, a send/receive, a close/receive and a release/acquire are
  the edges; two accesses to one cell with no edge between them are `SV03`,
  reported with both source spans and both task ids.  The algorithm is
  ThreadSanitizer's; the trace and the vocabulary are Pano's.
- **A wait-for graph.**  When nothing can run, the scheduler does not hang
  and does not guess: it records every blocked task, its wait and the
  holder, looks for a cycle, and reports `SV04` with the cycle
  (`t3 -> t4 -> t3`) or with the full blocked set when there is no cycle.
- **Eight codes, eight names.**  `SV01` unsynchronised write, `SV02` task
  leak, `SV03` data race, `SV04` deadlock, `SV05` channel misuse, `SV06`
  stale read, `SV07` lock-order inversion, `SV08` fan-out in a loop.  Every
  diagnostic carries a primary span, labelled spans, a hint and notes.
- **Sharing is explicit.**  A cell is created with `sv.sajha(v)` and read
  or written with `sv.padh` / `sv.likh`; a plain variable is not traced.
  That is the `Mutex<T>` boundary, and `SV01` enforces it instead of
  assuming it.  `sv.tal` / `sv.pakad` / `sv.chhod` are the lock;
  `sv.kanal` / `sv.bhej` / `sv.le` / `sv.band` are the channel, with
  capacity 0 meaning rendezvous.
- **A library written in Pano.**  `lib/pano/samanvay.pn` re-exports the
  builtins under the wave's names — so `sv.padh(cell)` is a direct builtin
  call at the caller's line and the trace points at the program, not at the
  library — and carries `niyam()`, `codes()`, `audit()` and `ledger()`.
  `audit()` proves eight things with real calls, including its own
  race-freedom, and prints `SAMANVAY_LEDGER_CERTIFIED 8/8`.
- **Three commands in one.**  `pano samanvay <file>` never runs the program;
  `--run [--seed=N]` runs it under the scheduler and prints the trace
  summary, the races and the deadlock cycle; `--seeds=A:B` sweeps seeds and
  reports the first one with a finding.  `--json`, `--dot`, `--stats`,
  `--verify` and `--explain` answer the five questions a tool asks.
- **A real bug found by the wave.**  A task body compiled by the register
  engine carries `consts`, and the pre-0.8 task runner assumed stack
  bytecode: running such a body on a `VM` failed with `KeyError: 'CONST'`.
  The runner now picks the machine that compiled the body.  The same
  assumption in `spawn` was fixed with it.
- **Receipts.**  `tests/test_samanvay.py` (57 tests), an external verifier
  `tools/verify_samanvay.py` that never imports the implementation, the
  three-engine byte-identical example, and the Hindi example whose output
  is byte-identical to the English one.

## 0.7.0 — 2026-11-14

The safety wave.  It adds **Raksha** (रक्षा, "protection"): a static
memory-safety pass, a runtime library written in Pano, and a ledger of
rules and error codes.  The idea is the useful half of Rust's ownership
model — exactly one owner, move, shared XOR exclusive loans, regions as
sets of program points, deterministic destruction, interior mutability,
result/option channels and labelled diagnostics.  **原理借用、语法未借用**
(the principle is borrowed, the syntax is not): there is no `&`, no `'a`,
no `mut`, no `unsafe`, no `Drop` trait and no `Result<T,E>`.  Every new
word is a function name of `pano:raksha`, no keyword was added, and the
118 language packs can therefore write the wave on the day it ships.

- **One memory flow per function.**  `pano/raksha.py` lowers statements to
  `bindu` (program points) and edges, computes predecessors, reverse
  postorder, dominators and natural loops, and infers each loan's `kaal`
  as the set of points reachable from its issue to its last use — the NLL
  idea of a region, not a lexical scope.  Two overlapping regions with an
  `adhikar` between them are refused statically.
- **14 error codes, 14 names.**  `RK01`–`RK14` cover use after move,
  double move, loan conflict, write through a shared loan, move while
  loaned, use after release, double release, loan escape, owner leak,
  unhandled result, unchecked option, unsafe/raw-pointer names refused,
  a loan crossing into `spawn`, and drop order.  Each `nidan` carries a
  primary `sthan`, labelled `chinh` spans, a hint and notes.
- **Pano-style RAII, not Rust syntax.**  `swatva(value)` returns an owner
  dict carrying `__enter__` and `__exit__`; the existing `with ... as ...`
  statement therefore calls `visarjan` on a normal exit *and* on a throw,
  with `__exit__(err)` distinguishing the two.  `on leave { ... }` is the
  explicit cleanup spelling.  No new statement, no new opcode.
- **A runtime library in Pano.**  `lib/pano/raksha.pn` exports `swatva`,
  `sanchay`, `udhaar`, `adhikar`, `padh`, `likh`, `visarjan`, `kosh`,
  `parinam_*`, `vikalp_*`, `niyam()`, `codes()`, `audit()` and
  `summary()`.  Its `audit()` uses real calls, not a table lookup, and
  certifies the ledger with `RAKSHA_LEDGER_CERTIFIED`.
- **Two commands.**  `pano raksha <file.pn>` prints the analysis;
  `--json`, `--dot`, `--stats`, `--verify` and `--explain` answer the
  five questions a tool asks.  A diagnostic or a failed `verify()` gives
  exit status 1.  `pano check --raksha <file.pn>` folds the nidan into
  the ordinary `check` diagnostics, and `pano check` without the flag is
  unchanged.
- **An honest boundary.**  `antar` refuses `with` by name because its
  machine does not implement that statement; Raksha does not refuse it —
  it is the construct the cleanup edge is built on.  The four-engine
  maturity program `tools/maturity/raksha_core.pn` deliberately avoids
  `with` so tree, vm, register and antar stay byte-identical.
- **The identity ledger grew without a keyword.**  `pano:identity` gains
  one `pano` family (`safety`, held to R5) and three canonical forms —
  `with rk.swatva(v) as a { ... }`, `on leave { rk.visarjan(a) }` and
  `import "pano:raksha" as rk`.  `keywords()` is untouched and `audit()`
  still runs exactly 15 falsifiable checks.  The counts in
  `docs/reference/pano-identity.md` are updated with it.
- **Reference and receipts.**  `docs/reference/raksha.md` is the normative
  reference: vocabulary, the 14 codes, the `with`/`__exit__` protocol,
  `kaal`/region, a Rust comparison table that names what was and was not
  borrowed, both commands, and reproducible commands.  The acceptance
  receipts (`pytest`, maturity probe, `tools/verify_raksha.py`,
  `pano doctor`, four-engine parity) live in `/workspace/`.

## 0.6.0 — 2026-11-14

The graph wave.  It adds **Antar** (`antar`, "the inside"), Pano's own
control-flow intermediate representation: one graph per function, built
from the syntax tree, verified before it runs, and shared by the engine,
the verifier and the dump.  The idea came from reading Rust's MIR and from
running REA over an optimised Rust binary; the design, the vocabulary and
the semantics are Pano's own.

- **A graph, not a seventh private lowering.**  `pano/antar.py` lowers
  `if`, `else if`, `while`, `for ... in range(...)`, `break`, `continue`
  and `return` into `khand` (straight-line blocks) that end in exactly one
  `nirnaya` (terminator): `ja`, `chunav`, `laut`, `samaapt` or `viram`.
  Short-circuit `and`/`or` in a condition becomes a chain of khand, so the
  short circuit is visible in the graph instead of hidden in an evaluator.
- **A verifier that runs before the engine.**  `verify()` checks that every
  khand has one terminator, that every edge names a khand that exists, that
  a `chunav` has both targets, that the entry exists, and that every action
  is known.  A dead khand is reported as `dead` in the stats, never deleted
  silently.
- **The three questions every later stage asks.**  `predecessors()`,
  `reverse_postorder()` and `dominators()` are computed on the graph, and
  `loops()` finds natural loops from back edges (`h` dominates `n` for an
  edge `n -> h`).  These are the queries Rust's `CfgCache` caches; Pano
  answers them on its own graph in pure Python.
- **A seventh engine.**  `pano --engine antar` walks the graph: a khand runs
  in order and control leaves only through its nirnaya.  Expressions are
  evaluated by the same evaluator the tree engine uses, and a call to a
  function of the program runs that function's own `pravah`, so the call
  stack is a stack of graphs.  `tree`, `vm`, `register` and `antar` agree
  on `tools/maturity/antar_core.pn` — a `gcd` loop, an `else if` chain, a
  labelled `for` with `break` and `continue`, a recursive `fib` and a
  short-circuit condition.
- **A command that shows the shape.**  `pano antar file.pn` prints the
  graph, `--json` gives blocks, edges, reverse postorder and loops, `--dot`
  gives Graphviz, `--verify` gives the structural report and `--stats`
  gives the counts.  The command never runs the program.
- **Refusals by name.**  `for` over anything but `range(...)`, a dynamic
  `range` step, `try`, `match`, `with`, generators, structs, enums,
  protocols, impls, imports, and assignment to a field or an index are
  refused with `Unsupported("antar", ...)`.  One semantic difference is
  documented: a `pravah` has one environment, so block scoping belongs to
  `--engine vm`.
- **What was read and what was measured.**  `docs/reference/antar.md`
  quotes the Rust MIR definitions the principle rests on (file and line),
  and records the REA run over `rustc -O` output: ELF x86_64, 684
  procedures, `main::main` at `0x1143e0` and `main` at `0x1147a0`, and the
  ambiguity refusal that made the design choose honest refusal over
  approximate lowering.  Optimisation removes instructions, not
  control-flow shape.
- **A live subject, checked honestly.** `pano:hawking_page` applies SUTRA to
  the Hawking–Page transition: a two-branch free energy, `Tc = 3/(2 pi L)`,
  and four models that differ only in signs. It measures `Tc ~ L^-1`,
  `S ~ T^3` and a slope jump of `4 k V Tc^3`, certifies six checks, and
  keeps the 2003 small-universe question `UNRESOLVED` and the 2026 preprint
  `UNVERIFIED`. The fourth check is *direction*, because a shape classifier
  cannot see a sign: `+T^4` and `-T^4` move identically.
- **`lang_table(code)` is a real builtin.** It was a host-only helper for the
  Pano-written front end; it is now in `builtins.py`, `types.py` and the docs
  registry, so the Python checker and the self-hosted checker agree on
  `selfhost/checker.pn` again.

## 0.5.0 — 2026-11-10 (shipped inside v0.6.0)

The engine wave.  It closes the last two open capabilities of the 2026-11-08
maturity ledger with working code, so the measured score goes from `98/100`
to `100/100` and `E` (runtime and engines) is `10/10`.  Nothing in the ledger
was weakened: E06 and E07 now run a real Pano program of the integer core, and
the two `test_maturity.py` guards that used to lock the gaps in now lock the
closed ledger in instead.

- **A binary WebAssembly backend, and Pano's own WebAssembly machine.**
  `pano/wasm.py` emits an actual `.wasm` module — type, import, function,
  memory, export, code and data sections, with LEB128 lengths and a data
  segment whose offset is an `i32.const`.  It is not WAT text: `pano compile
  --target wasm` writes bytes that begin `0061736d`, and the H07 probe checks
  that exact magic.  `pano/wasmvm.py` decodes those bytes and executes them on
  a machine Pano owns, with host imports `print_i64`, `print_bool` and
  `print_str`.  Two hidden helper functions make `/` and `%` obey Pano's
  floor-division semantics rather than WebAssembly's truncation-toward-zero
  semantics.  The module passed `WebAssembly.validate` in Node/V8.
- **A native x86-64 JIT.**  `pano/jit.py` emits machine code into an `mmap`
  region with `PROT_READ|PROT_WRITE|PROT_EXEC` and calls it through
  `ctypes.CFUNCTYPE`.  It handles local slots, function calls, loops,
  strings, shifts, division, modulo and short-circuit operands; callbacks are
  kept alive for the whole run.  The JIT is listed as available only on an
  x86-64 host.
- **One shared integer core, not two dialects.**  `pano/intcore.py` holds the
  parts the two native backends must agree on: how `range(...)` is read, the
  static type of an expression, and the `Unsupported` refusal that names the
  construct a backend does not implement.  Both engines run
  `tools/maturity/engine_core.pn` — a `gcd` function, a mutable accumulator
  in a loop, and arithmetic — and both print `6` and `385`.
- **Module-level localized keywords in the Pano-written front end.**  A
  `#lang:`, `#lang ` or `#!lang ` prefix at the top of a file now selects the
  language pack for that module.  A `lang_table` builtin (host-provided in
  0.5.0, a normal builtin since 0.6.0) and `selfhost/checker.pn`'s
  `module_lang` / `tokenize_module` let the self-hosted checker read the same
  keyword table as the Python lexer.
- **Honest scope.**  WASM and JIT implement the integer core, not the whole
  language; a program outside that core is refused with a diagnostic that
  names the missing construct, and `tests/test_engine_core.py` measures that
  refusal.  `100/100` means all 100 gaps measured on 2026-11-08 are closed
  with working code; it does not mean the language is finished.

`tests/test_engine_core.py` adds 23 tests over the binary emitter, the
decoder, the machine, the JIT, engine parity, the CLI dispatch and the
`Unsupported` refusal.  The full suite, the maturity probe, `pano doctor`,
`pano ci` and the independent verifier are run before the release; their
receipts are written next to the report.

## 0.4.0 — 2026-11-09

The language-core wave.  It closes the four language gaps that the 0.3.0
ledger left open, writes each one in Pano's own surface syntax, and repairs
a second measurement error in the ledger.  The score goes from `94/100`
to `98/100`; `D` is now `10/10`.

- **`on leave { ... }` — a scope-exit action.**  The block runs when
  control leaves the enclosing block, in the reverse order of
  registration, and it runs on a normal end, a `return`, a `break`, or a
  `throw`.  It is Pano's own form: a soft keyword pair, not a borrowed
  `defer`.  The parser lowers it to `try`/`finally`, so the tree
  interpreter, both virtual machines, the native C backend and the
  Pano-written front end run it with code they already have; there is no
  new opcode and no second semantics.
- **Recursive type arguments, in Pano's word form.**  `list of list of
  int` and `dict of string to list of int` are types; the bracket form
  `list<list<int>>` still works.  The lexer reads `>>` as a shift token,
  so the type parser splits it into two closing brackets only in a type.
  `types.type_args()` now splits nested argument lists on the commas that
  are not inside a nested type.
- **Function types as parameters.**  `fn(int) -> int` is parsed,
  checked (including the types inside it), and callable.  A function
  value of type `fn` is assignable to a declared function type with the
  same arity; the checker rejects a wrong argument type and an unknown
  type inside the signature.
- **Named loops.**  `for i in range(3) as outer { ... }` names a loop;
  `break outer` leaves it and `continue outer` restarts it from a nested
  loop.  The older `outer: for ...` form is still accepted and produces
  the same AST.  The compiler pops the `for` iterators between the jump
  and its target, so a `continue` to an outer loop does not leak the
  iterators of the loops it leaves.
- **`pano originality`.**  A lexical audit, not a proof: it reports the
  keywords Pano shares with Python, JavaScript, Go, Rust, C and Java, the
  one keyword no compared language has (`protocol`), and the constructs
  Pano spells in its own way (`on leave`, `for ... as name`, `list of
  int`, `div`, `import "path" as ns`, `scope`, `match` as an expression,
  `#lang:`, `pano:<name>`).  The command states its own limit in the
  output.

### Honest score breakdown

`D` moves from `6/10` to `10/10`; `E` stays `8/10`.  The two remaining
FAILs are the WASM (E06) and JIT (E07) execution engines, measured with a
real CLI attempt.  The ledger is now `98/100`.

`D02` also repairs an instrument error: the 0.3.0 probe expected
`"1\nbye"`, but a scope-exit action runs before the caller sees the
return value, so the only correct output is `"bye\n1"`.  A probe that
asks for the wrong order can never pass, however good the language is.
No ledger entry was edited to hide a failure.

`98/100` still does not mean "the language is 98% finished"; it means 98
of the 100 capabilities that were missing on 2026-11-08 now have working
code.

## 0.3.0 — 2026-11-08

The second maturity wave.  It adds native runtime value types, four pieces
of Pano-original syntax, and — just as importantly — repairs broken
measurement instruments in the maturity ledger.  The ledger goes from
`84/100` to `94/100`.

- **Native `bytes` value type.**  `PanoBytes` is a real byte buffer backed by
  a `memoryview` over immutable `bytes`, not a list of integers.  A slice
  returns another view onto the same memory (zero-copy).  Nine new builtins
  cover `bytes_from_list`, `bytes_to_list`, `bytes_len`, `bytes_concat`,
  `bytes_slice` (now native), and typed errors.  `PanoBytes + PanoBytes` and
  `==`-by-content work; `type_of()` reports `bytes`.  `pano/maturity.py` now
  owns **64** builtins (55 in 0.2.0 + 9), still mirrored by one idempotent
  sync.
- **Typed error values.**  `PanoErrorValue` is a first-class value with a
  `code` and `message`.  `fail_with` / `fail_with_message` build one;
  `error_code` / `error_message` / `is_error` inspect it.  Building an error
  is separate from raising it (`throw`); `type_of()` reports `error`.
- **Pano-original syntax, in both front ends and all engines.**  String
  repeat (`"ab" * 3` and `3 * "xy"`); optional semicolons as decorative
  statement separators (Pano's grammar still needs none); `div`, a soft word
  operator for floor division, because `//` is and stays the line-comment
  marker; and triple-quoted multiline strings (`"""..."""` / `'''...'''`).
  `div` has a real register opcode (`FLOORDIV`); the C backend refuses it
  by name rather than miscompiling.
- **Honest instrument repair.**  Seven 0.2.0 D-area probes were broken
  measuring devices, not capability tests: five called undefined
  `*_probe()` helpers, one used the invalid `fn f(): int` form, and one used
  `//` (a comment).  A broken probe cannot tell "feature missing" from
  "probe wrong".  Each is replaced with a real Pano program that attempts the
  actual syntax.  Three capabilities (class patterns in `match`, multiline
  strings, integer division) now PASS because the language really does them;
  the rest FAIL with a specific diagnostic naming the missing construct.
  No ledger entry was edited to hide a failure.

### Honest score breakdown

With the 0.3.0 implementation but the old broken probes the ledger reads
`91/100`; repairing the three placeholder probes that measure working
capabilities takes it to `94/100`.  `D` is `6/10` and `E` is `8/10`.  The
six remaining FAILs are genuine, honestly-measured gaps: `defer` (D02),
nested generic type arguments (D04), function type arguments (D05),
labelled break (D06), and the WASM (E06) and JIT (E07) execution engines.

`94/100` still does not mean "the language is 94% finished"; it means 94 of
the 100 capabilities that were missing on 2026-11-08 now have working code.

## 0.2.0 — 2026-11-08

The first measured maturity wave.  The ledger at
`tools/maturity_probe.py` scores 100 executable capabilities, one percent
each.  The baseline recorded on this date was `0/100`; this release adds
the first batch of real capabilities.

- **Standard library, 55 builtins.**  Encoding and digests (HMAC-SHA256/512,
  base64url, hex, gzip, SHA-512, BLAKE2b, timing-safe compare), UTC time
  and date (format/parse/parts/add/diff/weekday/leap/days/epoch-ms), text
  (named formatting, padding, centre, title/swap case, truncate, wrap, NFC
  normalisation, Levenshtein), URL/HTTP helpers (url/query/cookie/header
  parse and build, status text/class, MIME, percent encoding), data
  formats (struct pack/unpack, TOML, JSON pointer/equality, exact decimal
  addition, bitsets, ordered dicts, UUID v4, ULID), and semantic versions
  (`semver_compare`, `semver_satisfies`).
- **Unicode escapes.**  `\xHH`, `\uHHHH` and `\UHHHHHHHH` now work in
  ordinary strings and f-strings, in both the Python and the Pano-written
  front ends.  An invalid escape is reported, never silently accepted.
- **Single source of truth.**  `pano/maturity.py` owns the registry;
  `tools/sync_maturity.py` mirrors it into the checker, runtime, docs, the
  Pano-written docs and checker mirrors, and the C backend name list.  The
  sync is idempotent and has a `--check` mode used by the test suite.
- **Toolchain.**  `pano version`, `fmt`, `lint`, `pkg`, `doc --html`,
  `doc --exports`, `compile --cache`, `compile --target wasm`,
  `check --cycles`, `startup`, `engines`, `parallel`, `changelog`, `ci`,
  `release --dry-run`, `coverage`, `fuzz`, `bench`, `audit`, `doctor` and
  `maturity`.  Each command does real work and reports its own scope.
- **Maturity probe.**  A falsifiable external probe with a `selftest()`
  anchor; no capability is scored by reading a file or a checklist.

### Not implemented in 0.2.0

The ledger is honest about what is still missing: the WASM and JIT execution
engines, a native `bytes` value type, `defer`, labelled break, typed error
codes, class patterns in `match`, nested generics, and several package
manager operations are still `NOT_IMPLEMENTED`.  See the maturity receipt
shipped with the release.

## 0.1.0 — earlier work

The language core: lexer, parser, checker, tree/VM/register/C engines,
namespace imports, language packs, the Pano-written front end, and the
SUTRA / ETH / discovery libraries.
