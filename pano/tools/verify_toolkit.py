"""The verifier of the toolkit.

Every check runs a real command and reads its real output: the suite is
run, `pano kit` is asked what it holds, a program is compiled and executed
on more than one engine, and the index is compared with the directory.
Nothing here trusts the generator, the index or the suite to describe
itself.

    python3 tools/verify_toolkit.py

The last line is the verdict, the way the other verifiers of the project
end.
"""

import os
import re
import subprocess
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from pano.lexer import Lexer          # noqa: E402
from pano.parser import Parser        # noqa: E402
from pano.compiler import Compiler    # noqa: E402

KIT = os.path.join(ROOT, "lib", "pano", "kit")

PASSED = []
FAILED = []


def check(name, condition, detail=""):
    if condition:
        PASSED.append(name)
        print("PASS  %s" % name)
    else:
        FAILED.append(name)
        print("FAIL  %s%s" % (name, ("  (%s)" % detail) if detail else ""))


def pano(*args, timeout=600):
    return subprocess.run([sys.executable, "-m", "pano"] + list(args),
                          cwd=ROOT, capture_output=True, text=True,
                          timeout=timeout)


def modules():
    found = []
    for dirpath, _dirnames, filenames in os.walk(KIT):
        for name in filenames:
            if name.endswith(".pn"):
                found.append(os.path.relpath(os.path.join(dirpath, name), KIT))
    return sorted(found)


def main():
    print("PANO 0.11.0 — TOOLKIT VERIFIER")
    print("date: %s" % time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
    print("")

    version = pano("version", "--short").stdout.strip()
    check("the version is at least 0.11.0", version >= "0.11.0", version)

    files = modules()
    check("the toolkit has 1016 modules", len(files) == 1016, str(len(files)))

    with open(os.path.join(ROOT, "lib", "pano", "kit.pn"), encoding="utf-8") as handle:
        index = handle.read()
    check("the index imports nothing", "import " not in index)

    named_block = index.split("export let MODULES = [", 1)[1].split("]", 1)[0]
    named = re.findall(r'"name": "([a-z_0-9]+)"', named_block)
    check("the index names 18 modules", len(named) == 18, str(len(named)))
    on_disk = sorted(name[:-3] for name in os.listdir(KIT) if name.endswith(".pn"))
    check("every named module is a file", sorted(named) == on_disk)

    families = dict(
        (name, int(count)) for name, count in re.findall(
            r'\{"name": "([a-z_0-9]+)", "summary": "[^"]*", "modules": (\d+)\}', index))
    check("the index names 24 families", len(families) == 24, str(len(families)))
    directories = sorted(name for name in os.listdir(KIT)
                         if os.path.isdir(os.path.join(KIT, name)))
    check("every family is a directory", sorted(families) == directories)
    wrong = []
    for family, count in families.items():
        here = [path for path in files if path.startswith(family + os.sep)]
        if len(here) != count:
            wrong.append("%s: %d != %d" % (family, len(here), count))
    check("every family count is the number of files", wrong == [], "; ".join(wrong))

    total = len(named) + sum(families.values())
    check("the two layers add up to the directory", total == len(files),
          "%d vs %d" % (total, len(files)))

    # ---- every module is a module ------------------------------------
    bad_head = []
    bad_exports = []
    unparsed = []
    for path in files:
        full = os.path.join(KIT, path)
        with open(full, encoding="utf-8") as handle:
            text = handle.read()
        module = path[:-3]
        first = text.split("\n", 1)[0]
        if not first.startswith("// pano:kit/" + module) or "\u2014" not in first:
            bad_head.append(module)
        if "export fn " not in text and "export let " not in text:
            bad_exports.append(module)
        try:
            program = Parser(Lexer(text).tokenize()).parse()
            Compiler(full, text).compile_program(program)
        except Exception as error:            # noqa: BLE001 - the point is the failure
            unparsed.append("%s: %s" % (module, error))
    check("every module opens with its name", bad_head == [], ", ".join(bad_head[:3]))
    check("every module exports something", bad_exports == [],
          ", ".join(bad_exports[:3]))
    check("every module compiles", unparsed == [], "; ".join(unparsed[:2]))

    # ---- every test directory is reachable ----------------------------
    tests_root = os.path.join(ROOT, "tests", "kit")
    orphans = []
    for dirpath, _dirnames, filenames in os.walk(tests_root):
        if dirpath == tests_root or "all.pn" not in filenames:
            continue
        parent = os.path.dirname(dirpath)
        parent_all = os.path.join(parent, "all.pn")
        wanted = '"./%s/all"' % os.path.basename(dirpath)
        if not os.path.exists(parent_all):
            orphans.append(os.path.relpath(dirpath, tests_root) + " (no parent all.pn)")
            continue
        with open(parent_all, encoding="utf-8") as handle:
            if wanted not in handle.read():
                orphans.append(os.path.relpath(dirpath, tests_root))
    check("no test directory is orphaned", orphans == [], ", ".join(orphans[:3]))

    # ---- the suite ----------------------------------------------------
    started = time.perf_counter()
    suite = pano("tests/kit/run.pn", timeout=900)
    elapsed = time.perf_counter() - started
    passed = re.search(r"# pass (\d+)", suite.stdout)
    failed = re.search(r"# pass \d+, fail (\d+)", suite.stdout)
    check("the suite runs", suite.returncode == 0, suite.stderr[-200:])
    check("the suite passes", failed is not None and int(failed.group(1)) == 0)
    check("the suite has more than 4000 cases",
          passed is not None and int(passed.group(1)) > 4000,
          passed.group(1) if passed else "?")
    check("the suite finishes in under two minutes", elapsed < 120,
          "%.1fs" % elapsed)

    filtered = pano("tests/kit/run.pn", "npv", timeout=300)
    check("a filter selects fewer cases",
          filtered.stdout.count("ok ") < suite.stdout.count("ok "))

    # ---- the command line ---------------------------------------------
    listing = pano("kit")
    check("`pano kit` exits zero", listing.returncode == 0)
    check("`pano kit` prints the named modules", "18 modules," in listing.stdout)
    check("`pano kit` prints the families", "24 families," in listing.stdout)
    check("`pano kit` prints the total", "the toolkit: 1016 modules" in listing.stdout)

    family = pano("kit", "geom")
    check("`pano kit geom` lists a family",
          family.returncode == 0 and "geom/point" in family.stdout
          and "15 modules in geom" in family.stdout)

    one = pano("kit", "geom/point")
    check("`pano kit geom/point` shows one module",
          one.returncode == 0 and "distance, manhattan, chebyshev" in one.stdout)

    unknown = pano("kit", "no_such_module")
    check("`pano kit` refuses an unknown name", unknown.returncode == 2)

    demo = pano("kit", "demo")
    check("`pano kit demo` runs", demo.returncode == 0, demo.stderr[-200:])

    # ---- a program that uses it ---------------------------------------
    directory = tempfile.mkdtemp(prefix="pano-kit-verify-")
    try:
        source = os.path.join(directory, "app.pn")
        with open(source, "w", encoding="utf-8") as handle:
            handle.write(
                'import "pano:kit/path" as path\n'
                'import "pano:kit/json" as json\n'
                'import "pano:kit/geom/point" as point\n'
                'import "pano:kit/finance/npv" as npv\n'
                'import "pano:kit/units/mass/kilogram" as kg\n'
                '\n'
                'print(path.join_paths("a", "b"))\n'
                'print(json.encode({"ok": true}))\n'
                'print(point.distance(0, 0, 3, 4))\n'
                'print(npv.of(0.0, [0, 110]))\n'
                'print(kg.from_base(kg.to_base(2.5)))\n')
        machine = pano(source)
        expected = "a/b\n{\"ok\":true}\n5.0\n110.0\n2.5\n"
        check("a program imports five modules and runs",
              machine.returncode == 0, machine.stderr[-300:])
        check("the answers are the answers", machine.stdout == expected,
              machine.stdout.replace("\n", "|"))

        tree = pano("--engine", "tree", source)
        register = pano("--engine", "register", source)
        check("the tree engine agrees", tree.stdout == machine.stdout)
        check("the register engine agrees", register.stdout == machine.stdout)

        checked = pano("check", source)
        check("`pano check` accepts a program that uses the toolkit",
              checked.returncode == 0, checked.stderr[-200:])

        with open(os.path.join(ROOT, "docs", "reference", "toolkit.md"),
                  encoding="utf-8") as handle:
            page = handle.read()
        for phrase in ("1016 modules", "pano kit", "Daylight saving",
                       "Adding a module", "integer division"):
            check("the toolkit page mentions %r" % phrase, phrase in page)
    finally:
        import shutil
        shutil.rmtree(directory, ignore_errors=True)

    total_checks = len(PASSED) + len(FAILED)
    print("")
    print("TOOLKIT VERIFIER: %d/%d checks passed" % (len(PASSED), total_checks))
    if FAILED:
        print("VERDICT: TOOLKIT_FAILED")
        return 1
    print("VERDICT: TOOLKIT_VERIFIED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
