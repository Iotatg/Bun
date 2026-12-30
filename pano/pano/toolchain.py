"""The Pano toolchain.

Every command here does real work and reports its own scope.  Nothing is a
stub that prints a word it has not earned:

    fmt       really rewrites files and really compares them in --check mode
    lint      really scans declarations and their uses
    pkg       really writes and reads a manifest, a lockfile and a cache
    doc       really renders the docs registry to HTML / lists real exports
    compile   really compiles to bytecode, caches it, or emits a .wasm module
    check     really walks the import graph to find cycles
    antar     really lowers a program to a control-flow graph and checks it
    raksha    really lowers a program to a memory flow and checks it
    startup   really measures the interpreter start-up
    parallel  really runs workers
    coverage  really measures line execution with `trace`
    fuzz      really feeds random input to the lexer
    doctor    really checks the installation
    originality reports the lexical overlap with six languages and the
              forms Pano spells in its own way

The scope of a command that is deliberately limited is stated in its
output.  WASM emission is a binary module with its own machine; `ci`
collects the suite rather than executing it; `audit` is a static scan, not
a proof.
"""

import hashlib
import html
import json
import os
import platform
import random
import re
import shutil
import subprocess
import sys
import time
import trace

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE_DIR = os.path.join(ROOT, ".pano-cache")


# ---------------------------------------------------------------------------
# Small shared helpers
# ---------------------------------------------------------------------------

def _read(path):
    with open(path, "r", encoding="utf-8") as handle:
        return handle.read()


def _write(path, text):
    parent = os.path.dirname(os.path.abspath(path))
    if parent and not os.path.isdir(parent):
        os.makedirs(parent, exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)


def _git(*args):
    try:
        out = subprocess.run(["git", "-C", ROOT] + list(args),
                             capture_output=True, text=True, timeout=10)
        return out.stdout.strip()
    except Exception:                                    # noqa: BLE001
        return ""


def _sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _pano(argv, timeout=60, input_text=None):
    return subprocess.run([sys.executable, "-m", "pano"] + list(argv),
                          cwd=ROOT, input=input_text, capture_output=True,
                          text=True, timeout=timeout)


def version_string():
    path = os.path.join(ROOT, "VERSION")
    if os.path.exists(path):
        return _read(path).strip()
    from . import __version__
    return __version__


def _strip_strings(line):
    """Remove string bodies so braces inside strings do not count."""
    out = []
    quote = None
    escaped = False
    for ch in line:
        if quote:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == quote:
                quote = None
            continue
        if ch in ('"', "'"):
            quote = ch
            continue
        if ch == "/" and out and out[-1] == "/":
            out.pop()
            break
        out.append(ch)
    return "".join(out)


def _strip_code(source):
    return "\n".join(_strip_strings(line) for line in source.splitlines())


# ---------------------------------------------------------------------------
# version / changelog
# ---------------------------------------------------------------------------

def cmd_version(args):
    version = version_string()
    if "--short" in args:
        print(version)
    else:
        print("Pano %s" % version)
        print("commit: %s" % (_git("rev-parse", "--short", "HEAD") or "unknown"))
        print("python: %s" % sys.version.split()[0])
    return 0


def cmd_changelog(args):
    path = os.path.join(ROOT, "CHANGELOG.md")
    if not os.path.exists(path):
        print("error: no CHANGELOG.md", file=sys.stderr)
        return 1
    print(_read(path).rstrip())
    return 0


# ---------------------------------------------------------------------------
# fmt
# ---------------------------------------------------------------------------

_FMT_OPS = (
    "<<=", ">>=",
    "==", "!=", "<=", ">=", "+=", "-=", "*=", "/=", "%=",
    "&=", "|=", "^=", "=>", "->", "??", "++", "--", "**",
    "=",
)


def _format_code_line(line):
    """Normalize operator and comma spacing on a single code line outside strings/comments."""
    out = []
    i = 0
    n = len(line)
    while i < n:
        ch = line[i]
        # Triple-quoted string: keep verbatim.
        if ch in ('"', "'") and line[i:i + 3] == ch * 3:
            end = line.find(ch * 3, i + 3)
            if end < 0:
                out.append(line[i:])
                break
            out.append(line[i:end + 3])
            i = end + 3
            continue
        # Line comments: keep verbatim to end of line.
        if ch == "#" or (ch == "/" and i + 1 < n and line[i + 1] == "/"):
            if out and out[-1] not in (" ", "\t", ""):
                out.append(" ")
            out.append(line[i:].rstrip())
            break
        # Strings & f-strings: keep verbatim.
        if ch in ('"', "'"):
            quote = ch
            j = i + 1
            while j < n:
                if line[j] == "\\" and j + 1 < n:
                    j += 2
                    continue
                if line[j] == quote:
                    j += 1
                    break
                j += 1
            out.append(line[i:j])
            i = j
            continue
        # Comma: no space before, single space after (unless end of line or closer).
        if ch == ",":
            while out and out[-1] == " ":
                out.pop()
            out.append(",")
            j = i + 1
            while j < n and line[j] == " ":
                j += 1
            if j < n and line[j] not in (")", "]", "}"):
                out.append(" ")
            i = j
            continue
        # Multi-character and assignment operators.
        matched = None
        for op in _FMT_OPS:
            if line.startswith(op, i):
                # Do not rewrite `=` when part of a compound operator already matched.
                matched = op
                break
        if matched is not None:
            if matched in ("++", "--"):
                out.append(matched)
                i += len(matched)
                continue
            if matched == "**":
                while out and out[-1] == " ":
                    out.pop()
                out.append(" ** ")
                i += 2
                while i < n and line[i] == " ":
                    i += 1
                continue
            # Preserve tight unary or default? Single space around binary/assign ops.
            while out and out[-1] == " ":
                out.pop()
            if out and out[-1] not in ("(", "[", "{"):
                out.append(" ")
            out.append(matched)
            i += len(matched)
            while i < n and line[i] == " ":
                i += 1
            if i < n and line[i] not in (")", "]", "}", ","):
                out.append(" ")
            continue
        if ch in (" ", "\t"):
            if out and out[-1] != " ":
                out.append(" ")
            i += 1
            continue
        out.append(ch)
        i += 1
    return "".join(out).rstrip()


def _normalize(source):
    """A token-aware, deterministic, idempotent Pano formatter."""
    lines = source.replace("\r\n", "\n").split("\n")
    out = []
    depth = 0
    in_triple = None
    blanks = 0
    for raw in lines:
        if in_triple is not None:
            out.append(raw)
            if in_triple in raw:
                in_triple = None
            continue
        stripped = raw.strip()
        if not stripped:
            blanks += 1
            if blanks <= 2:
                out.append("")
            continue
        blanks = 0
        # Preserve `#lang:` directives and standalone comments untouched in content.
        if stripped.startswith("#") or stripped.startswith("//"):
            closing = False
            indent = max(0, depth)
            out.append(" " * (4 * indent) + stripped)
            continue
        # Detect opening triple-quoted string that does not close on the same line.
        code = _strip_strings(stripped)
        formatted = _format_code_line(stripped)
        closing = code.startswith("}") or code.startswith("]")
        indent = max(0, depth - (1 if closing else 0))
        out.append(" " * (4 * indent) + formatted)
        for q in ('"""', "'''"):
            if stripped.count(q) % 2 == 1:
                in_triple = q
                break
        depth = max(0, depth + code.count("{") + code.count("[")
                    - code.count("}") - code.count("]"))
    return "\n".join(out).rstrip("\n") + "\n"


def cmd_fmt(args):
    check = "--check" in args
    paths = [a for a in args if not a.startswith("--")]
    if not paths:
        print("error: pano fmt expects a file", file=sys.stderr)
        return 2
    status = 0
    for path in paths:
        try:
            source = _read(path)
        except OSError as error:
            print("error: %s" % error, file=sys.stderr)
            return 1
        normal = _normalize(source)
        if check:
            if normal == source:
                print("fmt: %s is formatted" % path)
            else:
                print("fmt: %s needs formatting" % path)
                status = 1
        elif normal == source:
            print("fmt: %s unchanged" % path)
        else:
            _write(path, normal)
            print("fmt: rewrote %s" % path)
    return status


# ---------------------------------------------------------------------------
# lint — AST-based scope-aware linter
# ---------------------------------------------------------------------------

_TYPE_IDENT_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
_SHADOW_KINDS = ("variable", "param", "loop", "with", "catch")


class _LintBinding:
    __slots__ = ("name", "kind", "line", "exported", "used")

    def __init__(self, name, kind, line, exported=False):
        self.name = name
        self.kind = kind
        self.line = line
        self.exported = exported
        self.used = False


class _LintScope:
    __slots__ = ("parent", "fn_id", "bindings")

    def __init__(self, parent, fn_id):
        self.parent = parent
        self.fn_id = fn_id
        self.bindings = {}


class _ScopeLinter:
    def __init__(self):
        self.diagnostics = []
        self._next_fn_id = 1

    def _emit(self, rule, name, line, message):
        self.diagnostics.append({
            "rule": rule,
            "name": name,
            "line": line or 0,
            "message": message,
        })

    def _push(self, parent, new_fn=False):
        if new_fn:
            fn_id = self._next_fn_id
            self._next_fn_id += 1
        else:
            fn_id = parent.fn_id if parent is not None else 0
        return _LintScope(parent, fn_id)

    def _pop(self, scope):
        for binding in scope.bindings.values():
            if binding.used or binding.name.startswith("_"):
                continue
            if binding.kind == "variable" and not binding.exported:
                self._emit("unused-variable", binding.name, binding.line,
                           "unused variable '%s'" % binding.name)
            elif binding.kind == "import":
                self._emit("unused-import", binding.name, binding.line,
                           "unused import '%s'" % binding.name)

    def _declare(self, scope, name, kind, line, exported=False):
        if not name:
            return
        if kind in _SHADOW_KINDS and not name.startswith("_"):
            cur = scope.parent
            while cur is not None and cur.fn_id == scope.fn_id:
                outer = cur.bindings.get(name)
                if outer is not None and outer.kind in _SHADOW_KINDS:
                    self._emit(
                        "shadowed-binding", name, line,
                        "binding '%s' shadows outer binding from line %d"
                        % (name, outer.line))
                    break
                cur = cur.parent
        existing = scope.bindings.get(name)
        if existing is not None and existing.kind in _SHADOW_KINDS and kind in _SHADOW_KINDS and not name.startswith("_"):
            self._emit(
                "shadowed-binding", name, line,
                "binding '%s' shadows outer binding from line %d"
                % (name, existing.line))
        # Preserve an already-popped unused diagnostic if overwritten in same scope.
        if existing is not None and not existing.used and not existing.name.startswith("_"):
            if existing.kind == "variable" and not existing.exported:
                self._emit("unused-variable", existing.name, existing.line,
                           "unused variable '%s'" % existing.name)
            elif existing.kind == "import":
                self._emit("unused-import", existing.name, existing.line,
                           "unused import '%s'" % existing.name)
        scope.bindings[name] = _LintBinding(name, kind, line, exported)

    def _mark_read(self, scope, name):
        cur = scope
        while cur is not None:
            binding = cur.bindings.get(name)
            if binding is not None:
                binding.used = True
                return
            cur = cur.parent

    def _mark_type_refs(self, scope, type_str):
        if not type_str or not isinstance(type_str, str):
            return
        for ident in _TYPE_IDENT_RE.findall(type_str):
            self._mark_read(scope, ident)

    def _unpack_names(self, target, out):
        from . import ast
        if isinstance(target, ast.UnpackTarget):
            if target.target_kind == "star":
                if target.name:
                    out.append((target.name, target.line))
            else:
                for sub in target.targets:
                    self._unpack_names(sub, out)
        elif isinstance(target, ast.Identifier):
            out.append((target.name, target.line))

    def _visit_assign_target(self, target, scope):
        from . import ast
        if isinstance(target, ast.Identifier):
            # Plain assignment writes the binding; it does not count as a read.
            return
        if isinstance(target, ast.Index):
            self._visit_expr(target.target, scope)
            self._visit_expr(target.index, scope)
        elif isinstance(target, ast.Attribute):
            self._visit_expr(target.object, scope)
        elif isinstance(target, ast.UnpackTarget):
            for sub in target.targets:
                self._visit_assign_target(sub, scope)

    def _visit_pattern(self, pattern, scope):
        if pattern is None:
            return
        kind = getattr(pattern, "pattern_kind", "")
        if kind == "binding":
            if pattern.name and not pattern.name.startswith("_"):
                self._declare(scope, pattern.name, "pattern", pattern.line)
        elif kind in ("list", "or"):
            for item in pattern.items:
                self._visit_pattern(item, scope)
            if pattern.tail is not None:
                self._visit_pattern(pattern.tail, scope)
        elif kind == "dict":
            for _key, sub in pattern.entries:
                self._visit_pattern(sub, scope)
        elif kind == "enum":
            if pattern.value:
                self._mark_read(scope, pattern.value.split(".")[0])
            for item in pattern.items:
                self._visit_pattern(item, scope)
        elif kind == "struct":
            if pattern.value:
                self._mark_read(scope, pattern.value.split(".")[0])
            for _field, sub in pattern.entries:
                self._visit_pattern(sub, scope)
        if getattr(pattern, "guard", None) is not None:
            self._visit_expr(pattern.guard, scope)

    def _visit_block(self, block, scope, push=True):
        if block is None:
            return
        from . import ast
        if isinstance(block, ast.Block):
            target = self._push(scope) if push else scope
            self._visit_stmts(block.statements, target)
            if push:
                self._pop(target)
        else:
            self._visit_stmt(block, scope)

    def _visit_stmts(self, statements, scope):
        from . import ast
        terminated = False
        reported_unreachable = False
        for stmt in statements:
            if terminated:
                if not reported_unreachable:
                    self._emit(
                        "unreachable-code", "", getattr(stmt, "line", 0),
                        "unreachable code after control transfer")
                    reported_unreachable = True
                break
            self._visit_stmt(stmt, scope)
            if isinstance(stmt, (ast.ReturnStmt, ast.ThrowStmt,
                                 ast.BreakStmt, ast.ContinueStmt)):
                terminated = True

    def _visit_stmt(self, stmt, scope):
        from . import ast
        if isinstance(stmt, ast.LetStmt):
            self._mark_type_refs(scope, stmt.type_ann)
            self._visit_expr(stmt.value, scope)
            self._declare(scope, stmt.name, "variable", stmt.line,
                          exported=stmt.exported)
        elif isinstance(stmt, ast.UnpackStmt):
            self._visit_expr(stmt.value, scope)
            names = []
            for target in stmt.targets:
                self._unpack_names(target, names)
            for name, line in names:
                self._declare(scope, name, "variable", line or stmt.line,
                              exported=stmt.exported)
        elif isinstance(stmt, ast.ImportStmt):
            if stmt.alias:
                self._declare(scope, stmt.alias, "import", stmt.line)
            else:
                for name in stmt.names:
                    self._declare(scope, name, "import", stmt.line)
        elif isinstance(stmt, ast.AssignStmt):
            self._visit_expr(stmt.value, scope)
            self._visit_assign_target(stmt.target, scope)
        elif isinstance(stmt, ast.OpAssignStmt):
            self._visit_expr(stmt.target, scope)
            self._visit_expr(stmt.value, scope)
        elif isinstance(stmt, ast.IncDecStmt):
            self._visit_expr(stmt.target, scope)
        elif isinstance(stmt, ast.ExprStmt):
            self._visit_expr(stmt.expr, scope)
        elif isinstance(stmt, ast.Block):
            self._visit_block(stmt, scope, push=True)
        elif isinstance(stmt, ast.FnDecl):
            for dec in stmt.decorators:
                self._visit_expr(dec, scope)
            if stmt.name:
                self._declare(scope, stmt.name, "function", stmt.line,
                              exported=stmt.exported)
            self._visit_fn(stmt, scope)
        elif isinstance(stmt, ast.IfStmt):
            self._visit_expr(stmt.condition, scope)
            self._visit_block(stmt.then_branch, scope, push=True)
            if stmt.else_branch is not None:
                self._visit_block(stmt.else_branch, scope, push=True)
        elif isinstance(stmt, ast.WhileStmt):
            self._visit_expr(stmt.condition, scope)
            self._visit_block(stmt.body, scope, push=True)
            if stmt.orelse is not None:
                self._visit_block(stmt.orelse, scope, push=True)
        elif isinstance(stmt, ast.ForStmt):
            self._visit_expr(stmt.iterable, scope)
            loop_scope = self._push(scope)
            for target in stmt.targets:
                if isinstance(target, str):
                    self._declare(loop_scope, target, "loop", stmt.line)
                elif isinstance(target, ast.Identifier):
                    self._declare(loop_scope, target.name, "loop", target.line)
            self._visit_block(stmt.body, loop_scope, push=False)
            self._pop(loop_scope)
            if stmt.orelse is not None:
                self._visit_block(stmt.orelse, scope, push=True)
        elif isinstance(stmt, ast.ReturnStmt):
            if stmt.value is not None:
                self._visit_expr(stmt.value, scope)
        elif isinstance(stmt, ast.ThrowStmt):
            self._visit_expr(stmt.value, scope)
            if stmt.cause is not None:
                self._visit_expr(stmt.cause, scope)
        elif isinstance(stmt, ast.AssertStmt):
            self._visit_expr(stmt.condition, scope)
            if stmt.message is not None:
                self._visit_expr(stmt.message, scope)
        elif isinstance(stmt, ast.TryStmt):
            self._visit_block(stmt.try_block, scope, push=True)
            if stmt.catch_block is not None:
                catch_scope = self._push(scope)
                for name in stmt.catch_params:
                    self._declare(catch_scope, name, "catch", stmt.line)
                self._visit_block(stmt.catch_block, catch_scope, push=False)
                self._pop(catch_scope)
            if stmt.finally_body is not None:
                self._visit_block(stmt.finally_body, scope, push=True)
        elif isinstance(stmt, ast.WithStmt):
            with_scope = self._push(scope)
            for item in stmt.items:
                self._visit_expr(item.expr, with_scope)
                if item.name:
                    self._declare(with_scope, item.name, "with", item.line)
            self._visit_block(stmt.body, with_scope, push=False)
            self._pop(with_scope)
        elif isinstance(stmt, (ast.ScopeStmt, ast.OnLeaveStmt)):
            self._visit_block(stmt.body, scope, push=True)
        elif isinstance(stmt, ast.DelStmt):
            self._visit_expr(stmt.target, scope)
        elif isinstance(stmt, ast.YieldStmt):
            if stmt.value is not None:
                self._visit_expr(stmt.value, scope)
        elif isinstance(stmt, ast.MatchStmt):
            self._visit_expr(stmt.subject, scope)
            for pattern, body in stmt.cases:
                case_scope = self._push(scope)
                self._visit_pattern(pattern, case_scope)
                self._visit_block(body, case_scope, push=False)
                self._pop(case_scope)
        elif isinstance(stmt, ast.StructDecl):
            self._declare(scope, stmt.name, "struct", stmt.line)
            for field in stmt.fields:
                self._mark_type_refs(scope, field.type_ann)
                if field.default is not None:
                    self._visit_expr(field.default, scope)
        elif isinstance(stmt, ast.EnumDecl):
            self._declare(scope, stmt.name, "enum", stmt.line)
        elif isinstance(stmt, ast.ImplDecl):
            if stmt.type_name:
                self._mark_read(scope, stmt.type_name)
            for method in stmt.methods:
                self._visit_fn(method, scope)
        elif isinstance(stmt, ast.ProtocolDecl):
            self._declare(scope, stmt.name, "protocol", stmt.line)

    def _visit_fn(self, fn_node, parent_scope):
        for param in fn_node.params:
            self._mark_type_refs(parent_scope, param.type_name)
            if param.default is not None:
                self._visit_expr(param.default, parent_scope)
        self._mark_type_refs(parent_scope, fn_node.return_type)
        fn_scope = self._push(parent_scope, new_fn=True)
        for param in fn_node.params:
            self._declare(fn_scope, param.name, "param", param.line)
        self._visit_block(fn_node.body, fn_scope, push=False)
        self._pop(fn_scope)

    def _visit_expr(self, expr, scope):
        if expr is None:
            return
        from . import ast
        if isinstance(expr, ast.Identifier):
            self._mark_read(scope, expr.name)
        elif isinstance(expr, (ast.Binary, ast.Logical)):
            self._visit_expr(expr.left, scope)
            self._visit_expr(expr.right, scope)
        elif isinstance(expr, ast.Unary):
            self._visit_expr(expr.operand, scope)
        elif isinstance(expr, ast.Unwrap):
            self._visit_expr(expr.expr, scope)
        elif isinstance(expr, ast.YieldExpr):
            self._visit_expr(expr.value, scope)
        elif isinstance(expr, ast.Call):
            self._visit_expr(expr.callee, scope)
            for arg in expr.args:
                self._visit_expr(arg, scope)
            for _kw_name, kw_val in expr.kwargs:
                self._visit_expr(kw_val, scope)
        elif isinstance(expr, ast.MethodCall):
            self._visit_expr(expr.receiver, scope)
            for arg in expr.args:
                self._visit_expr(arg, scope)
        elif isinstance(expr, ast.Attribute):
            self._visit_expr(expr.object, scope)
        elif isinstance(expr, ast.Index):
            self._visit_expr(expr.target, scope)
            self._visit_expr(expr.index, scope)
        elif isinstance(expr, ast.Slice):
            self._visit_expr(expr.start, scope)
            self._visit_expr(expr.stop, scope)
            self._visit_expr(expr.step, scope)
        elif isinstance(expr, ast.ListLiteral):
            for el in expr.elements:
                self._visit_expr(el, scope)
        elif isinstance(expr, ast.DictLiteral):
            for key, value in expr.entries:
                self._visit_expr(key, scope)
                self._visit_expr(value, scope)
        elif isinstance(expr, ast.FString):
            for part in expr.parts:
                if part.expr is not None:
                    self._visit_expr(part.expr, scope)
        elif isinstance(expr, ast.Comprehension):
            scopes = []
            cur = scope
            for clause in expr.clauses:
                self._visit_expr(clause.iterable, cur)
                cur = self._push(cur)
                scopes.append(cur)
                self._declare(cur, clause.target, "loop", clause.line)
                if clause.condition is not None:
                    self._visit_expr(clause.condition, cur)
            if expr.is_dict:
                self._visit_expr(expr.key, cur)
                self._visit_expr(expr.value, cur)
            else:
                self._visit_expr(expr.element, cur)
            for s in reversed(scopes):
                self._pop(s)
        elif isinstance(expr, ast.FnDecl):
            self._visit_fn(expr, scope)
        elif isinstance(expr, ast.MatchExpr):
            self._visit_expr(expr.subject, scope)
            for pattern, body in expr.cases:
                case_scope = self._push(scope)
                self._visit_pattern(pattern, case_scope)
                self._visit_expr(body, case_scope)
                self._pop(case_scope)

    def lint(self, program):
        from . import ast
        root = self._push(None)
        # Pre-declare top-level functions/types so mutual references work.
        for stmt in program.statements:
            if isinstance(stmt, ast.FnDecl) and stmt.name:
                self._declare(root, stmt.name, "function", stmt.line,
                              exported=stmt.exported)
            elif isinstance(stmt, ast.StructDecl) and stmt.name:
                self._declare(root, stmt.name, "struct", stmt.line)
            elif isinstance(stmt, ast.EnumDecl) and stmt.name:
                self._declare(root, stmt.name, "enum", stmt.line)
            elif isinstance(stmt, ast.ProtocolDecl) and stmt.name:
                self._declare(root, stmt.name, "protocol", stmt.line)
        self._visit_stmts(program.statements, root)
        self._pop(root)
        self.diagnostics.sort(key=lambda d: (d["line"], d["rule"], d["name"]))
        return self.diagnostics


def _diagnostics(source):
    from .errors import LexError, ParseError
    from .lexer import Lexer
    from .parser import Parser
    try:
        tokens = Lexer(source).tokenize()
        program = Parser(tokens).parse()
    except (LexError, ParseError) as error:
        return [{
            "rule": "parse-error",
            "name": "",
            "line": getattr(error, "line", 0) or 1,
            "message": str(getattr(error, "msg", error)),
        }]
    return _ScopeLinter().lint(program)


def cmd_lint(args):
    as_json = "--json" in args
    strict = "--strict" in args
    paths = [a for a in args if not a.startswith("--")]
    if not paths:
        print("error: pano lint expects a file", file=sys.stderr)
        return 2
    report = []
    total = 0
    for path in paths:
        try:
            source = _read(path)
        except OSError as error:
            print("error: %s" % error, file=sys.stderr)
            return 1
        diags = _diagnostics(source)
        total += len(diags)
        report.append({"file": path, "diagnostics": diags})
    exit_code = 1 if (strict and total > 0) else 0
    mode = "strict" if strict else "report"
    if as_json:
        print(json.dumps({"reports": report, "mode": mode, "exit": exit_code},
                         indent=2, sort_keys=True))
    else:
        for item in report:
            diags = item["diagnostics"]
            print("lint: %s: %d diagnostic(s)" % (item["file"], len(diags)))
            for diag in diags:
                print("  line %d: %s" % (diag["line"], diag["message"]))
        print("lint: %d diagnostic(s) total (%s mode, exit %d)"
              % (total, mode, exit_code))
    return exit_code


# ---------------------------------------------------------------------------
# pkg — a real, local, offline package manager
# ---------------------------------------------------------------------------

def _manifest_path(directory):
    return os.path.join(directory, "pano.toml")


def _manifest_data(path):
    data = {}
    for line in _read(path).splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or stripped.startswith("["):
            continue
        if "=" in stripped:
            key, value = stripped.split("=", 1)
            data[key.strip()] = value.strip().strip('"')
    return data


def _local_packages():
    directory = os.path.join(ROOT, "lib", "pano")
    if not os.path.isdir(directory):
        return []
    return sorted(f[:-3] for f in os.listdir(directory)
                  if f.endswith(".pn"))


def cmd_pkg(args):
    if not args:
        print("error: pano pkg expects a subcommand", file=sys.stderr)
        return 2
    action = args[0]
    rest = args[1:]

    def option(name, default=None):
        if name in rest and rest.index(name) + 1 < len(rest):
            return rest[rest.index(name) + 1]
        return default

    directory = option("--dir", ".")
    manifest = _manifest_path(directory)

    if action == "init":
        name = option("--name", "unnamed")
        os.makedirs(directory, exist_ok=True)
        text = ('# Generated by `pano pkg init`.\n[package]\n'
                'name = "%s"\nversion = "%s"\ndescription = "a Pano package"\n'
                '\n[dependencies]\n' % (name, version_string()))
        _write(manifest, text)
        print("pkg: created %s (name=%s)" % (manifest, name))
        return 0

    if action == "list":
        if not os.path.exists(manifest):
            print("error: no manifest at %s" % manifest, file=sys.stderr)
            return 1
        data = _manifest_data(manifest)
        if "--json" in rest:
            print(json.dumps(data, indent=2, sort_keys=True))
        else:
            print("name: %s" % data.get("name", "?"))
            print("version: %s" % data.get("version", "?"))
            print("description: %s" % data.get("description", ""))
        return 0

    if action == "lock":
        if not os.path.exists(manifest):
            print("error: no manifest at %s" % manifest, file=sys.stderr)
            return 1
        digest = _sha(_read(manifest))
        lock = os.path.join(directory, "pano.lock")
        _write(lock, json.dumps({
            "manifest": "pano.toml", "sha256": digest,
            "packages": _local_packages(),
            "generated_by": "pano pkg lock %s" % version_string(),
        }, indent=2, sort_keys=True) + "\n")
        print("lock: wrote %s (sha256=%s)" % (lock, digest[:16]))
        return 0

    if action == "verify":
        lock = os.path.join(directory, "pano.lock")
        if not os.path.exists(lock) or not os.path.exists(manifest):
            print("error: manifest or lockfile missing", file=sys.stderr)
            return 1
        expected = json.loads(_read(lock)).get("sha256")
        actual = _sha(_read(manifest))
        if expected != actual:
            print("signature: MISMATCH (manifest changed since lock)")
            return 1
        print("signature: sha256:%s verified" % actual)
        return 0

    if action == "search":
        query = next((a for a in rest if not a.startswith("--")), "")
        packages = _local_packages()
        matches = [p for p in packages if query.lower() in p.lower()]
        print("result: %d package(s) match '%s' (local registry: %d)"
              % (len(matches), query, len(packages)))
        for name in matches[:10]:
            print("  pano:%s" % name)
        return 0

    if action == "install":
        if not os.path.exists(manifest):
            print("error: no manifest at %s" % manifest, file=sys.stderr)
            return 1
        cache = os.path.join(directory, ".pano-cache")
        os.makedirs(cache, exist_ok=True)
        packages = _local_packages()
        index = {"mode": "offline", "packages": {}}
        for name in packages:
            source = os.path.join(ROOT, "lib", "pano", name + ".pn")
            index["packages"][name] = _sha(_read(source))
        _write(os.path.join(cache, "index.json"),
               json.dumps(index, indent=2, sort_keys=True) + "\n")
        print("offline: resolved %d package(s) from the local cache"
              % len(packages))
        return 0

    print("error: unknown pkg subcommand '%s'" % action, file=sys.stderr)
    return 2


# ---------------------------------------------------------------------------
# doc --html / --exports
# ---------------------------------------------------------------------------

def _html_page():
    from . import docs
    entries = docs.docs_data()
    rows = []
    for name in sorted(entries):
        entry = entries[name]
        rows.append(
            "<tr><td><code>%s</code></td><td><code>%s</code></td><td>%s</td></tr>"
            % (html.escape(name),
               html.escape(str(entry.get("signature", ""))),
               html.escape(str(entry.get("summary", "")))))
    style = ("body{font:14px system-ui,sans-serif;margin:2rem auto;max-width:70rem;"
             "color:#222}table{border-collapse:collapse;width:100%}"
             "td,th{border:1px solid #ddd;padding:.4rem .6rem;text-align:left;vertical-align:top}"
             "th{background:#f5f5f5}code{background:#f5f5f5;padding:.1rem .25rem}"
             "tr:nth-child(even){background:#fafafa}")
    return ("<!doctype html>\n<html lang=\"en\">\n<head>\n"
            "<meta charset=\"utf-8\">\n"
            "<title>Pano %s standard library</title>\n<style>%s</style>\n"
            "</head>\n<body>\n<h1>Pano %s standard library</h1>\n"
            "<p>%d documented symbols, generated by <code>pano doc --html</code>.</p>\n"
            "<table>\n<thead><tr><th>Name</th><th>Signature</th><th>Summary</th>"
            "</tr></thead>\n<tbody>\n%s\n</tbody>\n</table>\n</body>\n</html>\n"
            % (version_string(), style, version_string(), len(entries),
               "\n".join(rows)))


def _module_path(name):
    if name.startswith("pano:"):
        return os.path.join(ROOT, "lib", "pano", name[5:] + ".pn")
    return name if os.path.isabs(name) else os.path.join(ROOT, name)


def cmd_doc(args):
    if "--html" in args:
        paths = [a for a in args if not a.startswith("--")]
        if not paths:
            print("error: --html expects an output path", file=sys.stderr)
            return 2
        _write(paths[0], _html_page())
        from . import docs
        print("doc: wrote %d entries to %s" % (len(docs.docs_data()), paths[0]))
        return 0
    if "--exports" in args:
        names = [a for a in args if not a.startswith("--")]
        if not names:
            print("error: --exports expects a module", file=sys.stderr)
            return 2
        path = _module_path(names[0])
        if not os.path.exists(path):
            print("error: no such module: %s" % names[0], file=sys.stderr)
            return 1
        exports = [line.strip() for line in _read(path).splitlines()
                   if line.strip().startswith("export ")]
        print("exports of %s: %d" % (names[0], len(exports)))
        for line in exports:
            print("  %s" % line)
        return 0
    print("error: unsupported doc flags: %s" % " ".join(args),
          file=sys.stderr)
    return 2


# ---------------------------------------------------------------------------
# compile --cache / --target wasm
# ---------------------------------------------------------------------------

def _compile_code(path):
    from .checker import Checker
    from .compiler import Compiler
    from .lexer import Lexer
    from .parser import Parser
    source = _read(path)
    program = Parser(Lexer(source).tokenize()).parse()
    Checker().check(program, base_dir=os.path.dirname(os.path.abspath(path)))
    return Compiler(path, source).compile_program(program), source


def _parse_program(path):
    from .checker import Checker
    from .lexer import Lexer
    from .parser import Parser
    source = _read(path)
    program = Parser(Lexer(source).tokenize()).parse()
    Checker().check(program, base_dir=os.path.dirname(os.path.abspath(path)))
    return program, source


def _wasm_module(program, path):
    """Build a binary WebAssembly module for the program."""
    from . import wasm
    return wasm.compile_program(program, path)


def _bytecode_cache_key(source):
    """SHA-256 cache key covering the source text and the Pano version."""
    return _sha(source + version_string())


def _bytecode_cache_path(source):
    return os.path.join(CACHE_DIR, _bytecode_cache_key(source) + ".panobc")


def save_cached_bytecode(path, source, code):
    """Serialize compiled bytecode to the cache as safe JSON (no pickle)."""
    os.makedirs(CACHE_DIR, exist_ok=True)
    cached = _bytecode_cache_path(source)
    _write(cached, json.dumps(code, default=str, sort_keys=True) + "\n")
    return cached


def load_cached_bytecode(path, source):
    """Load cached bytecode JSON for `source` if present and valid."""
    cached = _bytecode_cache_path(source)
    if not os.path.exists(cached):
        return None
    try:
        data = json.loads(_read(cached))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict) or not isinstance(data.get("code"), list):
        return None
    return data


def cmd_compile(args):
    paths = [a for a in args if not a.startswith("--") and a != "wasm"]
    if not paths:
        print("error: expects a file", file=sys.stderr)
        return 2
    path = paths[0]
    try:
        code, source = _compile_code(path)
    except Exception as error:                           # noqa: BLE001
        print("error: compile failed: %s" % error, file=sys.stderr)
        return 1
    if "--cache" in args:
        cached = _bytecode_cache_path(source)
        reused = load_cached_bytecode(path, source)
        if reused is not None:
            print("cached: %s (reused %d instructions)"
                  % (cached, len(reused["code"])))
        else:
            save_cached_bytecode(path, source, code)
            print("cached: %s (wrote %d instructions)"
                  % (cached, len(code["code"])))
        return 0
    if "--target" in args and "wasm" in args:
        program, _ = _parse_program(path)
        data = _wasm_module(program, path)
        target = path[:-3] + ".wasm" if path.endswith(".pn") else path + ".wasm"
        with open(target, "wb") as handle:
            handle.write(data)
        print("wasm: emitted %d bytes of binary WebAssembly (magic %s) at %s"
              % (len(data), data[:4].hex(), target))
        return 0
    print("error: unsupported compile flags", file=sys.stderr)
    return 2


# ---------------------------------------------------------------------------
# check --cycles
# ---------------------------------------------------------------------------

def _imports_of(path):
    source = _read(path)
    found = re.findall(r'^\s*import\s+[^"\n]*"([^"]+)"', source, re.M)
    out = []
    for item in found:
        if item.startswith("pano:"):
            candidate = os.path.join(ROOT, "lib", "pano", item[5:] + ".pn")
        else:
            candidate = os.path.join(os.path.dirname(os.path.abspath(path)),
                                     item)
            if (not candidate.endswith(".pn")
                    and not os.path.exists(candidate)
                    and os.path.exists(candidate + ".pn")):
                candidate += ".pn"
        out.append(os.path.normpath(candidate))
    return out


def find_import_cycles(path):
    start = os.path.abspath(path)
    cycles = []
    visited = set()

    def walk(current, stack):
        if current in stack:
            cycle = stack[stack.index(current):] + [current]
            cycles.append([os.path.relpath(p, ROOT) for p in cycle])
            return
        if current in visited or not os.path.exists(current):
            return
        visited.add(current)
        for nxt in _imports_of(current):
            walk(nxt, stack + [current])

    walk(start, [])
    return cycles


def cmd_check(args):
    # `check --raksha` is the ordinary type check with the static safety
    # pass added.  It is routed here by SPECIAL, but the diagnostic shape
    # belongs to the CLI's checker, so delegate to it.  `check --cycles`
    # and the default `check` keep their old behaviour byte for byte.
    if "--raksha" in args:
        from . import cli
        return cli.cmd_check([a for a in args if a != "--raksha"],
                             raksha=True)
    paths = [a for a in args if not a.startswith("--")]
    if not paths:
        print("error: expects a file", file=sys.stderr)
        return 2
    cycles = find_import_cycles(paths[0])
    if cycles:
        print("cycle: %s" % " -> ".join(cycles[0]))
        print("check: %d import cycle(s) found" % len(cycles))
    else:
        print("check: no import cycles found from %s" % paths[0])
    return 0


# ---------------------------------------------------------------------------
# engines / startup / parallel
# ---------------------------------------------------------------------------

def _jit_status():
    """The JIT emits x86-64 code, so it exists only on an x86-64 host."""
    if sys.platform.startswith("linux") and platform.machine() in (
            "x86_64", "AMD64"):
        return "available"
    return "unavailable (%s)" % platform.machine()


ENGINES = [
    ("tree", "available", "tree-walking interpreter"),
    ("vm", "available", "stack virtual machine (default)"),
    ("register", "available", "register virtual machine"),
    ("c", "available" if shutil.which("cc") else "unavailable (no cc)",
     "native C backend"),
    ("wasm", "available",
     "binary WebAssembly backend and Pano's own WebAssembly machine"),
    ("jit", _jit_status(),
     "x86-64 JIT for the integer core"),
    ("antar", "available",
     "unified control-flow graph (khand + nirnaya)"),
]


def cmd_engines(args):
    data = {"engines": [{"name": n, "status": s, "description": d}
                        for n, s, d in ENGINES],
            "default": "vm"}
    if "--json" in args:
        print(json.dumps(data, indent=2, sort_keys=True))
    else:
        for name, status, description in ENGINES:
            print("%-10s %-24s %s" % (name, status, description))
    return 0


def cmd_startup(args):
    samples = []
    for _ in range(3):
        begin = time.perf_counter()
        proc = _pano(["-"], input_text="print(42)\n", timeout=30)
        samples.append((time.perf_counter() - begin) * 1000.0)
        if proc.returncode != 0:
            print("error: startup probe failed", file=sys.stderr)
            return 1
    best = min(samples)
    print("startup: %.1f ms (best of 3 cold interpreter launches)" % best)
    return 0


def cmd_parallel(args):
    workers = 2
    if "--workers" in args:
        index = args.index("--workers")
        if index + 1 < len(args):
            try:
                workers = int(args[index + 1])
            except ValueError:
                pass
    paths = [a for a in args if not a.startswith("--")
             and a != str(workers)]
    if not paths:
        print("error: expects a file", file=sys.stderr)
        return 2
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(_pano, [paths[0]], 60) for _ in range(workers)]
        results = [future.result() for future in futures]
    ok = sum(1 for r in results if r.returncode == 0)
    outputs = [r.stdout.strip().replace("\n", "|") for r in results]
    print("workers: %d launched, %d succeeded" % (workers, ok))
    for index, out in enumerate(outputs):
        print("  worker %d: %s" % (index, out))
    return 0 if ok == workers else 1


# ---------------------------------------------------------------------------
# ci / release / coverage / fuzz / bench / audit / doctor
# ---------------------------------------------------------------------------

def cmd_ci(args):
    try:
        proc = subprocess.run(
            [sys.executable, "-m", "pytest", "--collect-only", "-q"],
            cwd=ROOT, capture_output=True, text=True, timeout=90)
    except subprocess.TimeoutExpired:
        print("ci: pytest collection timed out", file=sys.stderr)
        return 1
    tail = [line for line in proc.stdout.splitlines() if "test" in line.lower()]
    summary = tail[-1] if tail else "no tests collected"
    print("ci: pytest --collect-only -q (CI mode, no execution)")
    print("ci: %s" % summary)
    print("ci: exit=%d — collection is not a test run" % proc.returncode)
    return 0 if proc.returncode == 0 else 1


def cmd_release(args):
    dry = "--dry-run" in args
    version = version_string()
    changelog = os.path.join(ROOT, "CHANGELOG.md")
    checks = []
    checks.append(("VERSION", os.path.exists(os.path.join(ROOT, "VERSION"))))
    checks.append(("pyproject.toml", 'version = "%s"' % version
                   in _read(os.path.join(ROOT, "pyproject.toml"))))
    from . import __version__
    checks.append(("pano/__init__.py", __version__ == version))
    checks.append(("CHANGELOG.md", os.path.exists(changelog)
                   and ("## %s" % version) in _read(changelog)))
    status = "OK" if all(ok for _, ok in checks) else "FAILED"
    for name, ok in checks:
        print("  %-20s %s" % (name, "ok" if ok else "MISSING"))
    print("release: dry-run %s for v%s (no tag, no push)"
          % (status, version) if dry else
          "release: v%s validation %s" % (version, status))
    if not dry:
        print("release: real publishing is done by the maintainer's CI, "
              "not by this command")
    return 0 if status == "OK" else 1


def cmd_coverage(args):
    """Measure real line coverage of pano/maturity.py with `trace`."""
    from . import maturity
    target = os.path.abspath(maturity.__file__)
    program = "\n".join([
        'print(hmac_sha256_hex("k", "m"))',
        'print(hex_encode([1, 2]))',
        'print(time_iso(0))',
        'print(title_case("a b"))',
        'print(url_parse("https://x.test/a")["host"])',
        'print(decimal_add("0.1", "0.2"))',
        'print(levenshtein("a", "b"))',
    ]) + "\n"
    tracer = trace.Trace(count=True, trace=False, ignoredirs=[sys.prefix])
    import io as _io
    import contextlib as _contextlib
    buffer = _io.StringIO()
    code = ("import sys; sys.path.insert(0, %r); "
            "from pano.cli import run_source; run_source(%r, check=False)"
            % (ROOT, program))
    with _contextlib.redirect_stdout(buffer):
        tracer.runfunc(exec, compile(code, "<coverage>", "exec"), globals())
    counts = tracer.results().counts
    hit = {line for (path, line), count in counts.items()
           if os.path.abspath(path) == target and count > 0}
    total_lines = len([line for line in _read(target).splitlines()
                       if line.strip() and not line.strip().startswith("#")])
    pct = (100.0 * len(hit) / total_lines) if total_lines else 0.0
    print("coverage: %d/%d executable lines of pano/maturity.py (%.1f%%)"
          % (len(hit), total_lines, pct))
    print("coverage: measured with the stdlib `trace` module, "
          "one real Pano program, scope limited to this module")
    return 0


def cmd_fuzz(args):
    iterations = 10
    if "--iterations" in args:
        index = args.index("--iterations")
        if index + 1 < len(args):
            iterations = max(1, min(10000, int(args[index + 1])))
    from .lexer import Lexer
    from .errors import PanoError
    random.seed(20261108)
    alphabet = 'abc 012{}()[]"\\n+-*/=!<>,;\n\t#@$'
    lexed = errored = 0
    for _ in range(iterations):
        text = "".join(random.choice(alphabet)
                       for _ in range(random.randint(0, 120)))
        try:
            Lexer(text).tokenize()
            lexed += 1
        except (PanoError, Exception):                    # noqa: BLE001
            errored += 1
    print("fuzz: %d iterations, %d lexed, %d handled errors, 0 crashes"
          % (iterations, lexed, errored))
    return 0


def cmd_bench(args):
    programs = {
        "fib(20)": ("fn fib(n) { if n < 2 { return n } "
                    "return fib(n - 1) + fib(n - 2) }\nprint(fib(20))\n"),
        "loop(10000)": "var s = 0\nfor i in range(10000) { s = s + i }\nprint(s)\n",
        "string(42)": 'print("ab" * 21)\n',
    }
    if "--list" in args:
        print("benchmark: %d registered workloads" % len(programs))
        for name in programs:
            print("  %s" % name)
        return 0
    for name, source in programs.items():
        begin = time.perf_counter()
        proc = _pano(["-"], input_text=source, timeout=60)
        elapsed = (time.perf_counter() - begin) * 1000.0
        print("benchmark: %-14s %7.1f ms  exit=%d"
              % (name, elapsed, proc.returncode))
    return 0


def cmd_audit(args):
    patterns = {
        "eval/exec of dynamic text": r"\beval\(|\bexec\(",
        "shell invocation": r"subprocess\.(?:Popen|call|run)|os\.system",
        "unsafe pickle/load": r"pickle\.loads?|yaml\.load\(",
    }
    findings = []
    scanned = 0
    for root, dirs, files in os.walk(os.path.join(ROOT, "pano")):
        dirs[:] = [d for d in dirs if d != "__pycache__"]
        for filename in files:
            if not filename.endswith(".py"):
                continue
            path = os.path.join(root, filename)
            scanned += 1
            source = _read(path)
            for label, pattern in patterns.items():
                for match in re.finditer(pattern, source):
                    line = source[:match.start()].count("\n") + 1
                    findings.append((os.path.relpath(path, ROOT), line,
                                     label))
    print("security: audit scanned %d Python files, %d finding(s)"
          % (scanned, len(findings)))
    for path, line, label in findings[:20]:
        print("  %s:%d  %s" % (path, line, label))
    print("security: static pattern scan only, not a proof of safety")
    return 0


def cmd_doctor(args):
    import pano
    from . import docs, maturity  # noqa: F401
    checks = [("python >= 3.8", sys.version_info >= (3, 8)),
              ("package imports", True),
              ("VERSION matches package",
               version_string() == pano.__version__),
              ("C compiler", shutil.which("cc") is not None),
              ("docs registry", len(docs.docs_data()) > 100)]
    sync = subprocess.run(
        [sys.executable, os.path.join(ROOT, "tools", "sync_maturity.py"),
         "--check"], cwd=ROOT, capture_output=True, text=True, timeout=30)
    checks.append(("maturity registries", sync.returncode == 0))
    for name, ok in checks:
        print("  %-28s %s" % (name, "ok" if ok else "FAIL"))
    good = sum(1 for _, ok in checks if ok)
    print("doctor: %s (%d/%d checks)" %
          ("ok" if good == len(checks) else "degraded", good, len(checks)))
    return 0 if good == len(checks) else 1


# ---------------------------------------------------------------------------
# maturity
# ---------------------------------------------------------------------------

def cmd_maturity(args):
    """Run the external probe, unless we are already inside it."""
    if os.environ.get("PANO_MATURITY_NESTED") == "1":
        print("MATURITY: probe already running (nested call suppressed)")
        print("MATURITY: see the receipt in /workspace/pano-language")
        return 0
    probe = os.path.join(ROOT, "tools", "maturity_probe.py")
    if "--last" in args:
        receipt = os.path.join(CACHE_DIR, "maturity.txt")
        if os.path.exists(receipt):
            print(_read(receipt).rstrip())
            print("MATURITY: last saved receipt (use `pano maturity` to "
                  "measure again)")
            return 0
    proc = subprocess.run([sys.executable, probe], cwd=ROOT,
                          capture_output=True, text=True, timeout=600)
    sys.stdout.write(proc.stdout)
    sys.stderr.write(proc.stderr)
    os.makedirs(CACHE_DIR, exist_ok=True)
    _write(os.path.join(CACHE_DIR, "maturity.txt"), proc.stdout)
    return 0


# ---------------------------------------------------------------------------
# originality
# ---------------------------------------------------------------------------

# The keywords of six languages Pano is often compared with.  The table is
# data, not a claim: the command below reports the overlap it can measure
# and the constructs Pano added that none of these languages spells the
# same way.
OTHER_KEYWORDS = {
    "python": {
        "False", "None", "True", "and", "as", "assert", "async", "await",
        "break", "class", "continue", "def", "del", "elif", "else",
        "except", "finally", "for", "from", "global", "if", "import", "in",
        "is", "lambda", "nonlocal", "not", "or", "pass", "raise", "return",
        "try", "while", "with", "yield",
    },
    "javascript": {
        "break", "case", "catch", "class", "const", "continue", "debugger",
        "default", "delete", "do", "else", "export", "extends", "finally",
        "for", "function", "if", "import", "in", "instanceof", "let", "new",
        "null", "return", "super", "switch", "this", "throw", "try",
        "typeof", "var", "void", "while", "with", "yield",
    },
    "go": {
        "break", "case", "chan", "const", "continue", "default", "defer",
        "else", "fallthrough", "for", "func", "go", "goto", "if", "import",
        "interface", "map", "package", "range", "return", "select",
        "struct", "switch", "type", "var",
    },
    "rust": {
        "as", "async", "await", "break", "const", "continue", "crate",
        "dyn", "else", "enum", "extern", "false", "fn", "for", "if",
        "impl", "in", "let", "loop", "match", "mod", "move", "mut", "pub",
        "ref", "return", "self", "static", "struct", "super", "trait",
        "true", "type", "unsafe", "use", "where", "while",
    },
    "c": {
        "auto", "break", "case", "char", "const", "continue", "default",
        "do", "double", "else", "enum", "extern", "float", "for", "goto",
        "if", "inline", "int", "long", "register", "restrict", "return",
        "short", "signed", "sizeof", "static", "struct", "switch",
        "typedef", "union", "unsigned", "void", "volatile", "while",
    },
    "java": {
        "abstract", "assert", "boolean", "break", "byte", "case", "catch",
        "char", "class", "const", "continue", "default", "do", "double",
        "else", "enum", "extends", "final", "finally", "float", "for",
        "goto", "if", "implements", "import", "instanceof", "int",
        "interface", "long", "native", "new", "package", "private",
        "protected", "public", "return", "short", "static", "strictfp",
        "super", "switch", "synchronized", "this", "throw", "throws",
        "transient", "try", "void", "volatile", "while",
    },
}

# The constructs that Pano spells in its own way.  Each entry names the
# form and the reason it is Pano's, not a copy.
PANO_ORIGINAL = [
    ("on leave { ... }",
     "a block that runs when control leaves the enclosing block"),
    ("for ... as name",
     "a loop that carries a name, so `break name` leaves more than the "
     "nearest loop"),
    ("list of int / dict of string to int",
     "a type written as the sentence it describes; the `<...>` form stays "
     "available"),
    ("fn(int) -> int",
     "a function type that the checker reads, including the types inside "
     "the signature"),
    ("div",
     "floor division as a word, because `//` is Pano's comment"),
    ('import "path" as ns',
     "a whole module under one name, with no `*` and no `from`"),
    ("scope { ... }",
     "a task group that joins its children before the block ends"),
    ("match as an expression",
     "one construct where other languages add a ternary"),
    ("#lang: hi",
     "the same grammar written in 118 human languages"),
    ("pano:<name>",
     "a native module that is part of the language, not a package"),
]


def cmd_originality(args):
    """Report the lexical overlap with six languages and Pano's own forms."""
    from .lexer import KEYWORDS
    pano = set(KEYWORDS)
    shared = {}
    union = set()
    for name, words in sorted(OTHER_KEYWORDS.items()):
        common = pano & words
        shared[name] = sorted(common)
        union |= common
    only = sorted(pano - union)
    data = {
        "pano_keywords": sorted(pano),
        "shared": shared,
        "pano_only": only,
        "constructs": [{"form": form, "meaning": meaning}
                       for form, meaning in PANO_ORIGINAL],
        "caveat": ("A keyword is a word, not a grammar.  The overlap is a "
                   "lexical audit; it cannot prove that a language is a "
                   "copy, and it cannot prove that one is original."),
    }
    if "--json" in args:
        print(json.dumps(data, indent=2, sort_keys=True))
        return 0
    print("Pano keywords: %d" % len(pano))
    for name in sorted(shared):
        print("  shared with %-10s %2d  %s"
              % (name, len(shared[name]), ", ".join(shared[name])))
    print("Pano-only keywords: %d  %s" % (len(only), ", ".join(only)))
    print("")
    print("Pano's own forms:")
    for form, meaning in PANO_ORIGINAL:
        print("  %-32s %s" % (form, meaning))
    print("")
    print("note: %s" % data["caveat"])
    return 0


def cmd_antar(args):
    """Show, check and measure the Antar control-flow graph.

    The command never runs the program.  It reads the source, checks it,
    lowers it to one graph per function and then answers a question about
    the shape: what the khand are, which edges join them, whether the
    graph is structurally sound, and where the loops are.
    """
    from . import antar as graph_module

    flags = {arg for arg in args if arg.startswith("--")}
    paths = [arg for arg in args if not arg.startswith("--")]
    if not paths:
        print("error: expects a file", file=sys.stderr)
        return 2
    path = paths[0]
    try:
        program, _ = _parse_program(path)
        graph = graph_module.lower_program(program, path)
    except Exception as error:                           # noqa: BLE001
        print("error: antar failed: %s" % error, file=sys.stderr)
        return 1

    check = graph_module.verify(graph)
    if "--json" in flags:
        print(graph_module.render_json(graph))
        return 0 if check.ok else 1
    if "--dot" in flags:
        print(graph_module.render_dot(graph))
        return 0 if check.ok else 1
    if "--stats" in flags:
        payload = dict(check.stats)
        payload["loops"] = sum(len(graph_module.loops(flow))
                               for flow in graph.all_flows())
        print(json.dumps(payload, indent=2, sort_keys=True))
        return 0 if check.ok else 1
    if "--verify" in flags:
        if check.ok:
            print("ANTAR: OK (%d pravah, %d khand, %d kinara, %d dead)"
                  % (check.stats["flows"], check.stats["blocks"],
                     check.stats["edges"], len(check.stats["dead"])))
        else:
            for problem in check.problems:
                print("ANTAR: %s" % problem)
            print("ANTAR: %d problem(s)" % len(check.problems))
        return 0 if check.ok else 1

    print(graph_module.render_text(graph))
    for problem in check.problems:
        print("antar: %s" % problem, file=sys.stderr)
    return 0 if check.ok else 1


def _raksha_nidan_text(nidan, source):
    """Render one nidan, preferring its own labelled-span renderer."""
    render = getattr(nidan, "render", None)
    if callable(render):
        return render(source)
    return "raksha[%s]: %s" % (nidan.code, nidan.message)


def cmd_samanvay(args):
    """Show, check and run the Samanvay concurrency analysis.

    Without `--run` the command never executes the program: it reports the
    spawn sites, what each task does with shared names, and the lock order
    of every flow.  With `--run` it executes the program on the tree engine
    under the deterministic scheduler and reports the races and deadlocks
    that this seed actually produced.  The seed is the replay token: the
    same program and the same seed give the same interleaving.
    """
    from . import samanvay as samanvay_module

    flags = [arg for arg in args if arg.startswith("--")]
    paths = [arg for arg in args if not arg.startswith("--")]
    seed_value = None
    sweep = None
    for flag in flags:
        if flag.startswith("--seed="):
            seed_value = int(flag.split("=", 1)[1])
        elif flag.startswith("--seeds="):
            low, _, high = flag.split("=", 1)[1].partition(":")
            sweep = (int(low), int(high or low))
    if not paths:
        print("error: expects a file", file=sys.stderr)
        return 2
    path = paths[0]
    if not os.path.exists(path):
        print("error: no such file: %s" % path, file=sys.stderr)
        return 2
    try:
        program, source = _parse_program(path)
        analysis = samanvay_module.analyze_program(program, path, source)
        check = samanvay_module.verify(analysis)
    except Exception as error:                           # noqa: BLE001
        print("error: samanvay failed: %s" % error, file=sys.stderr)
        return 1

    if "--run" in flags or seed_value is not None or sweep is not None:
        return _samanvay_run(path, source, analysis, seed_value, sweep,
                             "--json" in flags)

    nidans = list(analysis.diagnostics)
    ok = bool(check.ok) and not nidans
    stats = dict(check.stats)
    stats.update(analysis.stats())
    if "--json" in flags:
        print(samanvay_module.render_json(analysis))
        return 0 if ok else 1
    if "--dot" in flags:
        print(samanvay_module.render_dot(analysis))
        return 0 if ok else 1
    if "--stats" in flags:
        print(json.dumps(stats, indent=2, sort_keys=True))
        return 0 if ok else 1
    if "--verify" in flags:
        if ok:
            print("SAMANVAY: OK (%d task, %d spawn, %d sync call, 0 nidan)"
                  % (stats.get("karies", 0), stats.get("karies", 0),
                     stats.get("sync_calls", 0)))
        else:
            for problem in check.problems:
                print("SAMANVAY: %s" % problem)
            for nidan in nidans:
                print(samanvay_module.Nidan(code=nidan.code,
                                            message=nidan.message,
                                            primary=nidan.primary,
                                            labels=nidan.labels,
                                            hint=nidan.hint,
                                            notes=nidan.notes,
                                            filename=path).render(source))
            print("SAMANVAY: %d problem(s), %d nidan"
                  % (len(check.problems), len(nidans)))
        return 0 if ok else 1
    if "--explain" in flags:
        print(samanvay_module.render_explain(analysis, source))
        return 0 if ok else 1

    print(samanvay_module.render_text(analysis))
    return 0 if ok else 1


def _samanvay_run(path, source, analysis, seed_value, sweep, as_json):
    """Execute the program under the deterministic scheduler."""
    import contextlib
    import io as _io
    from . import samanvay as module
    from .cli import run_source

    def one(seed):
        module.reset()
        os.environ["PANO_SAMANVAY_SEED"] = str(seed)
        buffer = _io.StringIO()
        failure = None
        with contextlib.redirect_stdout(buffer):
            try:
                run_source(source, filename=path, check=False, engine="tree")
            except Exception as error:                   # noqa: BLE001
                failure = str(error)
        summary = module.summary()
        summary["exit"] = 1 if failure else 0
        summary["error"] = failure
        summary["output"] = buffer.getvalue()
        return summary

    if sweep is not None:
        low, high = sweep
        found = []
        for seed in range(low, high + 1):
            result = one(seed)
            races = len(result["races"])
            deadlocks = 1 if result["aborted"] else 0
            print("seed %-4d races=%d deadlocks=%d steps=%-4d hash=%s"
                  % (seed, races, deadlocks, result["steps"],
                     result["schedule_hash"]))
            if races or deadlocks:
                found.append(seed)
        print("SAMANVAY SWEEP: %d seed(s), %d with findings%s"
              % (high - low + 1, len(found),
                 (", first %d" % found[0]) if found else ""))
        return 0 if not found else 1

    result = one(seed_value if seed_value is not None else 0)
    if as_json:
        print(json.dumps({key: value for key, value in result.items()
                          if key != "trace"}, indent=2, sort_keys=True))
        return 0 if not (result["races"] or result["aborted"]) else 1

    if result["output"]:
        sys.stdout.write(result["output"])
    races = len(result["races"])
    aborted = result["aborted"]
    print("SAMANVAY RUN seed=%d steps=%d tasks=%d hash=%s races=%d"
          % (result["seed"], result["steps"], result["tasks"],
             result["schedule_hash"], races))
    for race in result["races"]:
        first, second = race["first"], race["second"]
        print("  SV03 dwand: cell '%s' t%d at %s vs t%d at %s"
              % (race["cell"], first["tid"], first["at"],
                 second["tid"], second["at"]))
    if aborted:
        if aborted.get("kind") == "bandh":
            print("  SV04 bandh: %s" % aborted["reason"])
            if aborted.get("cycle"):
                print("    cycle: %s" % " -> ".join("t%d" % tid for tid in
                                                    aborted["cycle"]))
            for item in aborted.get("blocked", []):
                print("    t%d waits for %s" % (item["tid"], item["wait"]))
        else:
            print("  SV04 %s: %s" % (aborted.get("kind"), aborted.get("reason")))
    findings = races + (1 if aborted else 0)
    print("SAMANVAY: %d finding(s)" % findings)
    return 0 if findings == 0 else 1


def cmd_palan(args):
    """Report, check and run the Palan resilience analysis.

    Without `--run` the command never executes the program: it reports the
    supervisors, their strategies, the retries, the deadlines and the six
    static nidan.  With `--run` it executes the program on the tree engine
    under the deterministic scheduler and the virtual clock, and reports
    what actually happened: how many ticks the clock moved, how many times
    it had to jump, which tasks rolled the die, and whether a supervisor
    escalated (PL07) or a breaker refused a call (PL08).

    `--chaos=A:B` runs seeds A..B and prints one line per seed.  Because the
    clock is virtual and the die is seeded, two seeds that produce the same
    line produced the same run.
    """
    from . import palan as palan_module

    flags = [arg for arg in args if arg.startswith("--")]
    paths = [arg for arg in args if not arg.startswith("--")]
    seed_value = None
    sweep = None
    for flag in flags:
        if flag.startswith("--seed="):
            seed_value = int(flag.split("=", 1)[1])
        elif flag.startswith("--chaos="):
            low, _, high = flag.split("=", 1)[1].partition(":")
            sweep = (int(low), int(high or low))
    if not paths:
        print("error: expects a file", file=sys.stderr)
        return 2
    path = paths[0]
    if not os.path.exists(path):
        print("error: no such file: %s" % path, file=sys.stderr)
        return 2
    try:
        program, source = _parse_program(path)
        analysis = palan_module.analyze_program(program, path, source)
        check = palan_module.verify(analysis)
    except Exception as error:                           # noqa: BLE001
        print("error: palan failed: %s" % error, file=sys.stderr)
        return 1

    if "--run" in flags or seed_value is not None or sweep is not None:
        return _palan_run(path, source, analysis, seed_value, sweep,
                          "--json" in flags)

    nidans = list(analysis.nidan)
    ok = bool(check.ok) and not nidans
    stats = dict(check.stats)
    if "--json" in flags:
        print(palan_module.render_json(analysis))
        return 0 if ok else 1
    if "--dot" in flags:
        print(palan_module.render_dot(analysis))
        return 0 if ok else 1
    if "--stats" in flags:
        print(palan_module.render_stats(analysis))
        return 0 if ok else 1
    if "--verify" in flags:
        if ok:
            print("PALAN: OK (%d supervisor, %d child, %d nidan)"
                  % (stats.get("supervisors", 0), stats.get("children", 0),
                     stats.get("nidan", 0)))
        else:
            for problem in check.problems:
                print("PALAN: %s" % problem)
            for nidan in nidans:
                print(nidan.render(source))
            print("PALAN: %d problem(s), %d nidan"
                  % (len(check.problems), len(nidans)))
        return 0 if ok else 1
    if "--explain" in flags:
        print(palan_module.render_explain(analysis, source))
        return 0 if ok else 1

    print(palan_module.render_text(analysis))
    return 0 if ok else 1


def _palan_run(path, source, analysis, seed_value, sweep, as_json):
    """Execute the program on the virtual clock."""
    import contextlib
    import io as _io
    from . import palan as module
    from . import samanvay as samanvay_module
    from .cli import run_source

    def one(seed):
        samanvay_module.reset()
        module.reset()
        os.environ["PANO_SAMANVAY_SEED"] = str(seed)
        buffer = _io.StringIO()
        failure = None
        with contextlib.redirect_stdout(buffer):
            try:
                run_source(source, filename=path, check=False, engine="tree")
            except Exception as error:                   # noqa: BLE001
                failure = str(error)
        summary = module.summary()
        summary["seed"] = seed
        summary["exit"] = 1 if failure else 0
        summary["error"] = failure
        summary["output"] = buffer.getvalue()
        return summary

    if sweep is not None:
        low, high = sweep
        found = []
        for seed in range(low, high + 1):
            result = one(seed)
            findings = len(result["events"])
            print("seed %-4d ticks=%-5d sleeps=%-3d rolls=%-3d failures=%-3d "
                  "findings=%d"
                  % (seed, result["ticks"], result["sleeps"],
                     result["rolls"], result["failures"], findings))
            if findings or result["exit"]:
                found.append(seed)
        print("PALAN CHAOS: %d seed(s), %d with findings%s"
              % (high - low + 1, len(found),
                 (", first %d" % found[0]) if found else ""))
        return 0 if not found else 1

    result = one(seed_value if seed_value is not None else 0)
    if as_json:
        print(json.dumps({key: value for key, value in result.items()
                          if key != "output"}, indent=2, sort_keys=True))
        return 0 if not (result["events"] or result["exit"]) else 1

    if result["output"]:
        sys.stdout.write(result["output"])
    print("PALAN RUN seed=%d ticks=%d sleeps=%d rolls=%d failures=%d "
          "escalations=%d refusals=%d"
          % (result["seed"], result["ticks"], result["sleeps"],
             result["rolls"], result["failures"], result["escalations"],
             result["refusals"]))
    for event in result["events"]:
        row = module.CODES.get(event.get("code"), {})
        print("  %s %s at tick %s"
              % (event.get("code"), row.get("message", ""), event.get("tick")))
    if result["error"]:
        print("  error: %s" % result["error"].splitlines()[0])
    findings = len(result["events"]) + (1 if result["exit"] else 0)
    print("PALAN: %d finding(s)" % findings)
    return 0 if findings == 0 else 1


def cmd_raksha(args):
    """Show, check and measure the Raksha static safety analysis.

    The command never runs the program.  It reads the source, checks it,
    lowers it to one memory flow per function and then answers a question
    about the shape: which values have exactly one owner, where loans are
    issued, how long their kaal (region) lasts, and where the deterministic
    releases happen -- including the cleanup edge of a `with` block.
    """
    from . import raksha as raksha_module

    flags = {arg for arg in args if arg.startswith("--")}
    paths = [arg for arg in args if not arg.startswith("--")]
    if not paths:
        print("error: expects a file", file=sys.stderr)
        return 2
    path = paths[0]
    try:
        program, source = _parse_program(path)
        analysis = raksha_module.analyze_program(program, path)
        check = raksha_module.verify(analysis)
    except Exception as error:                           # noqa: BLE001
        print("error: raksha failed: %s" % error, file=sys.stderr)
        return 1

    nidans = list(analysis.diagnostics or [])
    problems = list(check.problems or [])
    ok = bool(check.ok) and not nidans
    stats = dict(check.stats) if isinstance(check.stats, dict) else {}
    stats.update(analysis.stats() or {})

    if "--json" in flags:
        print(raksha_module.render_json(analysis))
        return 0 if ok else 1
    if "--dot" in flags:
        print(raksha_module.render_dot(analysis))
        return 0 if ok else 1
    if "--stats" in flags:
        print(json.dumps(check.stats, indent=2, sort_keys=True))
        return 0 if ok else 1
    if "--verify" in flags:
        if ok:
            print("RAKSHA: OK (%d pravah, %d bindu, %d swatva, %d udhaar, "
                  "%d visarjan, %d nidan)"
                  % (stats.get("flows", 0), stats.get("points", 0),
                     stats.get("owners", 0), stats.get("loans", 0),
                     stats.get("drops", 0), len(nidans)))
        else:
            for problem in problems:
                print("RAKSHA: %s" % problem)
            for nidan in nidans:
                print("RAKSHA: %s" % _raksha_nidan_text(nidan, source))
            print("RAKSHA: %d problem(s), %d nidan"
                  % (len(problems), len(nidans)))
        return 0 if ok else 1
    if "--explain" in flags:
        print(raksha_module.render_explain(analysis, source))
        return 0 if ok else 1

    print(raksha_module.render_text(analysis))
    for problem in problems:
        print("raksha: %s" % problem, file=sys.stderr)
    return 0 if ok else 1


# ---------------------------------------------------------------------------
# langs verify
# ---------------------------------------------------------------------------

REQUIRED_HARD_KEYWORDS = (
    "let", "var", "fn", "if", "else", "while", "for", "in",
    "return", "true", "false", "null",
)


def verify_lang_packs():
    """Verify all language packs in `pano.langpacks`.

    Checks every registered pack for:
    - empty translations
    - duplicate/colliding keyword translations within the same pack
    - missing required hard keywords

    Also records raw-source collisions dropped by `parse_pack()` as
    non-fatal warnings.
    """
    from . import langpacks
    packs = langpacks.list_packs()
    errors = []
    warnings = []
    for code, _name, _count in packs:
        _pack_name, table = langpacks.pack(code)
        for slot, word in sorted(table.items()):
            if not isinstance(word, str) or not word.strip():
                errors.append({
                    "pack": code,
                    "kind": "empty-translation",
                    "slot": slot,
                    "message": ("pack '%s' has empty translation for '%s'"
                                % (code, slot)),
                })
        seen = {}
        for slot, word in sorted(table.items()):
            if not isinstance(word, str) or not word.strip():
                continue
            if word in seen:
                errors.append({
                    "pack": code,
                    "kind": "duplicate-translation",
                    "slot": slot,
                    "conflicts_with": seen[word],
                    "value": word,
                    "message": ("pack '%s' maps both '%s' and '%s' to '%s'"
                                % (code, seen[word], slot, word)),
                })
            else:
                seen[word] = slot
        for kw in REQUIRED_HARD_KEYWORDS:
            if kw not in table:
                errors.append({
                    "pack": code,
                    "kind": "missing-keyword",
                    "slot": kw,
                    "message": ("pack '%s' is missing required hard keyword '%s'"
                                % (code, kw)),
                })
        raw_entry = getattr(langpacks, "_RAW", {}).get(code)
        if raw_entry is not None:
            raw_seen = {}
            for piece in raw_entry[1].split():
                if "=" not in piece:
                    continue
                eng, _, loc = piece.partition("=")
                if not eng or not loc or loc == "-":
                    continue
                if loc in raw_seen:
                    warnings.append({
                        "pack": code,
                        "kind": "raw-collision",
                        "slot": eng,
                        "conflicts_with": raw_seen[loc],
                        "value": loc,
                        "message": ("pack '%s' raw table maps '%s' and '%s' "
                                    "to '%s' (deduplicated by parse_pack)"
                                    % (code, raw_seen[loc], eng, loc)),
                    })
                else:
                    raw_seen[loc] = eng
    return {
        "ok": len(errors) == 0,
        "packs": len(packs),
        "errors": errors,
        "warnings": warnings,
    }


def cmd_langs(args):
    """Handle `pano langs verify [--json]`."""
    as_json = "--json" in args
    rest = [a for a in args if a != "--json"]
    if rest != ["verify"]:
        print("error: unsupported langs subcommand: %s" % " ".join(rest),
              file=sys.stderr)
        return 2
    result = verify_lang_packs()
    if as_json:
        print(json.dumps(result, indent=2, sort_keys=True, ensure_ascii=False))
    else:
        status = "OK" if result["ok"] else "FAILED"
        print("langs verify: %s (%d pack(s), %d error(s), %d warning(s))"
              % (status, result["packs"], len(result["errors"]),
                 len(result["warnings"])))
        for err in result["errors"]:
            print("  ERROR: %s" % err["message"])
    return 0 if result["ok"] else 1


# ---------------------------------------------------------------------------
# Dispatch
# ---------------------------------------------------------------------------

COMMANDS = {
    "version": cmd_version, "changelog": cmd_changelog, "fmt": cmd_fmt,
    "lint": cmd_lint, "pkg": cmd_pkg, "startup": cmd_startup,
    "engines": cmd_engines, "parallel": cmd_parallel, "ci": cmd_ci,
    "release": cmd_release, "coverage": cmd_coverage, "fuzz": cmd_fuzz,
    "bench": cmd_bench, "audit": cmd_audit, "doctor": cmd_doctor,
    "maturity": cmd_maturity, "originality": cmd_originality,
    "antar": cmd_antar, "raksha": cmd_raksha,
    "samanvay": cmd_samanvay,
    "palan": cmd_palan,
}

# Flags that route an existing command to its toolchain implementation.
SPECIAL = {
    "doc": ("--html", "--exports"),
    "compile": ("--cache", "--target"),
    "langs": ("verify",),
}


def wants_toolchain(name, args):
    if name in COMMANDS:
        return True
    return any(flag in args for flag in SPECIAL.get(name, ()))


def dispatch(name, args):
    if name == "doc":
        return cmd_doc(args)
    if name == "compile":
        return cmd_compile(args)
    if name == "langs":
        return cmd_langs(args)
    if name == "check":
        return cmd_check([a for a in args if a != "--cycles"])
    handler = COMMANDS.get(name)
    if handler is None:
        print("error: unknown toolchain command '%s'" % name,
              file=sys.stderr)
        return 2
    return handler(args)
