"""The machine surface of the language.

The language is queryable, not just readable: an assistant drives a
session of Pano over JSON-RPC 2.0, one object per line, on the standard
input and the standard output.

The protocol never changes the language. It is a surface over the same
front end, the same checker and the same machine, and the session it
keeps is the session of the REPL.
"""

import json
import os
import sys

from .checker import Checker
from .compiler import Compiler
from .dict import PanoDict
from .errors import PanoError, hint_for
from .lexer import Lexer
from .ops import type_name
from .parser import Parser
from .values import SECRET_MASK, PanoSecret, stringify
from .vm import VM

# The codes of the protocol.
PARSE_ERROR = -32700
INVALID_REQUEST = -32600
METHOD_NOT_FOUND = -32601
INVALID_PARAMS = -32602
LANGUAGE_ERROR = -32000

# The kinds of the errors of the language.
KINDS = {
    "LexError": "lex",
    "ParseError": "parse",
    "PanoTypeError": "type",
    "PanoRuntimeError": "runtime",
    "PanoError": "runtime",
}


def error_kind(error):
    """The kind of an error of the language."""
    return KINDS.get(type(error).__name__, "runtime")


def value_to_json(value):
    """The JSON of a value of the language.

    The structure is the answer; the text of the value is there too,
    because a human reads the text.
    """
    if value is None:
        return None
    if isinstance(value, bool):
        return value
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return value
    if isinstance(value, str):
        return value
    if isinstance(value, PanoSecret):
        return SECRET_MASK
    if isinstance(value, (list, tuple)):
        return [value_to_json(item) for item in value]
    if isinstance(value, PanoDict):
        return {str(key): value_to_json(item)
                for key, item in zip(value.keys(), value.values())}
    if isinstance(value, dict):
        return {str(key): value_to_json(item)
                for key, item in value.items()}
    return {"kind": "fn", "name": getattr(value, "name", "")}


def value_type(value):
    """The name of the type of a value, the way the language names it."""
    name = type_name(value)
    if name in ("PanoFunction", "Builtin"):
        return "fn"
    return name


def _ast_to_json(node):
    """Turn a Pano AST node into deterministic JSON-compatible data."""
    if node is None or isinstance(node, (bool, int, float, str)):
        return node
    if isinstance(node, (list, tuple)):
        return [_ast_to_json(item) for item in node]
    fields = getattr(type(node), "__record_fields__", None)
    if fields is not None:
        out = {"node": type(node).__name__}
        for name in fields:
            out[name] = _ast_to_json(getattr(node, name))
        return out
    return str(node)


def _diff_values(expected, actual, path=""):
    """Recursive structural diff returning mismatch path records."""
    out = []
    if type(expected) is not type(actual):
        out.append({
            "path": path,
            "kind": "type",
            "expected": type(expected).__name__,
            "actual": type(actual).__name__,
        })
        return out
    if isinstance(expected, list):
        shared = min(len(expected), len(actual))
        for index in range(shared):
            out.extend(_diff_values(expected[index], actual[index],
                                    "%s[%d]" % (path, index)))
        if len(expected) != len(actual):
            out.append({
                "path": path + ".len",
                "kind": "length",
                "expected": len(expected),
                "actual": len(actual),
            })
        return out
    if isinstance(expected, dict):
        for key in expected:
            child = str(key) if not path else "%s.%s" % (path, key)
            if key not in actual:
                out.append({
                    "path": child,
                    "kind": "missing",
                    "expected": expected[key],
                    "actual": None,
                })
            else:
                out.extend(_diff_values(expected[key], actual[key], child))
        for key in actual:
            if key not in expected:
                child = str(key) if not path else "%s.%s" % (path, key)
                out.append({
                    "path": child,
                    "kind": "extra",
                    "expected": None,
                    "actual": actual[key],
                })
        return out
    if expected != actual:
        out.append({
            "path": path,
            "kind": "value",
            "expected": expected,
            "actual": actual,
        })
    return out


def _lex(source, lang=None):
    return Lexer(source, lang=lang).tokenize()


def _binding_type(binding):
    text = getattr(binding, "type", None)
    if text is None:
        return "any"
    if text == "fn" and getattr(binding, "params", None) is not None:
        parts = [getattr(p, "type_name", None) or "any" for p in binding.params]
        ret = getattr(binding, "return_type", None) or "any"
        return "fn(%s) -> %s" % (", ".join(parts), ret)
    return str(text)


def _program_links(program):
    """Extract imports and exports from a parsed AST without running it."""
    from . import ast

    imports = []
    exports = []
    for stmt in program.statements:
        if isinstance(stmt, ast.ImportStmt):
            imports.append({
                "path": stmt.path,
                "names": list(stmt.names or []),
                "alias": stmt.alias,
                "line": stmt.line,
            })
        elif getattr(stmt, "exported", False) and hasattr(stmt, "name"):
            exports.append({
                "name": stmt.name,
                "kind": type(stmt).__name__,
                "line": stmt.line,
            })
    return imports, exports


def explain_source(source, filename="<rpc>", base_dir=None, lang=None,
                   raksha=False, samanvay=False, palan=False):
    """Return one deterministic structured report for a Pano source string."""
    diagnostics = []
    imports = []
    exports = []
    program = None
    checked = False
    try:
        tokens = _lex(source, lang=lang)
        program = Parser(tokens).parse()
        imports, exports = _program_links(program)
        Checker().check(program, base_dir=base_dir or os.getcwd())
        checked = True
    except PanoError as error:
        entry = {
            "file": filename,
            "severity": "error",
            "kind": error_kind(error),
            "message": error.msg,
            "line": error.line,
            "col": error.col,
        }
        hint = hint_for(error.msg)
        if hint is not None:
            entry["hint"] = hint
        diagnostics.append(entry)
    if checked and program is not None:
        from . import cli
        if raksha:
            diagnostics.extend(cli._raksha_diagnostics(program, filename))
        if samanvay:
            diagnostics.extend(cli._samanvay_diagnostics(program, filename))
        if palan:
            diagnostics.extend(cli._palan_diagnostics(program, filename))
    return {
        "ok": not diagnostics,
        "file": filename,
        "lang": lang,
        "imports": imports,
        "exports": exports,
        "diagnostics": diagnostics,
    }


class Session:
    """A session of the language.

    The session holds a machine and the scope of the names, so a value
    defined by one call is there for the next one.
    """

    def __init__(self, engine="vm", base_dir=None):
        self.engine = engine
        self.base_dir = base_dir or os.getcwd()
        self.vm = VM()
        self.checker = Checker()
        self.scope = {}

    def eval(self, source, check=True, lang=None):
        """Run the source in the session and return the value."""
        program = Parser(_lex(source, lang=lang)).parse()
        if check:
            self.scope = self.checker.check(program, base_dir=self.base_dir,
                                           scope=self.scope)
        statements = program.statements
        if len(statements) == 1 and _is_expression(statements[0]):
            value = self.vm.eval_expression(statements[0].expr,
                                            self.vm.globals, self.base_dir)
            return value
        code = Compiler("<repl>", source).compile_program(program)
        self.vm.run(code, env=self.vm.globals, base_dir=self.base_dir)
        return None

    def check(self, source, lang=None):
        """Check the source and return the diagnostics."""
        program = Parser(_lex(source, lang=lang)).parse()
        self.scope = self.checker.check(program, base_dir=self.base_dir,
                                       scope=self.scope)
        return {"ok": True}

    def compile(self, source, lang=None):
        """Return the bytecode of the source."""
        program = Parser(_lex(source, lang=lang)).parse()
        code = Compiler("<repl>", source).compile_program(program)
        return {"instructions": [_instruction(entry) for entry in code["code"]],
                "constants": [stringify(item) for item in code["params"]]}

    def tokens(self, source, lang=None):
        """Return the token stream of the source."""
        return {
            "tokens": [
                {"type": tok.type, "value": tok.value,
                 "line": tok.line, "col": tok.col}
                for tok in _lex(source, lang=lang)
            ]
        }

    def ast(self, source, lang=None):
        """Return the parsed AST of the source as JSON."""
        program = Parser(_lex(source, lang=lang)).parse()
        return _ast_to_json(program)

    def types(self):
        """Return the static types of the names in the session."""
        return {
            "types": {
                name: _binding_type(binding)
                for name, binding in sorted(self.scope.items())
            }
        }

    def symbols(self):
        """The names the session holds.

        The names of the program are the ones of the scope of the
        checker; the builtins are not names of the session, they are
        names of the language.
        """
        return {"names": sorted(self.scope)}

    def reset(self):
        """Empty the session."""
        self.vm = VM()
        self.checker = Checker()
        self.scope = {}
        return {"ok": True}


def _is_expression(statement):
    from . import ast
    return isinstance(statement, ast.ExprStmt)


def _instruction(entry):
    """The JSON of one instruction of the bytecode."""
    op, arg, line, col = entry
    if isinstance(arg, (list, tuple)):
        described = [str(item) for item in arg]
    else:
        described = str(arg)
    return {"op": op, "arg": described, "line": line, "col": col}


class Server:
    """The server of the protocol.

    The server reads the requests on the input and writes the answers on
    the output, one JSON object per line.
    """

    def __init__(self, session=None, input_stream=None, output_stream=None):
        self.session = session or Session()
        self.input = input_stream if input_stream is not None else sys.stdin
        self.output = output_stream if output_stream is not None else sys.stdout

    def handle(self, request):
        """The answer of one request, or None when the session ends."""
        if not isinstance(request, dict):
            return _error(None, INVALID_REQUEST,
                          "the request must be an object")
        identifier = request.get("id")
        method = request.get("method")
        if not isinstance(method, str):
            return _error(identifier, INVALID_REQUEST,
                          "the request must have a method")
        params = request.get("params", {})
        if params is None:
            params = {}
        if not isinstance(params, dict):
            return _error(identifier, INVALID_PARAMS,
                          "the params must be an object")
        handler = getattr(self, "_method_" + method.replace(".", "_"), None)
        if handler is None:
            return _error(identifier, METHOD_NOT_FOUND,
                          "unknown method '%s'" % method)
        try:
            result = handler(params)
        except PanoError as error:
            data = {"kind": error_kind(error), "line": error.line,
                    "col": error.col}
            hint = hint_for(error.msg)
            if hint is not None:
                data["hint"] = hint
            return _error(identifier, LANGUAGE_ERROR, error.msg, data)
        except (ValueError, TypeError, KeyError) as error:
            return _error(identifier, INVALID_PARAMS, str(error))
        if method == "shutdown":
            return _result(identifier, result)
        return _result(identifier, result)

    # The methods.

    def _method_eval(self, params):
        source = _source(params)
        value = self.session.eval(source, lang=params.get("lang"))
        return {"value": value_to_json(value), "type": value_type(value),
                "printed": stringify(value) if value is not None else ""}

    def _method_check(self, params):
        return self.session.check(_source(params), lang=params.get("lang"))

    def _method_compile(self, params):
        return self.session.compile(_source(params), lang=params.get("lang"))

    def _method_tokens(self, params):
        return self.session.tokens(_source(params), lang=params.get("lang"))

    def _method_ast(self, params):
        return self.session.ast(_source(params), lang=params.get("lang"))

    def _method_types(self, params):
        return self.session.types()

    def _method_explain(self, params):
        return explain_source(
            _source(params),
            filename=params.get("file", "<rpc>"),
            base_dir=self.session.base_dir,
            lang=params.get("lang"),
            raksha=bool(params.get("raksha", False)),
            samanvay=bool(params.get("samanvay", False)),
            palan=bool(params.get("palan", False)),
        )

    def _method_identity(self, params):
        from .cli import run_source
        source = (
            'import "pano:identity" as id\n'
            'let RULES = id.rules()\n'
            'let FAMILIES = id.families()\n'
            'let FORMS = id.forms()\n'
            'let VERDICT = id.verdict()\n'
        )
        env = run_source(source, filename="<identity>", engine="vm")
        return {
            "rules": value_to_json(env.get("RULES")),
            "families": value_to_json(env.get("FAMILIES")),
            "forms": value_to_json(env.get("FORMS")),
            "verdict": value_to_json(env.get("VERDICT")),
        }

    def _method_diff(self, params):
        if "left" in params and "right" in params:
            left = value_to_json(self.session.eval(params["left"],
                                                   lang=params.get("lang")))
            right = value_to_json(self.session.eval(params["right"],
                                                    lang=params.get("lang")))
        elif "expected" in params and "actual" in params:
            left = params["expected"]
            right = params["actual"]
        else:
            raise ValueError("diff expects expected/actual or left/right")
        diffs = _diff_values(left, right)
        return {"equal": not diffs, "diffs": diffs}

    def _method_snapshot(self, params):
        """Checkpoint JSON-serializable session bindings and types."""
        data = {}
        skipped = []
        for name in sorted(self.session.scope):
            try:
                value = self.session.vm.globals.get(name)
            except KeyError:
                continue
            encoded = value_to_json(value)
            if isinstance(encoded, dict) and encoded.get("kind") == "fn":
                skipped.append(name)
                continue
            data[name] = encoded
        return {"bindings": data, "skipped": skipped}

    def _method_restore(self, params):
        """Restore session bindings from a snapshot dictionary."""
        bindings = params.get("bindings")
        if not isinstance(bindings, dict):
            raise ValueError("restore expects a 'bindings' object")
        self.session.reset()
        restored = []
        for name, value in sorted(bindings.items()):
            source = "var %s = %s\n" % (name, json.dumps(value))
            self.session.eval(source)
            restored.append(name)
        return {"ok": True, "restored": restored}

    def _method_symbols(self, params):
        return self.session.symbols()

    def _method_reset(self, params):
        return self.session.reset()

    def _method_api(self, params):
        from .cli import api_data
        return api_data()

    def _method_docs(self, params):
        from . import docs
        symbol = params.get("symbol")
        if symbol is None:
            return {"symbols": docs.doc_names()}
        entry = docs.DOCS.get(symbol)
        if entry is None:
            raise ValueError("unknown symbol '%s'" % symbol)
        return dict(entry)

    def _method_shutdown(self, params):
        return {"ok": True}

    # The loop.

    def serve(self):
        """Read the requests until the end of the input."""
        for line in self.input:
            line = line.strip()
            if line == "":
                continue
            try:
                request = json.loads(line)
            except ValueError as error:
                self._write(_error(None, PARSE_ERROR, str(error)))
                continue
            answer = self.handle(request)
            if answer is not None:
                self._write(answer)
            if isinstance(request, dict) and request.get("method") == \
                    "shutdown":
                break
        return 0

    def _write(self, answer):
        self.output.write(json.dumps(answer) + "\n")
        self.output.flush()


def _source(params):
    source = params.get("source")
    if source is None:
        source = params.get("code")
    if not isinstance(source, str):
        raise ValueError("the params need a 'source'")
    return source


def _result(identifier, result):
    return {"jsonrpc": "2.0", "id": identifier, "result": result}


def _error(identifier, code, message, data=None):
    error = {"code": code, "message": message}
    if data is not None:
        error["data"] = data
    return {"jsonrpc": "2.0", "id": identifier, "error": error}
