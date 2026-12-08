"""Generate the bun:kit modules and their tests.

Usage:
    python3 tools/kitgen/gen.py            write every module
    python3 tools/kitgen/gen.py --check    report what would change
"""
from __future__ import annotations

import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import common
from families import text_case, text_basic, units, reference, reference2, reference3, algobase, structures, strings_algo, checksums, ciphers, numbers, text_more, dates, validate, parse_cli, geom_fin


FAMILIES = [text_case, text_basic, units, reference, reference2, reference3, algobase, structures, strings_algo, checksums, ciphers, numbers, text_more, dates, validate, parse_cli, geom_fin]


def collect():
    modules = []
    for family in FAMILIES:
        modules.extend(family.modules())
    return modules


def write_aggregators(modules):
    """A tree of import-only files, and one runner per directory.

    `all.bun` only imports, so a directory can be composed into a bigger
    one without running anything. `run.bun` imports the directory and runs
    it, which is what a person calls.
    """
    dirs = {}
    for module in modules:
        directory = os.path.dirname(module.path)
        while True:
            dirs.setdefault(directory, {"modules": [], "subdirs": set()})
            if directory == "":
                break
            parent = os.path.dirname(directory)
            dirs.setdefault(parent, {"modules": [], "subdirs": set()})
            dirs[parent]["subdirs"].add(directory)
            directory = parent
    for module in modules:
        dirs[os.path.dirname(module.path)]["modules"].append(module)

    for directory, entry in sorted(dirs.items()):
        lines = [
            "// tests/kit/%s/all.bun — everything below this directory." % (directory or "."),
            "",
        ]
        for sub in sorted(entry["subdirs"]):
            alias = re.sub(r"[^a-z0-9_]", "_", sub) + "_tree"
            lines.append('import "./%s/all" as %s' % (os.path.basename(sub), alias))
        for module in sorted(entry["modules"], key=lambda m: m.path):
            alias = re.sub(r"[^a-z0-9_]", "_", module.path) + "_mod"
            lines.append('import "./%s/all" as %s' % (os.path.basename(module.path), alias))
        # A directory of tests that the generator did not write — the cases
        # for a hand-written module inside a generated family — still has to
        # be imported, or its cases never run. The directory is the source of
        # truth here, not the module list.
        here = os.path.join(common.TESTS, directory)
        generated = {os.path.basename(sub) for sub in entry["subdirs"]}
        generated |= {os.path.basename(module.path) for module in entry["modules"]}
        if os.path.isdir(here):
            for name in sorted(os.listdir(here)):
                full = os.path.join(here, name)
                if name in generated or not os.path.isdir(full):
                    continue
                if not os.path.exists(os.path.join(full, "all.bun")):
                    continue
                # The alias cannot start with a digit: a family has a module
                # called `7z` and a status code is a number.
                alias = "d_" + re.sub(r"[^a-z0-9_]", "_", name) + "_tree"
                lines.append('import "./%s/all" as %s' % (name, alias))
        if directory == "":
            # The hand-written tests at the top of the directory are part of
            # the suite too: the modules they cover (`strings`, `json`,
            # `path`, `server`) are the ones a program imports by hand.
            extra = sorted(name for name in os.listdir(common.TESTS)
                           if name.endswith("_test.bun"))
            for name in extra:
                alias = re.sub(r"[^a-z0-9_]", "_", name[:-9]) + "_cases"
                lines.append('import "./%s" as %s' % (name[:-4], alias))
        lines.append("")
        target = os.path.join(common.TESTS, directory, "all.bun")
        common.write_if_changed(target, "\n".join(lines))

        run = [
            "// tests/kit/%s/run.bun — run this directory." % (directory or "."),
            "",
            'import "bun:kit/test" as t',
            'import "./all" as cases',
            "",
            "var filter = null",
            "let argv = args()",
            "if len(argv) > 0 { filter = argv[0] }",
            "exit(t.run(filter))",
            "",
        ]
        common.write_if_changed(os.path.join(common.TESTS, directory, "run.bun"), "\n".join(run))


def main(argv):
    check = "--check" in argv
    modules = collect()
    changed = 0
    for module in modules:
        for path, text in common.render(module):
            if check:
                old = None
                if os.path.exists(path):
                    with open(path, "r", encoding="utf-8") as handle:
                        old = handle.read()
                if old != text:
                    changed += 1
                    print("would write", path)
            else:
                if common.write_if_changed(path, text):
                    changed += 1
    if not check:
        write_aggregators(modules)
    print("%d module(s), %d file(s) changed" % (len(modules), changed))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
