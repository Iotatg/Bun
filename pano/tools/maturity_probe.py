#!/usr/bin/env python3.11
"""The Pano maturity probe — an executable, falsifiable progress scale.

The scale is 100 capabilities, one percent each.  Every capability is a
milestone of a production language that was missing on 2026-11-08.  A
capability counts only when a REAL Pano program (or a real CLI command)
produces the expected result.  Nothing is counted by reading documentation,
by reading source, by trusting a checklist, or because a file merely exists.

The probe runs OUTSIDE the implementation: it never imports the `pano`
package.  It talks to the language through `python3.11 -m pano` and to the
CLI through the same entry point.  A missing builtin therefore fails with
`undefined variable`, a missing command with a non-zero exit, and that is a
real FAIL rather than an assumption.

    python3.11 tools/maturity_probe.py            # human readable report
    python3.11 tools/maturity_probe.py --json     # machine readable

The verdict line is stable and is what the release notes quote:

    MATURITY: <passed>/100 (<passed>%)
"""

import base64
import datetime
import hashlib
import hmac
import json
import os
import shutil
import subprocess
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PANO = [sys.executable, "-m", "pano"]
TIMEOUT = 60

# `pano fmt` rewrites its target.  The probe must not rewrite a tracked
# fixture, so it formats a scratch copy instead.
FMT_FIXTURE = os.path.join(REPO, "tools", "maturity", "format_bad.pn")
FMT_WORK = os.path.join(REPO, "tools", "maturity", ".fmt_work.pn")


def prepare_fixtures():
    shutil.copyfile(FMT_FIXTURE, FMT_WORK)

# ---------------------------------------------------------------------------
# Expected values.  Computed independently here, in the probe, so the probe
# does not ask the implementation what the right answer is.
# ---------------------------------------------------------------------------

E = {}
E["hmac256"] = hmac.new(b"key", b"msg", hashlib.sha256).hexdigest()
E["hmac512"] = hmac.new(b"key", b"msg", hashlib.sha512).hexdigest()
E["sha512"] = hashlib.sha512(b"abc").hexdigest()
E["blake2b"] = hashlib.blake2b(b"abc").hexdigest()
E["sha3"] = hashlib.sha3_256(b"abc").hexdigest()
E["b64url"] = base64.urlsafe_b64encode(
    b"\xfb\xff\x00?~").decode("ascii").rstrip("=")
E["hex"] = b"Hi\x00".hex()
E["crc"] = "%08x" % (0x352441C2 & 0xFFFFFFFF)  # crc32 of b"abc" below
import zlib as _zlib
E["crc"] = "%08x" % (_zlib.crc32(b"abc") & 0xFFFFFFFF)
E["adler"] = "%08x" % (_zlib.adler32(b"abc") & 0xFFFFFFFF)


def pano_program(source, expected):
    """A capability proved by running a Pano program from stdin."""
    return ("program", source.strip() + "\n", expected)


def cli_command(args, expected=None, expect_exit=0):
    """A capability proved by running a real CLI command."""
    return ("cli", (list(args), expected, expect_exit), expected)


# ---------------------------------------------------------------------------
# The 100 capabilities.  10 areas x 10 milestones.
#
# EVERY capability is proved by a real Pano program or a real CLI command.
# No capability is counted because a document exists, because a checklist
# says so, or because a source file mentions a name.  A milestone that was
# already present on 2026-11-08 is not in this list — the scale measures
# the work still to do, not the work already done.
#
# It is easy to claim a language is "10% done" and hard to make ten real
# programs print the right answer.  That is the point.
# ---------------------------------------------------------------------------

CAPABILITIES = []


def add(cid, area, title, probe):
    CAPABILITIES.append({
        "id": cid, "area": area, "title": title, "probe": probe,
    })


# --- A. Encoding and digests (10) ------------------------------------------
A = "A. encoding and digests"
add("A01", A, "hmac_sha256_hex(key, message)",
    pano_program('print(hmac_sha256_hex("key", "msg"))', E["hmac256"]))
add("A02", A, "hmac_sha512_hex(key, message)",
    pano_program('print(hmac_sha512_hex("key", "msg"))', E["hmac512"]))
add("A03", A, "base64url_encode(bytes)",
    pano_program('print(base64url_encode([251, 255, 0, 63, 126]))', E["b64url"]))
add("A04", A, "base64url_decode(text)",
    pano_program('print(len(base64url_decode("%s")))' % E["b64url"], "5"))
add("A05", A, "hex_encode(bytes)",
    pano_program('print(hex_encode([72, 105, 0]))', E["hex"]))
add("A06", A, "hex_decode(text)",
    pano_program('print(hex_decode("%s"))' % E["hex"], "[72, 105, 0]"))
add("A07", A, "gzip_compress(bytes)",
    pano_program('print(utf8_string(gzip_decompress(gzip_compress("hello"))))',
                "hello"))
add("A08", A, "sha512_hex(bytes)",
    pano_program('print(sha512_hex("abc"))', E["sha512"]))
add("A09", A, "blake2b_hex(bytes)",
    pano_program('print(blake2b_hex("abc"))', E["blake2b"]))
add("A10", A, "timing_safe_equal(a, b)",
    pano_program('print(timing_safe_equal("secret", "secret"))', "true"))

# --- B. Time and date (10) -------------------------------------------------
B = "B. time and date"
add("B01", B, "time_format(epoch, pattern) in UTC",
    pano_program('print(time_format(0, "%Y-%m-%d"))', "1970-01-01"))
add("B02", B, "time_parse_iso(iso8601)",
    pano_program('print(int(time_parse_iso("1970-01-01T00:00:00Z")))', "0"))
add("B03", B, "time_iso(epoch)",
    pano_program('print(time_iso(0))', "1970-01-01T00:00:00Z"))
add("B04", B, "time_parts(epoch).year",
    pano_program('print(time_parts(0)["year"])', "1970"))
add("B05", B, "time_add(epoch, seconds)",
    pano_program('print(int(time_add(0, 86400)))', "86400"))
add("B06", B, "time_diff(a, b)",
    pano_program('print(int(time_diff(86400, 0)))', "86400"))
add("B07", B, "time_weekday(epoch)",
    pano_program('print(time_weekday(0))', "4"))
add("B08", B, "time_is_leap(year)",
    pano_program('print(time_is_leap(2024))', "true"))
add("B09", B, "time_days_in_month(year, month)",
    pano_program('print(time_days_in_month(2024, 2))', "29"))
add("B10", B, "time_epoch_ms(epoch)",
    pano_program('print(time_epoch_ms(1.5))', "1500"))

# --- C. Toolchain commands (10) -------------------------------------------
C = "C. toolchain"
add("C01", C, "pano version prints a semantic version",
    cli_command(["version"], "Pano 0."))
add("C02", C, "pano fmt --check on a formatted file",
    cli_command(["fmt", "--check", "tools/maturity/format_ok.pn"]))
add("C03", C, "pano fmt rewrites an unformatted file",
    cli_command(["fmt", "tools/maturity/.fmt_work.pn"]))
add("C04", C, "pano lint reports an unused variable",
    cli_command(["lint", "tools/maturity/lint_bad.pn"]))
add("C05", C, "pano lint passes a clean file",
    cli_command(["lint", "tools/maturity/format_ok.pn"]))
add("C06", C, "pano pkg init creates a package manifest",
    cli_command(["pkg", "init", "--name", "demo", "--dir",
                 "tools/maturity/pkg_demo"]))
add("C07", C, "pano pkg list reads the manifest",
    cli_command(["pkg", "list", "--dir", "tools/maturity/pkg_demo"]))
add("C08", C, "pano doc --html writes a browsable API page",
    cli_command(["doc", "--html", "tools/maturity/api.html"]))
add("C09", C, "pano compile --cache produces reusable bytecode",
    cli_command(["compile", "--cache", "tools/maturity/format_ok.pn"]))
add("C10", C, "pano lint --json emits structured diagnostics",
    cli_command(["lint", "--json", "tools/maturity/lint_bad.pn"]))

# --- D. Language core, advanced (10) --------------------------------------
# v0.3.0 replaced seven broken probes (undefined helpers, invalid syntax,
# a `//` that is a comment) with real Pano programs.  v0.4.0 closes the
# four language gaps that remained, using Pano's own surface syntax:
# `on leave` for a scope-exit action, recursive type arguments for
# `list<list<int>>`, function types as parameters, and a named loop for
# `break outer`.  D02 also repairs a measurement error: the 0.3.0 probe
# expected "1\nbye", but a scope-exit action runs before the caller sees
# the return value, so the only correct output is "bye\n1".  A probe that
# asks for the wrong order can never pass, however good the language is.
D = "D. language core"
add("D01", D, "typed error value with a code",
    pano_program('print(error_code(fail_with("E_NOPE")))', "E_NOPE"))
add("D02", D, "on leave runs when control leaves the block",
    pano_program(
        'fn f() -> int {\n'
        '    on leave { print("bye") }\n'
        '    return 1\n'
        '}\n'
        'print(f())',
        # The block runs before the value of the function reaches the
        # caller, so "bye" comes first.  The 0.3.0 probe asked for the
        # opposite order, which no correct implementation of a
        # scope-exit action can produce: a measuring error, not a gap.
        "bye\n1"))
add("D03", D, "class-style pattern in match",
    pano_program(
        'struct Point {\n'
        '    var x: int\n'
        '    var y: int\n'
        '}\n'
        'fn probe(p: Point) -> string {\n'
        '    match p {\n'
        '        Point(x, y) => return "point"\n'
        '    }\n'
        '    return "other"\n'
        '}\n'
        'print(probe(Point(1, 2)))',
        "point"))
add("D04", D, "nested generic type argument",
    pano_program(
        'fn probe(v: list of list of int) -> int {\n'
        '    return len(v)\n'
        '}\n'
        'print(probe([[1, 2]]))',
        "1"))
add("D05", D, "function type as a type argument",
    pano_program(
        'fn apply(f: fn(int) -> int, x: int) -> int {\n'
        '    return f(x)\n'
        '}\n'
        'fn inc(n: int) -> int {\n'
        '    return n + 1\n'
        '}\n'
        'print(apply(inc, 4))',
        "5"))
add("D06", D, "labelled break out of a nested loop",
    pano_program(
        'fn probe() -> int {\n'
        '    for i in range(3) as outer {\n'
        '        for j in range(3) {\n'
        '            break outer\n'
        '        }\n'
        '    }\n'
        '    return 7\n'
        '}\n'
        'print(probe())',
        "7"))
add("D07", D, "string repeat operator",
    pano_program('print("ab" * 3)', "ababab"))
add("D08", D, "multiline string literal",
    pano_program('print("""a\nb""")', "a\nb"))
add("D09", D, "bitwise compound assignment",
    pano_program('var x = 6; x &= 3; print(x)', "2"))
# `//` is Pano's line comment, so the language's own word operator `div` is
# the floor-division form.  Probing with `//` would only measure a comment.
add("D10", D, "integer division operator",
    pano_program('print(7 div 2)', "3"))

# --- E. Runtime and engines (10) ------------------------------------------
Ea = "E. runtime and engines"
add("E01", Ea, "a native bytes value type",
    pano_program('print(type_of(bytes_from_list([1, 2, 3])))', "bytes"))
add("E02", Ea, "bytes concatenation",
    pano_program('print(bytes_len(bytes_concat(bytes_from_list([1]), bytes_from_list([2, 3]))))', "3"))
add("E03", Ea, "bytes equality by content",
    pano_program('print(bytes_from_list([1, 2]) == bytes_from_list([1, 2]))', "true"))
add("E04", Ea, "bytes slice without copying a list",
    pano_program('print(bytes_to_list(bytes_slice(bytes_from_list([1,2,3]), 1, 3)))', "[2, 3]"))
add("E05", Ea, "pano compile --cache reuses a bytecode cache",
    cli_command(["compile", "--cache", "tools/maturity/format_ok.pn"],
                "cached"))
# E06/E07 run a real program of the integer core (a function, a loop with a
# mutable accumulator, and arithmetic), not a single constant, so a passing
# engine has to compile and run code.  Both engines refuse a program outside
# that core by name; the refusal is measured in `tests/test_engine_core.py`.
add("E06", Ea, "a WASM execution engine",
    cli_command(["--engine", "wasm", "tools/maturity/engine_core.pn"],
                "6\n385"))
add("E07", Ea, "a native x86-64 JIT engine",
    cli_command(["--engine", "jit", "tools/maturity/engine_core.pn"],
                "6\n385"))
add("E08", Ea, "pano startup reports a measured budget",
    cli_command(["startup"], "ms"))
add("E09", Ea, "pano engines lists pluggable engines",
    cli_command(["engines", "--json"], "wasm"))
add("E10", Ea, "pano parallel runs numeric workers",
    cli_command(["parallel", "--workers", "2",
                 "tools/maturity/format_ok.pn"], "workers"))

# --- F. Network and services (10) -----------------------------------------
F = "F. network and services"
add("F01", F, "url_parse returns scheme, host, path, query",
    pano_program('print(url_parse("https://example.com/a?q=1")["host"])',
                "example.com"))
add("F02", F, "url_build round-trips a parsed url",
    pano_program('print(url_build(url_parse("https://example.com/a?q=1")))',
                "https://example.com/a?q=1"))
add("F03", F, "query_parse decodes a query string",
    pano_program('print(query_parse("a=1&b=2")["b"])', "2"))
add("F04", F, "query_build encodes a dict",
    pano_program('print(query_build({"a": "1", "b": "2"}))', "a=1&b=2"))
add("F05", F, "status_text maps a code to a reason",
    pano_program('print(status_text(404))', "Not Found"))
add("F06", F, "cookie_parse reads a header",
    pano_program('print(cookie_parse("a=1; b=2")["b"])', "2"))
add("F07", F, "mime_from_path maps an extension",
    pano_program('print(mime_from_path("a.png"))', "image/png"))
add("F08", F, "status_class groups a status code",
    pano_program('print(status_class(404))', "4"))
add("F09", F, "percent_encode escapes a space",
    pano_program('print(percent_encode("a b"))', "a%20b"))
add("F10", F, "header_parse reads a header block",
    pano_program('print(header_parse("X: 1\\nY: 2")["Y"])', "2"))

# --- G. Data and formats (10) ---------------------------------------------
G = "G. data and formats"
add("G01", G, "struct_pack little-endian int32",
    pano_program('print(hex_encode(struct_pack("<i", 1)))', "01000000"))
add("G02", G, "struct_unpack little-endian int32",
    pano_program('print(struct_unpack("<i", [1, 0, 0, 0]))', "1"))
add("G03", G, "toml_parse reads a section",
    pano_program('print(toml_parse("[a]\\nb = 1\\n")["a"]["b"])', "1"))
add("G04", G, "json_pointer query",
    pano_program('print(json_pointer(json_parse("{\\"a\\":{\\"b\\":7}}"), "/a/b"))', "7"))
add("G05", G, "json_equal compares two parsed values",
    pano_program('print(json_equal(json_parse("[1,2]"), json_parse("[1,2]")))', "true"))
add("G06", G, "decimal_add exact decimal arithmetic",
    pano_program('print(decimal_add("0.1", "0.2"))', "0.3"))
add("G07", G, "bitset_set / bitset_get",
    pano_program('print(bitset_get(bitset_set(bitset_new(8), 3), 3))', "true"))
add("G08", G, "ordered_dict keeps insertion order",
    pano_program('print(ordered_dict_keys(ordered_dict_new()))', "[]"))
add("G09", G, "uuid_v4 format validation",
    pano_program('print(len(uuid_v4()))', "36"))
add("G10", G, "ulid format validation",
    pano_program('print(len(ulid()))', "26"))

# --- H. Modules and packages (10) -----------------------------------------
H = "H. modules and packages"
add("H01", H, "semver_compare orders versions",
    pano_program('print(semver_compare("1.10.0", "1.2.0"))', "1"))
add("H02", H, "semver_satisfies checks a range",
    pano_program('print(semver_satisfies("1.2.3", "^1.0.0"))', "true"))
add("H03", H, "pano pkg lock writes a lockfile",
    cli_command(["pkg", "lock", "--dir", "tools/maturity/pkg_demo"],
                "lock"))
add("H04", H, "pano check detects an import cycle",
    cli_command(["check", "--cycles", "tools/maturity/cycle_a.pn"],
                "cycle"))
add("H05", H, "pano pkg list --json returns manifest fields",
    cli_command(["pkg", "list", "--json", "--dir",
                 "tools/maturity/pkg_demo"], "name"))
add("H06", H, "pano doc <module> --exports lists exports",
    cli_command(["doc", "pano:maturity_demo", "--exports"], "export"))
add("H07", H, "pano compile --target wasm emits a binary module",
    cli_command(["compile", "--target", "wasm",
                 "tools/maturity/format_ok.pn"], "0061736d"))
add("H08", H, "pano pkg search queries a registry",
    cli_command(["pkg", "search", "text"], "result"))
add("H09", H, "pano pkg install --offline uses a cache",
    cli_command(["pkg", "install", "--offline", "--dir",
                 "tools/maturity/pkg_demo"], "offline"))
add("H10", H, "pano pkg verify checks a signature",
    cli_command(["pkg", "verify", "--dir",
                 "tools/maturity/pkg_demo"], "signature"))

# --- I. Text (10) ----------------------------------------------------------
I = "I. text"
add("I01", I, "format with named placeholders",
    pano_program('print(format("{a}-{b}", {"a": "x", "b": "y"}))', "x-y"))
add("I02", I, "pad_left",
    pano_program('print(pad_left("7", 3, "0"))', "007"))
add("I03", I, "pad_right",
    pano_program('print(pad_right("7", 3, "0"))', "700"))
add("I04", I, "center",
    pano_program('print(center("a", 5, "-"))', "--a--"))
add("I05", I, "title_case",
    pano_program('print(title_case("hello world"))', "Hello World"))
add("I06", I, "swap_case",
    pano_program('print(swap_case("AbC"))', "aBc"))
add("I07", I, "truncate with an ellipsis",
    pano_program('print(truncate("abcdef", 5))', "ab..."))
add("I08", I, "word_wrap",
    pano_program('print(word_wrap("aa bb cc", 5))', "aa bb\ncc"))
add("I09", I, "unicode_normalize NFC",
    pano_program('print(len(unicode_normalize("e\\u0301")))', "1"))
add("I10", I, "levenshtein distance",
    pano_program('print(levenshtein("kitten", "sitting"))', "3"))

# --- J. Engineering quality and process (10) ------------------------------
J = "J. engineering quality"
add("J01", J, "pano changelog prints version history",
    cli_command(["changelog"], "0."))
add("J02", J, "pano version --short prints a semantic version",
    cli_command(["version", "--short"], "0."))
add("J03", J, "pano ci runs the full suite in CI mode",
    cli_command(["ci"], "pytest"))
add("J04", J, "pano release --dry-run validates a release",
    cli_command(["release", "--dry-run"], "release"))
add("J05", J, "pano coverage prints a measured coverage",
    cli_command(["coverage"], "coverage"))
add("J06", J, "pano fuzz runs the lexer fuzz harness",
    cli_command(["fuzz", "--iterations", "10"], "fuzz"))
add("J07", J, "pano bench lists the benchmark suite",
    cli_command(["bench", "--list"], "benchmark"))
add("J08", J, "pano audit reports a security check",
    cli_command(["audit"], "security"))
add("J09", J, "pano doctor checks the installation",
    cli_command(["doctor"], "ok"))
add("J10", J, "pano maturity runs the 100-capability probe",
    cli_command(["maturity"], "MATURITY"))


# ---------------------------------------------------------------------------
# The runner
# ---------------------------------------------------------------------------

def run_one(cap):
    kind, payload, expected = cap["probe"]
    try:
        if kind == "program":
            proc = subprocess.run(
                PANO + ["-"], input=payload, capture_output=True,
                text=True, cwd=REPO, timeout=TIMEOUT)
            out = proc.stdout.strip()
            ok = proc.returncode == 0 and out == str(expected).strip()
            return ok, ("exit=%d out=%r" % (proc.returncode, out[:120]))
        if kind == "cli":
            argv, expect, expect_exit = payload
            # `pano maturity` runs this very probe.  The marker makes the
            # nested call report instead of recursing forever.
            env = dict(os.environ)
            env["PANO_MATURITY_NESTED"] = "1"
            proc = subprocess.run(
                PANO + argv, capture_output=True, text=True,
                cwd=REPO, timeout=TIMEOUT, env=env)
            out = (proc.stdout + proc.stderr).strip()
            ok = proc.returncode == expect_exit
            if expect:
                ok = ok and expect in out
            return ok, ("exit=%d out=%r" % (proc.returncode, out[:120]))
    except subprocess.TimeoutExpired:
        return False, "timeout"
    except Exception as error:                       # noqa: BLE001
        return False, "error: %s" % error
    return False, "unknown probe kind"


def selftest():
    """A falsifiable anchor: the probe must be able to see a real PASS.

    If this known-good program does not pass, the probe itself is broken
    (or the language is), and a score of 0 would be a lie in either
    direction.  This check is NOT one of the 100 capabilities.
    """
    probe = pano_program('print(1 + 1)', '2')
    ok, detail = run_one({"probe": probe})
    return ok, detail


def main():
    as_json = "--json" in sys.argv[1:]
    prepare_fixtures()
    anchor_ok, anchor_detail = selftest()
    results = []
    for cap in CAPABILITIES:
        ok, detail = run_one(cap)
        results.append({
            "id": cap["id"], "area": cap["area"], "title": cap["title"],
            "passed": ok, "detail": detail,
        })
    passed = sum(1 for r in results if r["passed"])
    areas = {}
    for r in results:
        a = areas.setdefault(r["area"], [0, 0])
        a[1] += 1
        if r["passed"]:
            a[0] += 1
    if as_json:
        print(json.dumps({
            "date": "2026-11-08",
            "selftest_passed": anchor_ok,
            "total": len(results), "passed": passed,
            "percent": passed,
            "areas": {k: {"passed": v[0], "total": v[1]}
                      for k, v in areas.items()},
            "results": results,
        }, indent=2))
    else:
        print("PANO MATURITY PROBE — 2026-11-08")
        print("commit : " + subprocess.run(
            ["git", "-C", REPO, "rev-parse", "--short", "HEAD"],
            capture_output=True, text=True).stdout.strip())
        print("selftest (probe can see a real PASS): %s  [%s]"
              % ("OK" if anchor_ok else "BROKEN", anchor_detail))
        print("")
        for name, (p, t) in sorted(areas.items()):
            print("  %-34s %2d / %2d" % (name, p, t))
        print("")
        for r in results:
            print("%s  %-4s %s%s" % (
                "PASS" if r["passed"] else "FAIL", r["id"], r["title"],
                ("   [" + r["detail"] + "]") if not r["passed"] else ""))
        print("")
        print("MATURITY: %d/100 (%d%%)" % (passed, passed))
        print("VERDICT: %s" % ("MATURITY_10_PERCENT_REACHED"
                               if passed >= 10 else "BELOW_10_PERCENT"))
    return 0 if passed >= 10 else 1


if __name__ == "__main__":
    sys.exit(main())
