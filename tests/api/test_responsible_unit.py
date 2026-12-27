"""Ticket 20, Seam 1. Only the release can establish responsibility."""

import json
from pathlib import Path
from typing import Any

import pytest
from api import test_direct_citation as trial
from fixtures.builder import login
from neo4j import Driver
from testcontainers.community.neo4j import Neo4jContainer

from ctu_assistant.ai.retrieval import BudgetConfig

infra = trial.infra
scoped_infra = trial.infra
type Infra = tuple[str, dict[str, Neo4jContainer], dict[str, Driver]]

OLD = "Phòng Hồ sơ cũ phụ trách cấp bản sao."
NEW = "Phòng Lưu trữ phụ trách cấp bản sao."
JOINT = "Ban Văn thư cùng phụ trách cấp bản sao."
STEP = "Bước 1: Ban Văn thư nhận báo cáo kiểm kê."
LIMITED = "Phòng Lưu trữ phụ trách cấp bản dịch cho giảng viên."


def snapshot(root: Path, *, scoped: bool = False) -> str:
    lines = [OLD, NEW, JOINT]
    start = "2025-01-01"
    change = "2026-01-01"
    orgs: list[dict[str, Any]] = [
        {"key": "old", "name": "Phòng Hồ sơ cũ", "effective_from": start, "effective_to": change},
        {"key": "new", "name": "Phòng Lưu trữ", "effective_from": change, "renamed_from": "old"},
        {"key": "joint", "name": "Ban Văn thư", "effective_from": change},
    ]
    for i, org in enumerate(orgs, 1):
        org.update(source=f"a{i}", verified=True)
    doc: dict[str, Any] = {
        "key": "D20",
        "kind": "Decision",
        "number": "20/2025/QĐ-ĐHCT",
        "title": "Phân công nhiệm vụ thử",
        "issuer": "CTU thử",
        "issued": start,
        "effective_from": start,
        "organizations": orgs,
        "functions": [
            {
                "organization": org["key"],
                "source": org["source"],
                "text": text,
                "topic": "cấp bản sao",
                "effective_from": org["effective_from"],
                "verified": True,
            }
            for org, text in zip(orgs, lines, strict=True)
        ],
        "procedures": [
            {
                "key": "báo cáo kiểm kê",
                "version": "1",
                "source": "a4",
                "verified": True,
                "steps": [
                    {
                        "order": 1,
                        "organization": "joint",
                        "source": "a4",
                        "verified": True,
                        "text": STEP,
                    }
                ],
            }
        ],
        "units": [
            {
                "key": f"a{i}",
                "text": text,
                "page": i,
                "location": f"Điều {i}",
                "number": str(i),
                "kind": "ARTICLE",
            }
            for i, text in enumerate([*lines, STEP], 1)
        ],
        "method": "manual",
        "source_hash": trial.put(root, "\f".join([*lines, STEP])),
        "distribution": "all",
        "publish_metadata": True,
    }
    if scoped:
        for unit, org_key in zip(doc["units"][1:3], ("new", "joint"), strict=True):
            unit["application"] = {
                "verified": True,
                "topic": "cấp bản sao",
                "norm_aspect": "responsible_unit",
                "norm_value": org_key,
            }
        doc["source_hash"] = trial.put(root, "\f".join([*lines, STEP, LIMITED]))
        doc["units"].append(
            {
                "key": "a5",
                "text": LIMITED,
                "page": 5,
                "location": "Điều 5",
                "number": "5",
                "kind": "ARTICLE",
                "application": {
                    "verified": True,
                    "topic": "cấp bản dịch",
                    "subjects": {"occupation": "Giảng viên"},
                },
            }
        )
        doc["functions"].append(
            {
                "organization": "new",
                "source": "a5",
                "text": LIMITED,
                "topic": "cấp bản dịch",
                "effective_from": change,
                "verified": True,
            }
        )
    note = "Sửa đổi khoản phân công Phòng Hồ sơ cũ."
    amendment = {
        "key": "D21",
        "kind": "Decision",
        "number": "21/2025/QĐ-ĐHCT",
        "title": "Thay đổi phân công thử",
        "issuer": "CTU thử",
        "issued": "2025-05-01",
        "effective_from": "2025-05-01",
        "method": "manual",
        "source_hash": trial.put(root, note),
        "distribution": "all",
        "publish_metadata": True,
        "units": [
            {
                "text": note,
                "key": "amend",
                "page": 1,
                "location": "Điều 1",
                "kind": "ARTICLE",
                "number": "1",
            }
        ],
        "relations": [
            {
                "source_label": "Sửa đổi",
                "source": "amend",
                "target": "D20",
                "unit": "a1",
                "effective_from": "2025-05-01",
                "effective_to": "2025-08-01",
                "verified": True,
                "content_verified": False,
            }
        ],
    }
    return trial.put(
        root, json.dumps({"version": "v1", "records": [doc, amendment]}, ensure_ascii=False)
    )


@pytest.fixture(scope="module")
def release(infra: Infra, tmp_path_factory: pytest.TempPathFactory) -> str:
    owner, _, drivers = infra
    root = tmp_path_factory.mktemp("assignments")
    embeddings = trial.SemanticEmbeddings()
    with trial.make_client(owner, model=None, embeddings=embeddings, graphs=drivers) as web:
        return trial.stage_and_verify(owner, web, root, drivers, embeddings, snapshot(root))


def test_renamed_and_joint_units_have_their_own_verified_citations(
    infra: Infra, release: str
) -> None:
    owner, _, drivers = infra
    with trial.make_client(owner, model=None, embeddings=None, graphs=drivers) as web:
        login(web, "USER")
        for day, expected in [
            ("31/12/2025", {"Phòng Hồ sơ cũ": OLD}),
            ("01/01/2026", {"Phòng Lưu trữ": NEW, "Ban Văn thư": JOINT}),
        ]:
            run_id, events, messages = trial.ask_and_read(
                web, f"Tại ngày {day}, việc cấp bản sao do đơn vị nào phụ trách?"
            )
            trace = web.get(f"runs/{run_id}").json()["trace"]
            assert trace["evidence_count"] == len(expected)
            assert trace["candidates_by_channel"]["assignments"] == len(expected)
            reply = messages[-1]
            assert reply["status"] == "ANSWERED", reply
            assert reply["release_id"] == release
            guidance = reply["contact_guidance"]
            assert events[-1]["contact_guidance"] == guidance
            assert guidance["kind"] == "assigned"
            assert {u["name"] for u in guidance["units"]} == expected.keys()
            citations = {c["claim_id"]: c["quote"] for c in reply["citations"]}
            assert len(citations) == len(expected)
            for unit in guidance["units"]:
                assert unit["name"] in reply["text"]
                assert [citations[k] for k in unit["claim_ids"]] == [expected[unit["name"]]]
                if unit["org_id"] != "new":
                    assert not any(unit.get(key) for key in ("phone", "email", "address"))


def test_partial_uses_verified_step_even_when_procedure_key_is_not_in_question(
    infra: Infra, release: str
) -> None:
    def handle(task: str, payload: dict[str, Any]) -> object:
        if task == "router":
            return {"intents": ["deadline"], "complexity": "simple", "out_of_scope": False}
        if task == "answer":
            step = next(e for e in payload["evidence"] if e["quote"] == STEP)
            return {
                "claims": [
                    {"claim_id": "first", "text": STEP, "evidence_refs": [step["version_id"]]}
                ],
                "gaps": [{"gap_id": "due", "description": "Chưa rõ thời hạn."}],
            }
        assert task == "verifier"
        return {"verdicts": [{"claim_id": "first", "support_status": "SUPPORTED"}]}

    owner, _, drivers = infra
    with trial.make_client(
        owner,
        model=trial.ScriptedChatModel(handle),
        embeddings=trial.SemanticEmbeddings(),
        graphs=drivers,
    ) as web:
        login(web, "USER")
        _, events, messages = trial.ask_and_read(
            web, "Thời hạn nhận báo cáo tại bước 1 là khi nào?"
        )
    reply = messages[-1]
    assert reply["status"] == "PARTIAL", reply
    guidance = reply["contact_guidance"]
    assert events[-1]["contact_guidance"] == guidance
    assert guidance["kind"] == "assigned"
    (unit,) = guidance["units"]
    assert unit["name"] == "Ban Văn thư"
    assert unit["claim_ids"] == ["first"]
    assert [c["quote"] for c in reply["citations"]] == [STEP]


@pytest.mark.parametrize(
    ("shared_claim", "source_fails"), [(False, False), (True, False), (False, True)]
)
def test_expert_interpretation_prefers_assignment_over_topic(
    infra: Infra,
    release: str,
    shared_claim: bool,
    source_fails: bool,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from api.test_contact_guidance import seed_contacts

    owner, _, drivers = infra
    seed_contacts(owner, release, "old", topics=("diễn giải chuyên môn",))
    seed_contacts(owner, release, "new", fields={"email": ("lt@example.org", "fixture:registry")})

    def handle(task: str, payload: dict[str, Any]) -> object:
        if task == "router":
            return {"intents": ["lookup_content"], "complexity": "simple", "out_of_scope": False}
        if task == "answer":
            quotes = [NEW, JOINT] if shared_claim else [NEW]
            refs = [e["version_id"] for e in payload["evidence"] if e["quote"] in quotes]
            assert len(refs) == len(quotes)
            text = NEW if shared_claim else NEW.removesuffix(".")
            return {"claims": [{"claim_id": "copy", "text": text, "evidence_refs": refs}]}
        assert task == "verifier"
        if source_fails:

            def unavailable(*args: Any, **kwargs: Any) -> None:
                raise OSError("fixture graph offline")

            monkeypatch.setattr(drivers["neo4j-blue"], "session", unavailable)
        return {"verdicts": [{"claim_id": "copy", "support_status": "SUPPORTED"}]}

    with trial.make_client(
        owner,
        model=trial.ScriptedChatModel(handle),
        embeddings=trial.SemanticEmbeddings(),
        graphs=drivers,
    ) as web:
        login(web, "USER")
        _, events, messages = trial.ask_and_read(
            web, "Quy định cấp bản sao cần diễn giải chuyên môn thế nào tại ngày 02/02/2026?"
        )
    if source_fails:
        assert events[-1]["status"] == "UNAVAILABLE", events[-1]
        assert messages[-1]["abstain_reason"] == "source_unavailable"
        assert NEW not in str([events, messages])
        return
    assert events[-1]["status"] == "ANSWERED", events[-1]
    guidance = messages[-1]["contact_guidance"]
    assert guidance == events[-1]["contact_guidance"]
    assert guidance["kind"] == "assigned"
    assert {u["org_id"]: u["email"] for u in guidance["units"]} == {
        "new": "lt@example.org",
        "joint": None,
    }
    assert {c["quote"] for c in messages[-1]["citations"]} == {NEW, JOINT}
    for unit in guidance["units"]:
        sources = [
            c["quote"] for c in messages[-1]["citations"] if c["claim_id"] in unit["claim_ids"]
        ]
        assert sources == [{"new": NEW, "joint": JOINT}[unit["org_id"]]]


@pytest.mark.parametrize(
    "query",
    [
        "đơn vị nào phụ trách cấp bản sao",
        "đơn vị nào phụ trách",
        "do đơn vị nào phụ trách",
        "phụ trách là đơn vị nào",
    ],
)
def test_question_naming_an_article_uses_only_that_assignment(
    infra: Infra, release: str, query: str
) -> None:
    owner, _, drivers = infra
    with trial.make_client(owner, model=None, embeddings=None, graphs=drivers) as web:
        login(web, "USER")
        _, events, messages = trial.ask_and_read(
            web,
            f"Theo Điều 2 Quyết định 20/2025/QĐ-ĐHCT, {query} tại ngày 01/02/2026?",
        )
    assert events[-1]["status"] == "ANSWERED"
    guidance = messages[-1]["contact_guidance"]
    assert guidance["kind"] == "assigned"
    assert [u["name"] for u in guidance["units"]] == ["Phòng Lưu trữ"]
    assert [c["quote"] for c in messages[-1]["citations"]] == [NEW]


def test_citing_an_article_does_not_assign_an_unrelated_topic(infra: Infra, release: str) -> None:
    owner, _, drivers = infra
    with trial.make_client(owner, model=None, embeddings=None, graphs=drivers) as web:
        login(web, "USER")
        _, events, messages = trial.ask_and_read(
            web,
            "Theo Điều 2 Quyết định 20/2025/QĐ-ĐHCT, đơn vị nào phụ trách học bổng tại ngày 01/02/2026?",
        )
    assert messages[-1]["contact_guidance"] == {"kind": "unknown", "units": []}
    assert events[-1]["status"] == "ABSTAINED"
    assert "Phòng Lưu trữ" not in str(events)


@pytest.mark.parametrize(
    "article, topic", [(2, "học bổng"), (4, "bước 1 xét học bổng"), (4, "bước 1 báo cáo học bổng")]
)
def test_expert_guidance_does_not_inherit_an_unrelated_citation(
    infra: Infra, release: str, article: int, topic: str
) -> None:
    owner, _, drivers = infra
    with trial.make_client(owner, model=None, embeddings=None, graphs=drivers) as web:
        login(web, "USER")
        _, events, messages = trial.ask_and_read(
            web,
            f"Theo Điều {article} Quyết định 20/2025/QĐ-ĐHCT, {topic} cần diễn giải chuyên môn thế nào tại ngày 01/02/2026?",
        )
    assert events[-1]["contact_guidance"] == {"kind": "unknown", "units": []}
    assert messages[-1]["contact_guidance"] == events[-1]["contact_guidance"]


def test_responsibility_cannot_come_from_a_different_document(infra: Infra, release: str) -> None:
    owner, _, drivers = infra
    with trial.make_client(owner, model=None, embeddings=None, graphs=drivers) as web:
        login(web, "USER")
        _, events, messages = trial.ask_and_read(
            web,
            "Theo Quyết định 21/2025/QĐ-ĐHCT, đơn vị nào phụ trách cấp bản sao tại ngày 01/02/2026?",
        )
    assert events[-1]["status"] == "ABSTAINED"
    assert messages[-1]["contact_guidance"] == {"kind": "unknown", "units": []}
    assert not messages[-1]["citations"]


def test_expired_unit_cannot_be_suggested(infra: Infra, release: str) -> None:
    from api.test_contact_guidance import seed_contacts

    owner, _, drivers = infra
    seed_contacts(owner, release, "old", topics=("thực hành",))
    with trial.make_client(owner, model=None, embeddings=None, graphs=drivers) as web:
        login(web, "USER")
        for day, kind in [("31/12/2025", "suggested"), ("01/01/2026", "unknown")]:
            _, events, messages = trial.ask_and_read(
                web, f"Đơn vị nào phụ trách thực hành tại ngày {day}?"
            )
            assert events[-1]["contact_guidance"]["kind"] == kind
            assert events[-1]["contact_guidance"] == messages[-1]["contact_guidance"]


def test_assignment_respects_the_subject_of_its_provision(
    scoped_infra: Infra, tmp_path: Path
) -> None:
    owner, _, drivers = scoped_infra
    embeddings = trial.SemanticEmbeddings()
    with trial.make_client(owner, model=None, embeddings=embeddings, graphs=drivers) as admin:
        trial.stage_and_verify(
            owner, admin, tmp_path, drivers, embeddings, snapshot(tmp_path, scoped=True)
        )
    with trial.make_client(owner, model=None, embeddings=None, graphs=drivers) as web:
        login(web, "USER")
        for subject, status in [("giảng viên", "ANSWERED"), ("chuyên viên", "ABSTAINED")]:
            _, events, messages = trial.ask_and_read(
                web, f"Đơn vị nào phụ trách cấp bản dịch cho {subject} tại ngày 01/02/2026?"
            )
            assert events[-1]["status"] == status, events[-1]
            if status == "ANSWERED":
                assert [c["quote"] for c in messages[-1]["citations"]] == [LIMITED]
            else:
                assert events[-1]["contact_guidance"] == {"kind": "unknown", "units": []}
                assert "Phòng Lưu trữ" not in str(messages)
        run_id, events, _ = trial.ask_and_read(
            web, "Đơn vị nào phụ trách cấp bản dịch cho đồng nghiệp của tôi tại ngày 01/02/2026?"
        )
        assert events[-1]["status"] == "CLARIFY", events[-1]
        trace = web.get(f"runs/{run_id}").json()["trace"]
        assert trace["candidates_by_channel"]["assignments"] == 1
        assert "assignments" in trace["channels_used"]
        request = next(e for e in events if e["event"] == "clarify")
        response = web.post(
            f"runs/{run_id}/clarification",
            json={
                "clarification_id": request["clarification_id"],
                "answer": "Giảng viên. " + "Chi tiết. " * 197,
            },
        )
        assert response.status_code == 202
        resumed = trial.parse_sse(web.get(f"runs/{run_id}/events").text)
        assert resumed[-1]["status"] == "ANSWERED", resumed[-1]
        assert resumed[-1]["contact_guidance"]["units"][0]["org_id"] == "new"
        _, conflict, history = trial.ask_and_read(
            web, "Đơn vị nào phụ trách cấp bản sao tại ngày 01/02/2026?"
        )
        assert conflict[-1]["abstain_reason"] == "conflict", conflict[-1]
        assert conflict[-1]["contact_guidance"] == {"kind": "unknown", "units": []}
        assert {c["quote"] for c in history[-1]["citations"]} == {NEW, JOINT}


def test_joint_assignment_cannot_silently_overrun_candidate_limit(
    infra: Infra, release: str
) -> None:
    owner, _, drivers = infra
    with trial.make_client(
        owner,
        model=None,
        embeddings=None,
        graphs=drivers,
        budget_config=BudgetConfig(max_candidates_per_channel=1),
    ) as web:
        login(web, "USER")
        run_id, events, _ = trial.ask_and_read(
            web, "Đơn vị nào phụ trách cấp bản sao tại ngày 01/02/2026?"
        )
        trace = web.get(f"runs/{run_id}").json()["trace"]
    assert events[-1]["status"] == "ABSTAINED"
    assert events[-1]["contact_guidance"] == {"kind": "unknown", "units": []}
    assert trace["evidence_count"] == 0
    assert trace["channels_used"] == ["assignments"]
    assert trace["candidates_by_channel"] == {"assignments": 1}
    assert trace["budget_exhausted"] == "max_candidates_per_channel"
    assert trace["tool_calls"] == 1


def test_exhausted_lookup_cannot_replace_assignment_with_suggestion(
    infra: Infra, release: str
) -> None:
    from api.test_contact_guidance import seed_contacts

    owner, _, drivers = infra
    seed_contacts(owner, release, "joint", topics=("dịch vụ cấp bản sao",))
    with trial.make_client(
        owner,
        model=None,
        embeddings=None,
        graphs=drivers,
        budget_config=BudgetConfig(max_tool_calls=1),
    ) as web:
        login(web, "USER")
        _, events, messages = trial.ask_and_read(
            web,
            "Theo Điều 2 Quyết định 20/2025/QĐ-ĐHCT, đơn vị nào phụ trách dịch vụ cấp bản sao tại ngày 01/02/2026?",
        )
    assert events[-1]["status"] == "ABSTAINED"
    assert events[-1]["contact_guidance"] == {"kind": "unknown", "units": []}
    assert "Ban Văn thư" not in str(messages)


def test_unverified_amendment_cannot_establish_responsibility(infra: Infra, release: str) -> None:
    owner, _, drivers = infra
    with trial.make_client(owner, model=None, embeddings=None, graphs=drivers) as web:
        login(web, "USER")
        _, events, messages = trial.ask_and_read(
            web, "Đơn vị nào phụ trách cấp bản sao tại ngày 01/06/2025?"
        )
    assert events[-1]["status"] == "ABSTAINED"
    assert messages[-1]["contact_guidance"] == {"kind": "unknown", "units": []}
    assert "Phòng Hồ sơ cũ" not in str(events)


def test_unassigned_step_never_inherits_general_function(infra: Infra, release: str) -> None:
    owner, _, drivers = infra
    with trial.make_client(owner, model=None, embeddings=None, graphs=drivers) as web:
        login(web, "USER")
        _, events, messages = trial.ask_and_read(
            web, "Tại ngày 02/02/2026, đơn vị nào phụ trách bước 2 cấp bản sao?"
        )
    assert events[-1]["status"] == "ABSTAINED"
    assert messages[-1]["contact_guidance"] == {"kind": "unknown", "units": []}
    assert not messages[-1]["citations"]


@pytest.mark.parametrize(
    "fabrication",
    [
        "Ban Tự Đoán phụ trách cấp bản sao. Liên hệ fake@example.org.",
        "Nộp hồ sơ tại Ban Tự Đoán.",
        "Nộp hồ sơ tại ban tự đoán.",
        "Hồ sơ do ban tự đoán xử lý.",
        "Bộ phận Một Cửa nhận hồ sơ.",
        "Hồ sơ do đoàn thanh niên xử lý.",
        "Hồ sơ do công đoàn duyệt.",
    ],
)
def test_even_a_positive_model_verdict_cannot_invent_an_assignment_or_contact(
    infra: Infra, release: str, fabrication: str
) -> None:
    def handle(task: str, payload: dict[str, Any]) -> object:
        if task == "router":
            return {"intents": ["deadline"], "complexity": "simple", "out_of_scope": False}
        if task == "answer":
            ref = next(e["version_id"] for e in payload["evidence"] if e["quote"] == NEW)
            return {
                "claims": [
                    {
                        "claim_id": "fake",
                        "text": fabrication,
                        "evidence_refs": [ref],
                    }
                ]
            }
        assert task == "verifier"
        return {"verdicts": [{"claim_id": "fake", "support_status": "SUPPORTED"}]}

    owner, _, drivers = infra
    with trial.make_client(
        owner,
        model=trial.ScriptedChatModel(handle),
        embeddings=trial.SemanticEmbeddings(),
        graphs=drivers,
    ) as web:
        login(web, "USER")
        _, events, messages = trial.ask_and_read(
            web, "Thời hạn cấp bản sao tại ngày 10/01/2026 là bao lâu?"
        )
    for output in [events, messages]:
        assert "tự đoán" not in str(output).casefold()
        assert "fake@example.org" not in str(output)
    assert events[-1]["status"] == "ABSTAINED"
    guidance = events[-1]["contact_guidance"]
    assert guidance == messages[-1]["contact_guidance"]
    assert guidance["kind"] == "assigned"
    assert {u["org_id"] for u in guidance["units"]} == {"new", "joint"}
    assert {c["quote"] for c in messages[-1]["citations"]} == {NEW, JOINT}
