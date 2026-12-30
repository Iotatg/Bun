"""Regression tests for Sprint 2: LSP, sandbox, cache, C bytes/error, port, lint, langs verify."""

import io
import json
import os
import shutil
import subprocess
import sys

import pytest

from pano.cli import main
from pano.lsp import LSPServer
from pano.port import backends, frontends, project

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HAS_COMPILER = shutil.which("cc") is not None


def _lsp_frame(msg):
    body = json.dumps(msg).encode("utf-8")
    return ("Content-Length: %d\r\n\r\n" % len(body)).encode("ascii") + body


def _lsp_read_all(raw):
    out = []
    pos = 0
    while pos < len(raw):
        sep = raw.find(b"\r\n\r\n", pos)
        if sep < 0:
            break
        headers = raw[pos:sep].decode("ascii")
        length = 0
        for line in headers.split("\r\n"):
            if line.lower().startswith("content-length:"):
                length = int(line.split(":", 1)[1].strip())
        start = sep + 4
        out.append(json.loads(raw[start:start + length].decode("utf-8")))
        pos = start + length
    return out


def test_lsp_diagnostics_hover_and_completion():
    uri = "file:///tmp/demo.pn"
    src = 'let greeting: string = "hi"\nfn add(a: int, b: int) -> int { return a + b }\nprint(greeting)\n'
    payload = b"".join([
        _lsp_frame({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}}),
        _lsp_frame({"jsonrpc": "2.0", "method": "initialized", "params": {}}),
        _lsp_frame({"jsonrpc": "2.0", "method": "textDocument/didOpen",
                    "params": {"textDocument": {"uri": uri, "languageId": "pano", "version": 1, "text": src}}}),
        _lsp_frame({"jsonrpc": "2.0", "id": 2, "method": "textDocument/hover",
                    "params": {"textDocument": {"uri": uri}, "position": {"line": 0, "character": 5}}}),
        _lsp_frame({"jsonrpc": "2.0", "id": 3, "method": "textDocument/completion",
                    "params": {"textDocument": {"uri": uri}, "position": {"line": 2, "character": 0}}}),
        _lsp_frame({"jsonrpc": "2.0", "method": "textDocument/didChange",
                    "params": {"textDocument": {"uri": uri, "version": 2},
                               "contentChanges": [{"text": 'let bad: int = "no"\n'}]}}),
        _lsp_frame({"jsonrpc": "2.0", "id": 4, "method": "shutdown"}),
        _lsp_frame({"jsonrpc": "2.0", "method": "exit"}),
    ])
    out = io.BytesIO()
    srv = LSPServer(io.BytesIO(payload), out)
    assert srv.serve() == 0
    msgs = _lsp_read_all(out.getvalue())
    by_id = {m["id"]: m for m in msgs if "id" in m}
    diags = [m for m in msgs if m.get("method") == "textDocument/publishDiagnostics"]
    assert by_id[1]["result"]["capabilities"]["hoverProvider"] is True
    assert "string" in by_id[2]["result"]["contents"]["value"]
    labels = {item["label"] for item in by_id[3]["result"]["items"]}
    assert "print" in labels and "let" in labels and "greeting" in labels
    assert diags[0]["params"]["diagnostics"] == []
    assert len(diags[1]["params"]["diagnostics"]) == 1
    assert diags[1]["params"]["diagnostics"][0]["severity"] == 1


def test_cli_sandbox_and_bytecode_cache(tmp_path):
    allowed = tmp_path / "ok.txt"
    denied = tmp_path / "secret.txt"
    allowed.write_text("hello-sandbox", encoding="utf-8")
    denied.write_text("top-secret", encoding="utf-8")
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({"fs": [str(allowed)]}), encoding="utf-8")

    ok_prog = tmp_path / "ok.pn"
    ok_prog.write_text('print(read_file("%s"))\n' % str(allowed), encoding="utf-8")
    r_ok = subprocess.run(
        [sys.executable, "-m", "pano", "run", "--sandbox", str(manifest), str(ok_prog)],
        cwd=ROOT, capture_output=True, text=True,
    )
    assert r_ok.returncode == 0, r_ok.stderr
    assert r_ok.stdout == "hello-sandbox\n"

    bad_prog = tmp_path / "bad.pn"
    bad_prog.write_text('print(read_file("%s"))\n' % str(denied), encoding="utf-8")
    r_bad = subprocess.run(
        [sys.executable, "-m", "pano", "run", "--sandbox", str(manifest), str(bad_prog)],
        cwd=ROOT, capture_output=True, text=True,
    )
    assert r_bad.returncode != 0
    assert "sandbox:" in r_bad.stderr

    cached = tmp_path / "cached.pn"
    cached.write_text("fn sq(n) { return n * n }\nprint(sq(7))\n", encoding="utf-8")
    for _ in range(2):
        r = subprocess.run(
            [sys.executable, "-m", "pano", "run", "--cache", str(cached)],
            cwd=ROOT, capture_output=True, text=True,
        )
        assert r.returncode == 0, r.stderr
        assert r.stdout == "49\n"


@pytest.mark.skipif(not HAS_COMPILER, reason="no C compiler")
def test_c_backend_native_bytes_and_error_values():
    code = (
        'let b = utf8_bytes("नमस्ते")\n'
        'let nb = bytes_from_list(b)\n'
        'print(type_of(nb), bytes_len(nb), bytes_to_list(bytes_slice(nb, 0, 3)))\n'
        'print(utf8_string(bytes_to_list(nb)))\n'
        'let c = bytes_concat(nb, bytes_from_list([33]))\n'
        'print(bytes_len(c), c[bytes_len(c) - 1])\n'
        'var m = [1, 2]\n'
        'print(bytes_append(m, [3, 4]), len(m), m == [1, 2, 3, 4])\n'
        'let e = fail_with_message("E_BAD", "bad input")\n'
        'print(type_of(e), is_error(e), error_code(e), error_message(e), str(e), dump(e))\n'
    )
    vm = subprocess.run([sys.executable, "-m", "pano", "--engine", "vm", "-"],
                        input=code, cwd=ROOT, capture_output=True, text=True)
    cc = subprocess.run([sys.executable, "-m", "pano", "--engine", "c", "-"],
                        input=code, cwd=ROOT, capture_output=True, text=True)
    assert vm.returncode == 0, vm.stderr
    assert cc.returncode == 0, cc.stderr
    assert cc.stdout == vm.stdout


def test_port_spread_default_export_and_vitest_compat(tmp_path):
    src_dir = tmp_path / "src"
    src_dir.mkdir()
    (src_dir / "mod.ts").write_text(
        "export default function double(n: number): number { return n * 2 }\n",
        encoding="utf-8",
    )
    (src_dir / "main.ts").write_text(
        'import double from "./mod"\n'
        "const a = { x: 1, y: 2 }\n"
        "const b = { ...a, y: 9, z: 3 }\n"
        "const xs = [1, ...[2, 3], 4]\n"
        "print(double(21), b.x, b.y, b.z, xs)\n",
        encoding="utf-8",
    )
    (src_dir / "spec.ts").write_text(
        'import { describe, it, expect, vi, run_summary } from "vitest"\n'
        'describe("math", () => {\n'
        '  it("checks matchers", () => {\n'
        '    expect(2 + 2).toBe(4)\n'
        '    expect([1, 2]).toContain(2)\n'
        '    expect(1).not.toBe(2)\n'
        '    const spy = vi.fn((x: number) => x + 1)\n'
        '    expect(spy(5)).toBe(6)\n'
        '  })\n'
        '})\n'
        'const s = run_summary()\n'
        'print(s.passed, s.failed)\n',
        encoding="utf-8",
    )
    out = tmp_path / "out"
    report = project.port_tree(str(src_dir), "pano", out=str(out), source="typescript")
    assert report.count("refused") == 0, report.text()
    r1 = subprocess.run([sys.executable, "-m", "pano", str(out / "main.pn")],
                        cwd=ROOT, capture_output=True, text=True)
    assert r1.returncode == 0, r1.stderr
    assert r1.stdout == "42 1 9 3 [1, 2, 3, 4]\n"
    r2 = subprocess.run([sys.executable, "-m", "pano", str(out / "spec.pn")],
                        cwd=ROOT, capture_output=True, text=True)
    assert r2.returncode == 0, r2.stderr
    assert r2.stdout == "1 0\n"


def test_lint_strict_and_langs_verify(capsys, tmp_path):
    f = tmp_path / "lint_me.pn"
    f.write_text(
        'import { sqrt } from "pano:math"\n'
        "let unused = 1\n"
        "fn dead() {\n"
        "    return 1\n"
        "    let after = 2\n"
        "}\n"
        "print(dead())\n",
        encoding="utf-8",
    )
    assert main(["lint", "--json", str(f)]) == 0
    report = json.loads(capsys.readouterr().out)
    rules = {d["rule"] for d in report["reports"][0]["diagnostics"]}
    assert "unused-import" in rules
    assert "unused-variable" in rules
    assert "unreachable-code" in rules
    assert main(["lint", "--strict", str(f)]) == 1
    capsys.readouterr()

    assert main(["langs", "verify", "--json"]) == 0
    v = json.loads(capsys.readouterr().out)
    assert v["ok"] is True
    assert v["packs"] == 118
