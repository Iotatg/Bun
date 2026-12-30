"""The workload benchmark of the language.

`tools/bench.py` measures the start of the runtime. This one measures
the work: five programs, each small enough to read and shaped like the
work a program actually does — calls, arithmetic in a loop, strings,
dicts, and a recursive function. Each is run by the three engines of the
language and, for scale, by CPython.

    python3 tools/bench_workloads.py
    python3 tools/bench_workloads.py --json
    python3 tools/bench_workloads.py --repeats=3

The numbers are wall clock around a subprocess, so they include the
start of the runtime. That is on purpose: a program that takes fifty
milliseconds to start is slow no matter how fast its loop is. The native
column builds the binary once and then runs it, which is what a
deployment does.
"""

import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

PROGRAMS = [
    ("fib(24)", """
fn fib(n) {
    if n < 2 {
        return n
    }
    return fib(n - 1) + fib(n - 2)
}
print(fib(24))
""", """
def fib(n):
    if n < 2:
        return n
    return fib(n - 1) + fib(n - 2)
print(fib(24))
"""),
    ("loop 1M", """
var total = 0
var i = 0
while i < 1000000 {
    total = total + i
    i = i + 1
}
print(total)
""", """
total = 0
i = 0
while i < 1000000:
    total = total + i
    i = i + 1
print(total)
"""),
    ("calls 200k", """
fn add(a, b) {
    return a + b
}
var total = 0
var i = 0
while i < 200000 {
    total = add(total, i)
    i = i + 1
}
print(total)
""", """
def add(a, b):
    return a + b
total = 0
i = 0
while i < 200000:
    total = add(total, i)
    i = i + 1
print(total)
"""),
    ("strings 100k", """
var parts = []
var i = 0
while i < 100000 {
    parts.push("piece")
    i = i + 1
}
print(len(join(parts, "")))
""", """
parts = []
i = 0
while i < 100000:
    parts.append("piece")
    i = i + 1
print(len("".join(parts)))
"""),
    ("dict 100k", """
var table = {}
var i = 0
while i < 100000 {
    table[str(i)] = i
    i = i + 1
}
var total = 0
var k = 0
while k < 100000 {
    total = total + table[str(k)]
    k = k + 1
}
print(total)
""", """
table = {}
i = 0
while i < 100000:
    table[str(i)] = i
    i = i + 1
total = 0
k = 0
while k < 100000:
    total = total + table[str(k)]
    k = k + 1
print(total)
"""),
]


def _time(command, repeats=1):
    best = None
    for _ in range(repeats):
        started = time.perf_counter()
        result = subprocess.run(command, capture_output=True, text=True,
                                cwd=ROOT)
        elapsed = time.perf_counter() - started
        if result.returncode != 0:
            raise RuntimeError("command failed: %s\n%s"
                               % (" ".join(command), result.stderr))
        if best is None or elapsed < best:
            best = elapsed
    return best


def _write(directory, name, text):
    path = os.path.join(directory, name)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)
    return path


def _build_native(path):
    from pano.cli import main as pano_main
    target = path[:-3]
    with contextlib.redirect_stdout(io.StringIO()):
        status = pano_main(["build", path, "-o", target])
    if status != 0:
        raise RuntimeError("the native build failed for %s" % path)
    return target


def run(repeats=1):
    rows = []
    with tempfile.TemporaryDirectory(prefix="pano-bench-") as directory:
        for index, (label, pano_source, python_source) in enumerate(PROGRAMS):
            pano_path = _write(directory, "program%d.pn" % index, pano_source)
            python_path = _write(directory, "program%d.py" % index,
                                 python_source)
            row = {"workload": label}
            row["vm"] = _time([sys.executable, "-m", "pano", pano_path],
                              repeats=repeats)
            row["register"] = _time(
                [sys.executable, "-m", "pano", "--engine", "register", pano_path],
                repeats=repeats)
            native = _build_native(pano_path)
            row["native"] = _time([native], repeats=repeats)
            row["python"] = _time([sys.executable, python_path],
                                  repeats=repeats)
            rows.append(row)
            print("  %-14s vm %7.0f ms   register %7.0f ms   native %7.0f ms"
                  "   python %7.0f ms"
                  % (label, row["vm"] * 1000, row["register"] * 1000,
                     row["native"] * 1000, row["python"] * 1000),
                  flush=True)
    return rows


def main(argv):
    as_json = "--json" in argv
    repeats = 1
    for item in argv:
        if item.startswith("--repeats="):
            repeats = int(item.split("=", 1)[1])
    if not as_json:
        print("PANO WORKLOAD BENCHMARK")
        print("date: %s" % time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
        print("")
    rows = run(repeats=repeats)
    if as_json:
        print(json.dumps({"workloads": rows}, indent=2))
        return 0
    total = {key: sum(row[key] for row in rows)
             for key in ("vm", "register", "native", "python")}
    print("")
    print("  %-14s vm %7.0f ms   register %7.0f ms   native %7.0f ms"
          "   python %7.0f ms"
          % ("total", total["vm"] * 1000, total["register"] * 1000,
             total["native"] * 1000, total["python"] * 1000))
    print("")
    print("  native is %.1fx the virtual machine and %.1fx CPython"
          % (total["vm"] / total["native"], total["python"] / total["native"]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
