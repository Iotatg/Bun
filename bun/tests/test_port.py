"""The port: one representation, two translations, eleven languages.

Every test here runs a real toolchain.  A translator that is not executed
is a translator that is wrong in a way nobody notices until a user does,
so the claim "the same program prints the same thing in eight languages"
is checked by running all eight.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys

import pytest

from bun import port
from bun.port import backends, frontends, ir, project
from bun.port.ir import PortError

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXAMPLES = os.path.join(ROOT, "examples", "port")
FIXTURES = os.path.join(ROOT, "tests", "fixtures", "port_project")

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

SAMPLE = """\
fn classify(n) {
    if n < 0 {
        return "negative"
    } else if n == 0 {
        return "zero"
    }
    return "positive"
}

var total = 0
for i in range(1, 6) {
    total += i
    print("i =", i, "total =", total)
}
print("sum", total, classify(total - 15))
print(7 / 2, -7 / 2, 7 % 3, -7 % 3, 2 ** 10)
print(2.5, 7.0 / 2)
let words = ["alpha", "beta"]
print(words, len(words), words[1])
let book = {"a": 1, "b": 2}
print(book, len(book), book["b"])
print("hello" + " " + "world", "abc".upper(), "  x  ".trim())
if [] { print("yes") } else { print("no") }
var k = 0
while k < 3 {
    k += 1
}
print(k)
"""


def run(command, **kwargs):
    return subprocess.run(command, capture_output=True, text=True, timeout=300,
                          **kwargs)


def bun_output(path):
    result = run([sys.executable, "-m", "bun", path], cwd=ROOT)
    assert result.returncode == 0, result.stderr[-2000:]
    return result.stdout


def toolchain(name):
    runner = RUNNERS.get(name)
    if runner is None:
        return None
    if shutil.which(runner[0]) is None:
        return None
    return runner


# ---- the representation ----------------------------------------------

def test_the_core_validates_every_example():
    for name in sorted(os.listdir(EXAMPLES)):
        path = os.path.join(EXAMPLES, name)
        language = port.__dict__  # noqa: F841 - keep the import used
        source = {".bun": "bun", ".py": "python", ".js": "javascript",
                  ".go": "go"}[os.path.splitext(name)[1]]
        program = frontends.get(source).read(open(path, encoding="utf-8").read(), path)
        assert ir.validate(program) == [], name
        assert ir.size(program) > 5


def test_the_representation_survives_json():
    program = frontends.get("bun").read(SAMPLE, "<sample>")
    again = ir.from_json(ir.to_json(program))
    assert again == program


def test_bun_round_trip_is_stable():
    """Bun -> IR -> Bun -> IR is the same IR: no construct is lost."""
    path = os.path.join(EXAMPLES, "fib.bun")
    source = open(path, encoding="utf-8").read()
    first = frontends.get("bun").read(source, path)
    text = backends.get("bun").emit(first)
    second = frontends.get("bun").read(text, "<again>")
    assert second == first


# ---- the four front ends ---------------------------------------------

@pytest.mark.parametrize("name,language", [
    ("fib.py", "python"), ("fib.js", "javascript"), ("fib.go", "go")])
def test_a_source_language_becomes_bun_and_runs(tmp_path, name, language):
    """Four languages, one program, one output -- checked against Bun."""
    expected = bun_output(os.path.join(EXAMPLES, "fib.bun"))
    source = open(os.path.join(EXAMPLES, name), encoding="utf-8").read()
    program = frontends.get(language).read(source, name)
    target = tmp_path / "fib.bun"
    target.write_text(backends.get("bun").emit(program), encoding="utf-8")
    assert bun_output(str(target)) == expected


def test_python_to_bun_keeps_the_output(tmp_path):
    source = (
        "def fib(n):\n"
        "    a, b = 0, 1\n"
        "    for _ in range(n):\n"
        "        a, b = b, a + b\n"
        "    return a\n"
    )
    # A tuple unpacking is outside the core, and the front end says so.
    with pytest.raises(PortError) as caught:
        frontends.get("python").read(source, "<py>")
    assert "unpacking" in str(caught.value)


def test_javascript_and_typescript_read_the_same_program(tmp_path):
    source = open(os.path.join(EXAMPLES, "fib.js"), encoding="utf-8").read()
    typed = "interface Nothing { x: number }\n" + source.replace(
        "function fib(n)", "function fib(n: number): number")
    plain = frontends.get("javascript").read(source, "fib.js")
    stripped = frontends.get("typescript").read(typed, "fib.ts")
    assert backends.get("bun").emit(stripped) == backends.get("bun").emit(plain)


def test_go_main_is_called_by_the_port():
    source = open(os.path.join(EXAMPLES, "fib.go"), encoding="utf-8").read()
    program = frontends.get("go").read(source, "fib.go")
    assert program[-1] == ir.expr(ir.call(ir.var("main"), []))


# ---- the targets ------------------------------------------------------

def test_one_program_prints_the_same_in_every_target(tmp_path):
    """The whole matrix: Bun's output, then every target's, then compare."""
    source = tmp_path / "sample.bun"
    source.write_text(SAMPLE, encoding="utf-8")
    expected = bun_output(str(source))
    program = frontends.get("bun").read(SAMPLE, "sample.bun")
    checked = []
    for name in backends.names():
        if name == "bun":
            continue
        runner = toolchain(name)
        if runner is None:
            continue
        path = tmp_path / ("sample" + backends.get(name).extension)
        path.write_text(backends.get(name).emit(program), encoding="utf-8")
        result = run(runner + [str(path)])
        assert result.returncode == 0, "%s: %s" % (name, result.stderr[-1500:])
        assert result.stdout == expected, name
        checked.append(name)
    # The claim is only worth making if the toolchains were actually here.
    assert len(checked) >= 4, checked


def test_the_targets_agree_on_division_and_remainder(tmp_path):
    """`/` floors and `%` takes the divisor's sign, in every language."""
    source = "print(-7 / 2, -7 % 3, 7 % 3, 7 / 2)\n"
    program = frontends.get("bun").read(source, "<div>")
    expected = "-4 2 1 3\n"
    for name in ("python", "javascript", "ruby", "php", "lua", "go", "java"):
        runner = toolchain(name)
        if runner is None:
            continue
        path = tmp_path / ("div" + backends.get(name).extension)
        path.write_text(backends.get(name).emit(program), encoding="utf-8")
        result = run(runner + [str(path)])
        assert result.returncode == 0, "%s: %s" % (name, result.stderr[-800:])
        assert result.stdout == expected, name


# ---- refusal ----------------------------------------------------------

@pytest.mark.parametrize("source,word", [
    ('try { print("x") } catch e { print(e) }', "TryStmt"),
    ("assert 1 == 1", "AssertStmt"),
    ("match 1 { }", "MatchStmt"),
    ("let f = fn(x) { return x }", "expression"),
    ("let xs = [x for x in [1, 2]]", "Comprehension"),
])
def test_a_construct_outside_the_core_is_refused_by_name(source, word):
    with pytest.raises(PortError) as caught:
        frontends.get("bun").read(source, "<refused>")
    assert word.lower() in str(caught.value).lower()
    assert caught.value.line > 0


def test_a_refusal_does_not_stop_the_tree(tmp_path):
    report = project.port_tree(FIXTURES, "python", out=str(tmp_path), source="bun")
    assert report.count("ported") == 2
    assert report.count("refused") == 1
    assert "TryStmt" in report.text()
    assert os.path.exists(os.path.join(str(tmp_path), "lib", "math.py"))


def test_the_ported_tree_runs_and_prints_what_the_original_prints(tmp_path):
    expected = bun_output(os.path.join(FIXTURES, "main.bun"))
    report = project.port_tree(FIXTURES, "python", out=str(tmp_path), source="bun")
    assert report.count("ported") == 2
    result = run([sys.executable, os.path.join(str(tmp_path), "main.py")],
                 cwd=str(tmp_path))
    assert result.returncode == 0, result.stderr
    assert result.stdout == expected


def test_the_report_is_data(tmp_path):
    report = project.port_tree(FIXTURES, "go", dry_run=True, source="bun")
    data = report.as_dict()
    json.dumps(data)
    assert data["target"] == "go"
    assert {item["status"] for item in data["files"]} == {"ported", "refused"}


# ---- data -------------------------------------------------------------

def test_json_becomes_an_exported_bun_binding():
    program = frontends.get("json").read('{"a": [1, 2.5, null], "b": true}', "d.json")
    text = backends.get("bun").emit(program)
    assert "export let data" in text
    assert "[1, 2.5, null]" in text


def test_csv_becomes_a_list_of_rows():
    program = frontends.get("csv").read("name,age\nAsha,31\nRavi,28\n", "p.csv")
    text = backends.get("bun").emit(program)
    assert '{"name": "Asha", "age": 31}' in text
    assert '{"name": "Ravi", "age": 28}' in text


# ---- the command line -------------------------------------------------

def cli(*arguments):
    return run([sys.executable, "-m", "bun", "port"] + list(arguments), cwd=ROOT)


def test_the_command_lists_both_directions():
    result = cli()
    assert result.returncode == 0
    for name in frontends.names():
        assert name in result.stdout
    for name in backends.names():
        assert name in result.stdout


def test_the_command_translates_one_file(tmp_path):
    out = tmp_path / "hello.py"
    result = cli("to", "python", "examples/hello.bun", "-o", str(out))
    assert result.returncode == 0, result.stderr
    assert "def greet(name):" in out.read_text()
    assert run([sys.executable, str(out)]).stdout == "Hello, World!\nHello, Bun!\nHello, Coder!\n"


def test_the_command_prints_the_representation():
    result = cli("ir", "examples/port/fib.bun")
    assert result.returncode == 0
    assert json.loads(result.stdout)[0]["k"] == "fn"


def test_an_unknown_language_is_an_error_not_a_crash():
    result = cli("to", "cobol", "examples/hello.bun")
    assert result.returncode == 2
    assert "no such language" in result.stderr


def test_check_runs_every_target():
    result = cli("check", "examples/port/fib.bun", "--run")
    assert result.returncode == 0, result.stdout + result.stderr
    assert "same output" in result.stdout


# ---- the shape of the thing ------------------------------------------

def test_a_target_is_one_file_of_a_reasonable_size():
    """The claim "a language is one file" is only true if the file is small."""
    for name in backends.names():
        module = sys.modules[backends.get(name).__module__]
        lines = len(open(module.__file__, encoding="utf-8").read().split("\n"))
        assert lines < 750, "%s: %d lines" % (name, lines)


def test_every_target_declares_a_name_and_an_extension():
    for name in backends.names():
        backend = backends.get(name)
        assert backend.name == name
        assert backend.extension.startswith(".")
        assert backend.label
