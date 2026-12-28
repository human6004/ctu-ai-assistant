"""Ticket 23 · Seam 1, real REST/SSE and releases, scripted local model."""

import asyncio
from collections.abc import Sequence
from datetime import date
from threading import Event
from typing import Any
from uuid import uuid4

import psycopg
from api import test_clarification_resume as trial
from api.test_clarification_resume import (
    ScriptedChatModel,
    login_account,
    make_client,
    make_qa_handler,
    parse_sse_with_ids,
)
from fastapi.testclient import TestClient
from fixtures.builder import login
from neo4j import Driver
from testcontainers.community.neo4j import Neo4jContainer

from ctu_assistant.ai.retrieval import BudgetConfig, RetrievalConfig
from ctu_assistant.models import ChatMessage

type Infra = tuple[str, dict[str, Neo4jContainer], dict[str, Driver], bytes, bytes]
dual_infra = trial.dual_infra
seeded_dual_releases = trial.seeded_dual_releases
TENURE = "Mức phụ cấp thâm niên hiện nay là bao nhiêu?"
KNOWN = "Tôi có thâm niên 6 năm và đã hết tập sự"
FOLLOW = "Thế còn mỗi tháng thì sao?"
STANDALONE = "Mỗi tháng tôi được hưởng phụ cấp thâm niên bao nhiêu?"


def client(
    infra: Infra,
    releases: dict[str, Any],
    model: ScriptedChatModel,
    budget: BudgetConfig | None = None,
) -> TestClient:
    owner, _, drivers, key, session = infra
    return make_client(
        owner,
        message_key=key,
        session_key=session,
        model=model,
        embeddings=releases["embedder"],
        graphs=drivers,
        clock=lambda: date(2026, 5, 1),
        retrieval_config=RetrievalConfig(structured_conditions_enabled=True),
        budget_config=budget,
    )


def conversation(web: TestClient) -> str:
    return str(
        web.post("conversations", json={}, headers={"Idempotency-Key": str(uuid4())}).json()[
            "conversation_id"
        ]
    )


def ask(web: TestClient, cid: str, question: str) -> tuple[str, list[dict[str, Any]]]:
    response = web.post(
        f"conversations/{cid}/messages",
        headers={"Idempotency-Key": str(uuid4())},
        json={"question": question},
    )
    assert response.status_code == 202, response.text
    rid = response.json()["run_id"]
    events = parse_sse_with_ids(web.get(f"runs/{rid}/events").text)
    assert events[-1]["event"] == "run.completed", events
    return rid, events


def resume(
    web: TestClient, rid: str, events: list[dict[str, Any]], text: str = KNOWN
) -> list[dict[str, Any]]:
    clarify = next(e for e in events if e["event"] == "clarify")
    response = web.post(
        f"runs/{rid}/clarification",
        json={
            "clarification_id": clarify["clarification_id"],
            "answer": text,
        },
    )
    assert response.status_code == 202 and response.json()["run_id"] == rid
    return parse_sse_with_ids(
        web.get(f"runs/{rid}/events", headers={"Last-Event-ID": str(events[-1]["id"])}).text
    )


def test_follow_up_after_clarification(
    dual_infra: Infra, seeded_dual_releases: dict[str, Any]
) -> None:
    qa = make_qa_handler()

    def handler(task: str, payload: dict[str, Any]) -> object:
        if task == "rewrite" and payload["question"] == FOLLOW:
            return {"question": STANDALONE}
        return qa(task, payload)

    model = ScriptedChatModel(handler)
    with client(dual_infra, seeded_dual_releases, model) as web:
        login_account(web, "user_a@example.org")
        cid = conversation(web)
        first, wave = ask(web, cid, TENURE)
        assert (
            resume(web, first, wave, KNOWN + ", ở Khoa Công nghệ Thông tin")[-1]["status"]
            == "ANSWERED"
        )
        second, events = ask(web, cid, FOLLOW)
        assert second != first
        assert events[-1]["status"] == "ANSWERED", events
        assert all(e["event"] != "clarify" for e in events)
        messages = web.get(f"conversations/{cid}/messages").json()
        assert messages[-2]["text"] == FOLLOW
        assert messages[-1]["question_standalone"] == STANDALONE, messages[-1]
        assert "1.000.000" in messages[-1]["text"]
        assert "hồ sơ tài khoản" in messages[-1]["text"]
        (rewrite,) = [p for t, p in model.calls if t == "rewrite"]
        assert rewrite["recent"][-1]["question"] == TENURE
        for key, value in (("years_of_service", 6), ("on_probation", False)):
            fact = rewrite["user_facts"][key]
            assert fact["value"] == value and fact["message_id"] == messages[2]["message_id"]
        organization = rewrite["user_facts"].get("organization")
        assert organization and organization["message_id"] == messages[2]["message_id"], rewrite[
            "user_facts"
        ]
        assert "1.000.000" not in str(rewrite)
        assert [p for t, p in model.calls if t == "answer"][-1]["question"] == STANDALONE


def test_summary_survives_reopen_and_never_supplies_evidence(
    dual_infra: Infra, seeded_dual_releases: dict[str, Any]
) -> None:
    qa = make_qa_handler()
    summary = {
        "topic": "Phụ cấp thâm niên",
        "documents": ["01/2026/QĐ-ĐHCT"],
        "open_questions": ["Còn mức mỗi tháng theo tin đồn 9.999.999 đồng?"],
    }

    def handler(task: str, payload: dict[str, Any]) -> object:
        if task == "summarize":
            return summary
        if task == "rewrite":
            if payload["question"] == FOLLOW and payload.get("summary") == summary:
                return {"question": STANDALONE}
            return {"question": TENURE}
        return qa(task, payload)

    budget = BudgetConfig(max_context_tokens=8192)
    model = ScriptedChatModel(handler)
    with client(dual_infra, seeded_dual_releases, model, budget) as web:
        login_account(web, "user_a@example.org")
        cid = conversation(web)
        original = f"{KNOWN} thì hưởng phụ cấp thâm niên bao nhiêu?"
        _, first = ask(web, cid, original)
        assert first[-1]["status"] == "ANSWERED", first[-1]
        source = web.get(f"conversations/{cid}/messages").json()[0]["message_id"]
        for i in range(4):
            follow = f"Tôi hỏi tiếp lần {i} về trường hợp đó. " + "x" * 1450
            assert ask(web, cid, follow)[1][-1]["status"] == "ANSWERED"
        summaries = [p for t, p in model.calls if t == "summarize"]
        assert summaries and summaries[0]["older"][0]["question"] == original
        assert "01/2026/QĐ-ĐHCT" in str(summaries[0]["older"])
        assert "1.000.000" not in str(summaries)

    # Supplementary storage check, using a marker generated only by the summary adapter.
    with psycopg.connect(dual_infra[0]) as db:
        blobs = db.execute(
            "SELECT type, blob FROM ai.checkpoint_blobs WHERE thread_id=%s AND channel='history'",
            (cid,),
        ).fetchall()
        assert blobs and all("aesgcm" in kind and b"9.999.999" not in raw for kind, raw in blobs)
        assert not db.execute(
            """SELECT 1 FROM ai.checkpoints WHERE thread_id=%s
               AND (checkpoint::text || metadata::text) LIKE '%%9.999.999%%'""",
            (cid,),
        ).fetchone()

    reopened = ScriptedChatModel(handler)
    with client(dual_infra, seeded_dual_releases, reopened, budget) as web:
        login_account(web, "user_a@example.org")
        assert len(web.get(f"conversations/{cid}/messages").json()) == 10
        rid, events = ask(web, cid, FOLLOW)
        assert events[-1]["status"] == "ANSWERED"
        (rewrite,) = [p for t, p in reopened.calls if t == "rewrite"]
        assert rewrite["summary"] == summary
        assert rewrite["recent"][-1]["question"] == follow
        assert original not in str(rewrite["recent"])
        assert rewrite["user_facts"]["years_of_service"]["message_id"] == source
        assert "9.999.999" not in str(events)
        assert "1.000.000" in str(events)
        assert web.get(f"runs/{rid}").json()["trace"]["budget_exhausted"] is None
        assert all(
            "9.999.999" not in str(p) for t, p in reopened.calls if t in ("answer", "verifier")
        )


def test_new_subject_overrides_stale_rewrite_and_stays_in_its_thread(
    dual_infra: Infra, seeded_dual_releases: dict[str, Any]
) -> None:
    qa = make_qa_handler()

    def handler(task: str, payload: dict[str, Any]) -> object:
        if task == "rewrite":
            # A rewrite that loses the new subject must not grant the speaker's allowance.
            return {"question": STANDALONE}
        return qa(task, payload)

    model = ScriptedChatModel(handler)
    with client(dual_infra, seeded_dual_releases, model) as web:
        login_account(web, "user_a@example.org")
        for correction in (
            "Thế còn giảng viên tập sự thì sao?",
            "Đính chính, tôi có thâm niên 2 năm thôi thì sao?",
            "Tôi hỏi thay đồng nghiệp là chuyên viên thì sao?",
        ):
            cid = conversation(web)
            _, answer = ask(web, cid, f"{KNOWN} thì hưởng phụ cấp thâm niên bao nhiêu?")
            assert answer[-1]["status"] == "ANSWERED"
            rid, changed = ask(web, cid, correction)
            assert changed[-1]["status"] == "ABSTAINED", (
                correction,
                [e.get("missing_facts") for e in changed],
                changed[-1],
            )
            assert "1.000.000" not in str(changed)
            if "đồng nghiệp" in correction:
                assert web.get(f"runs/{rid}").json()["trace"]["used_assumption_sources"] == []
        _, fresh = ask(web, conversation(web), TENURE)
        assert "years_of_service" in next(
            e["missing_facts"] for e in fresh if e["event"] == "clarify"
        )
        login_account(web, "user_b@example.org")
        assert web.get(f"conversations/{cid}/messages").status_code == 404
        denied = web.post(
            f"conversations/{cid}/messages",
            json={"question": FOLLOW},
            headers={"Idempotency-Key": str(uuid4())},
        )
        assert denied.status_code == 404
        assert len([p for t, p in model.calls if t == "rewrite"]) == 3


def test_filing_date_from_resume_is_reused_until_corrected(
    dual_infra: Infra, seeded_dual_releases: dict[str, Any]
) -> None:
    question = "Mức kinh phí xét duyệt đề cương hiện nay là bao nhiêu?"
    punctuated = question.rstrip("?") + "."
    qa = make_qa_handler()

    def handler(task: str, payload: dict[str, Any]) -> object:
        if task == "rewrite":
            return {"question": None if payload["question"] in (question, punctuated) else question}
        if task == "answer" and payload.get("event_date") == "2026-04-15":
            current = next(e for e in payload["evidence"] if e["quote"] == trial.TRANS_V2_TEXT)
            return {
                "claims": [
                    {
                        "claim_id": "c1",
                        "text": current["quote"],
                        "evidence_refs": [current["version_id"]],
                    }
                ]
            }
        return qa(task, payload)

    with client(dual_infra, seeded_dual_releases, ScriptedChatModel(handler)) as web:
        login_account(web, "user_a@example.org")
        cid = conversation(web)
        rid, wave = ask(web, cid, question)
        reply = resume(web, rid, wave, "Tôi nộp hồ sơ ngày 15/03/2026")
        assert "2.000.000" in str(reply)
        _, repeat = ask(web, cid, question)
        assert repeat[-1]["status"] == "ANSWERED", repeat[-1]
        assert "15/03/2026" in str(repeat) and "hội thoại" in str(repeat)
        _, repeated = ask(web, cid, punctuated)
        assert repeated[-1]["status"] == "ANSWERED" and "15/03/2026" in str(repeated), repeated[-1]
        assert ask(web, cid, "Xin chào")[1][-1]["status"] == "ANSWERED"
        _, follow = ask(web, cid, "Vậy mức của tôi thì sao?")
        assert follow[-1]["status"] == "ANSWERED", follow[-1]
        assert "2.000.000" in str(follow)
        _, corrected = ask(
            web, cid, "Đính chính, tôi nộp hồ sơ ngày 15/04/2026, xét hiện nay thì sao?"
        )
        assert corrected[-1]["status"] == "ANSWERED", corrected[-1]
        texts = [e["text"] for e in corrected if e["event"] == "answer.delta"]
        assert "3.500.000" in str(texts) and "2.000.000" not in str(texts), texts
        _, again = ask(web, cid, "Sau khi đính chính, mức đó là bao nhiêu?")
        assert "3.500.000" in str(again), again[-1]
        assert "15/04/2026" in str(again) and "hội thoại" in str(again)
        same, cited = ask(
            web, cid, "Cũng tại thời điểm đó, nếu tôi nộp hồ sơ ngày 15/03/2026 thì sao?"
        )
        assert "2.000.000" in str(cited)
        assert web.get(f"runs/{same}").json()["as_of"] == "2026-05-01"
        later, follow_up = ask(web, cid, "Vậy mức đó là bao nhiêu?")
        assert web.get(f"runs/{later}").json()["as_of"] == "2026-05-01"
        assert "15/03/2026" in str(follow_up) and "2.000.000" in str(follow_up)
        dated, _ = ask(web, cid, "Xét tại ngày 20/04/2026, mức đó là bao nhiêu?")
        assert web.get(f"runs/{dated}").json()["as_of"] == "2026-04-20"
        same, _ = ask(web, cid, "Cũng tại thời điểm đó, nếu tôi nộp hồ sơ ngày 15/03/2026 thì sao?")
        assert web.get(f"runs/{same}").json()["as_of"] == "2026-04-20"
        later, _ = ask(web, cid, "Vậy mức đó là bao nhiêu?")
        assert web.get(f"runs/{later}").json()["as_of"] == "2026-04-20"


def test_new_release_rechecks_h1_while_resume_keeps_pinned_source(
    dual_infra: Infra, seeded_dual_releases: dict[str, Any]
) -> None:
    qa = make_qa_handler()
    stale = False

    def handler(task: str, payload: dict[str, Any]) -> object:
        if task == "rewrite":
            return {"question": STANDALONE}
        if task == "answer" and stale:
            # Repeating the old amount with a new citation must fail even when
            # the semantic adapter calls it supported.
            return {
                "claims": [
                    {
                        "claim_id": "c1",
                        "text": trial.TENURE_TEXT_V1,
                        "evidence_refs": [payload["evidence"][0]["version_id"]],
                    }
                ]
            }
        return qa(task, payload)

    old, new = seeded_dual_releases["rel1"], seeded_dual_releases["rel2"]
    model = ScriptedChatModel(handler)
    with client(dual_infra, seeded_dual_releases, model) as web:
        login_account(web, "user_a@example.org")
        cid = conversation(web)
        rid, wave = ask(web, cid, TENURE)
        assert wave[0]["release_id"] == old
        login(web, "ADMIN")
        assert web.post(f"releases/{new}/activate").status_code == 200
        login_account(web, "user_a@example.org")
        resumed = resume(web, rid, wave)
        assert resumed[-1]["status"] == "ANSWERED" and "1.000.000" in str(resumed)
        assert web.get(f"runs/{rid}").json()["release_id"] == old
        second, events = ask(web, cid, FOLLOW)
        assert second != rid and events[0]["release_id"] == new
        assert events[-1]["status"] == "ANSWERED"
        assert "1.000.000" not in str(events)
        citations = next(e["citations"] for e in events if e["event"] == "citations")
        assert citations[0]["quote"] == trial.TENURE_TEXT_V2
        assert any(e.get("stage") == "verifying" for e in events)
        stored = web.get(f"conversations/{cid}/messages").json()
        assert stored[-1]["citations"] == citations
        assert stored[-3]["citations"][0]["quote"] == trial.TENURE_TEXT_V1
        stale = True
        _, rejected = ask(web, cid, FOLLOW)
        assert rejected[-1]["status"] == "ABSTAINED", rejected[-1]
        assert "1.000.000" not in str(rejected)
        assert "1.000.000" not in web.get(f"conversations/{cid}/messages").json()[-1]["text"]
        login(web, "ADMIN")
        assert web.post(f"releases/{old}/rollback").status_code == 200


def test_asking_for_someone_else_cannot_use_speakers_tenure(
    dual_infra: Infra, seeded_dual_releases: dict[str, Any]
) -> None:
    with client(dual_infra, seeded_dual_releases, ScriptedChatModel(make_qa_handler())) as web:
        login_account(web, "user_a@example.org")
        cid = conversation(web)
        assert ask(web, cid, KNOWN + ". " + TENURE)[1][-1]["status"] == "ANSWERED"
        _, other = ask(web, cid, "Tôi hỏi hộ một giảng viên khác. " + TENURE)
        assert other[-1]["status"] == "CLARIFY", other[-1]
        assert "years_of_service" in next(
            e["missing_facts"] for e in other if e["event"] == "clarify"
        )


def test_correction_on_resume_replaces_original_occupation(
    dual_infra: Infra, seeded_dual_releases: dict[str, Any]
) -> None:
    with client(dual_infra, seeded_dual_releases, ScriptedChatModel(make_qa_handler())) as web:
        login_account(web, "user_a@example.org")
        cid = conversation(web)
        rid, wave = ask(web, cid, "Tôi là giảng viên. " + TENURE)
        changed = resume(web, rid, wave, "Đính chính, tôi là chuyên viên. " + KNOWN)
        assert changed[-1]["status"] == "ABSTAINED", changed[-1]
        assert "1.000.000" not in str(changed)
        assert ask(web, cid, TENURE)[1][-1]["status"] == "ABSTAINED"


def test_clarified_colleague_is_not_the_speaker(
    dual_infra: Infra, seeded_dual_releases: dict[str, Any]
) -> None:
    qa = make_qa_handler()

    def handler(task: str, payload: dict[str, Any]) -> object:
        return {"question": STANDALONE} if task == "rewrite" else qa(task, payload)

    with client(dual_infra, seeded_dual_releases, ScriptedChatModel(handler)) as web:
        login_account(web, "user_a@example.org")
        cid = conversation(web)
        rid, wave = ask(web, cid, TENURE)
        other = resume(
            web,
            rid,
            wave,
            "Tôi hỏi thay đồng nghiệp là viên chức giảng dạy có thâm niên 6 năm và đã hết tập sự.",
        )
        assert other[-1]["status"] == "ANSWERED", other[-1]
        _, own = ask(web, cid, "Còn trường hợp của tôi thì sao?")
        assert own[-1]["status"] == "CLARIFY", own[-1]
        assert "years_of_service" in next(
            e["missing_facts"] for e in own if e["event"] == "clarify"
        )


def test_same_colleague_keeps_facts_but_new_person_does_not(
    dual_infra: Infra, seeded_dual_releases: dict[str, Any]
) -> None:
    qa = make_qa_handler()

    def handler(task: str, payload: dict[str, Any]) -> object:
        return {"question": STANDALONE} if task == "rewrite" else qa(task, payload)

    with client(dual_infra, seeded_dual_releases, ScriptedChatModel(handler)) as web:
        login_account(web, "user_a@example.org")
        cid = conversation(web)
        _, other = ask(
            web,
            cid,
            "Tôi hỏi thay đồng nghiệp là viên chức giảng dạy có thâm niên 6 năm và đã hết tập sự."
            + " "
            + TENURE,
        )
        assert other[-1]["status"] == "ANSWERED", other[-1]
        _, same = ask(web, cid, "Đồng nghiệp đó nhận mỗi tháng bao nhiêu?")
        assert same[-1]["status"] == "ANSWERED" and "6 năm" in str(same), same[-1]
        _, own = ask(web, cid, "Còn tôi có thâm niên 2 năm và đã hết tập sự thì sao?")
        assert own[-1]["status"] == "ABSTAINED", own[-1]
        _, again = ask(web, cid, "Vậy đồng nghiệp đó thì sao?")
        assert again[-1]["status"] == "ANSWERED" and "6 năm" in str(again), again[-1]
        _, different = ask(web, cid, "Còn một đồng nghiệp khác thì sao?")
        assert different[-1]["status"] == "CLARIFY", different[-1]


def test_unavailable_rewrite_does_not_discard_current_correction(
    dual_infra: Infra, seeded_dual_releases: dict[str, Any]
) -> None:
    qa = make_qa_handler()

    def handler(task: str, payload: dict[str, Any]) -> object:
        if task == "rewrite":
            if "Đính chính" in payload["question"]:
                raise TimeoutError
            return {"question": TENURE}
        return qa(task, payload)

    with client(dual_infra, seeded_dual_releases, ScriptedChatModel(handler)) as web:
        login_account(web, "user_a@example.org")
        cid = conversation(web)
        assert ask(web, cid, KNOWN + ". " + TENURE)[1][-1]["status"] == "ANSWERED"
        _, failed = ask(web, cid, "Đính chính, tôi có thâm niên 2 năm.")
        assert failed[-1]["status"] == "UNAVAILABLE", failed[-1]
        _, next_turn = ask(web, cid, FOLLOW)
        assert next_turn[-1]["status"] == "ABSTAINED", next_turn[-1]
        assert "1.000.000" not in str(next_turn)


def test_unfinished_summary_keeps_new_overflow(
    dual_infra: Infra, seeded_dual_releases: dict[str, Any]
) -> None:
    qa = make_qa_handler()

    def handler(task: str, payload: dict[str, Any]) -> object:
        if task == "summarize":
            return {"topic": "Thâm niên", "documents": [], "open_questions": []}
        return qa(task, payload)

    model = ScriptedChatModel(handler)
    budget = BudgetConfig(max_context_tokens=4096, max_model_calls=1)
    with client(dual_infra, seeded_dual_releases, model, budget) as web:
        login_account(web, "user_a@example.org")
        cid = conversation(web)
        ask(web, cid, "Thời tiết " + "ế" * 1500)
        ask(web, cid, "Hồ sơ thứ hai " + "ộ" * 1000)
        assert ask(web, cid, TENURE)[1][-1]["status"] == "ABSTAINED"
    with client(dual_infra, seeded_dual_releases, model) as web:
        login_account(web, "user_a@example.org")
        ask(web, cid, FOLLOW)
        chunks = "".join(str(p["older"]) for t, p in model.calls if t == "summarize")
        assert "Hồ sơ thứ hai" in chunks and chunks.count("ộ") == 1000


def test_rewrite_makes_room_for_current_question(
    dual_infra: Infra, seeded_dual_releases: dict[str, Any]
) -> None:
    qa = make_qa_handler()

    def handler(task: str, payload: dict[str, Any]) -> object:
        if task == "summarize":
            return {"topic": "Thời tiết", "documents": [], "open_questions": []}
        return {"question": TENURE} if task == "rewrite" else qa(task, payload)

    model = ScriptedChatModel(handler)
    with client(
        dual_infra, seeded_dual_releases, model, BudgetConfig(max_context_tokens=4096)
    ) as web:
        login_account(web, "user_a@example.org")
        cid = conversation(web)
        ask(web, cid, "Thời tiết " + "x" * 1850)
        rid, result = ask(web, cid, TENURE + " " + "x" * 1900)
        assert result[-1]["status"] == "CLARIFY", result[-1]
        assert web.get(f"runs/{rid}").json()["trace"]["budget_exhausted"] is None
        assert any(t == "rewrite" and p["summary"]["topic"] == "Thời tiết" for t, p in model.calls)


def test_rewrite_accepts_json_after_invalid_schema(
    dual_infra: Infra, seeded_dual_releases: dict[str, Any]
) -> None:
    qa = make_qa_handler()
    replies = iter(['{"wrong": true}', '{"question": "Mức phụ cấp thâm niên bao nhiêu?"}'])

    def handler(task: str, payload: dict[str, Any]) -> object:
        return next(replies) if task == "rewrite" else qa(task, payload)

    with client(dual_infra, seeded_dual_releases, ScriptedChatModel(handler)) as web:
        login_account(web, "user_a@example.org")
        cid = conversation(web)
        ask(web, cid, KNOWN + ". " + TENURE)
        _, result = ask(web, cid, FOLLOW)
        assert result[-1]["status"] == "ANSWERED", result[-1]
        assert "6 năm" in str(result)


def test_follow_up_inherits_filing_cutoff_unless_overridden(
    dual_infra: Infra, seeded_dual_releases: dict[str, Any]
) -> None:
    qa = make_qa_handler()
    question = "Tôi nộp hồ sơ ngày 15/03/2026, mức kinh phí xét duyệt đề cương là bao nhiêu?"

    def handler(task: str, payload: dict[str, Any]) -> object:
        if task == "rewrite":
            return {"question": "Mức kinh phí xét duyệt đề cương là bao nhiêu?"}
        return qa(task, payload)

    with client(dual_infra, seeded_dual_releases, ScriptedChatModel(handler)) as web:
        login_account(web, "user_a@example.org")
        cid = conversation(web)
        original, _ = ask(web, cid, question)
        assert web.get(f"runs/{original}").json()["as_of"] == "2026-03-15"
        rid, events = ask(web, cid, "Vậy mức đó là bao nhiêu?")
        info = web.get(f"runs/{rid}").json()
        assert info["as_of"] == "2026-03-15", info["as_of"]
        assert info["trace"]["as_of_source"] == "event_date"
        assert next(e["as_of"] for e in events if e["event"] == "citations") == "2026-03-15"
        current, _ = ask(web, cid, "Còn hiện nay thì sao?")
        assert web.get(f"runs/{current}").json()["as_of"] == "2026-05-01"


def test_asking_for_a_colleague_in_reply_excludes_speaker_prefix(
    dual_infra: Infra, seeded_dual_releases: dict[str, Any]
) -> None:
    qa = make_qa_handler()

    def handler(task: str, payload: dict[str, Any]) -> object:
        return {"question": STANDALONE} if task == "rewrite" else qa(task, payload)

    with client(dual_infra, seeded_dual_releases, ScriptedChatModel(handler)) as web:
        login_account(web, "user_a@example.org")
        cid = conversation(web)
        rid, wave = ask(web, cid, TENURE)
        result = resume(web, rid, wave, KNOWN + ", nhưng tôi hỏi hộ một viên chức giảng dạy khác.")
        assert result[-1]["status"] == "ABSTAINED", result[-1]
        assert result[-1]["abstain_reason"] == "insufficient_evidence"
        assert "1.000.000" not in next(e["text"] for e in result if e["event"] == "answer.delta")
        assert (
            next(e["citations"] for e in result if e["event"] == "citations")[0]["quote"]
            == trial.TENURE_TEXT_V1
        )
        _, follow = ask(web, cid, FOLLOW)
        assert follow[-1]["status"] == "CLARIFY", follow[-1]
        assert "years_of_service" in next(
            e["missing_facts"] for e in follow if e["event"] == "clarify"
        )


def test_unrelated_follow_up_does_not_revive_filing_date(
    dual_infra: Infra, seeded_dual_releases: dict[str, Any]
) -> None:
    qa = make_qa_handler()

    def handler(task: str, payload: dict[str, Any]) -> object:
        if task == "rewrite" and payload["question"] == FOLLOW:
            return {"question": STANDALONE}
        return qa(task, payload)

    with client(dual_infra, seeded_dual_releases, ScriptedChatModel(handler)) as web:
        login_account(web, "user_a@example.org")
        cid = conversation(web)
        ask(
            web, cid, "Tôi nộp hồ sơ ngày 15/03/2026, mức kinh phí xét duyệt đề cương là bao nhiêu?"
        )
        assert ask(web, cid, KNOWN + ". " + TENURE)[1][-1]["status"] == "ANSWERED"
        rid, events = ask(web, cid, FOLLOW)
        assert web.get(f"runs/{rid}").json()["as_of"] == "2026-05-01"
        assert "15/03/2026" not in str(events)


def test_ambiguous_filing_is_not_a_fact(
    dual_infra: Infra, seeded_dual_releases: dict[str, Any]
) -> None:
    qa = make_qa_handler()
    question = "Mức kinh phí xét duyệt đề cương hiện nay là bao nhiêu?"

    def handler(task: str, payload: dict[str, Any]) -> object:
        return {"question": question} if task == "rewrite" else qa(task, payload)

    with client(dual_infra, seeded_dual_releases, ScriptedChatModel(handler)) as web:
        login_account(web, "user_a@example.org")
        cid = conversation(web)
        ask(web, cid, "Thời tiết. Tôi nộp hồ sơ ngày 15/03/2026 hoặc nộp hồ sơ ngày 15/04/2026.")
        _, follow = ask(web, cid, question)
        assert follow[-1]["status"] == "CLARIFY", follow[-1]
        assert "event_date" in next(e["missing_facts"] for e in follow if e["event"] == "clarify")


def test_explicit_cutoff_before_colleague_is_not_a_personal_fact(
    dual_infra: Infra, seeded_dual_releases: dict[str, Any]
) -> None:
    with client(dual_infra, seeded_dual_releases, ScriptedChatModel(make_qa_handler())) as web:
        login_account(web, "user_a@example.org")
        cid = conversation(web)
        rid, _ = ask(
            web,
            cid,
            "Xét tại ngày 01/05/2026, tôi là giảng viên nhưng tôi hỏi hộ đồng nghiệp "
            "đã nộp hồ sơ ngày 15/03/2026. Mức kinh phí xét duyệt đề cương là bao nhiêu?",
        )
        info = web.get(f"runs/{rid}").json()
        assert info["as_of"] == "2026-05-01", info["as_of"]
        assert info["trace"]["as_of_source"] == "explicit_as_of"
        rid, _ = ask(
            web,
            conversation(web),
            "Xét tại ngày 20/04/2026, tôi là giảng viên nhưng tôi hỏi hộ đồng nghiệp "
            "được bổ nhiệm vào ngày 01/03/2026, đã nộp hồ sơ ngày 15/03/2026. "
            "Mức kinh phí xét duyệt đề cương là bao nhiêu?",
        )
        info = web.get(f"runs/{rid}").json()
        assert info["as_of"] == "2026-04-20", info["as_of"]
        assert info["trace"]["as_of_source"] == "explicit_as_of"
        for detail in (
            "có hợp đồng lao động có hiệu lực ngày",
            "có hợp đồng lao động có hiệu lực vào ngày",
            "có hồ sơ đính kèm văn bản có hiệu lực ngày",
        ):
            rid, _ = ask(
                web,
                conversation(web),
                "Xét tại ngày 20/04/2026, tôi là giảng viên nhưng tôi hỏi hộ đồng nghiệp "
                f"{detail} 01/03/2026, đã nộp hồ sơ ngày 15/03/2026. "
                "Mức kinh phí xét duyệt đề cương là bao nhiêu?",
            )
            info = web.get(f"runs/{rid}").json()
            assert info["as_of"] == "2026-04-20", info["as_of"]
            assert info["trace"]["as_of_source"] == "explicit_as_of"
        personal = "Hồ sơ của tôi được xét tại ngày 01/03/2026, nhưng tôi hỏi hộ đồng nghiệp"
        prior_rule = (
            "Tôi được hưởng phụ cấp theo quy định có hiệu lực ngày 01/03/2026. "
            "Tôi hỏi hộ đồng nghiệp"
        )
        for subject, cue in (
            (personal, "Xét tại ngày"),
            (
                prior_rule,
                "Theo quy định của Trường về quản lý hợp đồng và đề tài nghiên cứu có hiệu lực ngày",
            ),
            (
                prior_rule,
                "Theo quy định của Trường về mức hỗ trợ khi chấm dứt hợp đồng trước hạn có hiệu lực ngày",
            ),
            (
                (
                    "Tôi đã gửi danh sách hồ sơ mà tôi đang tra cứu theo quy định "
                    "có hiệu lực ngày 01/03/2026 cho đồng nghiệp"
                ),
                "Theo quy định của Trường có hiệu lực ngày",
            ),
            (
                (
                    "Tôi đã gửi thông tin về khoản phụ cấp của tôi mà tôi đang tra cứu "
                    "theo quy định có hiệu lực ngày 01/03/2026 cho đồng nghiệp xem. Đồng nghiệp"
                ),
                "Theo quy định của Trường có hiệu lực ngày",
            ),
            (
                (
                    "Tôi đã gửi kết quả xét hồ sơ của tôi theo quy định có hiệu lực "
                    "ngày 01/03/2026 cho đồng nghiệp"
                ),
                "Theo quy định của Trường có hiệu lực ngày",
            ),
            (
                (
                    "Tôi đã gửi thông báo về việc tôi được hưởng phụ cấp theo quy định "
                    "có hiệu lực ngày 01/03/2026 cho đồng nghiệp xem. Đồng nghiệp"
                ),
                "Theo quy định của Trường có hiệu lực ngày",
            ),
            (personal, "Theo quy định có hiệu lực ngày"),
            (personal, "Theo quy định có hiệu lực vào ngày"),
            (
                (
                    "Nhóm làm việc với tôi đang hỏi về phụ cấp theo quy định có hiệu lực ngày "
                    "01/03/2026, nhưng tôi hỏi hộ đồng nghiệp"
                ),
                "Theo quy định của Trường có hiệu lực ngày",
            ),
            (
                (
                    "Nhóm của tôi đang hỏi về phụ cấp theo quy định có hiệu lực ngày "
                    "01/03/2026, nhưng tôi hỏi hộ đồng nghiệp"
                ),
                "Theo quy định của Trường có hiệu lực ngày",
            ),
            (
                (
                    "Trường đã cho tôi biết tôi sẽ được hưởng phụ cấp theo quy định "
                    "có hiệu lực ngày 01/03/2026, nhưng tôi hỏi hộ đồng nghiệp"
                ),
                "Theo quy định của Trường có hiệu lực ngày",
            ),
            (
                (
                    "Hồ sơ của tôi được xét theo quy định có hiệu lực ngày 01/03/2026, "
                    "nhưng tôi hỏi hộ đồng nghiệp"
                ),
                "Theo quy định của Trường có hiệu lực ngày",
            ),
            (
                (
                    "Tôi được hưởng phụ cấp theo quy định có hiệu lực ngày 01/03/2026, "
                    "nhưng tôi hỏi hộ đồng nghiệp"
                ),
                "Theo quy định của Trường có hiệu lực ngày",
            ),
            (
                "Tôi có hồ sơ được xét tại ngày 01/03/2026, nhưng tôi hỏi hộ đồng nghiệp",
                "Theo quy định có hiệu lực ngày",
            ),
            (
                (
                    "Tôi là giảng viên nhưng tôi hỏi hộ đồng nghiệp có hợp đồng lao động "
                    "có hiệu lực ngày 01/03/2026,"
                ),
                "Theo quy định có hiệu lực ngày",
            ),
        ):
            rid, _ = ask(
                web,
                conversation(web),
                f"{subject} đã nộp hồ sơ ngày 15/03/2026. {cue} 20/04/2026, "
                "mức kinh phí xét duyệt đề cương là bao nhiêu?",
            )
            info = web.get(f"runs/{rid}").json()
            assert info["as_of"] == "2026-04-20", info["as_of"]
            assert info["trace"]["as_of_source"] == "explicit_as_of"
        for request in (
            (
                "Cho tôi biết mức kinh phí xét duyệt đề cương theo quy định có hiệu lực "
                "ngày 20/04/2026. Tôi hỏi hộ"
            ),
            "Tôi đang hỏi theo quy định có hiệu lực ngày 20/04/2026 cho",
            "Tôi đang tra cứu theo quy định có hiệu lực ngày 20/04/2026 cho",
            (
                "Tôi được hưởng phụ cấp theo quy định có hiệu lực ngày 01/03/2026. "
                "Tôi đang tra cứu theo quy định có hiệu lực ngày 20/04/2026 cho"
            ),
            (
                "Về hồ sơ mà tôi đã gửi thì tôi đang tra cứu theo quy định "
                "có hiệu lực ngày 20/04/2026 cho"
            ),
            (
                "Tôi đã gửi hồ sơ mà chưa nhận được phản hồi nên tôi đang tra cứu "
                "theo quy định có hiệu lực ngày 20/04/2026 cho"
            ),
            "Còn tôi đang hỏi theo quy định có hiệu lực ngày 20/04/2026 cho",
            "Nhóm làm việc với tôi đang hỏi theo quy định có hiệu lực ngày 20/04/2026 cho",
        ):
            rid, _ = ask(
                web,
                conversation(web),
                f"{request} đồng nghiệp có hợp đồng lao động có hiệu lực ngày 01/03/2026, "
                "đã nộp hồ sơ ngày 15/03/2026. Mức kinh phí xét duyệt đề cương là bao nhiêu?",
            )
            info = web.get(f"runs/{rid}").json()
            assert info["as_of"] == "2026-04-20", info["as_of"]
            assert info["trace"]["as_of_source"] == "explicit_as_of"
        for detail in ("và có", "về tuyển dụng và đã ký", "về giờ làm và đã ký"):
            rid, _ = ask(
                web,
                conversation(web),
                "Tôi đang hỏi theo quy định có hiệu lực ngày 20/04/2026 cho đồng nghiệp "
                f"làm việc theo quy định của Trường {detail} hợp đồng lao động có hiệu lực "
                "ngày 01/03/2026, đã nộp hồ sơ ngày 15/03/2026. "
                "Mức kinh phí xét duyệt đề cương là bao nhiêu?",
            )
            info = web.get(f"runs/{rid}").json()
            assert info["as_of"] == "2026-04-20", info["as_of"]
            assert info["trace"]["as_of_source"] == "explicit_as_of"
        appointment = (
            "Tôi là giảng viên, được bổ nhiệm vào ngày 01/03/2026, nhưng tôi hỏi hộ đồng nghiệp "
            "đã nộp hồ sơ ngày 15/03/2026. Xét tại ngày "
        )
        for prefix, expected, source in (
            (appointment + "01/05/2026, ", "2026-05-01", "explicit_as_of"),
            (appointment + "20/04/2026, ", "2026-04-20", "explicit_as_of"),
            ("Tôi sinh ngày 01/01/1990, tôi hỏi hộ đồng nghiệp. ", "2026-05-01", "question_date"),
        ):
            rid, _ = ask(
                web, conversation(web), prefix + "Mức kinh phí xét duyệt đề cương là bao nhiêu?"
            )
            info = web.get(f"runs/{rid}").json()
            assert info["as_of"] == expected, prefix
            assert info["trace"]["as_of_source"] == source, prefix


def test_personal_filing_date_is_not_a_colleagues(
    dual_infra: Infra, seeded_dual_releases: dict[str, Any]
) -> None:
    qa = make_qa_handler()
    question = "Mức kinh phí xét duyệt đề cương hiện nay là bao nhiêu?"

    def handler(task: str, payload: dict[str, Any]) -> object:
        return {"question": question} if task == "rewrite" else qa(task, payload)

    with client(dual_infra, seeded_dual_releases, ScriptedChatModel(handler)) as web:
        login_account(web, "user_a@example.org")
        cid = conversation(web)
        prefix = "Tôi nộp hồ sơ ngày 15/03/2026, nhưng tôi hỏi hộ đồng nghiệp."
        _, first = ask(web, cid, prefix + " " + question)
        assert first[-1]["status"] == "CLARIFY", first[-1]
        cid = conversation(web)
        rid, wave = ask(web, cid, question)
        reply = resume(web, rid, wave, prefix)
        assert reply[-1]["status"] == "ABSTAINED", reply[-1]
        _, follow = ask(web, cid, "Đồng nghiệp đó được bao nhiêu?")
        assert follow[-1]["status"] == "CLARIFY", follow[-1]
        assert "event_date" in next(e["missing_facts"] for e in follow if e["event"] == "clarify")


def test_hypothetical_trainee_does_not_change_speakers_probation(
    dual_infra: Infra, seeded_dual_releases: dict[str, Any]
) -> None:
    qa = make_qa_handler()

    def handler(task: str, payload: dict[str, Any]) -> object:
        return {"question": STANDALONE} if task == "rewrite" else qa(task, payload)

    with client(dual_infra, seeded_dual_releases, ScriptedChatModel(handler)) as web:
        login_account(web, "user_a@example.org")
        cid = conversation(web)
        assert ask(web, cid, KNOWN + ". " + TENURE)[1][-1]["status"] == "ANSWERED"
        _, alternate = ask(web, cid, "Thế còn giảng viên tập sự thì sao?")
        assert alternate[-1]["status"] == "ABSTAINED"
        _, own = ask(web, cid, "Vậy tôi được hưởng bao nhiêu?")
        assert own[-1]["status"] == "ANSWERED" and "6 năm" in str(own), own[-1]


def test_self_does_not_inherit_a_colleagues_tenure(
    dual_infra: Infra, seeded_dual_releases: dict[str, Any]
) -> None:
    qa = make_qa_handler()

    def handler(task: str, payload: dict[str, Any]) -> object:
        if task == "rewrite":
            return {"question": STANDALONE}
        return qa(task, payload)

    with client(dual_infra, seeded_dual_releases, ScriptedChatModel(handler)) as web:
        login_account(web, "user_a@example.org")
        cid = conversation(web)
        _, colleague = ask(
            web,
            cid,
            "Tôi hỏi thay đồng nghiệp là viên chức giảng dạy có thâm niên 6 năm và đã hết tập sự thì hưởng phụ cấp thâm niên bao nhiêu?",
        )
        assert colleague[-1]["status"] == "ANSWERED", colleague[-1]
        _, own = ask(web, cid, "Còn trường hợp của tôi thì sao?")
        assert own[-1]["status"] == "CLARIFY", own[-1]
        assert "years_of_service" in next(
            e["missing_facts"] for e in own if e["event"] == "clarify"
        )


def test_repeated_question_uses_only_facts_still_applicable(
    dual_infra: Infra, seeded_dual_releases: dict[str, Any]
) -> None:
    qa = make_qa_handler()

    def handler(task: str, payload: dict[str, Any]) -> object:
        return {"question": None} if task == "rewrite" else qa(task, payload)

    with client(dual_infra, seeded_dual_releases, ScriptedChatModel(handler)) as web:
        login_account(web, "user_a@example.org")
        cid = conversation(web)
        rid, wave = ask(web, cid, TENURE)
        assert resume(web, rid, wave)[-1]["status"] == "ANSWERED"
        _, repeat = ask(web, cid, TENURE)
        assert repeat[-1]["status"] == "ANSWERED", repeat[-1]
        answer = web.get(f"conversations/{cid}/messages").json()[-1]
        assert "hội thoại" in answer["text"] and "6 năm" in answer["text"], answer["text"]
        assert answer["question_standalone"] is None
        _, denied = ask(web, cid, "Tôi không phải giảng viên. " + TENURE)
        assert denied[-1]["status"] == "CLARIFY", denied[-1]
        assert "occupation" in next(e["missing_facts"] for e in denied if e["event"] == "clarify")


def test_failed_summary_cannot_resurrect_a_corrected_fact(
    dual_infra: Infra, seeded_dual_releases: dict[str, Any]
) -> None:
    qa = make_qa_handler()
    available = False

    def handler(task: str, payload: dict[str, Any]) -> object:
        if task == "summarize":
            if not available:
                raise TimeoutError("unavailable summary adapter")
            return {"topic": "Phụ cấp", "documents": [], "open_questions": []}
        if task == "rewrite":
            return {"question": TENURE}
        return qa(task, payload)

    model = ScriptedChatModel(handler)
    with client(
        dual_infra, seeded_dual_releases, model, BudgetConfig(max_context_tokens=8192)
    ) as web:
        login_account(web, "user_a@example.org")
        cid = conversation(web)
        assert (
            ask(web, cid, f"{KNOWN} thì hưởng phụ cấp thâm niên bao nhiêu?")[1][-1]["status"]
            == "ANSWERED"
        )
        for i in range(2):
            ask(web, cid, f"Lượt {i} " + "x" * 1450)
        _, correction = ask(web, cid, "Đính chính, tôi có thâm niên 2 năm. " + "x" * 1450)
        assert correction[-1]["status"] == "ABSTAINED"
        _, result = ask(web, cid, TENURE)
        assert any(t == "summarize" for t, _ in model.calls)
        assert result[-1]["status"] in ("ABSTAINED", "UNAVAILABLE"), result[-1]
        available = True
        _, retry = ask(web, cid, FOLLOW)
        assert retry[-1]["status"] == "ABSTAINED", retry[-1]
        assert "1.000.000" not in str(retry) and "1.500.000" not in str(retry)


def test_explicit_reference_to_same_cutoff_keeps_date_and_version(
    dual_infra: Infra, seeded_dual_releases: dict[str, Any]
) -> None:
    qa = make_qa_handler()
    previous = "Mức kinh phí xét duyệt đề cương tại ngày 01/03/2026 là bao nhiêu?"

    def handler(task: str, payload: dict[str, Any]) -> object:
        if task == "rewrite":
            return {"question": previous}
        if task == "answer" and payload["as_of"] == "2026-03-01":
            active = next(e for e in payload["evidence"] if e["quote"] == trial.TRANS_V1_TEXT)
            return {
                "claims": [
                    {
                        "claim_id": "c1",
                        "text": active["quote"],
                        "evidence_refs": [active["version_id"]],
                    }
                ]
            }
        return qa(task, payload)

    with client(dual_infra, seeded_dual_releases, ScriptedChatModel(handler)) as web:
        login_account(web, "user_a@example.org")
        cid = conversation(web)
        _, original = ask(web, cid, previous)
        assert original[-1]["status"] == "ANSWERED", original[-1]
        rid, follow = ask(web, cid, "Cũng tại thời điểm đó, mức cho tôi thì sao?")
        info = web.get(f"runs/{rid}").json()
        assert info["as_of"] == "2026-03-01", info["as_of"]
        assert info["trace"]["as_of_source"] == "explicit_as_of"
        assert follow[-1]["status"] == "ANSWERED" and "2.000.000" in str(follow)
        assert next(e["as_of"] for e in follow if e["event"] == "citations") == "2026-03-01"
        assert web.get(f"conversations/{cid}/messages").json()[-1]["as_of"] == "2026-03-01"


def test_return_to_self_recovers_only_own_facts(
    dual_infra: Infra, seeded_dual_releases: dict[str, Any]
) -> None:
    qa = make_qa_handler()

    def handler(task: str, payload: dict[str, Any]) -> object:
        return {"question": TENURE} if task == "rewrite" else qa(task, payload)

    model = ScriptedChatModel(handler)
    with client(dual_infra, seeded_dual_releases, model) as web:
        login_account(web, "user_a@example.org")
        cid = conversation(web)
        assert (
            ask(web, cid, f"{KNOWN} thì hưởng phụ cấp thâm niên bao nhiêu?")[1][-1]["status"]
            == "ANSWERED"
        )
        colleague = "Tôi hỏi thay đồng nghiệp là viên chức giảng dạy có thâm niên 2 năm, đã hết tập sự thì sao?"
        assert ask(web, cid, colleague)[1][-1]["status"] == "ABSTAINED"
        _, own = ask(web, cid, "Vậy tôi được hưởng bao nhiêu?")
        other_facts, my_facts = [p["user_facts"] for t, p in model.calls if t == "rewrite"]
        assert not other_facts and my_facts["years_of_service"]["value"] == 6
        assert own[-1]["status"] == "ANSWERED" and "6 năm" in str(own), own[-1]
        assert ask(web, cid, colleague)[1][-1]["status"] == "ABSTAINED"
        _, own_job = ask(web, cid, "Tôi làm giảng viên thì hưởng bao nhiêu?")
        assert own_job[-1]["status"] == "ANSWERED" and "6 năm" in str(own_job)
        _, specialist = ask(web, cid, "Tôi là chuyên viên thì sao?")
        assert specialist[-1]["status"] == "ABSTAINED"
        _, denied = ask(web, cid, "Tôi không phải nghiên cứu viên. " + TENURE)
        assert denied[-1]["status"] == "ABSTAINED", denied[-1]


def test_clarification_can_retract_subject_in_original_question(
    dual_infra: Infra, seeded_dual_releases: dict[str, Any]
) -> None:
    with client(dual_infra, seeded_dual_releases, ScriptedChatModel(make_qa_handler())) as web:
        login_account(web, "user_a@example.org")
        cid = conversation(web)
        rid, wave = ask(web, cid, "Tôi là giảng viên. " + TENURE)
        changed = resume(web, rid, wave, "Tôi không phải giảng viên. " + KNOWN)
        assert changed[-1]["status"] != "ANSWERED", changed[-1]
        _, follow = ask(web, cid, TENURE)
        assert follow[-1]["status"] == "CLARIFY", follow[-1]
        assert "occupation" in next(e["missing_facts"] for e in follow if e["event"] == "clarify")

        cid = conversation(web)
        rid, wave = ask(web, cid, "Tôi là giảng viên. " + TENURE)
        corrected = resume(
            web, rid, wave, "Tôi không phải giảng viên. Tôi là chuyên viên. " + KNOWN
        )
        assert corrected[-1]["status"] == "ABSTAINED", corrected[-1]
        assert ask(web, cid, TENURE)[1][-1]["status"] == "ABSTAINED"


def test_queued_follow_up_uses_the_just_completed_date_and_facts(
    dual_infra: Infra, seeded_dual_releases: dict[str, Any]
) -> None:
    entered, proceed = Event(), Event()
    qa = make_qa_handler()

    class PausedModel(ScriptedChatModel):
        async def structured(
            self,
            task: str,
            messages: Sequence[ChatMessage],
            schema: dict[str, Any],
            *,
            max_tokens: int,
        ) -> object:
            entered.set()
            assert await asyncio.to_thread(proceed.wait, 10)
            return await super().structured(task, messages, schema, max_tokens=max_tokens)

    def handler(task: str, payload: dict[str, Any]) -> object:
        return {"question": STANDALONE} if task == "rewrite" else qa(task, payload)

    with client(dual_infra, seeded_dual_releases, PausedModel(handler)) as web:
        login_account(web, "user_a@example.org")
        cid = conversation(web)

        def submit(text: str) -> str:
            return str(
                web.post(
                    f"conversations/{cid}/messages",
                    headers={"Idempotency-Key": str(uuid4())},
                    json={"question": text},
                ).json()["run_id"]
            )

        first = submit(f"{KNOWN} thì hưởng phụ cấp thâm niên bao nhiêu tại ngày 01/03/2026?")
        try:
            assert entered.wait(10)
            second = submit("Cũng tại thời điểm đó, mỗi tháng thì sao?")
        finally:
            proceed.set()
        assert parse_sse_with_ids(web.get(f"runs/{first}/events").text)[-1]["status"] == "ANSWERED"
        events = parse_sse_with_ids(web.get(f"runs/{second}/events").text)
        assert events[-1]["status"] == "ANSWERED" and "6 năm" in str(events), events[-1]
        assert web.get(f"runs/{second}").json()["as_of"] == "2026-03-01"
        assert next(e["as_of"] for e in events if e["event"] == "citations") == "2026-03-01"


def test_budget_exhaustion_during_summary_keeps_correction(
    dual_infra: Infra, seeded_dual_releases: dict[str, Any]
) -> None:
    qa = make_qa_handler()

    def handler(task: str, payload: dict[str, Any]) -> object:
        if task == "rewrite":
            return {"question": TENURE}
        if task == "summarize":
            return {"topic": "Thâm niên", "documents": [], "open_questions": []}
        return qa(task, payload)

    model = ScriptedChatModel(handler)
    with client(dual_infra, seeded_dual_releases, model) as web:
        login_account(web, "user_a@example.org")
        cid = conversation(web)
        _, initial = ask(web, cid, KNOWN + ". " + TENURE)
        assert initial[-1]["status"] == "ANSWERED"
        _, correction = ask(web, cid, "Đính chính, tôi có thâm niên 2 năm. " + "ế" * 850)
        assert correction[-1]["status"] == "ABSTAINED"
    budget = BudgetConfig(max_context_tokens=4096, max_model_calls=1)
    with client(dual_infra, seeded_dual_releases, model, budget) as web:
        login_account(web, "user_a@example.org")
        rid, result = ask(web, cid, FOLLOW)
        assert result[-1]["status"] == "ABSTAINED"
        assert web.get(f"runs/{rid}").json()["trace"]["budget_exhausted"] == "max_model_calls"
    with client(dual_infra, seeded_dual_releases, model) as web:
        login_account(web, "user_a@example.org")
        _, retry = ask(web, cid, FOLLOW)
        assert retry[-1]["status"] == "ABSTAINED", retry[-1]
        last = [p for t, p in model.calls if t == "rewrite"][-1]
        assert TENURE in str(last["recent"]) or "Thâm niên" in str(last["summary"])
        assert last["user_facts"]["years_of_service"]["value"] == 2


def test_correction_survives_exhaustion_after_rewrite(
    dual_infra: Infra, seeded_dual_releases: dict[str, Any]
) -> None:
    qa = make_qa_handler()

    def handler(task: str, payload: dict[str, Any]) -> object:
        return {"question": TENURE} if task == "rewrite" else qa(task, payload)

    model = ScriptedChatModel(handler)
    with client(dual_infra, seeded_dual_releases, model) as web:
        login_account(web, "user_a@example.org")
        cid = conversation(web)
        assert ask(web, cid, KNOWN + ". " + TENURE)[1][-1]["status"] == "ANSWERED"
    with client(dual_infra, seeded_dual_releases, model, BudgetConfig(max_model_calls=1)) as web:
        login_account(web, "user_a@example.org")
        rid, reply = ask(web, cid, "Đính chính, tôi có thâm niên 2 năm. " + TENURE)
        assert reply[-1]["status"] == "ABSTAINED"
        assert web.get(f"runs/{rid}").json()["trace"]["budget_exhausted"] == "max_model_calls"
    with client(dual_infra, seeded_dual_releases, model) as web:
        login_account(web, "user_a@example.org")
        assert ask(web, cid, FOLLOW)[1][-1]["status"] == "ABSTAINED"


def test_single_turn_larger_than_profile_does_not_block_the_thread(
    dual_infra: Infra, seeded_dual_releases: dict[str, Any]
) -> None:
    qa = make_qa_handler()

    def handler(task: str, payload: dict[str, Any]) -> object:
        if task == "summarize":
            return {"topic": "Ngoài phạm vi", "documents": [], "open_questions": []}
        return qa(task, payload)

    model = ScriptedChatModel(handler)
    with client(
        dual_infra, seeded_dual_releases, model, BudgetConfig(max_context_tokens=4096)
    ) as web:
        login_account(web, "user_a@example.org")
        cid = conversation(web)
        _, outside = ask(web, cid, "Thời tiết " + "ế" * 1500)
        assert outside[-1]["abstain_reason"] == "out_of_scope"
        _, again = ask(web, cid, TENURE)
        assert again[-1]["status"] == "CLARIFY", again[-1]
        assert "years_of_service" in next(
            e["missing_facts"] for e in again if e["event"] == "clarify"
        )
        summaries = [p for t, p in model.calls if t == "summarize"]
        assert sum(str(p["older"]).count("ế") for p in summaries) >= 1500

    model = ScriptedChatModel(handler)
    budget = BudgetConfig(max_context_tokens=4096, max_model_calls=2)
    with client(dual_infra, seeded_dual_releases, model, budget) as web:
        login_account(web, "user_a@example.org")
        cid = conversation(web)
        ask(web, cid, "Thời tiết " + "ế" * 1500)
        _, stopped = ask(web, cid, TENURE)
        assert stopped[-1]["status"] == "ABSTAINED"
        _, greeting = ask(web, cid, "Xin chào")
        assert greeting[-1]["status"] == "ANSWERED", greeting[-1]
        chunks = [str(p["older"]) for t, p in model.calls if t == "summarize"]
        assert "".join(chunks).count("ế") == ("Thời tiết " + "ế" * 1500).count("ế")
        ask(web, cid, FOLLOW)
        last = [p for t, p in model.calls if t == "rewrite"][-1]
        assert TENURE in str(last["recent"]), last["recent"]


def test_pending_summary_survives_smaller_profile(
    dual_infra: Infra, seeded_dual_releases: dict[str, Any]
) -> None:
    qa = make_qa_handler()

    def handler(task: str, payload: dict[str, Any]) -> object:
        if task == "summarize":
            return {"topic": "ế" * 300, "documents": [], "open_questions": []}
        return qa(task, payload)

    model = ScriptedChatModel(handler)
    budget = BudgetConfig(max_context_tokens=4096, max_model_calls=1)
    with client(dual_infra, seeded_dual_releases, model, budget) as web:
        login_account(web, "user_a@example.org")
        cid = conversation(web)
        ask(web, cid, "Thời tiết " + "ế" * 1500)
        assert ask(web, cid, TENURE)[1][-1]["status"] == "ABSTAINED"
    with client(
        dual_infra, seeded_dual_releases, model, BudgetConfig(max_context_tokens=2048)
    ) as web:
        login_account(web, "user_a@example.org")
        _, after = ask(web, cid, "Xin chào")
        assert after[-1]["status"] == "ANSWERED", after[-1]
        ask(web, cid, FOLLOW)
        last = [p for t, p in model.calls if t == "rewrite"][-1]
        assert TENURE in str(last["recent"])
