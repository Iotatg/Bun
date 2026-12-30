# Prabodh — Pano's AI-native system layer

Status: normative reference for `pano:prabodh` (`lib/pano/prabodh.pn`),
`pano explain`, and the extended `pano repl --json` surface (`pano/rpc.py`).

## 1. Why it exists

Most languages bolt AI tooling on afterwards by scraping compiler text or
adding macros and keywords that break localization. **Prabodh** (प्रबोध,
"clear understanding") builds the machine-queryable, deterministic layer
directly into Pano with **zero new keywords** (R5, R7):

- **`pano:prabodh`** gives AI agents and automated verifiers contracts,
  proof receipts, step budgets, recursive structural diffs, typed tool
  envelopes, and secret redaction — all written in Pano.
- **`pano explain <file.pn> --json`** gives a single deterministic report
  of syntax, types, exports, imports, and optional Raksha/Samanvay/Palan
  diagnostics.
- **`pano repl --json`** adds `ast`, `types`, `tokens`, `explain`,
  `identity`, and `diff` (plus optional `lang` on source-taking methods).

## 2. `pano:prabodh` API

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
$ pano explain --json app.pn
$ pano verify --json app.pn              # syntax + type + Raksha + Samanvay + Palan
$ pano oracle --json [--c] app.pn        # byte-level parity across engines
$ pano syntax                             # one-screen Pano grammar card
$ pano mcp                                # native MCP stdio JSON-RPC server
$ pano --lang hi explain --json examples/identity_hi.pn
```

`pano explain` and `pano verify` return deterministic JSON with `ok`, `file`,
`lang`, `imports`, `exports`, and `diagnostics` (each with `file`,
`severity`, `kind`, `message`, `line`, `col`, and optional `hint`/`code`).

## 4. Extended `pano repl --json` methods

| Method | Params | Returns |
|---|---|---|
| `ast` | `source`, optional `lang` | Structured JSON AST with `type`, `line`, `col`, fields |
| `types` | *(none)* | Static type map of session bindings |
| `tokens` | `source`, optional `lang` | Token stream with `type`, `value`, `line`, `col` |
| `explain` | `source`, optional `lang`, `raksha`, `samanvay`, `palan` | Unified diagnostics + imports/exports |
| `identity` | *(none)* | `rules`, `families`, `forms`, `verdict` from `pano:identity` |
| `diff` | `expected`, `actual` (values or `left`/`right` source) | Structural diff paths |
| `snapshot` | *(none)* | JSON checkpoint of session bindings |
| `restore` | `bindings` | Restores session state from a snapshot |

`eval`, `check`, `compile`, `ast`, `tokens`, and `explain` all accept an
optional `lang` parameter for any of Pano's 118 human-language packs.
