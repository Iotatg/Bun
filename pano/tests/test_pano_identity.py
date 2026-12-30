"""The executable identity contract: docs/reference/pano-identity.md.

`pano:identity` is written in Pano and holds the origin ledger. These tests
derive the *real* keyword set from pano/lexer.py and pano/langpacks.py, so a
new keyword with no attribution fails the suite. The guard is deliberately
simple and deliberately falsifiable — see test_guard_is_falsifiable.
"""

import contextlib
import io
import os

import pytest

from pano import langpacks
from pano.cli import run_source
from pano.errors import ParseError
from pano.lexer import KEYWORDS, Lexer
from pano.parser import Parser

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROBE = os.path.join(ROOT, "tests", "_identity_probe.pn")
LAB = os.path.join(ROOT, "tools", "identity_lab.pn")
HINDI = os.path.join(ROOT, "examples", "identity_hi.pn")
CHARTER = os.path.join(ROOT, "docs", "reference", "pano-identity.md")

ENGINES = [("tree", False), ("vm", False),
           ("register", False), ("register", True)]

ORIGINS = {"pano", "borrowed", "shared", "rejected"}
STATUSES = {"canonical", "compatibility", "rejected", "planned"}


def plain(value):
    """PanoDict is not a Python dict; normalise it for assertions."""
    if hasattr(value, "keys") and not isinstance(value, dict):
        return {key: plain(value.get(key)) for key in value.keys()}
    if isinstance(value, list):
        return [plain(item) for item in value]
    return value


def pano_value(expr, engine="vm", tier=False, lang=None):
    source = ('import "pano:identity" as id\n'
              'let RESULT = id.' + expr + '\n')
    env = run_source(source, filename=PROBE, engine=engine, tier=tier,
                     lang=lang)
    return plain(env.get("RESULT"))


def check_coverage(ledger):
    expected = set(KEYWORDS) | set(langpacks.SOFT_KEYWORDS)
    got = set(ledger)
    missing = expected - got
    extra = got - expected
    assert not missing, "keywords with no origin entry: %s" % sorted(missing)
    assert not extra, "ledger names keywords the lexer lacks: %s" % sorted(extra)


# ------------------------------------------------------------------ guard

def test_identity_ledger_covers_every_keyword():
    check_coverage(pano_value("keywords()"))


def test_guard_is_falsifiable():
    """Removing one entry must break the guard, or the guard is theatre."""
    ledger = dict(pano_value("keywords()"))
    ledger.pop("let")
    with pytest.raises(AssertionError, match="no origin entry"):
        check_coverage(ledger)


def test_every_keyword_maps_to_a_known_family():
    families = {f["name"] for f in pano_value("families()")}
    for keyword, family in pano_value("keywords()").items():
        assert family in families, (keyword, family)


# ------------------------------------------------------------------ ledger

def test_every_family_is_fully_attributed():
    families = pano_value("families()")
    assert len(families) == len({f["name"] for f in families})
    for f in families:
        assert f["origin"] in ORIGINS
        assert f["status"] in STATUSES
        assert f["reason"] and f["pano_rule"] and f["name"]
        if f["origin"] == "borrowed":
            assert f["from"], "borrowed family must name its source"
        if f["origin"] == "pano":
            assert f["from"] == "", "a Pano family must claim no source"


def test_every_form_is_fully_attributed():
    forms = pano_value("forms()")
    assert len(forms) == len({f["name"] for f in forms})
    for f in forms:
        assert f["origin"] in ORIGINS
        assert f["status"] in STATUSES
        assert f["reason"] and f["pano_rule"] and f["name"]
        if f["origin"] == "borrowed":
            assert f["from"], "borrowed form must name its source"
        if f["origin"] == "pano":
            assert f["status"] == "canonical"
    names = {f["name"] for f in forms}
    assert 'import "path" as ns' in names
    assert 'import * as ns from "path"' in names


def test_every_rule_reference_exists():
    rules = pano_value("rules()")
    ids = {r["id"] for r in rules}
    assert len(ids) == len(rules) >= 8
    for r in rules:
        assert r["name"] and r["text"] and r["source"]
    for entry in pano_value("families()") + pano_value("forms()"):
        assert entry["pano_rule"] in ids


def test_pano_module_form_is_canonical_and_the_copy_is_rejected():
    forms = {f["name"]: f for f in pano_value("forms()")}
    assert forms['import "path" as ns']["origin"] == "pano"
    assert forms['import "path" as ns']["status"] == "canonical"
    assert forms['import * as ns from "path"']["status"] == "rejected"
    assert "ECMAScript" in forms['import * as ns from "path"']["from"]


@pytest.mark.parametrize("engine,tier", ENGINES,
                         ids=["tree", "vm", "register", "register+tier"])
def test_audit_is_certified_on_every_engine(engine, tier):
    audit = pano_value("audit()", engine=engine, tier=tier)
    assert audit["ok"] is True
    assert audit["verdict"] == "IDENTITY_LEDGER_CERTIFIED"
    assert audit["passed"] == audit["total"] == 15
    assert all(c["ok"] for c in audit["checks"])


# ------------------------------------------------------------------ refusal

def test_ecmascript_module_spelling_is_refused_by_the_parser():
    source = 'import * as ns from "./m.pn"\nprint(ns.x)\n'
    with pytest.raises(ParseError, match="is not Pano syntax") as exc:
        Parser(Lexer(source).tokenize()).parse()
    assert 'import "path" as ns' in str(exc.value)


def test_readme_no_longer_defines_pano_by_other_languages():
    readme = open(os.path.join(ROOT, "README.md"), encoding="utf-8").read()
    assert "Rust/Go/Python-inspired syntax" not in readme
    assert "docs/reference/pano-identity.md" in readme


def test_charter_lists_every_rule():
    text = open(CHARTER, encoding="utf-8").read()
    for rule in pano_value("rules()"):
        assert rule["id"] in text
        assert rule["name"] in text
    assert "A ledger is not a proof of originality" in text


# ------------------------------------------------------------------ execution

def test_identity_lab_is_byte_identical_on_all_engines():
    source = open(LAB, encoding="utf-8").read()
    outputs = []
    for engine, tier in ENGINES:
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            run_source(source, filename=LAB, engine=engine, tier=tier)
        outputs.append(buf.getvalue())
    assert all(out == outputs[0] for out in outputs)
    assert "IDENTITY_LEDGER_CERTIFIED" in outputs[0]
    assert 'import "path" as ns' in outputs[0]
    assert 'import * as ns from "path"' in outputs[0]


@pytest.mark.parametrize("engine,tier", ENGINES,
                         ids=["tree", "vm", "register", "register+tier"])
def test_hindi_keyword_program_runs_on_every_engine(engine, tier, capsys):
    # A form made only of words the language packs translate can be written
    # in the reader's own language on the day it is introduced (R7).
    source = open(HINDI, encoding="utf-8").read()
    run_source(source, filename=HINDI, engine=engine, tier=tier)
    assert "IDENTITY_LEDGER_CERTIFIED" in capsys.readouterr().out
