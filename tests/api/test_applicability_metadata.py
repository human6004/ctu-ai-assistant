"""Ticket 18 · A published source does not imply verified applicability or authority."""

import json
from collections.abc import Iterator
from datetime import date
from pathlib import Path
from typing import Any

import pytest
from api import test_applicability_conflict as scenario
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
        return scenario.put(root, json.dumps(manifest, ensure_ascii=False))

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(scenario, "build_ticket18_snapshot", snapshot)
        yield


def test_missing_authority_or_classification_blocks_precedence(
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
                        "claim_id": "cap",
                        "text": scenario.CNTT_CONF_TEXT,
                        "evidence_refs": [
                            versions["u-cntt-conf"],
                            versions["u-ctu-rule"],
                            versions["u-ctu-deleg"],
                        ],
                    }
                ]
            }
        return {"verdicts": [{"claim_id": "cap", "support_status": "SUPPORTED"}]}

    with scenario.make_client(
        owner,
        model=scenario.ScriptedChatModel(handle),
        embeddings=scenario.ControlledEmbeddings(),
        graphs=drivers,
        clock=lambda: date(2026, 3, 15),
    ) as web:
        scenario.login_account(web, "user_cntt@example.org")
        _, _, events, messages, _ = scenario.ask_and_read(
            web, "Mức hỗ trợ dự hội thảo khoa học hiện nay là bao nhiêu?"
        )
    assert events[-1]["abstain_reason"] == "conflict", events[-1]
    assert "thẩm quyền ban hành" in messages[1]["text"]


def test_pending_application_cannot_be_used_as_unconditional_entitlement(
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
                        "claim_id": "tenure",
                        "text": scenario.TENURE_TEXT,
                        "evidence_refs": [versions["u-tenure"]],
                    }
                ]
            }
        return {"verdicts": [{"claim_id": "tenure", "support_status": "SUPPORTED"}]}

    with scenario.make_client(
        owner,
        model=scenario.ScriptedChatModel(handle),
        embeddings=scenario.ControlledEmbeddings(),
        graphs=drivers,
        clock=lambda: date(2026, 3, 15),
    ) as web:
        scenario.login_account(web, "user_cntt@example.org")
        _, _, events, messages, _ = scenario.ask_and_read(
            web, "Mức phụ cấp thâm niên hiện nay là bao nhiêu?"
        )
    assert events[-1]["status"] == "ABSTAINED", events[-1]
    assert "1.000.000" not in messages[1]["text"]


def test_temporal_unknown_sibling_cannot_make_general_rule_the_winner(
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
                        "claim_id": "cap",
                        "text": scenario.CTU_CONF_TEXT,
                        "evidence_refs": [versions["u-ctu-conf"]],
                    }
                ]
            }
        return {"verdicts": [{"claim_id": "cap", "support_status": "SUPPORTED"}]}

    with scenario.make_client(
        owner,
        model=scenario.ScriptedChatModel(handle),
        embeddings=scenario.ControlledEmbeddings(),
        graphs=drivers,
        clock=lambda: date(2026, 5, 31),
    ) as web:
        scenario.login_account(web, "user_cntt@example.org")
        _, _, events, messages, _ = scenario.ask_and_read(
            web, "Mức hỗ trợ dự hội thảo khoa học hiện nay là bao nhiêu?"
        )
    assert events[-1]["status"] == "ABSTAINED", events[-1]
    assert not messages[1]["claims"]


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

    with scenario.make_client(
        owner,
        model=scenario.ScriptedChatModel(handle),
        embeddings=scenario.ControlledEmbeddings(),
        graphs=drivers,
        clock=lambda: date(2026, 3, 15),
    ) as web:
        scenario.login_account(web, "user_cntt@example.org")
        _, _, events, messages, info = scenario.ask_and_read(
            web, "Mức hỗ trợ in ấn giáo trình chuẩn?"
        )
    assert info["trace"]["retrieval_iterations"] >= 1
    assert events[-1]["status"] == "ABSTAINED", events[-1]
    assert not messages[1]["claims"]
