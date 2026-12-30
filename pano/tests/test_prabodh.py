"""Tests for Wave 0.15.0 Prabodh — Pano's AI-native system layer."""

import contextlib
import io
import json
import os

import pytest

from pano.cli import main, run_source
from pano.rpc import Server, Session

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXAMPLE = os.path.join(ROOT, "examples", "prabodh.pn")
ENGINES = [
    ("tree", False),
    ("vm", False),
    ("register", False),
    ("register", True),
]


def _rpc(lines, session=None):
    out = io.StringIO()
    server = Server(
        session=session,
        input_stream=io.StringIO("\n".join(lines) + "\n"),
        output_stream=out,
    )
    server.serve()
    return [json.loads(line) for line in out.getvalue().splitlines() if line.strip()]


def _req(method, identifier=1, **params):
    return json.dumps({
        "jsonrpc": "2.0",
        "id": identifier,
        "method": method,
        "params": params,
    })


@pytest.mark.parametrize("engine,tier", ENGINES,
                         ids=["tree", "vm", "register", "register+tier"])
def test_prabodh_example_is_byte_identical_across_engines(engine, tier):
    source = open(EXAMPLE, encoding="utf-8").read()
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        run_source(source, filename=EXAMPLE, engine=engine, tier=tier)
    assert buf.getvalue() == (
        "tool ok: true value=42\n"
        "tool err: bad_param_type\n"
        "diff count: 2\n"
        "masked: ***\n"
        "receipt: true\n"
        "budget remaining: 1\n"
    )


def test_prabodh_contracts_and_budgets_return_structured_errors():
    source = (
        'import "pano:prabodh" as pb\n'
        'var code1 = ""\n'
        'try { pb.pakka(1 == 2, "math", "one is not two") } catch e { code1 = e["code"] }\n'
        'let b = pb.seema(1)\n'
        'let rem = pb.kadam(b, "first")\n'
        'var code2 = ""\n'
        'try { pb.kadam(b, "second") } catch e { code2 = e["code"] }\n'
        'let d = pb.tulna({"a": 1, "b": [1, 2]}, {"a": 1, "b": [1, 3], "c": true})\n'
        'let masked = pb.chhupa({"ok": 1, "nested": [{"password": "pw", "name": "x"}]})\n'
    )
    env = run_source(source, filename="<pb_test>", engine="vm")
    assert env.get("code1") == "contract_failed"
    assert env.get("rem") == 0
    assert env.get("code2") == "budget_exceeded"
    diffs = env.get("d")
    assert len(diffs) == 2
    assert env.get("masked").get("ok") == 1
    assert env.get("masked").get("nested")[0].get("password") == "***"
    assert env.get("masked").get("nested")[0].get("name") == "x"


def test_prabodh_tool_envelope_missing_and_exception():
    source = (
        'import "pano:prabodh" as pb\n'
        'let t = pb.yantra("boom", "Explodes", {"n": "int"}, fn(args) { throw "kaboom" })\n'
        'let meta = pb.parichay(t)\n'
        'let miss = pb.chalao(t, {})\n'
        'let fail = pb.chalao(t, {"n": 1})\n'
    )
    env = run_source(source, filename="<pb_tool>", engine="vm")
    assert env.get("meta").get("name") == "boom"
    assert env.get("miss").get("err").get("code") == "missing_param"
    assert env.get("fail").get("err").get("code") == "tool_failed"


def test_rpc_extended_ai_queries():
    session = Session()
    answers = _rpc([
        _req("eval", 1, source="let n: int = 10"),
        _req("types", 2),
        _req("tokens", 3, source="let x = 1"),
        _req("ast", 4, source="let x = 1 + 2"),
        _req("explain", 5, source="let bad: int = 'no'"),
        _req("identity", 6),
        _req("diff", 7, left="[1, 2]", right="[1, 3]"),
    ], session=session)
    assert answers[1]["result"]["types"]["n"] == "int"
    assert any(t["type"] == "LET" for t in answers[2]["result"]["tokens"])
    assert answers[3]["result"]["node"] == "Program"
    assert answers[4]["result"]["ok"] is False
    assert answers[4]["result"]["diagnostics"][0]["kind"] == "type"
    assert "hint" in answers[4]["result"]["diagnostics"][0]
    assert answers[5]["result"]["verdict"]["verdict"] == "IDENTITY_LEDGER_CERTIFIED"
    assert answers[6]["result"]["equal"] is False
    assert answers[6]["result"]["diffs"][0]["path"] == "[1]"


def test_rpc_supports_language_pack_param():
    answers = _rpc([
        _req("tokens", 1, source="आयात 'pano:identity' जैसे id", lang="hi"),
        _req("explain", 2, source="मानी x = 1\n", lang="hi"),
    ])
    assert answers[0]["result"]["tokens"][0]["type"] == "IMPORT"
    assert answers[1]["result"]["ok"] is True


def test_cli_explain_json(capsys, tmp_path):
    good = tmp_path / "good.pn"
    good.write_text('import "pano:prabodh" as pb\nexport fn f() { return 1 }\n')
    assert main(["explain", "--json", str(good)]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["ok"] is True
    assert data["imports"][0]["path"] == "pano:prabodh"
    assert data["exports"][0]["name"] == "f"

    bad = tmp_path / "bad.pn"
    bad.write_text('let x: int = "wrong"\n')
    assert main(["explain", "--json", str(bad)]) == 1
    data = json.loads(capsys.readouterr().out)
    assert data["ok"] is False
    assert data["diagnostics"][0]["kind"] == "type"


def test_prabodh_v2_nested_schema_manifest_and_trace():
    source = (
        'import "pano:prabodh" as pb\n'
        'let tool = pb.yantra(\n'
        '    "create_user",\n'
        '    "Create a user",\n'
        '    {"user": {"name": "string", "age": {"type": "int", "optional": true}}, "tags": ["string"]},\n'
        '    fn(args) { return args["user"]["name"] }\n'
        ')\n'
        'let m = pb.manifest([tool])\n'
        'let ok = pb.chalao(tool, {"user": {"name": "Asha"}, "tags": ["admin"]})\n'
        'let bad = pb.chalao(tool, {"user": {"name": "Asha"}, "tags": [123]})\n'
        'let tr = pb.trace_new()\n'
        'pb.trace_record(tr, "call", {"api_key": "secret", "user": "Asha"})\n'
        'let line = pb.trace_jsonl(tr)\n'
    )
    env = run_source(source, filename="<pb2>", engine="vm")
    assert env.get("ok").get("ok") == "Asha"
    assert env.get("bad").get("err").get("code") == "bad_param_type"
    assert env.get("m")[0].get("name") == "create_user"
    assert "***" in env.get("line") and "secret" not in env.get("line")


def test_pano_jwt_sign_verify_and_reject_tamper_and_alg_none():
    source = (
        'import "pano:jwt" as jwt\n'
        'let tok = jwt.sign({"sub": "u1", "exp": 200}, "my-secret")\n'
        'let ok = jwt.verify(tok, "my-secret", 100)\n'
        'let bad_sig = jwt.verify(tok, "wrong-secret", 100)\n'
        'let expired = jwt.verify(tok, "my-secret", 250)\n'
        'let dec = jwt.decode(tok)\n'
        'let alg_none = jwt.verify("eyJhbGciOiJub25lIiwidHlwIjoiSldUIn0.eyJzdWIiOiJ1MSJ9.abc", "my-secret")\n'
    )
    env = run_source(source, filename="<jwt>", engine="vm")
    assert env.get("ok").get("ok").get("sub") == "u1"
    assert "invalid signature" in env.get("bad_sig").get("err")
    assert "expired" in env.get("expired").get("err")
    assert env.get("dec").get("ok").get("header").get("alg") == "HS256"
    assert "HS256" in env.get("alg_none").get("err")


def test_rpc_snapshot_restore_and_mcp_server(capsys):
    from pano.mcp import MCPServer

    session = Session()
    answers = _rpc([
        _req("eval", 1, source="let x = 42"),
        _req("snapshot", 2),
        _req("reset", 3),
        _req("restore", 4, bindings={"x": 42}),
        _req("eval", 5, source="x + 1"),
    ], session=session)
    assert answers[1]["result"]["bindings"] == {"x": 42}
    assert answers[3]["result"]["ok"] is True
    assert answers[4]["result"]["value"] == 43

    out = io.StringIO()
    srv = MCPServer(
        input_stream=io.StringIO("\n".join([
            json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}}),
            json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/list"}),
            json.dumps({"jsonrpc": "2.0", "id": 3, "method": "tools/call",
                        "params": {"name": "pano_eval", "arguments": {"source": "20 + 22"}}}),
        ]) + "\n"),
        output_stream=out,
    )
    srv.serve()
    res = [json.loads(line) for line in out.getvalue().splitlines() if line.strip()]
    assert len(res[1]["result"]["tools"]) == 11
    assert json.loads(res[2]["result"]["content"][0]["text"])["value"] == 42

    assert main(["syntax"]) == 0
    assert "Pano syntax quick reference" in capsys.readouterr().out
    assert main(["oracle", "--json", EXAMPLE]) == 0
    assert json.loads(capsys.readouterr().out)["ok"] is True
    assert main(["verify", "--json", EXAMPLE]) == 0
    assert json.loads(capsys.readouterr().out)["ok"] is True
