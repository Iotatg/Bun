# Running Pano in production

Pano 0.10.0 ships one thing that 0.9.0 did not: **`pano build`**, which
turns a program into a single native binary. That changes the answer to
"can I run this?" from *maybe* to *yes, with the limits written below*.

This page is the honest version of that answer. It says what the
production path guarantees, what it does not, and how to deploy.

---

## 1. The two paths

| Path | Command | Start | Speed | Use it for |
|---|---|---|---|---|
| Virtual machine | `pano program.pn` | ~54 ms | 1x | development, tests, `pano check`, the REPL |
| Native binary | `pano build program.pn -o app` then `./app` | ~2 ms | ~55x the VM | deployment |

The native path compiles the program with the C backend, which writes C
and hands it to the system compiler at `-O3`. The binary links libc and
libm and nothing else: no Python, no Pano, no source file.

```bash
pano build app.pn -o app          # 95 KB to 300 KB, one file
pano build app.pn -o app --release  # the same, stripped
./app --port 8080
```

The build is refused, by name, when the program uses something the
backend cannot translate. That is deliberate: a build that succeeds is a
build that runs.

---

## 2. What the two paths share

The rule of the project, unchanged since the register engine: **a
program that prints something different under another engine is a bug in
the engine, never a difference in the language.** The test suite runs
the same programs through the tree walker, the stack machine, the
register machine and the native backend and compares the bytes.

That includes:

- integer overflow, division by zero and the error message that follows;
- the order of a dictionary, the formatting of a float, the shape of a
  `dump()`;
- `try`/`catch`/`finally`, including an error thrown across a call;
- strings are UTF-8, and indexing, slicing and `len()` **count
  characters, not bytes**, in both paths: `len("नमस्ते")` is 6
  everywhere, and `t[0]` is `न` rather than the first byte of it.

---

## 3. What the native path costs

| Limit | Detail |
|---|---|
| Compile time | about 0.7–1.0 s per program, once; the result is cached by content |
| Builtins | the list in `pano/cbackend.py`; anything else is refused at build time |
| Arity | `split()` takes two arguments natively; the VM also accepts a limit |
| No dynamic import | a module graph is resolved at build time |
| No `eval` | by design, in every engine |
| Debugging | no debugger; an error prints file, line, column and a caret |

The builtins the native path has today:

```
print len range str int chr ord float type_of abs min max bool sum any all
zip enumerate sorted reversed
read_file write_file append_file file_exists getenv
set secret dump Ok Err is_ok is_err some none is_some is_none
spawn task_join task_done cancel task_cancelled sleep
exit input args
index_of starts_with ends_with trim lower upper replace split substring join
```

`json_parse`, `http_get`, `tcp_listen` and the rest are in the virtual
machine only. A program that needs them runs on the VM, or waits.

---

## 4. What is still missing for a 1.0

These are the four things this release does **not** solve, in the order
they hurt:

1. **A package registry.** `pano pkg` works, but it resolves against a
   local index of 24 packages. There is no place to publish, and no way
   to depend on someone else's code.
2. **A debugger and an LSP.** `pano check`, `pano fmt`, `pano lint`,
   `pano doc` and `pano repl` exist; breakpoints, stepping and editor
   completion do not.
3. **OS threads.** `spawn` runs cooperative tasks on one thread, with a
   deterministic scheduler. That is a feature for tests and a ceiling
   for a CPU-bound server.
4. **Speed of the VM.** The native path is fast; the VM is not. If you
   develop against 10M iterations, you will feel it.

---

## 5. A deployment recipe

```bash
# 1. check, format, lint
pano check app.pn
pano fmt --check app.pn
pano lint app.pn

# 2. test
pano test

# 3. build
pano build app.pn -o dist/app --release

# 4. ship one file
scp dist/app server:/srv/app
```

In a `Dockerfile`, the build stage needs the compiler and this
repository; the run stage needs nothing:

```dockerfile
FROM gcc:13 AS build
COPY . /src
WORKDIR /src
RUN python3 -m pano build app.pn -o /out/app --release

FROM scratch
COPY --from=build /out/app /app
ENTRYPOINT ["/app"]
```

A `scratch` image works because the binary is statically linked against
the C runtime of the language, not against Python. (If your `cc` links
libc dynamically, use `debian:stable-slim` as the run stage instead.)

---

## 6. The numbers

`python3 tools/bench_workloads.py`, on the machine that built this
release, one run each, wall clock including start:

| Workload | VM | Register | Native | CPython |
|---|---|---|---|---|
| `fib(24)` | 600 ms | 952 ms | 2 ms | 16 ms |
| loop 1M | 2023 ms | 3861 ms | 5 ms | 87 ms |
| calls 200k | 1049 ms | 1777 ms | 3 ms | 30 ms |
| strings 100k | 416 ms | 499 ms | 4 ms | 18 ms |
| dict 100k | 862 ms | 1310 ms | 78 ms | 63 ms |
| **total** | **4950 ms** | **8400 ms** | **91 ms** | **213 ms** |

The native path is 54x the virtual machine and 2.4x CPython on this
suite. The dictionary workload is the one place where CPython wins per
operation; everything else is the compiled code doing the work.

The VM itself got 18% faster on calls in this release (frame slots, one
less store per instruction, a call path that does not build a binding
plan). That is progress, not parity: the VM is still 20 to 60 times
slower than CPython, and the native path is how you stop caring.

---

## 7. Compatibility

Pano is 0.x: the language is stable enough to write against, and the
runtime is not yet frozen. What that means in practice:

- **Syntax and semantics** do not change without a release note that
  says what changed and how to migrate.
- **The standard library** may gain functions in a minor release. It
  does not lose them.
- **The bytecode and the C runtime** are internal and change freely
  between releases; a binary built by 0.10.0 keeps running, a `.pn`
  file is expected to run on the next release.

1.0 is the promise that all three of those stop moving. This release is
the first one where the deployment story is real; it is not the promise.
