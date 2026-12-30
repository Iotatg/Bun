"""The verifier of the production path.

Every check runs a real command and reads its real output. Nothing here
trusts the build: the binary is built, the source is deleted, and the
binary is asked to do the work again.

    python3 tools/verify_production.py

The last line is the verdict, the way the other verifiers of the project
end.
"""

import os
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

PASSED = []
FAILED = []


def check(name, condition, detail=""):
    if condition:
        PASSED.append(name)
        print("PASS  %s" % name)
    else:
        FAILED.append(name)
        print("FAIL  %s%s" % (name, ("  (%s)" % detail) if detail else ""))


def pano(*args, stdin=None, timeout=120):
    return subprocess.run([sys.executable, "-m", "pano"] + list(args),
                          cwd=ROOT, capture_output=True, text=True,
                          input=stdin, timeout=timeout)


def build(directory, source, name="app", extra=()):
    path = os.path.join(directory, name + ".pn")
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(source)
    binary = os.path.join(directory, name)
    result = pano("build", path, "-o", binary, *extra)
    return binary, path, result


def run(binary, args=(), stdin=""):
    return subprocess.run([binary] + list(args), input=stdin,
                          capture_output=True, text=True, timeout=60)


def main():
    print("PANO 0.10.0 — PRODUCTION PATH VERIFIER")
    print("date: %s" % time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
    print("")

    version = pano("version", "--short").stdout.strip()
    check("the version is at least 0.10.0", version >= "0.10.0", version)

    help_text = pano("--help").stdout
    check("the command line lists `pano build`", "pano build" in help_text)

    directory = tempfile.mkdtemp(prefix="pano-verify-")
    try:
        binary, source, result = build(directory, 'print("hello")\n')
        check("a program builds", result.returncode == 0, result.stderr.strip())
        check("the binary exists and is executable",
              os.path.isfile(binary) and os.access(binary, os.X_OK))
        check("the binary is one file under a megabyte",
              os.path.getsize(binary) < 1024 * 1024,
              "%d bytes" % os.path.getsize(binary))
        check("the binary prints what the machine prints",
              run(binary).stdout == pano(source).stdout)

        os.remove(source)
        check("the binary runs after the source is gone",
              run(binary).stdout == "hello\n")

        binary, _, _ = build(directory, "print(args())\n", name="args")
        check("the arguments reach the binary",
              run(binary, ["one", "two"]).stdout == "[one, two]\n")

        binary, _, _ = build(directory,
                             'let name = input("? ")\nprint(name.upper())\n',
                             name="input")
        check("the binary reads standard input",
              run(binary, stdin="ravi\n").stdout == "? RAVI\n")

        binary, _, _ = build(directory, "exit(7)\n", name="exit")
        check("the binary keeps the exit status", run(binary).returncode == 7)

        source = 'let t = "नमस्ते"\nprint(len(t))\nprint(t[0])\nprint(t[1:4])\n'
        binary, path, _ = build(directory, source, name="utf8")
        native = run(binary).stdout
        machine = pano(path).stdout
        check("a string is counted in characters", native.splitlines()[0] == "6")
        check("the two paths agree on UTF-8", native == machine,
              "%r vs %r" % (native, machine))

        source = '''
print(index_of("hello world", "world"))
print(starts_with("hello", "he"))
print(ends_with("hello", "lo"))
print(trim("  pad  "))
print(upper("abc") + lower("DEF"))
print(replace("a-b", "-", "+"))
print(split("a,b", ","))
print(substring("abcdef", 2, 4))
print(join(["a", "b"], "-"))
'''
        binary, path, _ = build(directory, source, name="strings")
        check("the string builtins agree with the machine",
              run(binary).stdout == pano(path).stdout)

        binary, _, _ = build(directory,
                             'fn f() { throw "boom" }\nf()\n', name="boom")
        result = run(binary)
        check("an error in a binary exits non-zero", result.returncode != 0)
        check("an error in a binary says why", "boom" in result.stdout + result.stderr)

        _, _, result = build(directory, 'print(json_stringify({"a": 1}))\n',
                             name="refused")
        check("the build refuses a builtin it does not have",
              result.returncode == 1 and "json_stringify" in result.stderr)

        _, _, result = build(directory, "fn f( {\n", name="syntax")
        check("the build refuses a syntax error",
              result.returncode == 1 and "error:" in result.stderr)

        # the native path must be faster than the machine, or the point is lost
        loop = '''
var total = 0
var i = 0
while i < 200000 {
    total = total + i
    i = i + 1
}
print(total)
'''
        binary, path, _ = build(directory, loop, name="loop")
        started = time.perf_counter()
        native_out = run(binary).stdout
        native_time = time.perf_counter() - started
        started = time.perf_counter()
        machine_out = pano(path).stdout
        machine_time = time.perf_counter() - started
        check("the binary and the machine agree on a loop",
              native_out == machine_out)
        check("the binary is faster than the machine",
              native_time < machine_time,
              "%.3fs vs %.3fs" % (native_time, machine_time))

        docs = os.path.join(ROOT, "docs", "reference", "production.md")
        text = open(docs, encoding="utf-8").read()
        for phrase in ("pano build", "UTF-8", "package registry", "1.0"):
            check("the production page mentions %r" % phrase, phrase in text)
    finally:
        shutil.rmtree(directory, ignore_errors=True)

    total = len(PASSED) + len(FAILED)
    print("")
    print("PRODUCTION VERIFIER: %d/%d checks passed" % (len(PASSED), total))
    if FAILED:
        print("VERDICT: PRODUCTION_PATH_FAILED")
        return 1
    print("VERDICT: PRODUCTION_PATH_VERIFIED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
