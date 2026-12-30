"""`pano port` -- the command line over the two translations.

    pano port                        the languages, both directions
    pano port to python app.pn      Pano  -> Python
    pano port from python app.py     Python -> Pano
    pano port ir app.pn             the representation in the middle
    pano port repo src --to go       a whole tree, with a report
    pano port check app.pn --run    translate to every target and run it
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys

from . import backends, frontends, ir, project
from .ir import PortError

RUNNERS = {
    "python": ["python3"],
    "javascript": ["node"],
    "typescript": ["node", "--experimental-strip-types"],
    "ruby": ["ruby"],
    "php": ["php"],
    "lua": ["lua"],
    "go": ["go", "run"],
    "java": ["java"],
}


def main(argv):
    if not argv or argv[0] in ("list", "ls", "help", "--help", "-h"):
        return listing()
    command = argv[0]
    if command == "to":
        return one_way(argv[1:], direction="to")
    if command == "from":
        return one_way(argv[1:], direction="from")
    if command == "ir":
        return show_ir(argv[1:])
    if command == "repo":
        return repo(argv[1:])
    if command == "check":
        return check(argv[1:])
    print("error: no port command '%s'" % command, file=sys.stderr)
    print("commands: list, to, from, ir, repo, check", file=sys.stderr)
    return 2


# ---- list -------------------------------------------------------------

def listing():
    print("pano port -- read a program in one language, write it in another")
    print()
    print("from (source language)      reads")
    print("--------------------------  ------------------------------------------")
    for name in frontends.names():
        print("%-26s  %s" % (name, _source_note(name)))
    print()
    print("to (target language)        writes          runtime checked")
    print("--------------------------  --------------  ---------------")
    for name in backends.names():
        backend = backends.get(name)
        runner = RUNNERS.get(name)
        print("%-26s  %-14s  %s" % (name, backend.extension,
                                    " ".join(runner) if runner else "-"))
    print()
    print("a language is one file on either side: pano/port/frontends/<name>.py")
    print("or pano/port/backends/<name>.py.  `pano port check app.pn --run` runs")
    print("the same program in every target that has a toolchain here.")
    return 0


def _source_note(name):
    return {
        "pano": "Pano, through Pano's own parser",
        "python": "Python 3, through the `ast` module",
        "javascript": "JavaScript: functions, control flow, calls, literals",
        "typescript": "TypeScript, with the annotations dropped first",
        "go": "Go: funcs, control flow, fmt.Println, typed literals",
        "json": "JSON, as a Pano data module",
        "csv": "CSV, as a Pano list of dictionaries",
    }.get(name, "")


# ---- one file ---------------------------------------------------------

def one_way(argv, direction):
    if len(argv) < 2:
        print("usage: pano port %s <language> <file> [-o out]" % direction,
              file=sys.stderr)
        return 2
    language, path = argv[0], argv[1]
    out = None
    if "-o" in argv:
        out = argv[argv.index("-o") + 1]
    try:
        if direction == "to":
            source = _guess_source(path)
            target = language
        else:
            source = language
            target = "pano"
        with open(path, encoding="utf-8") as handle:
            text = handle.read()
        program = frontends.get(source).read(text, path)
        output = backends.get(target).emit(program, {"header": True})
    except KeyError as error:
        print("error: no such language %s" % error, file=sys.stderr)
        return 2
    except PortError as error:
        print("error: %s" % error, file=sys.stderr)
        if error.construct:
            print("       refused construct: %s" % error.construct, file=sys.stderr)
        return 1
    if out:
        with open(out, "w", encoding="utf-8") as handle:
            handle.write(output)
        print("%s -> %s (%d lines)" % (path, out, output.count("\n")))
    else:
        sys.stdout.write(output)
    return 0


def _guess_source(path):
    extension = os.path.splitext(path)[1].lower()
    return {".pn": "pano", ".py": "python", ".js": "javascript",
            ".mjs": "javascript", ".ts": "typescript", ".go": "go",
            ".json": "json", ".csv": "csv"}.get(extension, "pano")


def show_ir(argv):
    if not argv:
        print("usage: pano port ir <file> [--from lang]", file=sys.stderr)
        return 2
    path = argv[0]
    source = "pano"
    if "--from" in argv:
        source = argv[argv.index("--from") + 1]
    else:
        source = _guess_source(path)
    with open(path, encoding="utf-8") as handle:
        text = handle.read()
    try:
        program = frontends.get(source).read(text, path)
    except PortError as error:
        print("error: %s" % error, file=sys.stderr)
        return 1
    problems = ir.validate(program)
    print(ir.to_json(program))
    print("", file=sys.stderr)
    print("%d statements, %d nodes, %d kinds"
          % (len(program), ir.size(program), len(ir.count_kinds(program))),
          file=sys.stderr)
    if problems:
        print("INVALID: " + problems[0], file=sys.stderr)
        return 1
    return 0


# ---- a tree -----------------------------------------------------------

def repo(argv):
    if not argv:
        print("usage: pano port repo <dir> --to <language> [--out dir] [--from lang]",
              file=sys.stderr)
        return 2
    root = argv[0]
    target = "python"
    source = None
    out = None
    if "--to" in argv:
        target = argv[argv.index("--to") + 1]
    if "--from" in argv:
        source = argv[argv.index("--from") + 1]
    if "--out" in argv:
        out = argv[argv.index("--out") + 1]
    if not os.path.isdir(root):
        print("error: %s is not a directory" % root, file=sys.stderr)
        return 2
    if source is None:
        source = "pano" if any(name.endswith(".pn") for name in os.listdir(root)) else "python"
    if "--lower-async" in argv:
        frontends.get(source).lower_async(True)
    try:
        report = project.port_tree(root, target, out=out, source=source)
    except KeyError as error:
        print("error: no such language %s" % error, file=sys.stderr)
        return 2
    sys.stdout.write(report.text())
    return 0 if report.count("refused") == 0 else 1


# ---- every target -----------------------------------------------------

def check(argv):
    if not argv:
        print("usage: pano port check <file> [--run] [--from lang]", file=sys.stderr)
        return 2
    path = argv[0]
    run = "--run" in argv
    source = "pano"
    if "--from" in argv:
        source = argv[argv.index("--from") + 1]
    else:
        source = _guess_source(path)
    with open(path, encoding="utf-8") as handle:
        text = handle.read()
    try:
        program = frontends.get(source).read(text, path)
    except PortError as error:
        print("error: %s" % error, file=sys.stderr)
        return 1
    problems = ir.validate(program)
    if problems:
        print("error: %s" % problems[0], file=sys.stderr)
        return 1

    expected = None
    if run:
        if source == "pano":
            result = subprocess.run([sys.executable, "-m", "pano", path],
                                    capture_output=True, text=True)
            if result.returncode != 0:
                print("error: the Pano program does not run: %s"
                      % result.stderr.strip().splitlines()[-1], file=sys.stderr)
                return 1
            expected = result.stdout

    print("%-12s  %-9s  %-14s  %s" % ("target", "lines", "toolchain", "result"))
    print("%-12s  %-9s  %-14s  %s" % ("-" * 12, "-" * 9, "-" * 14, "-" * 20))
    failures = 0
    for name in backends.names():
        backend = backends.get(name)
        output = backend.emit(program, {"header": True})
        lines = output.count("\n")
        runner = RUNNERS.get(name)
        tool = runner[0] if runner else None
        if not run:
            print("%-12s  %-9d  %-14s  %s" % (name, lines, tool or "-",
                                              "translated"))
            continue
        if name == "pano":
            print("%-12s  %-9d  %-14s  %s" % (name, lines, "pano", "reference"))
            continue
        if tool is None or shutil.which(tool) is None:
            print("%-12s  %-9d  %-14s  %s" % (name, lines, tool or "-", "no toolchain"))
            continue
        if expected is None:
            print("%-12s  %-9d  %-14s  %s" % (name, lines, tool, "not run"))
            continue
        directory = _scratch()
        target_path = os.path.join(directory, "check" + backend.extension)
        with open(target_path, "w", encoding="utf-8") as handle:
            handle.write(output)
        try:
            result = subprocess.run(runner + [target_path], capture_output=True,
                                    text=True, timeout=180)
        except subprocess.TimeoutExpired:
            print("%-12s  %-9d  %-14s  %s" % (name, lines, tool, "timeout"))
            failures += 1
            continue
        if result.returncode != 0:
            first = (result.stderr.strip().splitlines() or [""])[0]
            print("%-12s  %-9d  %-14s  %s" % (name, lines, tool,
                                              "error: " + first[:60]))
            failures += 1
        elif result.stdout == expected:
            print("%-12s  %-9d  %-14s  %s" % (name, lines, tool, "same output"))
        else:
            print("%-12s  %-9d  %-14s  %s" % (name, lines, tool, "DIFFERENT output"))
            failures += 1
    return 0 if failures == 0 else 1


def _scratch():
    import tempfile

    return tempfile.mkdtemp(prefix="pano-port-")
