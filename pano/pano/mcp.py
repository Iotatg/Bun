"""Native MCP stdio server for the Pano programming language.

Exposes Pano's AI-native query surface (`pano/rpc.py`) directly over the
Model Context Protocol (JSON-RPC 2.0, newline-delimited on stdin/stdout)
with zero external dependencies.

Run with:
    pano mcp
"""

import json
import sys

from . import __version__
from .rpc import Server, Session

PROTOCOL_VERSION = "2024-11-05"

TOOLS = [
    {
        "name": "pano_eval",
        "description": "Evaluate Pano source code in the persistent session.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "source": {"type": "string", "description": "Pano code to evaluate"},
                "lang": {"type": "string", "description": "Optional language pack code (e.g. hi)"},
            },
            "required": ["source"],
        },
    },
    {
        "name": "pano_check",
        "description": "Type-check Pano source code without executing it.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "source": {"type": "string"},
                "lang": {"type": "string"},
            },
            "required": ["source"],
        },
    },
    {
        "name": "pano_explain",
        "description": "Return a unified report of syntax, types, imports, exports, hints, and optional static passes.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "source": {"type": "string"},
                "lang": {"type": "string"},
                "raksha": {"type": "boolean"},
                "samanvay": {"type": "boolean"},
                "palan": {"type": "boolean"},
            },
            "required": ["source"],
        },
    },
    {
        "name": "pano_ast",
        "description": "Parse Pano source and return its AST as JSON.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "source": {"type": "string"},
                "lang": {"type": "string"},
            },
            "required": ["source"],
        },
    },
    {
        "name": "pano_tokens",
        "description": "Tokenize Pano source (supports all 118 language packs).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "source": {"type": "string"},
                "lang": {"type": "string"},
            },
            "required": ["source"],
        },
    },
    {
        "name": "pano_types",
        "description": "Return static types of all bindings in the current session.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "pano_identity",
        "description": "Return Pano's originality rules (R1-R8), families, forms, and verdict.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "pano_diff",
        "description": "Compute a recursive structural diff between two values or Pano expressions.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "expected": {},
                "actual": {},
                "left": {"type": "string"},
                "right": {"type": "string"},
                "lang": {"type": "string"},
            },
        },
    },
    {
        "name": "pano_docs",
        "description": "Look up Pano standard-library docs or list documented symbols.",
        "inputSchema": {
            "type": "object",
            "properties": {"symbol": {"type": "string"}},
        },
    },
    {
        "name": "pano_api",
        "description": "Return all builtin signatures and doc metadata.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "pano_reset",
        "description": "Reset the persistent Pano session.",
        "inputSchema": {"type": "object", "properties": {}},
    },
]

_TOOL_TO_RPC = {
    "pano_eval": "eval",
    "pano_check": "check",
    "pano_explain": "explain",
    "pano_ast": "ast",
    "pano_tokens": "tokens",
    "pano_types": "types",
    "pano_identity": "identity",
    "pano_diff": "diff",
    "pano_docs": "docs",
    "pano_api": "api",
    "pano_reset": "reset",
}


class MCPServer:
    """Minimal MCP stdio server wrapping `pano.rpc.Server`."""

    def __init__(self, session=None, input_stream=None, output_stream=None):
        self.rpc = Server(session=session or Session())
        self.input = input_stream if input_stream is not None else sys.stdin
        self.output = output_stream if output_stream is not None else sys.stdout

    def handle(self, request):
        if not isinstance(request, dict):
            return _error(None, -32600, "request must be an object")
        req_id = request.get("id")
        method = request.get("method")
        params = request.get("params") or {}

        if method == "initialize":
            return _result(req_id, {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "pano-lang", "version": __version__},
            })
        if method in ("notifications/initialized", "initialized"):
            return None
        if method == "ping":
            return _result(req_id, {})
        if method == "tools/list":
            return _result(req_id, {"tools": TOOLS})
        if method == "tools/call":
            return self._call_tool(req_id, params)
        return _error(req_id, -32601, "unknown method '%s'" % method)

    def _call_tool(self, req_id, params):
        name = params.get("name")
        rpc_method = _TOOL_TO_RPC.get(name)
        if rpc_method is None:
            return _error(req_id, -32602, "unknown tool '%s'" % name)
        arguments = params.get("arguments") or {}
        answer = self.rpc.handle({
            "jsonrpc": "2.0",
            "id": req_id,
            "method": rpc_method,
            "params": arguments,
        })
        if "error" in answer:
            payload = answer["error"]
            return _result(req_id, {
                "isError": True,
                "content": [{"type": "text", "text": json.dumps(payload)}],
            })
        return _result(req_id, {
            "isError": False,
            "content": [{"type": "text", "text": json.dumps(answer["result"])}],
        })

    def serve(self):
        for line in self.input:
            line = line.strip()
            if not line:
                continue
            try:
                request = json.loads(line)
            except ValueError as error:
                self._write(_error(None, -32700, str(error)))
                continue
            answer = self.handle(request)
            if answer is not None:
                self._write(answer)
        return 0

    def _write(self, payload):
        self.output.write(json.dumps(payload) + "\n")
        self.output.flush()


def _result(req_id, result):
    return {"jsonrpc": "2.0", "id": req_id, "result": result}


def _error(req_id, code, message):
    return {"jsonrpc": "2.0", "id": req_id,
            "error": {"code": code, "message": message}}


def serve():
    return MCPServer().serve()
