# Prabodh — Bun's AI-native system layer

Status: normative reference for `bun:prabodh` (`lib/bun/prabodh.bun`),
`bun explain`, and the extended `bun repl --json` surface (`bun/rpc.py`).

## 1. Why it exists

Most languages bolt AI tooling on afterwards by scraping compiler text or
adding macros and keywords that break localization. **Prabodh** (प्रबोध,
"clear understanding") builds the machine-queryable, deterministic layer
directly into Bun with **zero new keywords** (R5, R7):

- **`bun:prabodh`** gives AI agents and automated verifiers contracts,
  proof receipts, step budgets, recursive structural diffs, typed tool
  envelopes, and secret redaction — all written in Bun.
- **`bun explain <file.bun> --json`** gives a single deterministic report
  of syntax, types, exports, imports, and optional Raksha/Samanvay/Palan
  diagnostics.
- **`bun repl --json`** adds `ast`, `types`, `tokens`, `explain`,
  `identity`, and `diff` (plus optional `lang` on source-taking methods).

## 2. `bun:prabodh` API

| Function | What it does |
|---|---|
| `pb.pakka(cond, label, detail)` | Assert a contract; throws `{"code": "contract_failed", "label", "detail", "message"}` on failure. |
| `pb.praman(claim, evidence, ok, rule)` | Return a canonical decision receipt dict. |
| `pb.seema(max_steps)` | Create a deterministic step budget. |
| `pb.kadam(budget, label)` | Consume one step; throws `budget_exceeded` when exhausted. |
| `pb.baki(budget)` | Remaining step count. |
| `pb.tulna(expected, actual, path)` | Recursive structural diff returning `[{"path", "kind", "expected", "actual"}]`. |
| `pb.yantra(name, summary, params, handler)` | Declare a typed tool with parameter schema. |
| `pb.parichay(tool)` | Return JSON-friendly tool metadata without the handler closure. |
| `pb.chalao(tool, args)` | Validate `args` (flat or nested dicts/lists/optional specs) and execute `handler`, returning `Ok(value)` or `Err(structured_error)`. |
| `pb.manifest(tools)` | Export MCP / JSON-Schema tool definitions straight from `yantra` values. |
| `pb.trace_new()` / `pb.trace_record(t, kind, data)` / `pb.trace_jsonl(t)` | Record redacted events and serialize deterministic JSON Lines for replay. |
| `pb.chhupa(value, keys)` | Recursively mask sensitive dictionary keys with `"***"`. |

## 3. CLI commands

```console
$ bun explain --json app.bun
$ bun verify --json app.bun              # syntax + type + Raksha + Samanvay + Palan
$ bun oracle --json [--c] app.bun        # byte-level parity across engines
$ bun syntax                             # one-screen Bun grammar card
$ bun mcp                                # native MCP stdio JSON-RPC server
$ bun --lang hi explain --json examples/identity_hi.bun
```

`bun explain` and `bun verify` return deterministic JSON with `ok`, `file`,
`lang`, `imports`, `exports`, and `diagnostics` (each with `file`,
`severity`, `kind`, `message`, `line`, `col`, and optional `hint`/`code`).

## 4. Extended `bun repl --json` methods

| Method | Params | Returns |
|---|---|---|
| `ast` | `source`, optional `lang` | Structured JSON AST with `type`, `line`, `col`, fields |
| `types` | *(none)* | Static type map of session bindings |
| `tokens` | `source`, optional `lang` | Token stream with `type`, `value`, `line`, `col` |
| `explain` | `source`, optional `lang`, `raksha`, `samanvay`, `palan` | Unified diagnostics + imports/exports |
| `identity` | *(none)* | `rules`, `families`, `forms`, `verdict` from `bun:identity` |
| `diff` | `expected`, `actual` (values or `left`/`right` source) | Structural diff paths |
| `snapshot` | *(none)* | JSON checkpoint of session bindings |
| `restore` | `bindings` | Restores session state from a snapshot |

`eval`, `check`, `compile`, `ast`, `tokens`, and `explain` all accept an
optional `lang` parameter for any of Bun's 118 human-language packs.
