"""Published evidence and contact guidance on the run stream and in history."""

from datetime import date
from typing import Any

import psycopg
import pytest
from api import test_applicability_conflict as fixture
from api.test_applicability_conflict import (
    CNTT_CONF_TEXT,
    CNTT_PUB_TEXT,
    CNTT_SUP_GV,
    CTU_CONF_TEXT,
    CTU_PRINT_TEXT,
    CTU_PUB_TEXT,
    CTU_RULE_TEXT,
    ControlledEmbeddings,
)
from fakes.models import ScriptedChatModel
from fixtures.builder import ask_with_history, login_account, make_client
from neo4j import Driver

from ctu_assistant.ai.retrieval import Budget, BudgetConfig, Retriever

infra = fixture.infra
active_release_and_accounts = fixture.active_release_and_accounts


@pytest.mark.parametrize(("limit", "reason"), [(6, "insufficient_evidence"), (None, "conflict")])
def test_conflict_hides_unchecked_quotes_when_budget_runs_out(
    limit: int | None,
    reason: str,
    monkeypatch: pytest.MonkeyPatch,
    infra: tuple[str, dict[str, Driver]],
    active_release_and_accounts: tuple[str, dict[str, str]],
) -> None:
    owner, drivers = infra
    _, versions = active_release_and_accounts
    reads = []
    original = Retriever.read_versions

    async def readback(*args: Any, budget: Budget, **kwargs: Any) -> Any:
        reads.append(set(kwargs["version_ids"]))
        # Exhaust the budget at readback regardless of the number of scope checks.
        while budget.tool_calls < budget.max_tool_calls:
            budget.consume_tool()
        return await original(*args, budget=budget, **kwargs)

    monkeypatch.setattr(Retriever, "read_versions", readback)

    def handle(task: str, payload: dict[str, Any]) -> object:
        if task == "router":
            return {"intents": ["amount_limit"], "complexity": "simple", "out_of_scope": False}
        assert task == "answer"
        return {
            "claims": [
                {
                    "claim_id": "wrong",
                    "text": CNTT_PUB_TEXT,
                    "evidence_refs": [versions["u-cntt-pub"]],
                }
            ]
        }

    with make_client(
        owner,
        model=ScriptedChatModel(handle),
        embeddings=ControlledEmbeddings(),
        graphs=drivers,
        clock=lambda: date(2026, 3, 15),
        budget_config=BudgetConfig(max_tool_calls=limit or 16, max_regenerations=0),
    ) as web:
        login_account(web, "user_cntt@example.org")
        _, _, events, messages, _ = ask_with_history(
            web, "Mức hỗ trợ công bố bài báo quốc tế hiện nay là bao nhiêu?"
        )
    assert events[-1]["abstain_reason"] == reason, events[-1]
    assert reads == ([] if limit else [{versions["u-cntt-pub"], versions["u-ctu-pub"]}])
    assert messages[1]["citations"] == []
    for quote in (CNTT_PUB_TEXT, CTU_PUB_TEXT):
        assert quote not in messages[1]["text"]
        assert quote not in str(events)


_CONFERENCE = "Mức hỗ trợ dự hội thảo khoa học hiện nay là bao nhiêu?"
_WINNER = (CNTT_CONF_TEXT, ("u-cntt-conf", "u-ctu-rule", "u-ctu-deleg"))
_WRONG = "Khoa Công nghệ Thông tin áp dụng mức hỗ trợ 500.000 đồng mỗi đợt."


def test_rejected_comparison_does_not_discard_independent_print_support(
    infra: tuple[str, dict[str, Driver]],
    active_release_and_accounts: tuple[str, dict[str, str]],
) -> None:
    owner, drivers = infra
    _, versions = active_release_and_accounts

    def handle(task: str, payload: dict[str, Any]) -> object:
        if task == "router":
            return {"intents": ["amount_limit"], "complexity": "simple", "out_of_scope": False}
        if task == "answer":
            return {
                "claims": [
                    {"claim_id": cid, "text": text, "evidence_refs": [versions[k] for k in refs]}
                    for cid, (text, refs) in (
                        ("winner", _WINNER),
                        ("comparison", (CTU_CONF_TEXT, ("u-ctu-conf",))),
                        ("print", (CTU_PRINT_TEXT, ("u-ctu-print",))),
                    )
                ]
            }
        assert task == "verifier"
        return {
            "verdicts": [
                {
                    "claim_id": c["claim_id"],
                    "support_status": "UNSUPPORTED"
                    if c["claim_id"] == "comparison"
                    else "SUPPORTED",
                }
                for c in payload["claims"]
            ]
        }

    with make_client(
        owner,
        model=ScriptedChatModel(handle),
        embeddings=ControlledEmbeddings(),
        graphs=drivers,
        clock=lambda: date(2026, 3, 15),
        budget_config=BudgetConfig(max_regenerations=0),
    ) as web:
        login_account(web, "user_cntt@example.org")
        _, _, events, messages, _ = ask_with_history(
            web, "Mức hỗ trợ in ấn giáo trình và dự hội thảo khoa học hiện nay là bao nhiêu?"
        )
    assert events[-1]["status"] == messages[1]["status"] == "PARTIAL", events[-1]
    assert [c["text"] for c in messages[1]["claims"]] == [CTU_PRINT_TEXT]
    assert [c["quote"] for c in messages[1]["citations"]] == [CTU_PRINT_TEXT]
    assert CNTT_CONF_TEXT not in str(events) + str(messages)


@pytest.mark.parametrize(
    ("question", "claims"),
    [
        (_CONFERENCE, [_WINNER]),
        (_CONFERENCE, [(CTU_RULE_TEXT, ("u-ctu-rule",))]),
        (_CONFERENCE, [_WINNER, (_WRONG, ("u-ctu-conf",))]),
        (_CONFERENCE, [(_WRONG, (*_WINNER[1], "u-ctu-conf"))]),
        ("Mức hỗ trợ bồi dưỡng hiện nay là bao nhiêu?", [(CNTT_SUP_GV, ("u-cntt-sup",))]),
    ],
    ids=["missing-other-side", "rule-only", "assert-loser", "mixed-claim", "missing-general"],
)
def test_h1_rejects_incomplete_or_contradictory_scope_before_publication(
    infra: tuple[str, dict[str, Driver]],
    active_release_and_accounts: tuple[str, dict[str, str]],
    question: str,
    claims: list[tuple[str, tuple[str, ...]]],
) -> None:
    owner, drivers = infra
    _, versions = active_release_and_accounts

    def handle(task: str, payload: dict[str, Any]) -> object:
        if task == "router":
            return {"intents": ["amount_limit"], "complexity": "simple", "out_of_scope": False}
        if task == "answer":
            return {
                "claims": [
                    {
                        "claim_id": f"c{idx}",
                        "text": text,
                        "evidence_refs": [versions[key] for key in keys],
                    }
                    for idx, (text, keys) in enumerate(claims)
                ]
            }
        assert task == "verifier"
        return {
            "verdicts": [
                {"claim_id": c["claim_id"], "support_status": "SUPPORTED"}
                for c in payload["claims"]
            ]
        }

    with make_client(
        owner,
        model=ScriptedChatModel(handle),
        embeddings=ControlledEmbeddings(),
        graphs=drivers,
        clock=lambda: date(2026, 3, 15),
        budget_config=BudgetConfig(max_regenerations=0),
    ) as web:
        login_account(web, "user_cntt@example.org")
        _, _, events, messages, _ = ask_with_history(web, question)
    assert events[-1]["status"] == "ABSTAINED", events[-1]
    assert messages[1]["claims"] == []
    assert messages[1]["citations"] == []
    for text, _ in claims:
        assert text not in messages[1]["text"]
        assert text not in str(events)


def seed_contacts(
    owner: str,
    release_id: str,
    org_id: str,
    *,
    topics: tuple[str, ...] = (),
    fields: dict[str, tuple[str, str | None]] | None = None,
) -> None:
    """Operational fixture only. The graph and verified projection stay immutable."""
    with psycopg.connect(owner) as db:
        for topic in topics:
            db.execute(
                """INSERT INTO app.topic_contacts (release_id, topic, org_id)
                   VALUES (%s, %s, %s)
                   ON CONFLICT (release_id, topic) DO UPDATE SET org_id=excluded.org_id""",
                (release_id, topic, org_id),
            )
        for field, (value, source) in (fields or {}).items():
            db.execute(
                """INSERT INTO app.organization_contacts (release_id, org_id, field, value, source_ref)
                   VALUES (%s, %s, %s, %s, %s)
                   ON CONFLICT (release_id, org_id, field)
                   DO UPDATE SET value=excluded.value, source_ref=excluded.source_ref""",
                (release_id, org_id, field, value, source),
            )


def test_assignment_keeps_the_required_general_and_unit_provisions(
    infra: tuple[str, dict[str, Driver]],
    active_release_and_accounts: tuple[str, dict[str, str]],
) -> None:
    owner, drivers = infra
    with make_client(
        owner, model=None, embeddings=None, graphs=drivers, clock=lambda: date(2026, 3, 15)
    ) as web:
        login_account(web, "user_cntt@example.org")
        _, _, events, messages, _ = ask_with_history(
            web, "Đơn vị nào phụ trách cấp thiết bị thực hành?"
        )
    assert events[-1]["status"] == "ANSWERED", events[-1]
    assert messages[-1]["contact_guidance"]["units"][0]["org_id"] == "CNTT"
    assert {c["quote"] for c in messages[-1]["citations"]} == {
        fixture.CTU_GEN_GV,
        fixture.CNTT_SUP_GV,
    }
    assert "hồ sơ tài khoản" in messages[-1]["text"]


def test_no_assignment_or_topic_does_not_reuse_account_unit(
    infra: tuple[str, dict[str, Driver]],
    active_release_and_accounts: tuple[str, dict[str, str]],
) -> None:
    owner, drivers = infra
    with make_client(
        owner,
        model=ScriptedChatModel(),
        embeddings=fixture.ControlledEmbeddings(),
        graphs=drivers,
        clock=lambda: date(2026, 3, 15),
    ) as web:
        login_account(web, "user_local@example.org")
        _, _, events, messages, _ = ask_with_history(web, "Đơn vị nào phụ trách học bổng?")
    result = events[-1]
    assert result["event"] == "run.completed"
    assert result["contact_guidance"] == {"kind": "unknown", "units": []}
    assert result["status"] == "ABSTAINED"
    assert messages[-1]["contact_guidance"] == result["contact_guidance"]
    assert "Tổ dự án chưa xác minh" not in str(events)
    assert messages[-1]["citations"] == []


def test_configured_topic_is_only_a_suggestion_and_saved_with_sourced_fields(
    infra: tuple[str, dict[str, Driver]],
    active_release_and_accounts: tuple[str, dict[str, str]],
) -> None:
    owner, drivers = infra
    release_id, _ = active_release_and_accounts
    seed_contacts(
        owner,
        release_id,
        "KT",
        topics=("Bồi dưỡng",),
        fields={
            "phone": ("0292 000 0020", "fixture:directory#kt"),
            "email": ("unknown@example.org", None),
            "address": ("Khu thử", "fixture:directory#kt"),
        },
    )
    with make_client(
        owner,
        model=ScriptedChatModel(),
        embeddings=fixture.ControlledEmbeddings(),
        graphs=drivers,
        clock=lambda: date(2026, 3, 15),
    ) as web:
        login_account(web, "user_local@example.org")
        cid, _, events, messages, _ = ask_with_history(web, "Đơn vị nào phụ trách bồi dưỡng?")
        result = events[-1]
        assert result["status"] == "ABSTAINED"
        expected = {
            "kind": "suggested",
            "units": [
                {
                    "org_id": "KT",
                    "name": "Khoa Kinh tế",
                    "claim_ids": [],
                    "phone": "0292 000 0020",
                    "email": None,
                    "address": "Khu thử",
                }
            ],
        }
        assert result["contact_guidance"] == expected
        assert messages[-1]["contact_guidance"] == expected
        assert messages[-1]["claims"] == messages[-1]["citations"] == []
        assert "unknown@example.org" not in str(events)
        seed_contacts(owner, release_id, "CNTT", topics=("Bồi dưỡng",))
        reopened = web.get(f"conversations/{cid}/messages").json()
        assert reopened[-1]["contact_guidance"] == expected
        _, _, current, _, _ = ask_with_history(web, "Đơn vị nào phụ trách bồi dưỡng?")
        assert current[-1]["contact_guidance"]["units"][0]["name"] == "Khoa Công nghệ Thông tin"


def test_topic_must_match_a_single_specific_phrase_in_the_pinned_projection(
    infra: tuple[str, dict[str, Driver]],
    active_release_and_accounts: tuple[str, dict[str, str]],
) -> None:
    owner, drivers = infra
    release_id, _ = active_release_and_accounts
    seed_contacts(owner, release_id, "CTU", topics=("Hội thảo", "Nghiên cứu"))
    seed_contacts(owner, release_id, "CNTT", topics=("Hội thảo khoa học",))
    seed_contacts(owner, release_id, "account-only", topics=("Văn thư",))
    with psycopg.connect(owner) as db:
        other = db.execute(
            """INSERT INTO app.build_jobs (snapshot_id, snapshot_hash, target, version, state, staging)
               SELECT snapshot_id, snapshot_hash, 'neo4j-green', version, 'Retired', staging
               FROM app.build_jobs WHERE release_id=%s RETURNING release_id""",
            (release_id,),
        ).fetchone()
        assert other
    seed_contacts(
        owner,
        str(other[0]),
        "CNTT",
        topics=("Thực tập",),
        fields={"email": ("retired@example.org", "fixture:old")},
    )
    with make_client(
        owner,
        model=ScriptedChatModel(),
        embeddings=fixture.ControlledEmbeddings(),
        graphs=drivers,
        clock=lambda: date(2026, 3, 15),
    ) as web:
        login_account(web, "user_local@example.org")
        _, _, events, _, _ = ask_with_history(web, "Đơn vị nào phụ trách HỘI THẢO khoa học?")
        guidance = events[-1]["contact_guidance"]
        assert guidance["kind"] == "suggested"
        assert [u["org_id"] for u in guidance["units"]] == ["CNTT"]
        assert "retired@example.org" not in str(events)
        for phrase in ("hội thảo khoa học, nghiên cứu", "văn thư", "thực tập", "hội thảomẫu"):
            _, _, events, _, _ = ask_with_history(web, f"Đơn vị nào phụ trách {phrase}?")
            assert events[-1]["contact_guidance"] == {"kind": "unknown", "units": []}
