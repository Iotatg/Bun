"""Regression tests for Sprint 3 (all 10 tracks):
VM bytes parity, C JSON/crypto builtins, web hardening, pano:os, PanoOS demo,
pano:sys (ELF64 + TAR), Rust port backend, TS destructuring + node:path,
token-aware pano fmt, and CI YAML sanity.
"""

import json
import os
import shutil
import subprocess
import sys

import pytest

from pano.cli import main, run_source
from pano.port import backends, frontends, project
from pano.toolchain import _normalize

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO_ROOT = os.path.dirname(ROOT)
HAS_COMPILER = shutil.which("cc") is not None


def test_vm_bytes_len_slice_and_utf8_string():
    env = run_source(
        'let b = bytes_from_list(utf8_bytes("नमस्ते"))\n'
        'let n = len(b)\n'
        'let head = b[0:3]\n'
        'let step = b[0:6:2]\n'
        'let text = utf8_string(b)\n'
        'let round = utf8_string(head)\n',
        filename="<vm_bytes>",
        engine="vm",
    )
    assert env.get("n") == 18
    assert env.get("text") == "नमस्ते"
    assert env.get("round") == "न"
    assert len(bytes(env.get("step").data)) == 3


@pytest.mark.skipif(not HAS_COMPILER, reason="no C compiler")
def test_c_backend_json_hex_base64_timing_and_url_parity():
    code = r'''
let obj = json_parse("{\"a\": 1, \"b\": [true, null, -2.5, \"hi\\n\\u0041\"]}")
print(obj["a"], obj["b"][0], obj["b"][1], obj["b"][2], obj["b"][3])
print(json_stringify(obj))
print(hex_encode("Pano!"), hex_decode("42756e21"))
print(base64_encode("hello"), base64_decode("aGVsbG8="))
print(base64url_encode([251, 255, 254]), base64url_decode(base64url_encode([251, 255, 254])))
print(timing_safe_equal("abc", "abc"), timing_safe_equal("abc", "abd"), timing_safe_equal("abc", "ab"))
print(url_encode("a b/c?d=1"), url_decode("a%20b%2Fc%3Fd%3D1"))
try { json_parse("{bad}") } catch e { print("json_err") }
try { hex_decode("zz") } catch e { print("hex_err") }
'''
    vm = subprocess.run([sys.executable, "-m", "pano", "--engine", "vm", "-"],
                        input=code, cwd=ROOT, capture_output=True, text=True)
    cc = subprocess.run([sys.executable, "-m", "pano", "--engine", "c", "-"],
                        input=code, cwd=ROOT, capture_output=True, text=True)
    assert vm.returncode == 0, vm.stderr
    assert cc.returncode == 0, cc.stderr
    assert cc.stdout == vm.stdout


def test_web_hardening_helpers():
    env = run_source(
        'import { security_headers, cors_headers, rate_limiter, rate_allow, sse_event, check_body_limit, access_log_entry, server_defaults } from "pano:web"\n'
        'let sh = security_headers()\n'
        'let ch = cors_headers("https://app.example")\n'
        'let rl = rate_limiter(2, 60)\n'
        'let r1 = rate_allow(rl, "ip1", 100)\n'
        'let r2 = rate_allow(rl, "ip1", 101)\n'
        'let r3 = rate_allow(rl, "ip1", 102)\n'
        'let ev = sse_event("hi", "msg", "7")\n'
        'let ok_b = check_body_limit("abc", 5)\n'
        'let big_b = check_body_limit("नमस्ते", 5)\n'
        'let log = access_log_entry("get", "/", 200, 3)\n'
        'let cfg = server_defaults()\n',
        filename="<web_hardening>",
        engine="vm",
    )
    assert env.get("sh").get("X-Content-Type-Options") == "nosniff"
    assert env.get("ch").get("Access-Control-Allow-Origin") == "https://app.example"
    assert env.get("r1").get("allowed") is True
    assert env.get("r2").get("allowed") is True
    assert env.get("r3").get("allowed") is False
    assert "event: msg\n" in env.get("ev") and "data: hi\n\n" in env.get("ev")
    assert env.get("ok_b").get("ok") == "abc"
    assert env.get("big_b").get("err").get("status") == 413
    assert env.get("log").get("method") == "GET"
    assert env.get("cfg").get("max_body_bytes") == 1048576


@pytest.mark.skipif(not HAS_COMPILER, reason="no C compiler")
def test_bunos_oracle_matches_all_engines_including_c(capsys):
    example = os.path.join(ROOT, "examples", "panoos.pn")
    assert main(["oracle", "--c", "--json", example]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["ok"] is True
    assert {e["engine"] for e in report["engines"]} == {
        "tree", "vm", "register", "register+tier", "c"
    }


def test_pano_sys_endian_checksums_elf64_and_tar():
    env = run_source(
        'import { u16_le, read_u16_le, u32_le, read_u32_le, u64_le, read_u64_le, u32_be, read_u32_be, checksum16, fletcher32, elf64_header, elf64_parse, tar_pack, tar_unpack } from "pano:sys"\n'
        'let a = read_u16_le(u16_le(51342))\n'
        'let b = read_u32_le(u32_le(305419896))\n'
        'let c = read_u64_le(u64_le(123456789012345))\n'
        'let d = read_u32_be(u32_be(305419896))\n'
        'let cs = checksum16([1, 2, 3, 4])\n'
        'let fl = fletcher32([1, 2, 3, 4])\n'
        'let elf = elf64_parse(elf64_header(4198400))["ok"]\n'
        'let tar = tar_pack([{"name": "a.txt", "data": "hello"}, {"name": "b.txt", "data": "PanoOS!"}])\n'
        'let files = tar_unpack(tar)["ok"]\n'
        'let t0 = utf8_string(files[0]["data"])\n'
        'let t1 = utf8_string(files[1]["data"])\n',
        filename="<sys_test>",
        engine="vm",
    )
    assert env.get("a") == 51342
    assert env.get("b") == 305419896
    assert env.get("c") == 123456789012345
    assert env.get("d") == 305419896
    assert isinstance(env.get("cs"), int) and isinstance(env.get("fl"), int)
    assert env.get("elf").get("machine") == 62
    assert env.get("elf").get("entry") == 4198400
    assert env.get("t0") == "hello" and env.get("t1") == "PanoOS!"


def test_port_rust_backend_emits_clean_code():
    assert "rust" in backends.names()
    path = os.path.join(ROOT, "examples", "port", "fib.pn")
    program = frontends.get("pano").read(open(path, encoding="utf-8").read(), path)
    rs = backends.get("rust").emit(program)
    assert "enum Val" in rs
    assert "fn fib(" in rs
    assert "fn main()" in rs
    assert "pano_say(" in rs


def test_port_ts_destructuring_and_node_path_compat(tmp_path):
    src_dir = tmp_path / "src"
    src_dir.mkdir()
    (src_dir / "main.ts").write_text(
        'import { join, basename, dirname, extname } from "node:path"\n'
        "const obj = { a: 1, b: 2 }\n"
        "const { a, b: renamed, c = 99 } = obj\n"
        "const arr = [10, 20, 30]\n"
        "const [x, , z, w = 40] = arr\n"
        'const full = join("/usr", "local", "bin/pano.exe")\n'
        "print(a, renamed, c, x, z, w, full, basename(full, '.exe'), dirname(full), extname(full))\n",
        encoding="utf-8",
    )
    out = tmp_path / "out"
    report = project.port_tree(str(src_dir), "pano", out=str(out), source="typescript")
    assert report.count("refused") == 0, report.text()
    proc = subprocess.run([sys.executable, "-m", "pano", str(out / "main.pn")],
                          cwd=ROOT, capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr
    assert proc.stdout == "1 2 99 10 30 40 /usr/local/bin/pano.exe pano /usr/local/bin .exe\n"


def test_token_aware_fmt_is_idempotent_and_preserves_strings_comments():
    messy = (
        "#lang: en\n"
        "let x=1+2 // keep=tight,comment\n"
        'let s = "a=b,c"\n'
        "if x==3{\n"
        "print(x,s)\n"
        "}\n"
        "\n\n\n"
        "var y=0\n"
        "y+=1\n"
        "y++\n"
    )
    once = _normalize(messy)
    twice = _normalize(once)
    assert once == twice
    assert "let x = 1+2 // keep=tight,comment" in once
    assert 'let s = "a=b,c"' in once
    assert "if x == 3{" in once
    assert "    print(x, s)" in once
    assert "y += 1" in once
    assert "y++" in once
    assert "\n\n\n\n" not in once


def test_ci_workflow_exists_and_is_valid_yaml():
    wf = os.path.join(REPO_ROOT, ".github", "workflows", "ci.yml")
    text = open(wf, encoding="utf-8").read()
    assert "matrix:" in text
    assert "full-suite:" in text
    assert "sync_maturity.py --check" in text
    assert "langs verify" in text
    try:
        import yaml
    except ImportError:
        return
    data = yaml.safe_load(text)
    assert "matrix" in data["jobs"]
    assert "full-suite" in data["jobs"]
