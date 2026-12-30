"""Tests of `throw` and what `catch` binds.

The toolkit made this visible: `throw {"code": 404, "why": "no such file"}`
is how a module reports a failure a caller wants to branch on, and a
`catch` that binds the *rendering* of the dictionary instead of the
dictionary makes that impossible.  So `throw` carries the value and
`catch` binds the value, on every engine, and an uncaught error still
prints the sentence it always printed.

The rule of the project applies: a program that prints something
different under another engine is a bug in the engine.
"""

import io
import contextlib

import pytest

from pano.cli import run_source
from pano.errors import PanoRuntimeError

ENGINES = ["tree", "vm", "register"]


def run(source, engine):
    buffer = io.StringIO()
    with contextlib.redirect_stdout(buffer):
        run_source(source, filename="<throw>", check=True, engine=engine)
    return buffer.getvalue()


@pytest.mark.parametrize("engine", ENGINES)
def test_a_thrown_dict_is_caught_as_a_dict(engine):
    out = run("""
fn risky() { throw {"code": 42, "why": "boom"} }
try {
    risky()
} catch err {
    print(type_of(err))
    print(err["code"])
    print(err["why"])
}
""", engine)
    assert out == "dict\n42\nboom\n"


@pytest.mark.parametrize("engine", ENGINES)
def test_a_thrown_list_is_caught_as_a_list(engine):
    out = run("""
try {
    throw [1, 2, 3]
} catch err {
    print(type_of(err))
    print(len(err))
}
""", engine)
    assert out == "array\n3\n"


@pytest.mark.parametrize("engine", ENGINES)
def test_a_thrown_number_keeps_its_type(engine):
    out = run("""
try {
    throw 7
} catch err {
    print(type_of(err))
    print(err + 1)
}
""", engine)
    assert out == "int\n8\n"


@pytest.mark.parametrize("engine", ENGINES)
def test_a_thrown_string_is_still_a_string(engine):
    out = run("""
try {
    throw "boom"
} catch err {
    print(err)
    print(type_of(err))
}
""", engine)
    assert out == "boom\nstring\n"


@pytest.mark.parametrize("engine", ENGINES)
def test_finally_still_sees_the_error(engine):
    out = run("""
fn work() {
    try {
        throw {"code": 1}
    } finally {
        print("cleanup")
    }
}
try {
    work()
} catch err {
    print(err["code"])
}
""", engine)
    assert out == "cleanup\n1\n"


@pytest.mark.parametrize("engine", ENGINES)
def test_an_error_from_the_runtime_is_still_a_message(engine):
    """A division by zero has no thrown value, so `catch` binds its text."""
    out = run("""
try {
    let zero = 0
    print(1 / zero)
} catch err {
    print(type_of(err))
    print(len(err) > 0)
}
""", engine)
    assert out == "string\ntrue\n"


@pytest.mark.parametrize("engine", ENGINES)
def test_an_uncaught_throw_still_prints_the_sentence(engine):
    with pytest.raises(PanoRuntimeError) as caught:
        run_source("""
throw {"code": 404, "why": "no such file"}
""", filename="<throw>", check=True, engine=engine)
    assert "code" in str(caught.value)
    assert "404" in str(caught.value)
