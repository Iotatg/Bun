"""The tests of `bun build` and of the runtime behind it.

`bun build` turns a program into one native binary. The promise is the
one the language makes everywhere: the binary prints what the virtual
machine prints, it takes the arguments the machine takes, and it reads
the same standard input. A difference is a bug in the backend.

The tests here build real programs with the real compiler and run the
real binaries, so they cost a second each; they are the only tests that
can say the deployment path works.
"""

import os
import shutil
import subprocess

import pytest

from bun.cli import main

needs_compiler = pytest.mark.skipif(shutil.which("cc") is None,
                                    reason="no C compiler")


def _build(tmp_path, source, name="app"):
    """Build a program and answer the path of the binary."""
    source_path = tmp_path / (name + ".bun")
    source_path.write_text(source, encoding="utf-8")
    binary = tmp_path / name
    status = main(["build", str(source_path), "-o", str(binary)])
    assert status == 0, "the build failed"
    return binary, source_path


def _run(binary, args=(), stdin=""):
    return subprocess.run([str(binary)] + list(args), input=stdin,
                          capture_output=True, text=True)


@needs_compiler
def test_a_built_program_runs(tmp_path):
    binary, _ = _build(tmp_path, 'print("hello from a binary")\n')
    result = _run(binary)
    assert result.returncode == 0
    assert result.stdout == "hello from a binary\n"


@needs_compiler
def test_the_binary_needs_no_source_file(tmp_path):
    binary, source = _build(tmp_path, 'print(6 * 7)\n')
    os.remove(source)
    result = _run(binary)
    assert result.stdout == "42\n"


@needs_compiler
def test_the_binary_is_an_executable_file(tmp_path):
    binary, _ = _build(tmp_path, 'print(1)\n')
    assert os.access(binary, os.X_OK)
    assert binary.stat().st_size > 1000


@needs_compiler
def test_the_arguments_reach_the_program(tmp_path):
    binary, _ = _build(tmp_path, "print(args())\n")
    result = _run(binary, ["one", "two"])
    assert result.stdout == "[one, two]\n"


@needs_compiler
def test_input_reads_a_line(tmp_path):
    binary, _ = _build(tmp_path, 'let name = input("name? ")\nprint("hi " + name)\n')
    result = _run(binary, stdin="Ravi\n")
    assert result.stdout == "name? hi Ravi\n"


@needs_compiler
def test_exit_sets_the_status(tmp_path):
    binary, _ = _build(tmp_path, 'print("before")\nexit(3)\nprint("after")\n')
    result = _run(binary)
    assert result.returncode == 3
    assert result.stdout == "before\n"


@needs_compiler
def test_a_string_is_counted_in_characters(tmp_path):
    source = '''
let text = "नमस्ते"
print(len(text))
print(text[0])
print(substring(text, 0, 2))
print(text[1:4])
'''
    binary, _ = _build(tmp_path, source)
    result = _run(binary)
    assert result.stdout == "6\nन\nनम\nमस्\n"


@needs_compiler
def test_the_string_builtins_agree_with_the_machine(tmp_path, capfd):
    source = '''
print(index_of("hello world", "world"))
print(starts_with("hello", "he"))
print(ends_with("hello", "lo"))
print(trim("  pad  "))
print(upper("abc") + lower("DEF"))
print(replace("a-b-c", "-", "+"))
print(split("a,b,c", ","))
print(substring("abcdef", 2, 4))
print(join(["a", "b", "c"], "-"))
print(len("नमस्ते"))
'''
    binary, _ = _build(tmp_path, source)
    native = _run(binary).stdout
    capfd.readouterr()  # the receipt of the build is not output of a program

    from bun.cli import run_source
    run_source(source, filename="<vm>", check=True, engine="vm")
    machine = capfd.readouterr().out
    assert native == machine


@needs_compiler
def test_a_built_program_keeps_its_exit_code_on_an_error(tmp_path):
    binary, _ = _build(tmp_path, "fn f() { throw \"boom\" }\nf()\n")
    result = _run(binary)
    assert result.returncode != 0
    assert "boom" in result.stdout + result.stderr


@needs_compiler
def test_an_imported_module_is_built_in(tmp_path):
    (tmp_path / "lib.bun").write_text(
        "export fn twice(n) {\n    return n * 2\n}\n", encoding="utf-8")
    binary, _ = _build(tmp_path,
                       'import { twice } from "./lib"\nprint(twice(21))\n')
    assert _run(binary).stdout == "42\n"


def test_build_refuses_a_builtin_the_backend_does_not_have(tmp_path, capsys):
    source_path = tmp_path / "app.bun"
    source_path.write_text('print(json_stringify({"a": 1}))\n', encoding="utf-8")
    status = main(["build", str(source_path), "-o", str(tmp_path / "app")])
    captured = capsys.readouterr()
    assert status == 1
    assert "does not support the builtin 'json_stringify'" in captured.err


def test_build_reports_a_syntax_error(tmp_path, capsys):
    source_path = tmp_path / "app.bun"
    source_path.write_text("fn f( {\n", encoding="utf-8")
    status = main(["build", str(source_path), "-o", str(tmp_path / "app")])
    captured = capsys.readouterr()
    assert status == 1
    assert "error:" in captured.err


def test_build_needs_a_file(capsys):
    status = main(["build"])
    captured = capsys.readouterr()
    assert status == 2
    assert "expects a file" in captured.err


def test_build_rejects_an_unknown_option(capsys):
    status = main(["build", "x.bun", "--turbo"])
    captured = capsys.readouterr()
    assert status == 2
    assert "unknown option" in captured.err
