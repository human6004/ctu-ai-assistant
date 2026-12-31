import math
from typing import Any, cast
from uuid import uuid4

import pytest

from ctu_assistant import endpoints


def test_no_endpoint_or_implicit_fallback(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("LLM_BASE_URL", raising=False)
    assert endpoints.chat() is None
    monkeypatch.setenv("LLM_MODEL", "custom/model:4")
    url = "http://localhost:8100/v1"
    monkeypatch.setenv("LLM_BASE_URL", url)
    release = uuid4()
    model = endpoints.chat()
    assert model and not model.allowed(release)
    monkeypatch.setenv("LLM_ACCESS", "public-test@" + url)
    model = endpoints.chat()
    assert model and not model.allowed(release)
    monkeypatch.setenv("AI_PUBLIC_RELEASE", str(release))
    monkeypatch.setenv("LLM_API_KEY", "test")
    model = endpoints.chat()
    assert model and model.allowed(release) and not model.allowed(uuid4())
    assert not model.allowed(release, "chưa duyệt")
    monkeypatch.setenv("AI_PUBLIC_INPUTS", '["đã duyệt"]')
    model = endpoints.chat()
    assert model and model.allowed(release, "đã duyệt")
    import httpx

    response = httpx.Response(
        200, content=b'{"choices":[{"message":{"content":"deny","content":"allow"}}]}'
    )
    monkeypatch.setattr("httpx.post", lambda *a, **kw: response)
    with pytest.raises(ValueError, match="Duplicate JSON field"):
        model.post("/chat/completions")
    assert not model.allowed(release, "đã duyệt", "bổ sung riêng")
    monkeypatch.setenv("LLM_BASE_URL", "https://other.example.org/v1")
    changed = endpoints.chat()
    assert changed and not changed.allowed(release)
    for invalid in (
        "http://example.org/v1",
        "https://user@example.org",
        "https://example.org/?key=x",
    ):
        monkeypatch.setenv("LLM_BASE_URL", invalid)
        with pytest.raises(ValueError):
            endpoints.chat()


def test_embeddings_check_response(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("EMBEDDING_ACCESS", "trusted@http://localhost:1234/v1")
    monkeypatch.setenv("EMBEDDING_MODEL", "demo")
    monkeypatch.setenv("EMBEDDING_BASE_URL", "http://localhost:1234/v1")
    monkeypatch.setenv("EMBEDDING_DIMENSION", "2")
    port = endpoints.embeddings()
    assert port
    body: dict[str, Any] = {"model": "demo", "data": [{"index": 0, "embedding": [3, 4]}]}
    monkeypatch.setattr(endpoints.Endpoint, "post", lambda *a, **kw: body)
    assert port.embed(["x"]) == [[0.6, 0.8]]
    for vector in ([1], [0, 0], [math.inf, 1], [True, 2]):
        body["data"][0]["embedding"] = vector
        with pytest.raises(ValueError):
            port.embed(["x"])
    body.update(model="other", data=[{"index": 0, "embedding": [3, 4]}])
    with pytest.raises(ValueError):
        port.embed(["x"])


def test_agent_rejects_untrusted_calls_and_missing_refs() -> None:
    import json

    from ctu_assistant.ai.agent import Search, action, result

    messages: list[dict[str, Any]] = []
    result(
        messages,
        "fulltext",
        Search(query="test"),
        [],
        {
            "id": "a",
            "extra_content": {"provider": {"thought_signature": "opaque", "other": "PRIVATE"}},
        },
    )
    call_data = messages[0]["tool_calls"][0]
    assert call_data["extra_content"] == {"provider": {"thought_signature": "opaque"}}
    assert call_data["id"] == "a" and "PRIVATE" not in str(messages)

    def call(name: str, **args: object) -> tuple[str, object]:
        return action(
            {
                "tool_calls": [
                    {
                        "id": "test",
                        "type": "function",
                        "function": {"name": name, "arguments": json.dumps(args)},
                    }
                ]
            }
        )

    with pytest.raises(ValueError, match="Duplicate"):
        action(
            {
                "tool_calls": [
                    {
                        "type": "function",
                        "function": {"name": "traversal", "arguments": '{"ref":1,"ref":2}'},
                    }
                ]
            }
        )
    assert call("fulltext", query="Nghỉ phép")[0] == "fulltext"
    assert (
        call(
            "answer",
            claims=[{"text": "a", "refs": [1]}, {"text": "b", "refs": [2]}],
            missing="none",
        )[0]
        == "answer"
    )
    invalid: list[tuple[str, dict[str, Any]]] = [
        ("cypher", {"query": "MATCH (n)"}),
        ("vector", {"query": "text", "limit": 999}),
        ("traversal", {"ref": -1}),
        ("answer", {"claims": [{"text": "x", "refs": []}], "missing": "none"}),
        ("answer", {"claims": [{"text": "x", "refs": [True]}], "missing": "none"}),
        ("answer", {"claims": [{"text": "x", "refs": [0]}], "missing": "none"}),
        ("answer", {"claims": [{"text": "", "refs": [1, 2]}], "missing": "none"}),
    ]
    for name, args in invalid:
        with pytest.raises(ValueError):
            call(name, **args)


def test_remote_embedding_never_sends_unapproved_text(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("EMBEDDING_MODEL", "test")
    monkeypatch.setenv("EMBEDDING_BASE_URL", "https://example.org/v1")
    monkeypatch.setenv("EMBEDDING_API_KEY", "test")
    monkeypatch.setenv("EMBEDDING_DIMENSION", "2")
    monkeypatch.setattr(endpoints.Endpoint, "post", lambda *a, **kw: pytest.fail("Network call"))
    port = endpoints.embeddings()
    assert port
    with pytest.raises(ValueError):
        port.embed(["x"])
    monkeypatch.setenv("EMBEDDING_ACCESS", "public-test@https://example.org/v1")
    release = uuid4()
    monkeypatch.setenv("AI_PUBLIC_RELEASE", str(release))
    port = endpoints.embeddings()
    assert port and port.allowed(release) and not port.allowed(uuid4())
    with pytest.raises(ValueError):
        port.embed(["private"])
    with pytest.raises(ValueError):
        port.embed(["private"], release_id=release)


def test_agent_uses_results_and_stops_on_repeat(monkeypatch: pytest.MonkeyPatch) -> None:
    import asyncio
    import json
    from datetime import date

    from ctu_assistant.ai.public import Answer, GraphRelease, Run, UserContext
    from ctu_assistant.ai.retrieval import HybridSearchResult, SourceUnavailableError
    from ctu_assistant.ai.runtime import Runtime
    from ctu_assistant.models import EmbeddingProfile

    monkeypatch.setenv("LLM_ACCESS", "trusted@http://localhost:1234/v1")
    monkeypatch.setenv("LLM_BASE_URL", "http://localhost:1234/v1")
    monkeypatch.setenv("LLM_MODEL", "test")
    model = endpoints.chat()
    assert model
    profile = EmbeddingProfile(model_id="demo", dimension=2, normalization="l2")
    run = Run(
        "request",
        uuid4(),
        uuid4(),
        UserContext(uuid4()),
        "Tra cứu quy định",
        date.today(),
        GraphRelease(uuid4(), "blue", profile),
    )
    runtime = Runtime(model)
    seen: list[str] = []

    class Unavailable:
        def __init__(self) -> None:
            self.profile = profile

        def embed(self, texts: list[str]) -> list[list[float]]:
            raise AssertionError

    runtime.retriever.embeddings = Unavailable()

    async def search(*args: Any, **kw: Any) -> HybridSearchResult:
        seen.append(kw["channel"])
        if kw["channel"] == "vector":
            raise SourceUnavailableError("embedding_failed")
        return HybridSearchResult([], [], (), {}, 0, "1", "f06")

    async def complete(
        messages: list[dict[str, Any]], tokens: int, **options: Any
    ) -> dict[str, Any]:
        if seen:
            assert messages[-1]["role"] == "tool"
            assert "clarify" not in {x["function"]["name"] for x in options["tools"]}
            assert "vector" not in {x["function"]["name"] for x in options["tools"]}
            assert json.loads(messages[-1]["content"]) == (
                {"error": "embedding_unavailable"} if len(seen) == 1 else []
            )
        name = "fulltext" if seen else "vector"
        return {
            "tool_calls": [
                {
                    "type": "function",
                    "function": {"name": name, "arguments": json.dumps({"query": "quy định"})},
                }
            ]
        }

    monkeypatch.setattr(runtime.retriever, "hybrid_search", search)
    monkeypatch.setattr(model, "complete", complete)

    async def execute() -> Answer:
        [result] = [e async for e in runtime.start_run(run) if isinstance(e, Answer)]
        return result

    answer = asyncio.run(execute())
    assert seen == ["vector", "fulltext"]
    assert answer.status == "ABSTAINED" and answer.trace and answer.trace.model_calls == 3


def test_remote_without_permission_uses_no_network(monkeypatch: pytest.MonkeyPatch) -> None:
    import asyncio
    from datetime import date

    from ctu_assistant.ai.public import Answer, GraphRelease, Run, UserContext
    from ctu_assistant.ai.runtime import Runtime
    from ctu_assistant.models import EmbeddingProfile

    monkeypatch.setenv("LLM_BASE_URL", "https://example.org/v1")
    monkeypatch.setenv("LLM_API_KEY", "test")
    monkeypatch.setenv("LLM_MODEL", "demo")
    monkeypatch.setenv("LLM_ACCESS", "public-test@https://example.org/v1")
    monkeypatch.setenv("AI_PUBLIC_INPUTS", '["Một câu đã duyệt"]')
    monkeypatch.setattr(endpoints.Endpoint, "post", lambda *a, **kw: pytest.fail("Network call"))
    profile = EmbeddingProfile(model_id="demo", dimension=2, normalization="l2")
    run = Run(
        "request",
        uuid4(),
        uuid4(),
        UserContext(uuid4()),
        "Tra cứu thông tin cá nhân",
        date.today(),
        GraphRelease(uuid4(), "blue", profile),
    )

    assert run.release
    monkeypatch.setenv("AI_PUBLIC_RELEASE", str(run.release.release_id))

    async def execute() -> Answer:
        [result] = [
            e async for e in Runtime(endpoints.chat()).start_run(run) if isinstance(e, Answer)
        ]
        return result

    answer = asyncio.run(execute())
    assert answer.status == "UNAVAILABLE" and answer.trace and answer.trace.model_calls == 0


@pytest.mark.parametrize(
    ("missing", "status", "repeat", "limited"),
    [
        ("none", "ANSWERED", False, False),
        ("invalid_ref", "PARTIAL", False, False),
        ("no_tool", "UNAVAILABLE", False, False),
        ("duplicate_verdict", "UNAVAILABLE", False, False),
        ("second_hop", "ABSTAINED", False, False),
        ("recycled", "ABSTAINED", False, False),
        ("amount_limit", "PARTIAL", False, True),
        ("amount_limit", "PARTIAL", True, False),
        ("deadline", "PARTIAL", True, False),
    ],
)
def test_agent_verifies_independent_claims_without_sending_history(
    monkeypatch: pytest.MonkeyPatch, missing: str, status: str, repeat: bool, limited: bool
) -> None:
    import asyncio
    import json
    from datetime import date

    from ctu_assistant.ai.public import Answer, GraphRelease, PreviousTurn, Run, UserContext
    from ctu_assistant.ai.retrieval import BudgetConfig, EvidenceItem, HybridSearchResult
    from ctu_assistant.ai.runtime import Runtime
    from ctu_assistant.models import EmbeddingProfile

    release = GraphRelease(
        uuid4(), "blue", EmbeddingProfile(model_id="demo", dimension=2, normalization="l2")
    )
    monkeypatch.setenv("LLM_BASE_URL", "https://example.org/v1")
    monkeypatch.setenv("LLM_ACCESS", "public-test@https://example.org/v1")
    monkeypatch.setenv("LLM_API_KEY", "test")
    monkeypatch.setenv("LLM_MODEL", "demo")
    monkeypatch.setenv("AI_PUBLIC_RELEASE", str(release.release_id))
    monkeypatch.setenv("AI_PUBLIC_INPUTS", '["Mượn được mấy cuốn, trong bao lâu?"]')
    model = endpoints.chat()
    assert model
    previous = cast(PreviousTurn, {"question": "PRIVATE", "source_units": ["TEST/1 · Điều 3"]})
    runtime = Runtime(
        model,
        read_turn=lambda *_: previous,
        budget_config=BudgetConfig(max_tool_calls=9) if limited else None,
    )
    run = Run(
        "test",
        uuid4(),
        uuid4(),
        UserContext(uuid4(), position="PRIVATE"),
        "Mượn được mấy cuốn, trong bao lâu?",
        date.today(),
        release,
    )
    evidence = [
        EvidenceItem(
            "d",
            "TEST/1",
            "Test",
            "Test",
            str(i),
            f"Điều {i}",
            str(i),
            "2021-01-01",
            None,
            text,
            str(i),
            "a" * 64,
            1,
            0,
            len(text.encode()),
            str(i),
            str(release.release_id),
        )
        for i, text in enumerate(["Mỗi người được mượn 3 cuốn.", "Thời hạn mượn là 10 ngày."], 1)
    ]

    searches = 0

    async def search(*args: Any, **kw: Any) -> HybridSearchResult:
        nonlocal searches
        searches += 1
        for _ in range(3):
            kw["budget"].consume_tool()
        if missing in {"second_hop", "recycled"}:
            # Re-resolving a prior traversal hit alongside a fresh text search must not promote it.
            return HybridSearchResult(
                evidence[:searches],
                [],
                (kw["channel"],),
                {kw["channel"]: 1},
                1,
                "1",
                "f06",
                direct_units=frozenset({"1"}) if kw["channel"] == "fulltext" else frozenset(),
            )
        assert kw["channel"] == "fulltext" and kw["query"] == "mượn sách"
        return HybridSearchResult(evidence, [], ("fulltext",), {"fulltext": 2}, 2, "1", "f06")

    async def readback(*args: Any, **kw: Any) -> dict[str, tuple[EvidenceItem, bool]]:
        kw["budget"].consume_tool()
        return {e.version_id: (e, True) for e in evidence}

    async def complete(messages: list[dict[str, Any]], tokens: int, **opts: Any) -> dict[str, Any]:
        assert "PRIVATE" not in str(messages)
        if fmt := opts.get("response_format"):
            if missing == "duplicate_verdict":
                return {
                    "content": '{"verdicts":[{"claim_id":"c1","support_status":"UNSUPPORTED","support_status":"SUPPORTED"},{"claim_id":"c2","support_status":"SUPPORTED"}]}'
                }
            schema = fmt["json_schema"]["schema"]["$defs"]["ClaimVerdict"]
            assert set(schema["properties"]) == set(schema["required"])
            return {
                "content": json.dumps(
                    {
                        "verdicts": [
                            {"claim_id": f"c{i}", "support_status": "SUPPORTED"} for i in (1, 2)
                        ]
                    }
                )
            }
        if missing == "recycled" and searches == 2:
            return {
                "tool_calls": [
                    {
                        "type": "function",
                        "function": {
                            "name": "fulltext",
                            "arguments": json.dumps({"query": "thư viện"}),
                        },
                    }
                ]
            }
        if missing in {"second_hop", "recycled"} and searches:
            return {
                "tool_calls": [
                    {
                        "type": "function",
                        "function": {
                            "name": "traversal",
                            "arguments": json.dumps({"ref": min(2, searches)}),
                        },
                    }
                ]
            }
        if len(messages) > 2 and (not repeat or len(messages) > 4):
            assert messages[3]["tool_call_id"] == "abc"
            if missing == "no_tool":
                return {"content": "PRIVATE"}
            if repeat or limited:
                assert {t["function"]["name"] for t in opts["tools"]} == {"answer", "abstain"}
            rows = json.loads(messages[3]["content"])
            name = "answer"
            params: dict[str, Any] = {
                "claims": [{"text": "", "refs": [r["ref"]]} for r in rows],
                "missing": "none" if missing in {"invalid_ref", "duplicate_verdict"} else missing,
            }
            if missing == "invalid_ref":
                params["claims"].append({"text": "PRIVATE", "refs": [99]})
        else:
            assert "TEST/1" in messages[1]["content"]
            name = "fulltext"
            params = {"query": "mượn sách"}
        return {
            "tool_calls": [
                {
                    "id": "abc",
                    "type": "function",
                    "function": {"name": name, "arguments": json.dumps(params)},
                }
            ]
        }

    monkeypatch.setattr(runtime.retriever, "hybrid_search", search)
    monkeypatch.setattr(runtime.retriever, "read_versions", readback)
    monkeypatch.setattr(model, "complete", complete)

    async def execute() -> Answer:
        [answer] = [e async for e in runtime.start_run(run) if isinstance(e, Answer)]
        return answer

    answer = asyncio.run(execute())
    if missing in {"second_hop", "recycled"}:
        assert searches == (3 if missing == "recycled" else 2)
        assert answer.status == status and not answer.citations
        assert answer.trace and answer.trace.channels_used == ["fulltext", "traversal"]
        return
    assert searches == 1
    assert answer.trace and answer.trace.channels_used == ["fulltext"]
    if missing == "duplicate_verdict":
        assert answer.status == "UNAVAILABLE" and not answer.citations
        return
    if missing == "no_tool":
        assert answer.status == status and answer.trace.model_calls == 2
        assert not answer.citations and "PRIVATE" not in answer.text
        return
    assert answer.status == status and answer.trace and answer.trace.model_calls == 3 + repeat
    assert [c.quote for c in answer.citations] == [e.quote for e in evidence]
    assert [c.text for c in answer.claims] == [e.quote for e in evidence]
    assert ("mức áp dụng" in answer.text) == (missing == "amount_limit")
    if missing == "deadline":
        assert "chưa đủ căn cứ để kết luận về thời hạn" not in answer.text
        assert "chưa đủ căn cứ" in answer.text


def test_summary_cannot_turn_permission_into_obligation() -> None:
    from ctu_assistant.ai.rules import preserves_case_condition

    assert not preserves_case_condition("Bạn đọc phải mượn sách.", "Bạn đọc được mượn sách.")


def test_only_plain_citation_requests_bypass_agent() -> None:
    import asyncio
    from datetime import date

    from fakes.models import ScriptedChatModel

    from ctu_assistant.ai.planning import resolve_dates, route_question
    from ctu_assistant.ai.retrieval import Budget

    class ToolModel:
        profile = "custom"

        def allowed(self, release_id: object, *inputs: str) -> bool:
            return False

        async def complete(
            self, messages: object, max_tokens: int, **options: Any
        ) -> dict[str, Any]:
            raise AssertionError("Routing does not call the model")

        async def structured(
            self, task: str, messages: object, schema: object, *, max_tokens: int
        ) -> object:
            raise AssertionError("Routing does not call the model")

    model = ToolModel()
    ref = "Khoản 2 Điều 5 của văn bản 01/2026/QĐ-ĐHCT"
    today = date(2026, 5, 1)
    issued = "Điều 5 của Quyết định (01/2026/QĐ-ĐHCT) ngày 01/01/2026"
    assert resolve_dates(issued, question_date=today) == (today, None, "question_date")
    two_dates = f"{ref} tại ngày 15/01/2026, tại ngày 15/02/2026"
    for adapter in (None, ScriptedChatModel()):
        decision = asyncio.run(
            route_question(
                two_dates, has_release=True, model=adapter, budget=Budget(), model_timeout=1
            )
        )
        assert decision.path == "needs_planner"
    for suffix in (
        "cho sự việc xảy ra ngày 15/01/2026",
        "cho sự việc xảy ra vào ngày 15/01/2026",
        "ban hành vào ngày 01/01/2026",
        "cho hồ sơ đã nộp vào ngày 15/03/2026",
        "có ngày ban hành là ngày 15/01/2026",
        "cho hồ sơ phát sinh ngày 15/03/2026, nộp ngày 10/04/2026, xét tại ngày 01/05/2026",
    ):
        decision = asyncio.run(
            route_question(
                f"{ref} {suffix}", has_release=True, model=None, budget=Budget(), model_timeout=1
            )
        )
        assert decision.path == "direct_lookup", suffix
    for question, expected in (
        (ref, "direct_lookup"),
        (f"Trích nguyên văn {ref}", "direct_lookup"),
        (
            "Trích Khoản 2 Điều 5 Quy định về chế độ báo cáo và công tác phí số 01/2026/QĐ-ĐHCT",
            "direct_lookup",
        ),
        (f"Xem {ref} tại ngày 15/01/2026", "direct_lookup"),
        (f"{ref} ngày 01/01/2026 tại ngày 16/02/2026", "direct_lookup"),
        (f"{ref} tại ngày 15 tháng 1 năm 2026", "direct_lookup"),
        (two_dates, "agent"),
        (f"{ref},tại ngày 15/01/2026", "direct_lookup"),
        (f"Trích nguyên văn {ref} tại ngày 31/02/2026", "needs_planner"),
        ("Trích Điều 5 và 6 của văn bản số 01/2026/QĐ-ĐHCT", "agent"),
        ("TRÍCH ĐIỀU 5 VÀ PHÂN TÍCH QUYẾT ĐỊNH SỐ 01/2026/QĐ-ĐHCT", "agent"),
        ("Trích Điều 5 của quyết định số 01/2026/QĐ-ĐHCT", "direct_lookup"),
        ("Xem Điều 5 của quyết định số 01/2026/QĐ-ĐHCT", "direct_lookup"),
        ("Trích Điều 5 rồi giải thích Quyết định số 01/2026/QĐ-ĐHCT", "agent"),
        ("Trích Điều 5 và phân tích Quyết định số 01/2026/QĐ-ĐHCT", "agent"),
        ("Trích Điều 5 áp dụng cho tôi theo văn bản số 01/2026/QĐ-ĐHCT", "agent"),
        ("Trích Điều 5 và giải thích Quyết định số 01/2026/QĐ-ĐHCT", "agent"),
        ("Trích nguyên văn Điều 5 của Quy chế đào tạo 01/2026/QĐ-ĐHCT", "direct_lookup"),
        (f"Giải thích {ref} giúp tôi.", "agent"),
        (f"Theo {ref} tôi nộp sau 8 ngày thì sao?", "agent"),
        (f"Trích {ref} rồi đánh giá hồ sơ này.", "agent"),
    ):
        decision = asyncio.run(
            route_question(
                question, has_release=True, model=model, budget=Budget(), model_timeout=1
            )
        )
        assert decision.path == expected, question

    for question in (
        "Theo Điều 110 của Bộ luật Lao động 45/2019/QH14 tôi nghỉ 8 giờ thì sao?",
        "Trích nguyên văn Điều 110 của Bộ luật Hình sự 45/2019/QH14",
    ):
        decision = asyncio.run(
            route_question(question, has_release=True, model=None, budget=Budget(), model_timeout=1)
        )
        assert decision.path != "direct_lookup" or decision.document_title == "bộ luật hình sự"
