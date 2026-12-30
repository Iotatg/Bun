"""Zero-dependency Language Server Protocol (LSP) stdio server for Pano.

Speaks LSP over Content-Length-framed JSON-RPC 2.0 on binary stdio streams.
Reuses Pano's existing lexer, parser, checker, docs, type signatures, and
`pano.rpc.explain_source()` for diagnostics, hover, and completion.

Run with:
    pano lsp
"""

import json
import os
import sys
from urllib.parse import unquote, urlparse
from urllib.request import url2pathname

from . import __version__
from . import docs
from . import langpacks
from . import types
from .checker import Checker
from .errors import PanoError
from .lexer import KEYWORDS, Lexer
from .parser import Parser
from .rpc import explain_source

# LSP DiagnosticSeverity constants
SEVERITY_ERROR = 1
SEVERITY_WARNING = 2
SEVERITY_INFORMATION = 3
SEVERITY_HINT = 4

_SEVERITY_MAP = {
    "error": SEVERITY_ERROR,
    "warning": SEVERITY_WARNING,
    "info": SEVERITY_INFORMATION,
    "information": SEVERITY_INFORMATION,
    "hint": SEVERITY_HINT,
}

# LSP CompletionItemKind constants
COMPLETION_FUNCTION = 3
COMPLETION_VARIABLE = 6
COMPLETION_ENUM = 13
COMPLETION_KEYWORD = 14
COMPLETION_STRUCT = 22

# JSON-RPC error codes
PARSE_ERROR = -32700
INVALID_REQUEST = -32600
METHOD_NOT_FOUND = -32601
INVALID_PARAMS = -32602


def _uri_to_path(uri):
    """Convert a file:// URI to a local filename and base directory."""
    if not isinstance(uri, str) or not uri:
        return "<lsp>", os.getcwd()
    parsed = urlparse(uri)
    if parsed.scheme == "file":
        raw_path = url2pathname(unquote(parsed.path))
        if raw_path:
            return raw_path, os.path.dirname(os.path.abspath(raw_path))
    return uri, os.getcwd()


def _is_ident_char(ch):
    return ch.isalnum() or ch == "_"


def _word_at(text, line0, char0):
    """Return the identifier word at a 0-based (line, character) position."""
    lines = text.splitlines()
    if line0 < 0 or line0 >= len(lines):
        return None
    line = lines[line0]
    if not line:
        return None
    pos = max(0, min(char0, len(line)))
    if pos < len(line) and _is_ident_char(line[pos]):
        start = pos
        end = pos
    elif pos > 0 and _is_ident_char(line[pos - 1]):
        start = pos - 1
        end = pos - 1
    else:
        return None
    while start > 0 and _is_ident_char(line[start - 1]):
        start -= 1
    while end + 1 < len(line) and _is_ident_char(line[end + 1]):
        end += 1
    return line[start:end + 1] or None


def _apply_change(text, change):
    """Apply a single LSP TextDocumentContentChangeEvent to `text`."""
    if not isinstance(change, dict):
        return text
    new_text = change.get("text", "")
    rng = change.get("range")
    if not isinstance(rng, dict):
        return new_text
    start = rng.get("start") or {}
    end = rng.get("end") or {}
    lines = text.splitlines(keepends=True)

    def offset_of(pos):
        target_line = max(0, int(pos.get("line", 0)))
        target_char = max(0, int(pos.get("character", 0)))
        if target_line >= len(lines):
            return len(text)
        total = sum(len(item) for item in lines[:target_line])
        line_text = lines[target_line].rstrip("\r\n")
        return total + min(target_char, len(line_text))

    start_off = offset_of(start)
    end_off = max(start_off, offset_of(end))
    return text[:start_off] + new_text + text[end_off:]


def _format_binding(name, binding):
    """Format a Checker Binding for hover/completion display."""
    btype = getattr(binding, "type", None) or types.ANY
    if btype == types.FN and getattr(binding, "params", None) is not None:
        parts = []
        for param in binding.params:
            if isinstance(param, dict):
                pname = param.get("name")
                ptype = param.get("type") or types.ANY
                parts.append("%s: %s" % (pname, ptype) if pname else str(ptype))
            else:
                parts.append(str(getattr(param, "type_name", None) or types.ANY))
        ret = getattr(binding, "return_type", None) or types.ANY
        return "fn %s(%s) -> %s" % (name, ", ".join(parts), ret)
    if btype in (types.STRUCT, types.ENUM):
        return "%s %s" % (btype, name)
    mut = "var" if getattr(binding, "mutable", False) else "let"
    return "%s %s: %s" % (mut, name, btype)


def _format_builtin_signatures(name):
    """Format all overloads of a builtin from `pano.types.BUILTIN_SIGNATURES`."""
    sigs = types.BUILTIN_SIGNATURES.get(name)
    if not sigs:
        return None
    lines = []
    for params, ret in sigs:
        if params == (types.VARARGS,):
            rendered = "args: any..."
        else:
            rendered = ", ".join("arg%d: %s" % (i, item)
                                 for i, item in enumerate(params))
        lines.append("%s(%s) -> %s" % (name, rendered, ret))
    return "\n".join(lines)


def _collect_bindings(text, uri):
    """Return top-level Checker bindings for `text` (best-effort on errors)."""
    _, base_dir = _uri_to_path(uri)
    scope = {}
    try:
        tokens = Lexer(text).tokenize()
        program = Parser(tokens).parse()
    except PanoError:
        return scope
    checker = Checker()
    try:
        checker.check(program, base_dir=base_dir, scope=scope)
    except PanoError:
        # Preserve any bindings collected before the failing statement.
        pass
    return scope


def _binding_completion_kind(binding):
    btype = getattr(binding, "type", None)
    if btype == types.FN:
        return COMPLETION_FUNCTION
    if btype == types.STRUCT:
        return COMPLETION_STRUCT
    if btype == types.ENUM:
        return COMPLETION_ENUM
    return COMPLETION_VARIABLE


def _to_lsp_diagnostic(diag):
    """Convert one `pano.rpc.explain_source()` diagnostic dict to LSP format."""
    line0 = max(0, int(diag.get("line") or 1) - 1)
    col0 = max(0, int(diag.get("col") or 1) - 1)
    severity = _SEVERITY_MAP.get(str(diag.get("severity", "error")).lower(),
                                 SEVERITY_ERROR)
    message = str(diag.get("message", ""))
    hint = diag.get("hint")
    if hint:
        message = "%s\nHint: %s" % (message, hint)
    entry = {
        "range": {
            "start": {"line": line0, "character": col0},
            "end": {"line": line0, "character": col0 + 1},
        },
        "severity": severity,
        "source": "pano",
        "message": message,
    }
    if diag.get("code") is not None:
        entry["code"] = str(diag["code"])
    return entry


def _read_message(stream):
    """Read one Content-Length-framed JSON object from a binary stream.

    Returns `(payload, raw_error)`:
    - `(None, None)` on clean EOF.
    - `(payload_dict, None)` on success.
    - `(None, error_message)` on framing or JSON parse failure.
    """
    headers = {}
    while True:
        raw_line = stream.readline()
        if not raw_line:
            if not headers:
                return None, None
            return None, "unexpected EOF while reading LSP headers"
        line = raw_line.decode("ascii", errors="replace").strip()
        if not line:
            break
        if ":" in line:
            key, value = line.split(":", 1)
            headers[key.strip().lower()] = value.strip()
    length_raw = headers.get("content-length")
    if length_raw is None:
        return None, "missing Content-Length header"
    try:
        length = int(length_raw)
    except ValueError:
        return None, "invalid Content-Length header '%s'" % length_raw
    if length < 0:
        return None, "negative Content-Length header '%d'" % length
    chunks = []
    remaining = length
    while remaining > 0:
        chunk = stream.read(remaining)
        if not chunk:
            return None, "unexpected EOF while reading LSP message body"
        chunks.append(chunk)
        remaining -= len(chunk)
    body = b"".join(chunks)
    try:
        return json.loads(body.decode("utf-8")), None
    except (UnicodeDecodeError, ValueError) as error:
        return None, str(error)


def _write_message(stream, payload):
    """Write one Content-Length-framed JSON object to a binary stream."""
    body = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    header = ("Content-Length: %d\r\n\r\n" % len(body)).encode("ascii")
    stream.write(header + body)
    stream.flush()


class LSPServer:
    """Minimal LSP stdio server for Pano."""

    def __init__(self, input_stream=None, output_stream=None):
        self.input = input_stream if input_stream is not None else sys.stdin.buffer
        self.output = output_stream if output_stream is not None else sys.stdout.buffer
        self.documents = {}
        self._shutdown_requested = False
        self._should_exit = False
        self._exit_code = 0

    def serve(self):
        """Process LSP messages until `exit` or EOF."""
        while not self._should_exit:
            message, err = _read_message(self.input)
            if err is not None:
                self._send(_error(None, PARSE_ERROR, err))
                continue
            if message is None:
                break
            self.handle(message)
        return self._exit_code

    def handle(self, message):
        """Handle a single decoded JSON-RPC message and emit any response."""
        if not isinstance(message, dict):
            self._send(_error(None, INVALID_REQUEST, "request must be an object"))
            return
        req_id = message.get("id")
        is_notification = "id" not in message
        method = message.get("method")
        if not isinstance(method, str):
            if not is_notification:
                self._send(_error(req_id, INVALID_REQUEST,
                                  "request must have a method"))
            return
        params = message.get("params")
        if params is None:
            params = {}
        if not isinstance(params, dict):
            if not is_notification:
                self._send(_error(req_id, INVALID_PARAMS,
                                  "params must be an object"))
            return

        if method == "initialize":
            self._send(_result(req_id, {
                "capabilities": {
                    "textDocumentSync": 1,
                    "hoverProvider": True,
                    "completionProvider": {"triggerCharacters": [".", ":"]},
                },
                "serverInfo": {
                    "name": "pano-lsp",
                    "version": __version__,
                },
            }))
            return
        if method == "initialized":
            return
        if method == "shutdown":
            self._shutdown_requested = True
            self._send(_result(req_id, None))
            return
        if method == "exit":
            self._exit_code = 0 if self._shutdown_requested else 1
            self._should_exit = True
            return
        if method == "textDocument/didOpen":
            self._on_did_open(params)
            return
        if method == "textDocument/didChange":
            self._on_did_change(params)
            return
        if method == "textDocument/didSave":
            self._on_did_save(params)
            return
        if method == "textDocument/didClose":
            self._on_did_close(params)
            return
        if method == "textDocument/hover":
            self._send(_result(req_id, self._on_hover(params)))
            return
        if method == "textDocument/completion":
            self._send(_result(req_id, self._on_completion(params)))
            return

        if not is_notification:
            self._send(_error(req_id, METHOD_NOT_FOUND,
                              "unknown method '%s'" % method))

    def _on_did_open(self, params):
        doc = params.get("textDocument") or {}
        uri = doc.get("uri")
        if not isinstance(uri, str):
            return
        text = doc.get("text", "")
        self.documents[uri] = text
        self._publish_diagnostics(uri, text)

    def _on_did_change(self, params):
        doc = params.get("textDocument") or {}
        uri = doc.get("uri")
        if not isinstance(uri, str):
            return
        text = self.documents.get(uri, "")
        for change in params.get("contentChanges") or []:
            text = _apply_change(text, change)
        self.documents[uri] = text
        self._publish_diagnostics(uri, text)

    def _on_did_save(self, params):
        doc = params.get("textDocument") or {}
        uri = doc.get("uri")
        if not isinstance(uri, str):
            return
        if "text" in params and isinstance(params["text"], str):
            self.documents[uri] = params["text"]
        if uri in self.documents:
            self._publish_diagnostics(uri, self.documents[uri])

    def _on_did_close(self, params):
        doc = params.get("textDocument") or {}
        uri = doc.get("uri")
        if not isinstance(uri, str):
            return
        self.documents.pop(uri, None)
        self._send({
            "jsonrpc": "2.0",
            "method": "textDocument/publishDiagnostics",
            "params": {"uri": uri, "diagnostics": []},
        })

    def _publish_diagnostics(self, uri, text):
        filename, base_dir = _uri_to_path(uri)
        report = explain_source(text, filename=filename, base_dir=base_dir)
        lsp_diags = [_to_lsp_diagnostic(item)
                     for item in report.get("diagnostics", [])]
        self._send({
            "jsonrpc": "2.0",
            "method": "textDocument/publishDiagnostics",
            "params": {"uri": uri, "diagnostics": lsp_diags},
        })

    def _on_hover(self, params):
        doc = params.get("textDocument") or {}
        uri = doc.get("uri")
        pos = params.get("position") or {}
        text = self.documents.get(uri)
        if text is None:
            return None
        line0 = int(pos.get("line", 0))
        char0 = int(pos.get("character", 0))
        word = _word_at(text, line0, char0)
        if not word:
            return None

        bindings = _collect_bindings(text, uri)
        if word in bindings:
            rendered = _format_binding(word, bindings[word])
            return {
                "contents": {
                    "kind": "markdown",
                    "value": "```pano\n%s\n```" % rendered,
                }
            }

        doc_entry = docs.DOCS.get(word)
        sig_text = None
        summary = None
        if isinstance(doc_entry, dict):
            sig_text = doc_entry.get("signature")
            summary = doc_entry.get("summary")
        if sig_text is None:
            sig_text = _format_builtin_signatures(word)
        if sig_text is None and summary is None:
            return None
        parts = []
        if sig_text:
            parts.append("```pano\n%s\n```" % sig_text)
        if summary:
            parts.append(summary)
        return {
            "contents": {
                "kind": "markdown",
                "value": "\n\n".join(parts),
            }
        }

    def _on_completion(self, params):
        doc = params.get("textDocument") or {}
        uri = doc.get("uri")
        text = self.documents.get(uri, "") if isinstance(uri, str) else ""

        items = []
        seen = set()

        bindings = _collect_bindings(text, uri) if text else {}
        for name in sorted(bindings):
            seen.add(name)
            items.append({
                "label": name,
                "kind": _binding_completion_kind(bindings[name]),
                "detail": _format_binding(name, bindings[name]),
            })

        for name in sorted(types.BUILTIN_SIGNATURES):
            if name in seen:
                continue
            seen.add(name)
            sig_text = _format_builtin_signatures(name) or ""
            first_sig = sig_text.splitlines()[0] if sig_text else ""
            item = {
                "label": name,
                "kind": COMPLETION_FUNCTION,
                "detail": first_sig,
            }
            doc_entry = docs.DOCS.get(name)
            if isinstance(doc_entry, dict) and doc_entry.get("summary"):
                item["documentation"] = doc_entry["summary"]
            items.append(item)

        keywords = sorted(set(KEYWORDS) | set(langpacks.SOFT_KEYWORDS))
        for kw in keywords:
            if kw in seen:
                continue
            seen.add(kw)
            items.append({
                "label": kw,
                "kind": COMPLETION_KEYWORD,
                "detail": "keyword",
            })

        return {"isIncomplete": False, "items": items}

    def _send(self, payload):
        _write_message(self.output, payload)


def _result(req_id, result):
    return {"jsonrpc": "2.0", "id": req_id, "result": result}


def _error(req_id, code, message):
    return {
        "jsonrpc": "2.0",
        "id": req_id,
        "error": {"code": code, "message": message},
    }


def serve():
    return LSPServer().serve()
