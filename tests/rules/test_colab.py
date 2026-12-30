"""Public seams of the optional terminal model. No GPU or OAuth required."""

import asyncio
from typing import Any
from uuid import uuid4

import pytest

from ctu_assistant.ai import agent
from ctu_assistant.ai.colab import Colab
from ctu_assistant.models import ToolModel


def test_only_approved_release_and_inputs_can_start() -> None:
    rid = uuid4()
    model = Colab("org/model", rid, ["public"], lambda _: "")
    assert isinstance(model, ToolModel)
    assert model.allowed(rid, "public")
    assert not model.allowed(uuid4(), "public")
    assert not model.allowed(None, "public")
    assert not model.allowed(rid, "public", "private")
    assert not model.allowed(rid)


def test_required_function_survives_qwen_wire_format_and_dynamic_subset() -> None:
    raw = '<tool_call>\n{"name": "traversal", "arguments": {"ref": 2}}\n</tool_call>'
    model = Colab("org/model", uuid4(), ["public"], lambda _: raw)

    def ask(choices: set[str], choice: str = "required") -> dict[str, Any]:
        return asyncio.run(model.complete([], 512, tools=agent.tools(choices), tool_choice=choice))

    name, args = agent.action(ask({"traversal", "abstain"}))
    assert (name, args.model_dump()) == ("traversal", {"ref": 2})
    with pytest.raises(ValueError):
        ask({"answer", "abstain"})
    with pytest.raises(ValueError):
        ask({"traversal"}, "auto")
    for bad in [raw + raw, raw.replace("2", '"2"'), raw.replace("2", '2,"ref":3'), "plain answer"]:
        raw = bad
        with pytest.raises(ValueError):
            ask({"traversal"})


def test_verifier_checks_original_schema_without_repair() -> None:
    from ctu_assistant.ai.answer import VerificationReport

    schema = VerificationReport.model_json_schema()
    raw = '{"verdicts":[{"claim_id":"c1","support_status":"SUPPORTED"}]}'
    model = Colab("org/model", uuid4(), ["public"], lambda _: raw)

    def check() -> object:
        return asyncio.run(model.structured("verifier", [], schema, max_tokens=256))

    assert check() == raw
    raw = '{"answers":[]}'
    with pytest.raises(ValueError):
        check()


def script(name: str) -> dict[str, Any]:
    import runpy
    from pathlib import Path

    return runpy.run_path(str(Path(__file__).resolve().parents[2] / "deploy" / name))


def test_grammar_key_binds_every_offered_schema_and_choice() -> None:
    key = script("colab_gpu.py")["tool_key"]
    req: dict[str, Any] = {"tool_choice": "required", "tools": agent.tools({"exact", "fulltext"})}
    old = key(req)
    req["tools"][0]["function"]["parameters"] = {"type": "object"}
    assert old != key(req)
    assert old != key({"tool_choice": "required", "tools": agent.tools({"exact"})})
    for invalid in [
        dict(req, tool_choice="auto"),
        dict(req, tools=[]),
        dict(req, tools=req["tools"] * 2),
    ]:
        with pytest.raises(ValueError):
            key(invalid)


def test_disconnect_invalidates_session_without_replaying() -> None:
    from unittest.mock import Mock

    session = script("colab.py")["Session"]("a" * 16, "org/model")
    remote = Mock()
    remote.execute_code.side_effect = TimeoutError
    session.rt = remote
    with pytest.raises(TimeoutError):
        session.ask({"task": "agent"})
    with pytest.raises(RuntimeError):
        session.ask({"task": "agent"})
    remote.execute_code.assert_called_once()
    remote.stop.assert_called_once_with(shutdown_kernel=False)


def test_reconnect_requires_same_idle_kernel_and_free_assignment() -> None:
    from types import SimpleNamespace as NS

    mod = script("colab.py")
    vm = NS(endpoint="one", accelerator=NS(value="T4"))
    idle = {"id": "first", "execution_state": "idle"}
    assert mod["select_kernel"]([idle], vm, None) == "first"
    for kernels, previous in [
        ([], None),
        ([idle, idle], None),
        ([idle], ("two", "first")),
        ([idle], ("one", "other")),
        ([dict(idle, execution_state="busy")], None),
    ]:
        with pytest.raises(RuntimeError):
            mod["select_kernel"](kernels, vm, previous)
    for sessions, balance in [
        ([], 0),
        ([vm], 1),
        ([vm, vm], 0),
        ([NS(accelerator=NS(value="A100"))], 0),
    ]:
        with pytest.raises(RuntimeError):
            mod["free_t4"](sessions, balance)


def test_terminal_requires_explicit_public_inputs_and_local_embedding(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from ctu_assistant.ai.colab import public_inputs

    monkeypatch.setenv("AI_PUBLIC_INPUTS", '["approved"]')
    monkeypatch.setenv("EMBEDDING_BASE_URL", "http://host.docker.internal:11434/v1")
    assert public_inputs() == ["approved"]
    monkeypatch.setenv("EMBEDDING_BASE_URL", "https://external.example/v1")
    with pytest.raises(ValueError):
        public_inputs()
    monkeypatch.setenv("EMBEDDING_BASE_URL", "http://host.docker.internal:11434/v1")
    for value in ["[]", '[""]', '"approved"', "[2]"]:
        monkeypatch.setenv("AI_PUBLIC_INPUTS", value)
        with pytest.raises(ValueError):
            public_inputs()


def test_terminal_honors_historical_date() -> None:
    from datetime import date

    from ctu_assistant.ai.colab import terminal_run
    from ctu_assistant.ai.public import GraphRelease
    from ctu_assistant.models import EmbeddingProfile

    release = GraphRelease(
        uuid4(), "neo4j-blue", EmbeddingProfile(model_id="demo", dimension=2, normalization="l2")
    )
    run = terminal_run(
        "Trích nguyên văn Điều 110 Bộ luật Lao động 45/2019/QH14 tại ngày 01/01/2020",
        date(2026, 12, 30),
        release,
    )
    assert (run.as_of, run.as_of_source) == (date(2020, 1, 1), "explicit_as_of")
