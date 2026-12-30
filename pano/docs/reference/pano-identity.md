# Pano in its own voice

Status: normative reference. The executable form of this document is
`lib/pano/identity.pn` (`pano:identity`), and `tests/test_pano_identity.py`
enforces it against the real lexer. `tools/identity_lab.pn` prints the
whole ledger; it is byte-identical on every engine.

## 1. The rule

> **A construct of another language is not taken because it is convenient
> there.** It is taken only when it fits the grammar of Pano, when the checker
> of Pano can hold it, when the errors of Pano can say it, and when the
> language would be poorer without it.

That sentence is not new. It is section 1 of
`docs/superpowers/specs/2026-10-29-pano-everyday-language-design.md`, and it
was already the rule of Phases 26–28. This document makes it the rule of
the whole language, gives it an id (**R5**), and makes it executable.

Pano did **not** invent everything, and this document does not claim it did.
Several families of its syntax are borrowed. What Pano refuses is the
*unexamined* copy: a construct that arrives with no attribution, no reason,
and no rule holding it in place.

## 2. The eight rules

These are the rules in `pano:identity` → `rules()`. Every family and every
form in the ledger names the rule it satisfies.

| Id | Rule | Where it comes from |
|----|------|---------------------|
| R1 | `one_rule_per_concept` — one semantics per concept, stated once; no unnamed exceptions. | Advanced design I1 |
| R2 | `refuse_dont_guess` — a construct the checker or a backend cannot hold is refused by name. | Everyday design §2 |
| R3 | `static_before_run` — anything refusable before the run is refused before the run, with line, column, reason and hint. | I2, I3 |
| R4 | `one_program_all_engines` — tree, vm, register, register+tier and both front ends must agree; the C backend either agrees or refuses by name (R2). | Everyday §2, I10 |
| R5 | `own_grammar_not_a_copy` — the rule quoted above. | Everyday §1 |
| R6 | `one_obvious_way` — one way to say a thing; a borrowed spelling is compatibility, never the definition. | I9, coherence rule 1 |
| R7 | `writable_in_any_language` — a new keyword form uses words the language packs can already translate, or ships translations with it. | `languages.md` |
| R8 | `runtime_is_the_spec` — the golden corpus and front-end parity define the language; a disagreement is a bug. | I5 |

The ten design invariants (I1–I10) and the seven coherence rules in
`docs/superpowers/specs/2026-10-19-pano-advanced-language-design.md` remain
in force. R1–R8 are the short list a new construct is checked against.

## 3. The origin ledger

`pano:identity` → `families()` records 17 families. This is the honest count,
not a score to be proud of:

| Origin | Families | Meaning |
|--------|----------|---------|
| `pano` | 9 | Pano's own answer: literals (one `null`), the error channels, structured concurrency, language packs, the multi-engine oracle, the queryable diagnostic surface, the 0.7.0 safety pass (`safety`), the 0.8.0 coordination pass (`coordination`), and the 0.9.0 resilience pass (`resilience`). |
| `borrowed` | 7 | Bindings, functions, control flow, modules, data types, patterns, resources. Each names the languages it came from and the reason it was kept. |
| `shared` | 1 | Operators — the shared alphabet of arithmetic. |

`pano:identity` → `keywords()` maps **all 37 keywords** (33 hard keywords
from `pano/lexer.py` plus the 4 soft keywords from `pano/langpacks.py`) to one
of those families. The 0.7.0 wave added a family and three forms, the
0.8.0 wave added one more family and three more forms, and the 0.9.0 wave
added a third and three more, without touching this table: every new
safety, coordination and resilience word is a module function name, not a
keyword. `forms()` records 23 sentence shapes with an origin, a reason, a
rule and a status (`canonical`, `compatibility`, `rejected`); 20 are
canonical, 1 is compatibility and 2 are rejected.

`audit()` runs 15 falsifiable checks over these tables: complete
attribution, unique names, valid origins, borrowed entries naming their
source, Pano entries claiming none, every rule reference existing, the
canonical module form present, and the copied module form rejected. The
current result is `IDENTITY_LEDGER_CERTIFIED 15 / 15`.

**A ledger is not a proof of originality.** A family marked `borrowed` stays
borrowed no matter how many rules it satisfies.

## 4. What was done about one real copy

The first implementation of whole-module imports used the ECMAScript
spelling verbatim:

```pano
import * as ns from "./greeting.pn"     // ECMAScript, not Pano
```

That was a copy. It was replaced before release by Pano's own form:

```pano
import "./greeting.pn" as greet         // Pano

print(greet.hello("Pano") + greet.punctuation)
```

Why this reads like Pano:

- **The path comes first.** A module path in Pano is always a string that
  names a file (`compatibility.md` §9); it is not a name to be resolved, so
  it needs no `from` in front of it.
- **The local name follows, once.** There is no `{}` list, no `*`, and no
  third position for the path.
- **Only `import` and `as` appear.** Both are already translated by every
  one of the 118 language packs, so the form is writable in the reader's own
  language on the day it is introduced (R7). See
  `examples/identity_hi.pn`, which writes the whole ledger call in Hindi
  keywords and runs on every engine.
- **The copy is refused, not silently accepted.** The parser raises a
  `ParseError` saying `"'import * as ns from ...' is not Pano syntax; bind a
  whole module with import \"path\" as ns"`. Errors say what to do next.

`import { a, b } from "path"` remains. It is borrowed too, but it is used
by hundreds of existing programs, so it is recorded as `compatibility` and
is **not** extended: no new module syntax is modelled on it. Removing it
would be a breaking migration and is not done here.

See `README.md` → Modules and `compatibility.md` §9 for the user-facing
description; `tests/test_namespace_import.py` for the refusal test.

### 4.1 The front end reads its own language

R7 says a new form must be writable in the reader's own language. That is
only half true if the front end written in Pano cannot read those programs.
Until this change, `--front-end pano` treated `#lang: hi` as a comment and
then reported `undefined variable 'आयात'` for the Hindi word for `import`.
A Pano front end that cannot read Pano's own language packs is a copy-shaped
gap in the self-hosting claim, so it is now closed.

`selfhost/lexer.pn` owns the whole word logic: hard aliases keep their own
spelling in the token value but take the English keyword's type, soft
keywords become an `IDENT` carrying the English name, and a keyword glued
to a name in a script without spaces (Chinese, Japanese, Thai and friends)
is peeled off longest-first. Without a `#lang:` directive no word is ever
split, so a CJK identifier stays one name. `selfhost/main.pn` passes the
pack to `tokenize_lang()`; the older `tokenize()` remains the plain-English
entry point used by the parser and checker for source fragments.

**Where the data comes from.** `pano/lexer.py` → `Lexer.lang_aliases()` hands
the Pano lexer the exact hard/soft/split tables that the Python lexer built
for that file. This is one source of truth, so the two front ends cannot
drift. It is also a real boundary: the host still owns the language-pack
data, just as it owns module resolution (`module_path`, `read_module`).
The grammar and the splitting rules are Pano code; the dictionary is not.
Self-hosting here means *both front ends read one grammar*, not that the
language packs have been reimplemented in Pano.

**Per-module packs.** Both front ends now detect a module's own `#lang:`
directive: `selfhost/checker.pn` runs `module_lang()` + `tokenize_module()`
calling `lang_table(code)` and `tokenize_lang(source, table)` for imported
modules, matching `modules.load_module_source()` on the Python checker.

`tests/test_selfhost_langpacks.py` holds the contract: twelve programs
(Hindi with a soft keyword, Chinese glued and spaced, Japanese, Thai,
French, Hinglish, plain English, no directive, unknown directive) each
compared for tokens, AST, bytecode, static errors and actual execution on
both front ends. `examples/identity_hi.pn` is also in the shared corpus,
so the general parity suite guards it too.

### 4.2 The four language-core forms of 0.4.0

The 0.4.0 wave had to close four capabilities that the maturity ledger
measured: a scope-exit action, nested type arguments, a function type as a
parameter, and a labelled `break`.  A capability is not a spelling, so each
one was written in Pano's own grammar rather than imported with its
neighbouring language's punctuation:

| Capability | Pano form | Origin | Why it is Pano's |
|---|---|---|---|
| scope-exit action | `on leave { ... }` | pano | A soft keyword pair; lowered to the `try`/`finally` the language already has, so all engines share one semantics and no opcode was added. |
| nested type argument | `list of list of int`, `dict of string to int` | pano | The type reads as the sentence it describes; `of` and `to` are only type words, so they stay ordinary names in expressions. |
| function type | `fn(int) -> int` | borrowed (Rust, TypeScript) | The arrow is the common spelling; Pano keeps its own `fn` and checks the whole signature, including the types inside it, before the run. |
| named loop | `for i in range(3) as outer { ... }` | pano | The name lives in the loop header and uses `as`, a word every pack already translates. `outer: for` remains as compatibility. |

`pano originality` prints the lexical audit behind this table: the keywords
Pano shares with Python, JavaScript, Go, Rust, C and Java, the one keyword no
compared language has (`protocol`), and the constructs Pano spells in its own
way.  The command states its own limit in the output: a keyword is a word,
not a grammar, so the overlap can neither prove nor disprove a copy.

### 4.3 The 0.7.0 safety forms

The Raksha wave adds **one family** and **three forms**, and adds **no
keyword**. The family is `safety`, held to R5 (`own_grammar_not_a_copy`):
its reason is that memory safety is expressed with the `with` and `on leave`
statements Pano already has plus universal `pano:raksha` module names, so no
language pack needs a new translation. The three forms are:

| Form | Origin | Rule | Why it is Pano's |
|---|---|---|---|
| `with rk.swatva(v) as a { ... }` | pano | R5 | The existing `with` calls `__enter__`/`__exit__`; `swatva` returns an owner dict carrying both. No `Drop` trait, no new statement. |
| `on leave { rk.visarjan(a) }` | pano | R5 | The existing scope-exit block (already lowered to `try`/`finally`) is the explicit cleanup spelling; the pass reads it as a cleanup drop point. |
| `import "pano:raksha" as rk` | pano | R5 | Only `import` and `as` appear, both translated by all 118 packs; `rk.swatva` and friends are function names, not keywords. |

`keywords()` is unchanged (37 entries), `audit()` still runs exactly 15
falsifiable checks, and the current result is
`IDENTITY_LEDGER_CERTIFIED 15 / 15` on tree, vm, register and
register+tier. The safety wave is a case of §5 step 1 with **no** step 3:
no keyword form was introduced, so no new translation had to ship. The
normative reference is `docs/reference/raksha.md`.

### 4.4 The 0.8.0 coordination forms

The Samanvay wave adds **one family** (`coordination`, held to R5) and
**three forms**, and adds **no keyword** — `keywords()` is still 37
entries and `audit()` still runs exactly 15 checks.

| Form | Origin | Rule | Why it is Pano's |
|---|---|---|---|
| `let c = sv.sajha(v)` | pano | R5 | Sharing is a value created by a call, not an annotation; every traced access goes through `sv.padh`/`sv.likh`. |
| `sv.pakad(l) ... sv.chhod(l)` | pano | R5 | A lock is two calls, not a block form; the release is a happens-before edge the detector can see. |
| `sv.beej(n)` | pano | R5 | The seed is the replay token: one integer fixes the interleaving, so a failure is repeatable byte for byte. |

The normative reference is `docs/reference/samanvay.md`.

### 4.5 The 0.9.0 resilience forms

The Palan wave adds **one family** (`resilience`, held to R5) and **three
forms**, and adds **no keyword** — `keywords()` is still 37 entries and
`audit()` still runs exactly 15 checks.

| Form | Origin | Rule | Why it is Pano's |
|---|---|---|---|
| `pl.sona(n)` | pano | R5 | Time is a counter: sleeping parks the task on a scheduler-owned timer, so an hour costs microseconds and lands on the same tick every run. |
| `pl.sankat(p)` then `pl.jokhim()` | pano | R5 | A failure is declared where it can happen and decided by a seeded roll, so a chaos run is a function of one integer. |
| `pl.rakshak(strategy, budget, window)` | pano | R5 | Supervision is a value built by calls and run by `chalau`, and the budget is measured in ticks rather than seconds; joining instead of killing is Pano's, because cancellation here is cooperative. |

The normative reference is `docs/reference/palan.md`.

### 4.6 The 0.15.0 AI-native forms (Prabodh)

The Prabodh wave adds **one family** (`ai_native`, held to R5) and
**three forms**, and adds **no keyword** — `keywords()` is still 37
entries and `audit()` still runs exactly 15 checks.

| Form | Origin | Rule | Why it is Pano's |
|---|---|---|---|
| `import "pano:prabodh" as pb` | pano | R5 | Contracts (`pakka`), receipts (`praman`), step budgets (`seema`/`kadam`/`baki`), recursive diffs (`tulna`), typed tool envelopes (`yantra`/`chalao`), and secret redaction (`chhupa`) live in one Pano-written module with zero new keywords. |
| `pano explain <file.pn> --json` | pano | R3 | One deterministic report uniting syntax, types, imports, exports, hints and optional Raksha/Samanvay/Palan passes. |
| `pano repl --json` (`ast`/`types`/`tokens`/`explain`/`identity`/`diff`) | pano | R4 | Exposes the compiler's own AST, types, localized tokens, unified diagnostics, identity ledger and structural diffs over JSON-RPC 2.0. |

The normative reference is `docs/reference/prabodh.md`.

## 5. Adding a construct

A change that adds a keyword, a statement shape or an operator must:

1. Add an entry to `pano:identity` → `keywords()`, `families()` or `forms()`
   with `origin`, `from`, `reason`, `pano_rule` and `status`.
2. Name the Pano rule it satisfies. If none of R1–R8 fits, the construct
   does not belong in the language yet — the rule list must be argued
   first, not bent afterwards.
3. If it is a keyword form, satisfy R7: use words the packs already
   translate, or add translations to the packs in the same change.
4. Make it work on every engine, or have the C backend refuse it **by name**
   (R2, R4).
5. Add golden output and tests. The guard test
   `test_identity_ledger_covers_every_keyword` compares
   `pano:identity` → `keywords()` to the real `pano/lexer.py` tables; a new
   keyword without an entry fails the suite.

## 6. What is deliberately refused

`forms()` records these as `rejected`:

- `import * as ns from "path"` — ECMAScript (section 4).
- `class` / `None` / `undefined` / `unsafe` — Pano has `struct`/`impl`/
  `protocol`, one `null`, and a capability-bounded `ffi_load` allowlist (I8).

The compatibility document `compatibility.md` is a **bridge** for a reader
arriving from Python. It is not the definition of Pano, and it says so.

## 7. What this document does not claim

- It does not claim Pano is 100% original. Seven of fifteen families are
  borrowed and are named as such.
- It does not claim the borrowed surface has been removed. It has been
  attributed and is no longer being extended.
- It does not claim a performance figure, a completeness percentage, or a
  proof about any mathematical conjecture.
- It does not change the semantics of any existing program except the
  module-binding spelling described in section 4, which was one commit old
  when it was corrected.
- It does not claim the language packs are self-hosted. The Pano front end
  reads them using tables supplied by the host (section 4.1); the pack
  dictionaries themselves still live in `pano/langpacks.py`.
- It does not claim per-module language packs work on the Pano front end.
  Only the entry program's directive or `--lang` flag is honoured there
  (section 4.1).
