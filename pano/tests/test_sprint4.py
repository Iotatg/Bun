"""Sprint 4 verification: C SHA-256/HMAC/binary I/O + pano:jwt, node_fs compat,
Setu kit->python (942/1016), and rustc-verified Rust backend."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

from pano import port

ROOT = Path(__file__).resolve().parent.parent


def _run_pano(source: str) -> subprocess.CompletedProcess[str]:
    with tempfile.NamedTemporaryFile("w", suffix=".pn", delete=False, encoding="utf-8") as handle:
        handle.write(source)
        path = handle.name
    try:
        return subprocess.run(
            [sys.executable, "-m", "pano", "run", path],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
    finally:
        Path(path).unlink(missing_ok=True)


def test_c_sha256_hmac_binary_io_and_jwt_oracle(tmp_path):
    if shutil.which("gcc") is None:
        pytest.skip("gcc not installed")
    bin_path = (tmp_path / "payload.bin").as_posix()
    script = tmp_path / "crypto_jwt.pn"
    script.write_text(
        f'''import {{ sign, verify }} from "pano:jwt"

print(len(sha256("")))
print(hex_encode(sha256("")))
print(hex_encode(sha256("hello")))
print(hmac_sha256_hex("secret", "message"))
print(hmac_sha256_hex("a" * 80, "long-key-test"))
print(has_builtin("sha256"))
print(has_builtin("hmac_sha256_hex"))
print(has_builtin("nonexistent_builtin_xyz"))

let tok = sign({{"sub": "pano-os", "role": "admin", "n": 42}}, "top-secret")
print(tok)
print(is_ok(verify(tok, "top-secret")))
print(is_err(verify(tok, "wrong-secret")))

let written = write_bytes("{bin_path}", [0, 1, 127, 128, 255])
print(written)
print(read_bytes("{bin_path}"))
''',
        encoding="utf-8",
    )
    res = subprocess.run(
        [sys.executable, "-m", "pano", "oracle", "--c", "--json", str(script)],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        check=False,
    )
    assert res.returncode == 0, res.stderr + res.stdout
    data = json.loads(res.stdout)
    assert data["ok"] is True
    by_engine = {row["engine"]: row for row in data["engines"]}
    for engine in ("tree", "vm", "register", "register+tier", "c"):
        assert by_engine[engine]["ok"] is True
        assert by_engine[engine]["matches"] is True
    lines = by_engine["c"]["output"].strip().splitlines()
    assert lines[0] == "32"
    assert lines[1] == "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
    assert lines[2] == "2cf24dba5fb0a30e26e83b2ac5b9e29e1b161e5c1fa7425e73043362938b9824"
    assert lines[3] == "8b5f48702995c1598c573db1e21866a9b825d4a794d169d7060a03605796360b"
    assert lines[5] == "true"
    assert lines[6] == "true"
    assert lines[7] == "false"
    assert lines[9] == "true"
    assert lines[10] == "true"
    assert lines[11] == "5"
    assert lines[12] == "[0, 1, 127, 128, 255]"


def test_node_fs_compat_sync_and_mapping(tmp_path):
    from pano.port import mapping

    assert mapping.COMPAT_PACKAGES["node:fs"] == "pano:compat/node_fs"
    assert mapping.COMPAT_PACKAGES["fs"] == "pano:compat/node_fs"

    sub = (tmp_path / "dir").as_posix()
    txt = (tmp_path / "dir" / "hello.txt").as_posix()
    raw = (tmp_path / "dir" / "raw.bin").as_posix()
    src = f'''import {{ mkdirSync, writeFileSync, appendFileSync, readFileSync, existsSync, readdirSync }} from "pano:compat/node_fs"

mkdirSync("{sub}")
print(existsSync("{txt}"))
writeFileSync("{txt}", "hi")
appendFileSync("{txt}", " there")
print(existsSync("{txt}"))
print(readFileSync("{txt}", "utf8"))
writeFileSync("{raw}", [0, 42, 200, 255])
print(readFileSync("{raw}"))
print(len(readdirSync("{sub}")))
'''
    res = _run_pano(src)
    assert res.returncode == 0, res.stderr
    assert res.stdout.strip().splitlines() == [
        "false",
        "true",
        "hi there",
        "[0, 42, 200, 255]",
        "2",
    ]


def test_setu_kit_words_pad_time_python_port():
    src = '''import "pano:kit/text/words" as w
import "pano:kit/text/pad" as p
import "pano:kit/time/leap_year" as ly
import "pano:kit/time/days_in_month" as dim

print(w.words("HTTPServer"))
print(w.lower_words("v2Beta_test"))
print(p.pad_right("hi", 5, "."))
print(p.pad_center("x", 5, "-"))
print(ly.is_leap(2024))
print(ly.is_leap(1900))
print(dim.of(2024, 2))
print(dim.of(2023, 2))
'''
    emitted = port.translate(src, "pano", "python")
    out: list[str] = []

    def _capture(*args, **kwargs):
        out.append(" ".join(str(a) for a in args))

    env = {"__builtins__": dict(__builtins__, print=_capture)}
    exec(compile(emitted, "<ported>", "exec"), env, env)
    assert out == [
        "[HTTP, Server]",
        "[v2, beta, test]",
        "hi...",
        "--x--",
        "true",
        "false",
        "29",
        "28",
    ]


def test_rust_backend_compiles_and_matches_vm(tmp_path):
    rustc = shutil.which("rustc")
    if rustc is None:
        pytest.skip("rustc not installed")

    src = '''fn fib(n) {
    if n <= 1 { return n }
    return fib(n - 1) + fib(n - 2)
}

var xs = [3, 1, 2]
xs.push(4)
xs.sort()
print(xs)
print(xs.contains(3))
print(xs.reverse())
print("hello".index_of("ll"))
print(fib(10))
print(7 / -2)
print(-7 % 2)
print(type_of({"a": 1}))
let d = {1: "one", "1": "str"}
print(len(d))
print(d[1])
print(d["1"])
print(bool({}))
'''
    vm_res = _run_pano(src)
    assert vm_res.returncode == 0, vm_res.stderr

    rs_code = port.translate(src, "pano", "rust")
    rs_file = tmp_path / "prog.rs"
    rs_bin = tmp_path / "prog"
    rs_file.write_text(rs_code, encoding="utf-8")

    cc = subprocess.run(
        [rustc, "-O", str(rs_file), "-o", str(rs_bin)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert cc.returncode == 0, cc.stderr
    rs_res = subprocess.run([str(rs_bin)], capture_output=True, text=True, check=False)
    assert rs_res.returncode == 0, rs_res.stderr
    assert rs_res.stdout == vm_res.stdout
