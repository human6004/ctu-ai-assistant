"""Ticket 18 · A published source does not imply verified applicability or authority."""

import json
from collections.abc import Iterator
from datetime import date
from pathlib import Path
from typing import Any

import pytest
from api import test_applicability_conflict as scenario
from fakes.models import ScriptedChatModel
from fixtures.builder import ask_with_history, login_account, make_client, put
from neo4j import Driver

infra = scenario.infra
active_release_and_accounts = scenario.active_release_and_accounts


@pytest.fixture(scope="module", autouse=True)
def incomplete_snapshot() -> Iterator[None]:
    build = scenario.build_ticket18_snapshot

    def snapshot(root: Path) -> str:
        manifest = json.loads((root / build(root)).read_bytes())
        ctu, faculty, _ = manifest["records"]
        del faculty["authority_verified"]
        del ctu["issuer_level"]
        faculty["effective_to"] = "2026-05-31"
        for unit in ctu["units"]:
            if unit["key"] == "u-tenure":
                unit["application"]["verified"] = False
        return put(root, json.dumps(manifest, ensure_ascii=False))

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(scenario, "build_ticket18_snapshot", snapshot)
        yield


def test_incomplete_metadata_prevents_an_unconditional_answer(
    infra: tuple[str, dict[str, Driver]],
    active_release_and_accounts: tuple[str, dict[str, str]],
) -> None:
    owner, drivers = infra
    _, versions = active_release_and_accounts
    conference = "Mức hỗ trợ dự hội thảo khoa học hiện nay là bao nhiêu?"
    march = date(2026, 3, 15)

    def check(
        day: date, question: str, claim_id: str, text: str, *keys: str
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        def handle(task: str, payload: dict[str, Any]) -> object:
            if task == "router":
                return {"intents": ["amount_limit"], "complexity": "simple", "out_of_scope": False}
            if task == "answer":
                return {
                    "claims": [
                        {
                            "claim_id": claim_id,
                            "text": text,
                            "evidence_refs": [versions[k] for k in keys],
                        }
                    ]
                }
            return {"verdicts": [{"claim_id": claim_id, "support_status": "SUPPORTED"}]}

        with make_client(
            owner,
            model=ScriptedChatModel(handle),
            embeddings=scenario.ControlledEmbeddings(),
            graphs=drivers,
            clock=lambda: day,
        ) as web:
            login_account(web, "user_cntt@example.org")
            _, _, events, messages, _ = ask_with_history(web, question)
        assert events[-1]["status"] == "ABSTAINED", events[-1]
        return events[-1], messages[1]

    event, reply = check(
        march,
        conference,
        "cap",
        scenario.CNTT_CONF_TEXT,
        "u-cntt-conf",
        "u-ctu-rule",
        "u-ctu-deleg",
    )
    assert event["abstain_reason"] == "conflict"
    assert "thẩm quyền ban hành" in reply["text"]
    _, reply = check(
        march,
        "Mức phụ cấp thâm niên hiện nay là bao nhiêu?",
        "tenure",
        scenario.TENURE_TEXT,
        "u-tenure",
    )
    assert "1.000.000" not in reply["text"]
    _, reply = check(date(2026, 5, 31), conference, "cap", scenario.CTU_CONF_TEXT, "u-ctu-conf")
    assert not reply["claims"]


def test_targeted_retrieval_to_pending_application_fails_closed(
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
                    {
                        "claim_id": "print",
                        "text": scenario.CTU_PRINT_TEXT,
                        "evidence_refs": [versions["u-ctu-print"]],
                    }
                ],
                "gaps": [
                    {
                        "gap_id": "g-pending",
                        "description": "Cần kiểm tra Điều 6",
                        "retrieval_target": "Điều 6 01/2026/QĐ-ĐHCT",
                    }
                ],
            }
        return {
            "verdicts": [
                {"claim_id": c["claim_id"], "support_status": "SUPPORTED"}
                for c in payload["claims"]
            ]
        }

    with make_client(
        owner,
        model=ScriptedChatModel(handle),
        embeddings=scenario.ControlledEmbeddings(),
        graphs=drivers,
        clock=lambda: date(2026, 3, 15),
    ) as web:
        login_account(web, "user_cntt@example.org")
        _, _, events, messages, info = ask_with_history(web, "Mức hỗ trợ in ấn giáo trình chuẩn?")
    assert info["trace"]["retrieval_iterations"] >= 1
    assert events[-1]["status"] == "ABSTAINED", events[-1]
    assert not messages[1]["claims"]
