"""Ticket 18 · H1 guards on public SSE output and persisted conversation history."""

from datetime import date
from typing import Any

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
    ScriptedChatModel,
    ask_and_read,
    login_account,
    make_client,
)
from neo4j import Driver

from ctu_assistant.ai.retrieval import BudgetConfig

infra = fixture.infra
active_release_and_accounts = fixture.active_release_and_accounts


def test_conflict_hides_unchecked_quotes_when_readback_exhausts_budget(
    infra: tuple[str, dict[str, Driver]],
    active_release_and_accounts: tuple[str, dict[str, str]],
) -> None:
    owner, drivers = infra
    _, versions = active_release_and_accounts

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
        budget_config=BudgetConfig(max_tool_calls=6, max_regenerations=0),
    ) as web:
        login_account(web, "user_cntt@example.org")
        _, _, events, messages, _ = ask_and_read(
            web, "Mức hỗ trợ công bố bài báo quốc tế hiện nay là bao nhiêu?"
        )
    assert events[-1]["abstain_reason"] == "conflict", events[-1]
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
        _, _, events, messages, _ = ask_and_read(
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
        _, _, events, messages, _ = ask_and_read(web, question)
    assert events[-1]["status"] == "ABSTAINED", events[-1]
    assert messages[1]["claims"] == []
    assert messages[1]["citations"] == []
    for text, _ in claims:
        assert text not in messages[1]["text"]
        assert text not in str(events)
