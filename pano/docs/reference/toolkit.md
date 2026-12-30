# The toolkit — `pano:kit`

Pano 0.11.0 ships a standard library: **1016 modules, 3188 exports,
34,872 lines**, and a suite of **4404 cases** that runs them all on the
virtual machine in about thirty seconds.

The library is written in Pano, tested in Pano, and imported the way any
other module is:

```pano
import "pano:kit/path" as path
import "pano:kit/json" as json
import "pano:kit/geom/point" as point

print(path.join_paths("a", "b"))          # a/b
print(json.encode({"ok": true}))          # {"ok":true}
print(point.distance(0, 0, 3, 4))         # 5.0
```

Nothing is global. A program that imports `path` does not load `server`,
`shell` or the test runner, because every module is a file and the index
is data rather than a set of imports.

---

## 1. The two layers

| Layer | Count | What it is | Import it as |
|---|---|---|---|
| Named modules | 18 | the modules a program imports by hand: paths, JSON, files, HTTP, text | `pano:kit/path` |
| Families | 24 / 998 modules | the reference layer: one idea per file, one function or one table | `pano:kit/geom/point` |

The named modules are the ones with a surface worth learning. The
families are the ones worth looking up: a module per formula, per unit,
per country, per status code. Both live under `lib/pano/kit`, and the
path is the import path.

| Family | Modules | What it holds |
|---|---|---|
| `algo` | 51 | binary search, the sorts, string matching |
| `cli` | 10 | argument specs, boxes, colour, progress, spinners, trees |
| `codec` | 13 | base16, base32, base58, base62, base64, ascii85, quoted-printable |
| `colors` | 59 | the named colours, each with hex and rgb |
| `core` | 1 | `guard`, the checks every other module opens with |
| `countries` | 59 | ISO 3166 codes, capital, currency, calling code, tld |
| `crypto` | 52 | adler32, crc8/16/32, luhn, ean13, iban, vin, and the classical ciphers |
| `currencies` | 53 | ISO 4217 code, minor unit, symbol |
| `data` | 23 | avl, bst, trie, skip list, segment tree, bloom filter, lru, union-find |
| `elements` | 60 | the periodic table: symbol, number, weight, category |
| `finance` | 12 | compound interest, loans, npv, irr, roi, cagr, depreciation |
| `geom` | 15 | points, vectors, lines, polygons, convex hull, bezier |
| `http` | 61 | status codes, methods, header names |
| `languages` | 59 | ISO 639 codes, so a pack can name itself |
| `matrix` | 6 | multiply, transpose, determinant, inverse |
| `mime` | 50 | extension to media type |
| `num` | 59 | bases, primes, digits, combinatorics, integer roots |
| `parse` | 10 | csv, ini, cookies, duration, env files, query strings, json pointers |
| `text` | 60 | folding, wrapping, counting, similarity, case conversion |
| `time` | 24 | civil dates, add days, add months, age, business days |
| `timezones` | 38 | fixed offsets from UTC-12 to UTC+14 |
| `unicode` | 30 | blocks and their ranges |
| `units` | 173 | 12 categories of unit, each with a base unit and a factor |
| `validate` | 20 | email, ipv4, ipv6, mac address, credit card, cron, uuid |

A name can be both: `pano:kit/time` is the named module about durations,
and `pano:kit/time/add_days` is a family module about dates. The import
path decides, and the two do not collide because one is a file and the
other is a directory.

---

## 2. The command

```bash
$ pano kit
module       exports   lines  what it is for
-----------  -------  ------  --------------------
args               4     179  the command line, parsed the way a user types it
...
18 modules, 235 exports, 3519 lines

family      modules  exports   lines  what it is for
----------  -------  -------  ------  --------------------
algo             51       58    1723  searching, sorting and the string algorithms...
...
24 families, 998 modules, 2953 exports, 31353 lines

the toolkit: 1016 modules. `pano kit <family>` lists one family,
`pano kit <family>/<module>` shows one module.
```

| Command | What it does |
|---|---|
| `pano kit` | both tables, with the totals |
| `pano kit geom` | every module of one family, with exports and headline |
| `pano kit geom/point` | one module: its path, its first lines, its exports |
| `pano kit test` | the whole suite on the virtual machine; a second word filters by name |
| `pano kit demo` | `examples/kit.pn`, which imports eleven modules and prints what they do |

`pano kit test` is the same suite the release gate runs:
`python3 -m pytest tests/test_kit.py` runs it once and then checks the
things a suite cannot check about itself — that the index still describes
the directory, that every module opens with the line that names it, and
that `pano kit` can say all of it.

---

## 3. What every module keeps

Five rules, applied without exception, because a library of a thousand
files is only usable if the thousandth behaves like the first.

**The first line names the module and says what it is for.**

```pano
// pano:kit/geom/point — the distance between two points
```

The command line prints that sentence, the index stores it, and a test
compares it with the path. A module whose first line drifts from its name
fails the suite.

**A wrong argument throws at the call, with the module in the message.**

```pano
g.need_number("geom", "x", x)
# geom: x must be a number, got string
```

`pano:kit/core/guard` is the whole convention: `need_string`, `need_int`,
`need_number`, `need_list`, `need_dict`, `need_fn`, `need_index`,
`need_same_length`. A module that is handed the wrong shape says so in
one line instead of failing three frames later on a missing field.

**Division is integer division between two integers.** `7 / 2` is `3` in
Pano, so every module that wants a fraction converts first:

```pano
export fn margin(price, cost) {
    if price == 0.0 { g.fail("markup", "price must not be zero") }
    return float(price - cost) / float(price)
}
```

This is the trap the toolkit itself fell into during the 0.11.0 wave:
`margin(125, 100)` returned `0` until the conversion was added. The
behaviour is documented in `docs/reference/compatibility.md` §12 and it
is not going to change; the modules are written for it.

**No hidden state.** A module holds values and functions, not a cache, a
clock or a socket. `pano:kit/time` reads the clock only in `now_seconds()`
and `now_ms()`; everything else takes the time as an argument, which is
why the date tests do not depend on the day they run.

**The tests live beside the module.** Every module has a directory under
`tests/kit` with one file per function, and the suite is generated from
the same source as the module.

---

## 4. Where the modules come from

Writing a thousand files by hand is how a library becomes inconsistent,
so 996 of the 1016 are generated by `tools/kitgen`, from seventeen family
scripts:

```bash
python3 tools/kitgen/gen.py            # write every module and its tests
python3 tools/kitgen/gen.py --check    # report what would change
```

A family script is a list of small records — a path, a summary, a body, a
few cases — and the generator writes the module, the test file, the
`all.pn` that imports a directory and the `run.pn` that runs it. The
output is committed, so a clone needs no generator to use the toolkit;
`--check` is what keeps the two from drifting.

The twenty modules that are not generated are the ones a generator
would make worse: `json`, `toml`, `path`, `strings`, `fs`, `server`,
`shell`, `args`, `env`, `glob`, `hash`, `inspect`, `log`, `semver`,
`test`, `time`, `which`, `collections`, the word splitter and the guard.

---

## 5. What is not there

The honest list, because a standard library is judged by the things it
promises and then does not do.

| Not there | What to do instead |
|---|---|
| Complete registers | The tables are the entries a program meets most often: 59 countries of 249, 60 elements of 118, 50 media types, 59 languages, 53 currencies. A missing country is a file to add, not a redesign. |
| Daylight saving | `timezones` is fixed offsets. A zone that changes twice a year needs a tz database, and this is not one. |
| Decimal money | `int` is a signed 64-bit integer and `float` is a double; money that must not round needs integers in cents, or the `bigint_*` helpers over byte lists. |
| Locale-aware collation | `sorted` is codepoint order. `text/ascii_fold` removes accents, which is not the same thing. |
| 64-bit hashes | `int` is signed 64 bits, so a hash that overflows at 2^64 cannot be an `int`. `pano:kit/hash` reaches sha-256, sha-1 and md5 through the runtime; the FNV family stops at 32 bits. |
| Constant-time crypto | `crypto` has the checksums and the classical ciphers; the digests are in `pano:kit/hash`, over the runtime's sha-256, sha-1 and md5, and `aes_ctr_crypt` is a runtime builtin. None of it is written to resist a timing attack. |
| A package manager | The toolkit is what ships with the language. There is no registry, and `import` resolves only inside the repository. |

---

## 6. Adding a module

1. Pick the family. If none fits, a new family is a directory and an
   entry in `FAMILIES` in `lib/pano/kit.pn`.
2. Write the file with the header line, the summary paragraph, and the
   guard calls.
3. Add the cases. A generated module gets them from its family script; a
   hand-written one gets `tests/kit/<path>/<fn>_test.pn` and an `all.pn`
   beside it.
4. Run `python3 tools/kitgen/gen.py` if the module is generated, then
   `pano kit test`, then `python3 -m pytest tests/test_kit.py`.
5. Update the count in `FAMILIES` if the module is in a family: the index
   test compares the number with the directory and fails when they differ.

The rule behind the checklist: **a module that cannot be described in one
sentence and tested in three cases is two modules.**
