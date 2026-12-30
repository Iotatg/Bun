"""Tests for panoc — the from-scratch self-hosted Pano compiler written in Pano."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
PANOC = ROOT / "bin" / "panoc"
PANOC_BUILD = ROOT / "bin" / "panoc-build"
PANOC_SRC = ROOT / "panoc" / "panoc.pn"


def _ensure_panoc() -> Path:
    if not PANOC.exists():
        pytest.skip("bin/panoc not built (run: ./bin/pano build panoc/panoc.pn -o bin/panoc --release)")
    return PANOC


def test_panoc_self_check_passes():
    panoc = _ensure_panoc()
    res = subprocess.run([str(panoc), "check", str(PANOC_SRC)], capture_output=True, text=True, check=False)
    assert res.returncode == 0, res.stdout + res.stderr
    assert "0 error(s), 0 warning(s)" in res.stdout


def test_panoc_catches_errors_before_compile_json(tmp_path):
    panoc = _ensure_panoc()
    bad = tmp_path / "bad.pn"
    bad.write_text(
        '''let x: int = "oops"
let y = 10
y = 20
fn add(a: int, b: int) -> int {
    return "bad"
}
fn missing_ret(n: int) -> int {
    if n > 0 { return 1 }
}
let z = add(1)
let w = add(1, "two")
let q = 10 div 0
print(missng_var)
''',
        encoding="utf-8",
    )
    res = subprocess.run([str(panoc), "check", str(bad), "--json"], capture_output=True, text=True, check=False)
    assert res.returncode == 1
    data = json.loads(res.stdout)
    assert data["ok"] is False
    codes = {d["code"] for d in data["diagnostics"]}
    assert {"E301", "E303", "E304", "E305", "E306", "E307", "E308", "E309"} <= codes


def test_panoc_warns_unreachable_and_unused_strict(tmp_path):
    panoc = _ensure_panoc()
    prog = tmp_path / "warn.pn"
    prog.write_text(
        '''fn f() -> int {
    let unused_local = 42
    return 1
    let dead = 2
}
print(f())
''',
        encoding="utf-8",
    )
    ok_res = subprocess.run([str(panoc), "check", str(prog)], capture_output=True, text=True, check=False)
    assert ok_res.returncode == 0
    assert "W401" in ok_res.stdout
    assert "W402" in ok_res.stdout
    strict_res = subprocess.run([str(panoc), "check", str(prog), "--strict"], capture_output=True, text=True, check=False)
    assert strict_res.returncode == 1


def test_panoc_run_and_fast_native_build(tmp_path):
    panoc = _ensure_panoc()
    prog = tmp_path / "fib.pn"
    prog.write_text(
        '''fn fib(n: int) -> int {
    if n <= 1 { return n }
    return fib(n - 1) + fib(n - 2)
}
print(fib(20))
''',
        encoding="utf-8",
    )
    run_res = subprocess.run([str(panoc), "run", str(prog)], capture_output=True, text=True, check=False)
    assert run_res.returncode == 0, run_res.stderr
    assert run_res.stdout.strip() == "6765"

    if shutil.which("gcc") is None or not PANOC_BUILD.exists():
        pytest.skip("gcc or bin/panoc-build unavailable")
    out_bin = tmp_path / "fib"
    bld = subprocess.run([str(PANOC_BUILD), str(prog), "-o", str(out_bin)], capture_output=True, text=True, check=False)
    assert bld.returncode == 0, bld.stderr
    exe = subprocess.run([str(out_bin)], capture_output=True, text=True, check=False)
    assert exe.returncode == 0
    assert exe.stdout.strip() == "6765"
