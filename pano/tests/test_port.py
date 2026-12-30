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

from pano import port
from pano.port import backends, frontends, ir, project
from pano.port.ir import PortError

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


def pano_output(path):
    result = run([sys.executable, "-m", "pano", path], cwd=ROOT)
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
        source = {".pn": "pano", ".py": "python", ".js": "javascript",
                  ".go": "go"}[os.path.splitext(name)[1]]
        program = frontends.get(source).read(open(path, encoding="utf-8").read(), path)
        assert ir.validate(program) == [], name
        assert ir.size(program) > 5


def test_the_representation_survives_json():
    program = frontends.get("pano").read(SAMPLE, "<sample>")
    again = ir.from_json(ir.to_json(program))
    assert again == program


def test_pano_round_trip_is_stable():
    """Pano -> IR -> Pano -> IR is the same IR: no construct is lost."""
    path = os.path.join(EXAMPLES, "fib.pn")
    source = open(path, encoding="utf-8").read()
    first = frontends.get("pano").read(source, path)
    text = backends.get("pano").emit(first)
    second = frontends.get("pano").read(text, "<again>")
    assert second == first


# ---- the four front ends ---------------------------------------------

@pytest.mark.parametrize("name,language", [
    ("fib.py", "python"), ("fib.js", "javascript"), ("fib.go", "go")])
def test_a_source_language_becomes_pano_and_runs(tmp_path, name, language):
    """Four languages, one program, one output -- checked against Pano."""
    expected = pano_output(os.path.join(EXAMPLES, "fib.pn"))
    source = open(os.path.join(EXAMPLES, name), encoding="utf-8").read()
    program = frontends.get(language).read(source, name)
    target = tmp_path / "fib.pn"
    target.write_text(backends.get("pano").emit(program), encoding="utf-8")
    assert pano_output(str(target)) == expected


def test_python_to_pano_keeps_the_output(tmp_path):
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
    assert backends.get("pano").emit(stripped) == backends.get("pano").emit(plain)


def test_go_main_is_called_by_the_port():
    source = open(os.path.join(EXAMPLES, "fib.go"), encoding="utf-8").read()
    program = frontends.get("go").read(source, "fib.go")
    assert program[-1] == ir.expr(ir.call(ir.var("main"), []))


# ---- the targets ------------------------------------------------------

def test_one_program_prints_the_same_in_every_target(tmp_path):
    """The whole matrix: Pano's output, then every target's, then compare."""
    source = tmp_path / "sample.pn"
    source.write_text(SAMPLE, encoding="utf-8")
    expected = pano_output(str(source))
    program = frontends.get("pano").read(SAMPLE, "sample.pn")
    checked = []
    for name in backends.names():
        if name == "pano":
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
    program = frontends.get("pano").read(source, "<div>")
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
        frontends.get("pano").read(source, "<refused>")
    assert word.lower() in str(caught.value).lower()
    assert caught.value.line > 0


def test_a_refusal_does_not_stop_the_tree(tmp_path):
    report = project.port_tree(FIXTURES, "python", out=str(tmp_path), source="pano")
    assert report.count("ported") == 2
    assert report.count("refused") == 1
    assert "TryStmt" in report.text()
    assert os.path.exists(os.path.join(str(tmp_path), "lib", "math.py"))


def test_the_ported_tree_runs_and_prints_what_the_original_prints(tmp_path):
    expected = pano_output(os.path.join(FIXTURES, "main.pn"))
    report = project.port_tree(FIXTURES, "python", out=str(tmp_path), source="pano")
    assert report.count("ported") == 2
    result = run([sys.executable, os.path.join(str(tmp_path), "main.py")],
                 cwd=str(tmp_path))
    assert result.returncode == 0, result.stderr
    assert result.stdout == expected


def test_the_report_is_data(tmp_path):
    report = project.port_tree(FIXTURES, "go", dry_run=True, source="pano")
    data = report.as_dict()
    json.dumps(data)
    assert data["target"] == "go"
    assert {item["status"] for item in data["files"]} == {"ported", "refused"}


# ---- data -------------------------------------------------------------

def test_json_becomes_an_exported_pano_binding():
    program = frontends.get("json").read('{"a": [1, 2.5, null], "b": true}', "d.json")
    text = backends.get("pano").emit(program)
    assert "export let data" in text
    assert "[1, 2.5, null]" in text


def test_csv_becomes_a_list_of_rows():
    program = frontends.get("csv").read("name,age\nAsha,31\nRavi,28\n", "p.csv")
    text = backends.get("pano").emit(program)
    assert '{"name": "Asha", "age": 31}' in text
    assert '{"name": "Ravi", "age": 28}' in text


# ---- the command line -------------------------------------------------

def cli(*arguments):
    return run([sys.executable, "-m", "pano", "port"] + list(arguments), cwd=ROOT)


def test_the_command_lists_both_directions():
    result = cli()
    assert result.returncode == 0
    for name in frontends.names():
        assert name in result.stdout
    for name in backends.names():
        assert name in result.stdout


def test_the_command_translates_one_file(tmp_path):
    out = tmp_path / "hello.py"
    result = cli("to", "python", "examples/hello.pn", "-o", str(out))
    assert result.returncode == 0, result.stderr
    assert "def greet(name):" in out.read_text()
    assert run([sys.executable, str(out)]).stdout == "Hello, World!\nHello, Pano!\nHello, Coder!\n"


def test_the_command_prints_the_representation():
    result = cli("ir", "examples/port/fib.pn")
    assert result.returncode == 0
    assert json.loads(result.stdout)[0]["k"] == "fn"


def test_an_unknown_language_is_an_error_not_a_crash():
    result = cli("to", "cobol", "examples/hello.pn")
    assert result.returncode == 2
    assert "no such language" in result.stderr


def test_check_runs_every_target():
    result = cli("check", "examples/port/fib.pn", "--run")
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


# ---- the constructs a real project uses -------------------------------

def emit_pair(tmp_path, sources):
    """Write each (name, TypeScript source) as .pn and return the paths."""
    written = {}
    for name, text in sources.items():
        program = frontends.get("typescript").read(text, name + ".ts")
        path = tmp_path / (name + ".pn")
        path.write_text(backends.get("pano").emit(program), encoding="utf-8")
        written[name] = str(path)
    return written


def test_a_module_imports_what_another_module_exports(tmp_path):
    """Two files, one import, one export: the port keeps the module shape."""
    files = emit_pair(tmp_path, {
        "shape": "export const TAU = 6.283\n"
                 "export function area(r: number): number {\n"
                 "  return TAU * r * r\n"
                 "}\n",
        "main": 'import { area, TAU } from "./shape"\n'
                "const r: number = 2\n"
                "print(area(r))\n"
                "print(TAU)\n",
    })
    assert pano_output(files["main"]) == "25.132\n6.283\n"


def test_a_class_becomes_a_struct_and_its_methods(tmp_path):
    files = emit_pair(tmp_path, {"counter": (
        "class Counter {\n"
        "  count: number = 0\n"
        "  step: number\n"
        "  constructor(step: number) {\n"
        "    this.step = step\n"
        "  }\n"
        "  bump(): number {\n"
        "    this.count += this.step\n"
        "    return this.count\n"
        "  }\n"
        "}\n"
        "const c = new Counter(3)\n"
        "print(c.bump())\n"
        "print(c.bump())\n")})
    text = open(files["counter"], encoding="utf-8").read()
    assert "struct __cls_Counter {" in text
    assert "impl __cls_Counter {" in text
    assert "fn Counter(step)" in text
    assert "fn bump(self)" in text
    assert pano_output(files["counter"]) == "3\n6\n"


def test_a_class_exported_to_another_module_links(tmp_path):
    """An exported class is a constructor function another module imports."""
    files = emit_pair(tmp_path, {
        "point": "export class Point {\n"
                 "  x: number\n"
                 "  y: number\n"
                 "  constructor(x: number, y: number) {\n"
                 "    this.x = x\n"
                 "    this.y = y\n"
                 "  }\n"
                 "  norm(): number {\n"
                 "    return Math.sqrt(this.x * this.x + this.y * this.y)\n"
                 "  }\n"
                 "}\n",
        "main": 'import { Point } from "./point"\n'
                "const p = new Point(3, 4)\n"
                "print(p.norm())\n",
    })
    assert "export fn Point(x, y)" in open(files["point"],
                                            encoding="utf-8").read()
    assert pano_output(files["main"]) == "5.0\n"


def test_an_object_literal_carries_its_own_methods(tmp_path):
    """`counter.add(2)` calls the function stored under `add` with `this`."""
    files = emit_pair(tmp_path, {"object": (
        "const counter = {\n"
        "  count: 0,\n"
        "  add(n: number): number {\n"
        "    this.count = this.count + n\n"
        "    return this.count\n"
        "  },\n"
        "  reset() { this.count = 0 },\n"
        "}\n"
        "print(counter.add(2), counter.add(3))\n"
        "counter.reset()\n"
        "print(counter.count)\n")})
    text = open(files["object"], encoding="utf-8").read()
    assert "__method(" in text
    assert pano_output(files["object"]) == "2 5\n0\n"


def test_the_effect_runtime_runs_gen_pipe_and_schema(tmp_path):
    """`effect` is a compatibility runtime, not only a syntax rewrite."""
    files = emit_pair(tmp_path, {"effect": (
        'import { Effect, Schema, pipe } from "effect"\n'
        "const program = Effect.gen(function* () {\n"
        "  const a: number = yield* Effect.succeed(20)\n"
        "  const b: number = yield* Effect.sync(() => 22)\n"
        "  return a + b\n"
        "})\n"
        "print(Effect.runSync(program))\n"
        "const doubled = program.pipe(Effect.map((x: number) => x * 2))\n"
        "print(Effect.runSync(doubled))\n"
        "const failed = Effect.fail('no').pipe(\n"
        "  Effect.catchAll((e: string) => Effect.succeed('caught ' + e)))\n"
        "print(Effect.runSync(failed))\n"
        "const Person = Schema.Struct({ name: Schema.String, age: Schema.Number })\n"
        "const p = Schema.decodeUnknownSync(Person)({ name: 'Asha', age: 31 })\n"
        "print(p.name, p.age)\n")})
    text = open(files["effect"], encoding="utf-8").read()
    assert 'from "pano:compat/effect"' in text
    assert "yield Effect.succeed(20)" in text
    assert pano_output(files["effect"]) == "42\n84\ncaught no\nAsha 31\n"


def test_a_reexport_links_through_the_tree(tmp_path):
    """`export *` and `export { a as b }` carry names across three files."""
    source = tmp_path / "src"
    source.mkdir()
    (source / "math.ts").write_text(
        "export const TAU = 6.28\n"
        "export function double(x: number) { return x * 2 }\n"
        "export interface Hidden { x: number }\n", encoding="utf-8")
    (source / "index.ts").write_text(
        'export { TAU as CIRCLE, type Hidden } from "./math"\n'
        'export * from "./math"\n', encoding="utf-8")
    (source / "main.ts").write_text(
        'import { CIRCLE, double } from "./index"\n'
        "print(CIRCLE, double(3))\n", encoding="utf-8")
    out = tmp_path / "out"
    report = project.port_tree(str(source), "pano", out=str(out),
                               source="typescript")
    assert report.count("refused") == 0, report.text()
    text = (out / "index.pn").read_text(encoding="utf-8")
    assert "export let CIRCLE" in text
    assert "Hidden" not in text
    assert pano_output(str(out / "main.pn")) == "6.28 6\n"


def test_a_symbol_registry_name_is_a_stable_key(tmp_path):
    files = emit_pair(tmp_path, {"symbol": (
        'const TypeId = Symbol.for("@example/TypeId")\n'
        "const table = {}\n"
        "table[TypeId] = 7\n"
        "print(table[Symbol.for('@example/TypeId')], TypeId === Symbol.for('@example/TypeId'))\n")})
    assert pano_output(files["symbol"]) == "7 true\n"


def test_try_throw_and_finally_keep_their_shape(tmp_path):
    files = emit_pair(tmp_path, {"guard": (
        "function check(n: number): number {\n"
        "  if (n < 0) {\n"
        "    throw 'negative'\n"
        "  }\n"
        "  return n * 2\n"
        "}\n"
        "try {\n"
        "  print(check(-1))\n"
        "} catch (e) {\n"
        "  print('caught', e)\n"
        "} finally {\n"
        "  print('done')\n"
        "}\n")})
    assert pano_output(files["guard"]) == "caught negative\ndone\n"


def test_a_conditional_expression_becomes_a_choice(tmp_path):
    files = emit_pair(tmp_path, {"pick": (
        "function label(n: number): string {\n"
        "  return n > 3 ? 'big' : 'small'\n"
        "}\n"
        "print(label(5), label(1))\n")})
    text = open(files["pick"], encoding="utf-8").read()
    assert "match" in text
    assert pano_output(files["pick"]) == "big small\n"


def test_a_switch_over_literals_becomes_the_chain_it_is(tmp_path):
    files = emit_pair(tmp_path, {"grade": (
        "function grade(n: number): string {\n"
        "  switch (n) {\n"
        "    case 1:\n"
        "      return 'one'\n"
        "    case 2:\n"
        "      return 'two'\n"
        "    default:\n"
        "      return 'many'\n"
        "  }\n"
        "}\n"
        "print(grade(1), grade(2), grade(9))\n")})
    assert pano_output(files["grade"]) == "one two many\n"


def test_an_arrow_function_becomes_an_anonymous_function(tmp_path):
    files = emit_pair(tmp_path, {"doubles": (
        "const xs = [1, 2, 3]\n"
        "const doubled = xs.map((x: number) => x * 2)\n"
        "print(doubled)\n"
        "const add = (a: number, b: number) => a + b\n"
        "print(add(2, 3))\n")})
    text = open(files["doubles"], encoding="utf-8").read()
    assert "fn (" in text
    assert pano_output(files["doubles"]) == "[2, 4, 6]\n5\n"


def test_a_name_that_is_a_pano_word_is_written_with_an_underscore(tmp_path):
    """`from` is a parameter in JavaScript and a word in Pano."""
    files = emit_pair(tmp_path, {"range": (
        "function between(from: number, to: number): number {\n"
        "  return to - from\n"
        "}\n"
        "print(between(2, 7))\n")})
    text = open(files["range"], encoding="utf-8").read()
    assert "fn between(from_, to)" in text
    assert pano_output(files["range"]) == "5\n"


def test_async_is_refused_unless_the_port_asks_to_lower_it(tmp_path):
    source = ("async function f(): Promise<number> { return 1 }\n"
              "const g = async () => 2\n")
    with pytest.raises(PortError) as caught:
        frontends.get("typescript").read(source, "a.ts")
    assert "async" in str(caught.value)

    frontends.get("typescript").lower_async(True)
    try:
        program = frontends.get("typescript").read(source, "a.ts")
    finally:
        frontends.get("typescript").lower_async(False)
    text = backends.get("pano").emit(program)
    assert "async" not in text
    assert "await" not in text


@pytest.mark.parametrize("source,word", [
    ("const re = /ab+c/\n", "regular expression"),
    ('import { x } from "left-pad"\n', "package"),
    ("class A extends B {}\n", "inheritance"),
])
def test_a_construct_the_core_cannot_hold_is_named(source, word):
    with pytest.raises(PortError) as caught:
        frontends.get("typescript").read(source, "a.ts")
    assert word in str(caught.value)


def test_a_target_without_the_construct_refuses_it_by_name(tmp_path):
    """A backend that meets a node it has no branch for says so, not a crash."""
    (tmp_path / "a.ts").write_text(
        "class A { x = 1 }\nprint(new A().x)\n", encoding="utf-8")
    report = project.port_tree(str(tmp_path), "python", source="typescript")
    assert report.count("refused") == 1
    assert "does not know" in report.text()


# ---- the details a real module depends on -----------------------------

def test_a_string_is_not_type_syntax(tmp_path):
    """`as` and `:` inside a string are text, not an annotation."""
    files = emit_pair(tmp_path, {"note": (
        "const who = 'world'\n"
        "const line: string = `hello as ${who}: ok`\n"
        "print(line)\n"
        "const plain: string = 'Signed in as admin'\n"
        "print(plain)\n")})
    assert pano_output(files["note"]) == "hello as world: ok\nSigned in as admin\n"


def test_a_numeric_key_reads_a_string_keyed_object(tmp_path):
    files = emit_pair(tmp_path, {"palette": (
        "const slate: Record<string, string> = { 900: '#0f1826', 100: '#f1f5f9' }\n"
        "print(slate[900], slate[100])\n")})
    assert pano_output(files["palette"]) == "#0f1826 #f1f5f9\n"


def test_slice_and_index_of_take_the_javascript_arity(tmp_path):
    files = emit_pair(tmp_path, {"text": (
        "const s = 'abcdef'\n"
        "print(s.slice(2))\n"
        "print(s.indexOf('cd', 1))\n"
        "const xs = [1, 2, 3, 4]\n"
        "print(xs.slice(1))\n")})
    assert pano_output(files["text"]) == "cdef\n2\n[2, 3, 4]\n"


def test_a_generic_mapped_type_and_a_nested_declaration_strip(tmp_path):
    files = emit_pair(tmp_path, {"handlers": (
        "function pick<K extends keyof T>(handlers: { [P in K]: T[P] }): { [P in K]: T[P] } {\n"
        "  const chosen: number = 1\n"
        "  return handlers\n"
        "}\n"
        "print(pick({ a: 7 }))\n")})
    assert pano_output(files["handlers"]) == "{a: 7}\n"


def test_a_set_literal_and_has_become_a_pano_set(tmp_path):
    files = emit_pair(tmp_path, {"names": (
        "const allowed = new Set(['a', 'b'])\n"
        "print(allowed.has('a'), allowed.has('z'))\n")})
    assert pano_output(files["names"]) == "true false\n"


def test_a_return_at_end_of_line_returns_nothing(tmp_path):
    files = emit_pair(tmp_path, {"guard": (
        "function check(x: number): string {\n"
        "  if (!x) return\n"
        "  if (x > 1) {\n"
        "    return 'big'\n"
        "  } else {\n"
        "    return 'one'\n"
        "  }\n"
        "}\n"
        "print(check(0), check(1), check(5))\n")})
    assert pano_output(files["guard"]) == "null one big\n"


def test_a_number_gets_grouped_digits_for_the_locale(tmp_path):
    files = emit_pair(tmp_path, {"size": (
        "const n = 1048576\n"
        "print(n.toLocaleString('en-US'))\n")})
    assert pano_output(files["size"]) == "1,048,576\n"


def test_number_helpers_handle_large_floats_signs_and_decimals(tmp_path):
    files = emit_pair(tmp_path, {"nums": (
        "const big = 1e308 * 2\n"
        "const nan = big - big\n"
        "print(Number.isFinite(1e16), Number.isFinite(big), Number.isFinite(nan))\n"
        "print(Number.isInteger(1e30), Number.isInteger(1.5), Number.isInteger(big), Number.isInteger(nan))\n"
        "print((-100).toLocaleString(), (-1234567).toLocaleString(), (1234.56).toLocaleString())\n")})
    assert pano_output(files["nums"]) == (
        "true false false\n"
        "true false false false\n"
        "-100 -1,234,567 1,234.56\n"
    )
    # Also verify INT64_MAX does not overflow in __pano_is_finite.
    source = tmp_path / "int64.pn"
    source.write_text(
        backends.get("pano").emit([
            ir.print_([ir.call(ir.var("__pano_is_finite"), [ir.int_(9223372036854775807)])])
        ])
    )
    assert pano_output(str(source)) == "true\n"


def test_reserved_names_are_escaped_in_for_and_catch():
    program = [
        ir.for_("from", ir.list_([ir.int_(1)]), [ir.print_([ir.var("from")])]),
        ir.try_([ir.throw(ir.str_("x"))], "from", [ir.print_([ir.var("from")])]),
    ]
    text = backends.get("pano").emit(program)
    assert "for from_ in" in text
    assert "} catch from_ {" in text


def test_renamed_named_import_is_refused_instead_of_dropping_source_name():
    with pytest.raises(PortError) as caught:
        frontends.get("typescript").read('import { foo as bar } from "./m"\n', "a.ts")
    assert "renamed import" in str(caught.value)


def test_python_backend_handles_guard_cond_and_keywords(tmp_path):
    program = frontends.get("pano").read(
        'import "pano:kit/core/guard" as g\n'
        'fn pass(x) {\n'
        '    g.need_int("demo", "x", x)\n'
        '    return x * 2\n'
        '}\n'
        'print(pass(21))\n',
        "guard_kw.pn",
    )
    py_file = tmp_path / "guard_kw.py"
    py_file.write_text(backends.get("python").emit(program), encoding="utf-8")
    result = run(["python3", str(py_file)])
    assert result.returncode == 0, result.stderr
    assert result.stdout == "42\n"
    # Verify bool is rejected by _guard_need_int.
    bad_file = tmp_path / "guard_bad.py"
    bad_program = frontends.get("pano").read(
        'import "pano:kit/core/guard" as g\n'
        'g.need_int("demo", "x", true)\n',
        "guard_bad.pn",
    )
    bad_file.write_text(backends.get("python").emit(bad_program), encoding="utf-8")
    bad = run(["python3", str(bad_file)])
    assert bad.returncode != 0
    assert "ValueError" in bad.stderr
    # Verify Pano round-trips guard calls without refusing.
    rt = backends.get("pano").emit(program)
    assert 'g.need_int("demo", "x", x)' in rt


def test_ts_nullish_coalescing_and_type_specifiers(tmp_path):
    files = emit_pair(tmp_path, {"nullish": (
        'import { type Foo } from "./types"\n'
        'var calls = 0\n'
        'function once(v: any) { calls += 1; return v }\n'
        'print(null ?? "fallback", 0 ?? "fallback", "" ?? "fallback")\n'
        'print(once("ok") ?? "no", calls)\n'
        'print(once(null) ?? "yes", calls)\n')})
    assert pano_output(files["nullish"]) == (
        "fallback 0 \n"
        "ok 1\n"
        "yes 2\n"
    )


def test_pano_backend_assigns_numeric_index_directly():
    program = frontends.get("pano").read(
        "var xs = [1, 2]\nxs[0] = 9\nxs[1] += 3\nprint(xs)\n",
        "idx.pn",
    )
    text = backends.get("pano").emit(program)
    assert "xs[0] = 9" in text
    assert "__pano_index(xs, 0) =" not in text


def test_ts_optional_chaining_short_circuits_and_evaluates_once(tmp_path):
    files = emit_pair(tmp_path, {"opt": (
        "var hits = 0\n"
        "function once(v: any) { hits += 1; return v }\n"
        "function boom() { throw 'must not run' }\n"
        "print(null?.x, ({x: 7})?.x, ({a: {b: [10, 20]}})?.a?.b?.[1])\n"
        "print(null?.foo(boom()), once({k: 9})?.k, hits)\n"
        "print(once(null)?.[boom()], hits)\n"
        "print(false ? .5 : 2.0)\n")})
    assert pano_output(files["opt"]) == (
        "null 7 20\n"
        "null 9 1\n"
        "null 2\n"
        "2.0\n"
    )


def test_python_backend_negation_join_and_guard(tmp_path):
    pano_src = (
        'print(!true, !false, ["a", "b", "c"].join(","))\n'
    )
    pano_file = tmp_path / "neg_join.pn"
    pano_file.write_text(pano_src, encoding="utf-8")
    expected = pano_output(str(pano_file))
    program = frontends.get("pano").read(pano_src, "neg_join.pn")
    py_file = tmp_path / "neg_join.py"
    py_file.write_text(backends.get("python").emit(program), encoding="utf-8")
    res = run(["python3", str(py_file)])
    assert res.returncode == 0, res.stderr
    assert res.stdout == expected


def test_python_backend_maps_common_pano_methods(tmp_path):
    pano_src = (
        'print("abcdef".index_of("cd"), "abcdef".index_of("cd", 3))\n'
        'let d = {"a": 1, "b": 2}\n'
        'print(d.has("a"), d.has("z"), d.items())\n'
        'var xs = [3, 1, 2]\n'
        'xs.sort()\n'
        'print(xs)\n'
        'print(xs.reverse(), xs, min(xs), max(xs))\n'
    )
    pano_file = tmp_path / "methods.pn"
    pano_file.write_text(pano_src, encoding="utf-8")
    expected = pano_output(str(pano_file))
    program = frontends.get("pano").read(pano_src, "methods.pn")
    py_file = tmp_path / "methods.py"
    py_file.write_text(backends.get("python").emit(program), encoding="utf-8")
    result = run(["python3", str(py_file)])
    assert result.returncode == 0, result.stderr[-1000:]
    assert result.stdout == expected


def test_effect_compat_runtime_collections_and_defects(tmp_path):
    prog = tmp_path / "effect_more.pn"
    prog.write_text(
        'import { Effect, Schema, Queue, PubSub, Chunk, HashMap, Array, Stream } from "pano:compat/effect"\n'
        'print("all_list:", Effect.runSync(Effect.all([Effect.succeed(1), Effect.succeed(2)])))\n'
        'print("all_dict:", Effect.runSync(Effect.all({"a": Effect.succeed(10), "b": Effect.succeed(20)})))\n'
        'print("forEach:", Effect.runSync(Effect.forEach([1, 2, 3], fn(x) { return Effect.succeed(x * 10) })))\n'
        'print("defect:", Effect.runSync(Effect.catchAllDefect(Effect.die("boom"), fn(d) { return Effect.succeed("caught:" + str(d)) })))\n'
        'print("non_defect:", Effect.runSync(Effect.catchAll(Effect.catchAllDefect(Effect.fail("err"), fn(d) { return Effect.succeed("wrong") }), fn(e) { return Effect.succeed("ok:" + e) })))\n'
        'let Arr = Schema.Array(Schema.Number)\n'
        'print("schema_arr:", Schema.decodeUnknownSync(Arr)([1, 2, 3]))\n'
        'let U = Schema.Union([Schema.String, Schema.Number])\n'
        'print("schema_union:", Schema.decodeUnknownSync(U)("hi"))\n'
        'let q = Effect.runSync(Queue.unbounded())\n'
        'Effect.runSync(Queue.offer(q, "x"))\n'
        'Effect.runSync(Queue.offerAll(q, ["y", "z"]))\n'
        'print("queue:", Effect.runSync(Queue.take(q)), Effect.runSync(Queue.takeAll(q)))\n'
        'let ps = Effect.runSync(PubSub.unbounded())\n'
        'let sub = Effect.runSync(PubSub.subscribe(ps))\n'
        'Effect.runSync(PubSub.publish(ps, 99))\n'
        'print("pubsub:", sub)\n'
        'print("chunk:", Chunk.map(Chunk.filter([1, 2, 3, 4], fn(x) { return x % 2 == 0 }), fn(x) { return x * 5 }))\n'
        'print("array:", Array.append(Array.flatten([[1, 2], [3]]), 4))\n'
        'let hm = HashMap.make([["k", 1], ["m", 2]])\n'
        'print("hashmap:", HashMap.has(hm, "k"), HashMap.size(HashMap.remove(hm, "k")))\n'
        'print("stream:", Effect.runSync(Stream.runCollect(Stream.map(Stream.filter(Stream.fromArray([1, 2, 3, 4]), fn(x) { return x % 2 == 1 }), fn(x) { return x * 10 }))))\n',
        encoding="utf-8",
    )
    assert pano_output(str(prog)) == (
        "all_list: [1, 2]\n"
        "all_dict: {a: 10, b: 20}\n"
        "forEach: [10, 20, 30]\n"
        "defect: caught:boom\n"
        "non_defect: ok:err\n"
        "schema_arr: [1, 2, 3]\n"
        "schema_union: hi\n"
        "queue: x [y, z]\n"
        "pubsub: [99]\n"
        "chunk: [10, 20]\n"
        "array: [1, 2, 3, 4]\n"
        "hashmap: true 1\n"
        "stream: [10, 30]\n"
    )
