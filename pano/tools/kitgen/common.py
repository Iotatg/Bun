"""Shared plumbing for the pano:kit generator.

Every family emits Module objects; this file turns them into the two files a
module owns (the implementation and its test) and keeps the output stable, so
running the generator twice produces the same bytes.
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from typing import List


ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
KIT = os.path.join(ROOT, "lib", "pano", "kit")
TESTS = os.path.join(ROOT, "tests", "kit")


@dataclass
class Module:
    path: str                 # e.g. "text/case/camel"
    summary: str              # one line, used in the header and the index
    doc: str                  # the comment block under the summary
    code: str                 # implementation body, already indented
    tests: List[str] = field(default_factory=list)  # test case sources
    suite: str = ""           # defaults to the path

    @property
    def file(self) -> str:
        return os.path.join(KIT, self.path + ".pn")

    @property
    def test_file(self) -> str:
        return os.path.join(TESTS, self.path + "_test.pn")

    def header(self) -> str:
        lines = ["// pano:kit/%s — %s" % (self.path, self.summary), "//"]
        for line in self.doc.strip().splitlines():
            lines.append(("// " + line).rstrip())
        lines.append("")
        return "\n".join(lines)


def ensure_dir(path: str) -> None:
    os.makedirs(path, exist_ok=True)


def write_if_changed(path: str, text: str) -> bool:
    ensure_dir(os.path.dirname(path))
    old = None
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as handle:
            old = handle.read()
    if old == text:
        return False
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)
    return True


def pano_string(text: str) -> str:
    """A Pano string literal for `text`."""
    out = ['"']
    for ch in text:
        if ch == "\\":
            out.append("\\\\")
        elif ch == '"':
            out.append('\\"')
        elif ch == "\n":
            out.append("\\n")
        elif ch == "\t":
            out.append("\\t")
        elif ch == "\r":
            out.append("\\r")
        else:
            out.append(ch)
    out.append('"')
    return "".join(out)


def module_alias(path: str) -> str:
    return re.sub(r"[^a-z0-9_]", "_", path.split("/")[-1])


def group_tests(module: Module):
    """Cases grouped by the first export they call, so each export gets its
    own test file and a failure names the function before it names the case."""
    groups = {}
    for item in module.tests:
        found = re.search(r"\bm\.([a-zA-Z_][a-zA-Z0-9_]*)\(", item)
        key = found.group(1) if found else "misc"
        groups.setdefault(key, []).append(item)
    return groups


def render(module: Module):
    """Every file a module owns: the implementation, one test file per
    export that has cases, and the file that runs them together."""
    body = module.code.rstrip() + "\n"
    impl = module.header() + body
    suite = module.suite or module.path
    files = [(module.file, impl)]

    groups = group_tests(module)
    test_names = []
    for name in sorted(groups):
        filename = name + "_test.pn"
        test_names.append((name, filename))
        lines = [
            "// tests/kit/%s/%s — the %s cases for pano:kit/%s" % (module.path, filename, name, module.path),
            "",
            'import "pano:kit/test" as t',
            'import "pano:kit/%s" as m' % module.path,
            "",
            "t.suite(%s)" % pano_string(suite + " / " + name),
            "",
        ]
        for item in groups[name]:
            lines.append(item.rstrip())
            lines.append("")
        files.append((os.path.join(TESTS, module.path, filename), "\n".join(lines).rstrip() + "\n"))

    runner = [
        "// tests/kit/%s/all.pn — imports every case for pano:kit/%s" % (module.path, module.path),
        "",
    ]
    for name, filename in test_names:
        runner.append('import "./%s" as %s' % (filename[:-3], name + "_cases"))
    runner.append("")
    files.append((os.path.join(TESTS, module.path, "all.pn"), "\n".join(runner)))
    return files


def case(name: str, *body: str, alias: str = "") -> str:
    """One t.test block. `body` lines are Pano statements."""
    inner = "\n".join("    " + line for line in body)
    return 't.test(%s, fn() {\n%s\n})' % (pano_string(name), inner)


def eq(expr: str, expected: str) -> str:
    return "t.eq(%s, %s)" % (expr, expected)


def check(expr: str) -> str:
    return "t.is_true(%s)" % expr


def raises(expr: str) -> str:
    return "t.raises(fn() { %s })" % expr
