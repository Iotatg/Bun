# Pano 1.0 production readiness checklist

Status: honest readiness snapshot for **Pano 0.14.0** on the road to **1.0.0**.
For the native deployment recipe and benchmark numbers, see
[`production.md`](production.md).

Pano can already compile and ship real standalone binaries and run a broad
multi-engine, AI-native, multilingual toolchain. It is **not** yet 1.0:
freezing the bytecode/ABI, shipping native TLS/HTTP/2 networking, and
replacing the C runtime's allocation strategy remain open.

---

## 1. Shipped and ready

### Toolchain and runtimes

- [x] **Python 3.12 / 3.13 / 3.14 CI matrix** — verified across Python 3.12,
  3.13, and 3.14 via [`.github/workflows/ci.yml`](../../../.github/workflows/ci.yml),
  including a dedicated full-suite job on Python 3.13.
- [x] **GCC 14 native build pipeline** — `pano build <file.pn> -o app [--release]`
  emits C via `pano/cbackend.py` and compiles a standalone native binary with
  `gcc` (tested against GCC 14.2).
- [x] **Native value types in C runtime** — `PANO_BYTES` and `PANO_ERROR` are
  first-class immutable value tags in `lib/pano/c_runtime.h`.
- [x] **Core language parity** — floor division via `div`, and UTF-8
  character-indexed string semantics (`len()`, indexing, slicing) aligned across
  the VM and native paths.

### Developer, editor, and AI-native tooling

- [x] **`pano lsp`** — native stdio Language Server Protocol server
  (`Content-Length` framed).
- [x] **`pano mcp`** — native stdio Model Context Protocol server over
  JSON-RPC 2.0.
- [x] **`pano explain`** — unified machine/human report (`--json`, `--raksha`,
  `--samanvay`, `--palan`).
- [x] **`pano verify`** — combined syntax, type, safety, concurrency, and
  resilience check gate.
- [x] **`pano oracle`** — cross-engine output comparison across `tree`, `vm`,
  `register`, `register+tier`, and `c`.
- [x] **`pano syntax`** — one-screen canonical reference of Pano's own syntax.
- [x] **`pano --sandbox <manifest.json>`** — runtime capability manifest
  enforcement.
- [x] **`pano --cache`** — VM bytecode cache reuse across runs.

### Standard library modules

- [x] **`pano:prabodh`** — AI-native contracts (`pakka`), proof receipts
  (`praman`), step budgets (`seema`/`kadam`/`baki`), recursive diffs (`tulna`),
  typed tools (`yantra`/`parichay`/`chalao`/`manifest`), redacted JSONL traces,
  and secret masking (`chhupa`).
- [x] **`pano:jwt`** — JWT helpers shipped in `lib/pano/jwt.pn` (runs across
  VM engines and compiles natively to C via `pano build` / `pano oracle --c`).
- [x] **`pano:compat/node_fs`** — synchronous POSIX subset (`readFileSync`,
  `writeFileSync`, `appendFileSync`, `existsSync`, `readdirSync`, `mkdirSync`)
  mapped from `node:fs` / `fs`.
- [x] **`pano:os`** — OS-facing standard module surface.
- [x] **`pano:sys`** — system-facing standard module surface.

### Porting, languages, and identity

- [x] **`pano port` (Setu)** — **942/1016** kit coverage with support for
  optional chaining (`?.`), spread syntax, default parameters, `vitest`,
  `node:path`, `node:fs`, `text/words`, `text/pad`, `time/leap_year`,
  `time/days_in_month`, and a `rustc`-verified Rust target backend.
- [x] **118 verified human-language packs** — `python -m pano langs verify`
  passes with 0 errors across all 118 packs.
- [x] **Identity ledger** — `IDENTITY_LEDGER_CERTIFIED 15/15` verified by
  `pano:identity` and `tests/test_pano_identity.py`.
- [x] **Maturity registry sync** — `python tools/sync_maturity.py --check`
  keeps all 64 maturity builtins aligned across runtime, checker, docs,
  self-hosted mirrors, and C backend drift guards.

---

## 2. Remaining before a full 1.0 freeze

These items are **not** complete today and block declaring 1.0.0:

- [ ] **Bare-metal bootloader** — booting Pano binaries/runtime directly on
  hardware without a host OS.
- [ ] **OS event loop** — non-blocking `epoll`/`kqueue`/IOCP I/O loop driving
  concurrent tasks and network sockets across OS threads.
- [ ] **Native `tcp_tls_listen`** — TLS server listener available directly in
  the native C runtime (no VM fallback).
- [ ] **HTTP/2 server** — native/production-grade HTTP/2 server implementation.
- [ ] **Remote package registry** — publishing, versioning, and dependency
  resolution beyond the local package index.
- [ ] **Bytecode and ABI freeze** — versioned stability guarantee for VM
  bytecode format and C runtime ABI across minor releases.
- [ ] **C arena collector** — bounded memory reclamation / arena collector in
  `lib/pano/c_runtime.h` for long-running native processes.

---

## 3. Release gate commands

Run from `pano/`:

```sh
python -m pano version
python tools/sync_maturity.py --check
python -m pano langs verify
python -m pano originality
python -m pano explain --json examples/prabodh.pn
python -m pano oracle examples/prabodh.pn
pytest tests -q
```

These commands are mirrored in [`.github/workflows/ci.yml`](../../../.github/workflows/ci.yml).
