"""Seam 1: real HTTPS through the application proxy and a disposable database."""

import asyncio
import json
from collections.abc import AsyncIterator, Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from datetime import date
from pathlib import Path
from secrets import token_bytes, token_urlsafe
from subprocess import check_output
from threading import Event as ThreadEvent
from time import sleep
from typing import Any
from uuid import UUID, uuid4

import httpx2 as http
import psycopg
import pytest
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient
from psycopg.conninfo import make_conninfo
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool
from testcontainers.community.postgres import PostgresContainer
from testcontainers.core.container import DockerContainer
from testcontainers.core.network import Network
from testcontainers.core.wait_strategies import LogMessageWaitStrategy

from ctu_assistant.ai import public
from ctu_assistant.ai.runtime import INTRO, Runtime
from ctu_assistant.api import create_app
from ctu_assistant.backend import conversations, identity
from ctu_assistant.backend.events import Started, Stream
from ctu_assistant.bootstrap import install

PASSWORD = token_urlsafe(24)
ORIGIN = "https://localhost:8443"


def issue_sessions(db: psycopg.Connection[tuple[Any, ...]]) -> dict[UUID, UUID]:
    db.execute("UPDATE app.users SET terms_accepted_at=now()")
    return dict(
        db.execute("""INSERT INTO app.sessions
               (user_id,access_hash,refresh_hash,access_expires_at,refresh_expires_at)
               SELECT id,sha256(id::text::bytea),sha256(id::text::bytea),
               now()+interval '10 minutes',now()+interval '1 day' FROM app.users
               RETURNING user_id,login_session_id""").fetchall()
    )


@pytest.fixture(scope="module")
def stack() -> Iterator[tuple[str, str, DockerContainer]]:
    image = check_output(
        ["docker", "build", "--quiet", "--target", "api", "-f", "deploy/Dockerfile", "."],
        text=True,
    ).strip()
    pg = PostgresContainer("postgres:17.11-bookworm", dbname="ctu", driver=None)
    with Network() as network, pg.with_network(network).with_network_aliases("postgres"):
        owner = pg.get_connection_url()
        secret = token_urlsafe(24)
        install(owner, secret, "admin@example.org", PASSWORD)
        api = (
            DockerContainer(image)
            .with_network(network)
            .with_network_aliases("api")
            .with_env("TEST_PASSWORD", secret)
            .with_env("TEST_KEY", token_bytes(32).hex())
            .with_env("TEST_SESSION_KEY", token_bytes(32).hex())
            .with_volume_mapping(Path("tests/fakes").resolve(), "/test")
            .with_command("uvicorn service:app --app-dir /test --host 0.0.0.0 --no-access-log")
            .waiting_for(LogMessageWaitStrategy("Uvicorn running"))
        )
        proxy = (
            DockerContainer("caddy:2-alpine")
            .with_network(network)
            .with_volume_mapping(Path("deploy/Caddyfile").resolve(), "/etc/caddy/Caddyfile")
            .with_exposed_ports(443)
            .waiting_for(LogMessageWaitStrategy("serving initial configuration"))
        )
        with api, proxy:
            yield f"https://localhost:{proxy.get_exposed_port(443)}/api/v1/", owner, api


@contextmanager
def browser(url: str) -> Iterator[http.Client]:
    with http.Client(
        base_url=url,
        headers={"Origin": ORIGIN, "X-CTU-Client": "web"},
        verify=False,
        trust_env=False,
        timeout=10,
    ) as client:
        yield client


def create_account(owner: str, role: str) -> str:
    email = f"{uuid4()}@example.org"
    with psycopg.connect(owner) as db:
        db.execute(
            """INSERT INTO app.users (email, password_hash, role)
               SELECT %s, password_hash, %s FROM app.users WHERE email='admin@example.org'""",
            (email, role),
        )
    return email


def sign_in(web: http.Client, owner: str, role: str) -> None:
    email = create_account(owner, role)
    response = web.post("auth/login", json={"email": email, "password": PASSWORD})
    assert response.status_code == 200
    web.headers["Authorization"] = "Bearer " + response.json()["access_token"]


def create(web: http.Client) -> str:
    response = web.post("conversations", json={}, headers={"Idempotency-Key": token_urlsafe()})
    assert response.status_code == 201
    return str(response.json()["conversation_id"])


@pytest.mark.parametrize("role", ["USER", "LEGAL_OFFICER", "ADMIN"])
def test_conversations_belong_only_to_the_consenting_owner(
    stack: tuple[str, str, DockerContainer],
    role: str,
) -> None:
    url, owner, _ = stack
    with browser(url) as web, browser(url) as other:
        assert web.get("conversations").status_code == 401
        sign_in(web, owner, role)
        assert web.post("conversations", json={}).status_code == 403
        assert web.post("me/terms", json={"accepted": True}).is_success
        for field in ("user_id", "owner", "thread_id", "target", "release_id"):
            assert (
                web.post(
                    "conversations",
                    json={field: str(uuid4())},
                    headers={"Idempotency-Key": "create"},
                ).status_code
                == 422
            )
        cid = create(web)
        assert web.get("conversations").json()[0]["conversation_id"] == cid
        assert web.get(f"conversations/{cid}/messages").json() == []
        assert events(web, ask(web, cid, "Xin chào").json()["run_id"])[-1]["status"] == "ANSWERED"
        sign_in(other, owner, "ADMIN")
        assert other.post("me/terms", json={"accepted": True}).is_success
        assert other.get("conversations").json() == []
        assert other.get(f"conversations/{cid}/messages").status_code == 404


@pytest.fixture
def web(stack: tuple[str, str, DockerContainer]) -> Iterator[http.Client]:
    url, owner, _ = stack
    with browser(url) as client:
        sign_in(client, owner, "USER")
        assert client.post("me/terms", json={"accepted": True}).is_success
        yield client


def ask(web: http.Client, cid: str, question: str, key: str = "first") -> http.Response:
    return web.post(
        f"conversations/{cid}/messages",
        json={"question": question},
        headers={"Idempotency-Key": key},
    )


def test_one_question_per_key_and_thread(web: http.Client) -> None:
    cid = create(web)
    path = f"conversations/{cid}/messages"
    assert web.post(path, json={"question": "Xin chào"}).status_code == 422
    for text in ("  ", "a" * 2001):
        assert ask(web, cid, text).status_code == 422
    for field in ("user_id", "owner", "thread_id", "target", "release_id", "user_context"):
        response = web.post(
            path, json={"question": "Chào", field: str(uuid4())}, headers={"Idempotency-Key": "k"}
        )
        assert response.status_code == 422
    first = ask(web, cid, "Xin chào")
    assert first.status_code == 202 and first.json()["run_id"]
    assert ask(web, cid, "Xin chào").json() == first.json()
    assert ask(web, cid, "Chào").status_code == 409
    assert ask(web, create(web), "Xin chào").json() != first.json()
    messages = web.get(path).json()
    assert [m["text"] for m in messages if m["role"] == "user"] == ["Xin chào"]
    assert messages[0]["run_id"] == first.json()["run_id"]
    previews = web.get("conversations").json()
    assert next(c for c in previews if c["conversation_id"] == cid)["title"] == "Xin chào"


def events(
    web: http.Client, run_id: str, *, last_event_id: str | None = None
) -> list[dict[str, Any]]:
    headers = {"Last-Event-ID": last_event_id} if last_event_id is not None else {}
    response = web.get(f"runs/{run_id}/events", headers=headers)
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    items = []
    for block in response.text.replace("\r\n", "\n").split("\n\n"):
        if not block or block.startswith(":"):
            continue
        event = dict(line.split(": ", 1) for line in block.splitlines())
        parsed: dict[str, Any] = {"event": event["event"], **json.loads(event["data"])}
        if "id" in event:
            parsed["id"] = int(event["id"])
        items.append(parsed)
    start = int(last_event_id) + 1 if last_event_id and last_event_id.isdigit() else 1
    stateful = [item for item in items if item["event"] != "heartbeat"]
    assert all("id" not in item for item in items if item["event"] == "heartbeat")
    assert [item["id"] for item in stateful] == list(range(start, start + len(stateful)))
    return items


def test_verified_capabilities_are_saved_before_completion(web: http.Client) -> None:
    cid = create(web)
    sent = ask(web, cid, "Bạn có thể làm gì?")
    run = sent.json()["run_id"]
    stream = events(web, run)
    assert stream[0]["event"] == "run.started"
    assert stream[0]["run_id"] == run and stream[0]["release_id"] is None
    assert [e["event"] for e in stream if e["event"] != "heartbeat"] == [
        "run.started",
        "progress",
        "progress",
        "progress",
        "answer.delta",
        "run.completed",
    ]
    assert [e["stage"] for e in stream if e["event"] == "progress"] == [
        "understanding",
        "generating",
        "verifying",
    ]
    delta = next(e for e in stream if e["event"] == "answer.delta")
    assert delta["claim_ids"] == [] and delta["segment_id"]
    assert "Đại học Cần Thơ" in delta["text"]
    assert stream[-1]["status"] == "ANSWERED" and stream[-1]["abstain_reason"] is None
    answer = web.get(f"conversations/{cid}/messages").json()[1]
    assert answer["text"] == delta["text"] and answer["role"] == "assistant"
    assert answer["status"] == "ANSWERED" and answer["release_id"] is None
    assert answer["model_profile"] == "script-v1" and answer["question_standalone"] is None
    detail = web.get(f"runs/{run}").json()
    assert "key_hash" not in detail
    assert detail["request_id"] == sent.headers["x-request-id"]
    assert detail["status"] == "ANSWERED"
    assert 0 <= detail["first_progress_ms"] <= detail["first_content_ms"] <= detail["duration_ms"]


@pytest.mark.parametrize(
    ("status", "reason", "questions"),
    [
        (
            "ANSWERED",
            None,
            [
                "Xin chào!",
                "Xin chào bạn nhé!",
                "Trợ lý có thể giúp gì cho tôi?",
                "Trợ lý có thể giúp gì hôm nay?",
                "Bạn có thể giúp tôi những gì?",
                "Trợ lý làm được gì?",
            ],
        ),
        (
            "UNAVAILABLE",
            "source_unavailable",
            [
                "Xin chào, tôi được nghỉ phép bao nhiêu ngày?",
                "Điều 2 quy định gì?",
                "Bạn có thể làm gì? Trích quy định về lương",
            ],
        ),
        (
            "ABSTAINED",
            "out_of_scope",
            [
                "Thời tiết Cần Thơ hôm nay thế nào?",
                "Hãy viết một bài thơ",
                "Hôm nay thời tiết thế nào?",
                "Cho tôi hỏi thời tiết hôm nay",
                "Xin lỗi, bạn ơi giá vàng hôm nay bao nhiêu?",
                "Nhờ trợ lý viết một bài thơ về mùa thu",
            ],
        ),
    ],
)
def test_only_meta_questions_are_answered_without_sources(
    web: http.Client, status: str, reason: str | None, questions: list[str]
) -> None:
    for question in questions:
        cid = create(web)
        stream = events(web, ask(web, cid, question).json()["run_id"])
        assert stream[-1]["status"] == status, question
        assert stream[-1]["abstain_reason"] == reason
        stages = [e["stage"] for e in stream if e["event"] == "progress"]
        if status == "ANSWERED":
            assert stages == ["understanding", "generating", "verifying"]
        else:
            assert stages == ["understanding"]
        answer = web.get(f"conversations/{cid}/messages").json()[1]
        assert answer["status"] == status and answer["abstain_reason"] == reason
        assert answer["release_id"] is None and answer["text"]
        if status != "ANSWERED":
            assert "script-v1" != answer["model_profile"]
            assert "không có quy định" not in answer["text"].lower()


@pytest.mark.parametrize(
    ("question", "expected_reason", "secret"),
    [
        ("Bạn là ai?", "verification_failed", "UNSAFE_DRAFT"),
        ("Hello", "model_unavailable", "PRIVATE_MODEL_ERROR"),
        ("Hi", "model_unavailable", "PRIVATE_RUNTIME_ERROR"),
        ("Xin chào trợ lý", "model_unavailable", "PRIVATE_HTTP_502"),
    ],
)
def test_untrusted_draft_and_model_error_are_never_disclosed(
    web: http.Client, question: str, expected_reason: str, secret: str
) -> None:
    cid = create(web)
    run = ask(web, cid, question).json()["run_id"]
    result = events(web, run)
    saved = web.get(f"conversations/{cid}/messages")
    for forbidden in (secret, "Điều 99", "Đại học Cần Thơ"):
        assert forbidden not in str(result) and forbidden not in saved.text
    assert result[-1]["event"] == "run.completed"
    assert result[-1]["status"] == "UNAVAILABLE"
    assert result[-1]["abstain_reason"] == expected_reason
    assert saved.json()[1]["abstain_reason"] == expected_reason
    assert saved.json()[1]["status"] == "UNAVAILABLE"
    detail = web.get(f"runs/{run}").json()
    assert detail["execution"] == "completed"
    assert detail["status"] == "UNAVAILABLE"
    assert detail["abstain_reason"] == expected_reason


def test_slow_generation_is_live_through_the_proxy_and_serial_per_thread(
    web: http.Client, stack: tuple[str, str, DockerContainer]
) -> None:
    url, _, _ = stack
    cid = create(web)
    run = ask(web, cid, "Chào bạn").json()["run_id"]
    second = ask(web, cid, "Xin chào", "next").json()["run_id"]

    def watch_queued() -> list[dict[str, Any]]:
        with browser(url) as peer:
            peer.headers["Authorization"] = web.headers["Authorization"]
            return events(peer, second)

    with ThreadPoolExecutor(max_workers=1) as pool:
        queued_future = pool.submit(watch_queued)
        with web.stream("GET", f"runs/{run}/events") as response:
            seen = []
            for line in response.iter_lines():
                if not line.startswith("data: "):
                    continue
                item = json.loads(line[6:])
                seen.append(item["event"])
                if item["event"] == "heartbeat":
                    assert web.get(f"runs/{run}").json()["execution"] == "running"
                    assert "answer.delta" not in seen
                    assert ask(web, cid, "Chào bạn").json()["run_id"] == run
                    assert web.get(f"runs/{second}").json()["execution"] == "running"
                    break
            assert "heartbeat" in seen
        # Dropping the first subscriber cannot discard either answer; live queued subscriber got heartbeat.
        live_waiting = queued_future.result(timeout=15)
    assert live_waiting[0]["event"] == "run.started"
    assert any(item["event"] == "heartbeat" for item in live_waiting)
    assert live_waiting[-1]["status"] == "ANSWERED"
    # Replay buffer must not retain historical heartbeats and must honor Last-Event-ID.
    replayed = events(web, second)
    assert all(item["event"] != "heartbeat" for item in replayed)
    resumed = events(web, second, last_event_id="1")
    assert resumed[0]["id"] == 2 and all(item["event"] != "run.started" for item in resumed)
    history = web.get(f"conversations/{cid}/messages").json()
    assert [m["run_id"] for m in history] == [run, run, second, second]
    # Turn order keeps each pair together even when the next question arrived first.
    assert history[2]["created_at"] < history[1]["created_at"]
    assert history[1]["created_at"] < history[3]["created_at"]


def test_failed_answer_insert_emits_only_a_traceable_problem(
    web: http.Client, stack: tuple[str, str, DockerContainer]
) -> None:
    _, owner, _ = stack
    cid = create(web)
    with psycopg.connect(owner, autocommit=True) as db:
        db.execute(
            "ALTER TABLE app.messages ADD CONSTRAINT test_write_failure CHECK (role='user') NOT VALID"
        )
        try:
            sent = ask(web, cid, "Xin chào")
            run = sent.json()["run_id"]
            result = events(web, run)
            assert all(e["event"] not in ("answer.delta", "run.completed") for e in result)
            error = result[-1]
            assert error["event"] == "error" and error["status"] >= 500
            assert error["type"] and error["title"] and error["detail"]
            assert error["request_id"] == sent.headers["x-request-id"]
            assert web.get(f"runs/{run}").json()["execution"] == "failed"
            history = web.get(f"conversations/{cid}/messages").json()
            assert len(history) == 1 and history[0]["execution"] == "failed"
        finally:
            db.execute("ALTER TABLE app.messages DROP CONSTRAINT test_write_failure")


def test_ownership_and_consent_also_guard_posts_run_and_stream(
    web: http.Client, stack: tuple[str, str, DockerContainer]
) -> None:
    url, owner, _ = stack
    cid = create(web)
    run = ask(web, cid, "Xin chào").json()["run_id"]
    with browser(url) as peer:
        for status in (401, 403, 404):
            if status == 403:
                sign_in(peer, owner, "ADMIN")
            if status == 404:
                assert peer.post("me/terms", json={"accepted": True}).is_success
            assert ask(peer, cid, "Xin chào").status_code == status
            for path in (f"runs/{run}", f"runs/{run}/events", f"conversations/{cid}/messages"):
                assert peer.get(path).status_code == status
        assert ask(peer, create(peer), "Xin chào").json()["run_id"] != run


def test_trace_includes_commit_latency_and_no_message_text(
    web: http.Client, stack: tuple[str, str, DockerContainer]
) -> None:
    _, owner, api = stack
    cid = create(web)
    question = "Hỏi về mã riêng " + token_urlsafe(16)
    with psycopg.connect(owner, autocommit=True) as db:
        # A deferred trigger isolates time between INSERT and the real commit.
        db.execute("""CREATE FUNCTION test_delay() RETURNS trigger LANGUAGE plpgsql AS $$
                      BEGIN PERFORM pg_sleep(0.2); RETURN NEW; END $$""")
        db.execute("""CREATE CONSTRAINT TRIGGER test_delay AFTER INSERT ON app.messages
                      DEFERRABLE INITIALLY DEFERRED FOR EACH ROW WHEN (NEW.role='assistant')
                      EXECUTE FUNCTION test_delay()""")
        try:
            sent = ask(web, cid, question)
            run = sent.json()["run_id"]
            events(web, run)
            history = web.get(f"conversations/{cid}/messages").json()
            assert history[0]["text"] == question and history[1]["text"]
            rows = db.execute("SELECT content FROM app.messages WHERE run_id=%s", (run,)).fetchall()
            trace = db.execute(
                "SELECT row_to_json(r) FROM app.runs r WHERE run_id=%s", (run,)
            ).fetchone()
            assert len(rows) == 2 and trace
            logs = b"".join(api.get_logs())
            assert sent.headers["x-request-id"].encode() in logs
            for text in (question, history[1]["text"]):
                assert all(text.encode() not in row[0] for row in rows)
                assert text not in str(trace) and text.encode() not in logs
            assert trace[0]["first_content_ms"] - trace[0]["first_progress_ms"] >= 190
            assert trace[0]["duration_ms"] >= trace[0]["first_content_ms"]
        finally:
            db.execute("DROP FUNCTION test_delay() CASCADE")


def test_missing_final_measurements_cannot_be_reported_as_success(
    web: http.Client, stack: tuple[str, str, DockerContainer]
) -> None:
    _, owner, _ = stack
    cid = create(web)
    with psycopg.connect(owner, autocommit=True) as db:
        db.execute(
            "ALTER TABLE app.runs ADD CONSTRAINT test_trace_failure CHECK (first_content_ms IS NULL) NOT VALID"
        )
        try:
            run = ask(web, cid, "Xin chào").json()["run_id"]
            stream = events(web, run)
            assert stream[-1]["event"] == "error"
            assert all(item["event"] not in ("answer.delta", "run.completed") for item in stream)
            assert web.get(f"runs/{run}").json()["execution"] == "failed"
            assert len(web.get(f"conversations/{cid}/messages").json()) == 1
            orphan = db.execute(
                "SELECT count(*) FROM app.messages WHERE run_id=%s AND role='assistant'",
                (run,),
            ).fetchone()
            assert orphan == (0,)
        finally:
            db.execute("ALTER TABLE app.runs DROP CONSTRAINT test_trace_failure")


def test_reload_shows_the_latest_turns_of_a_long_conversation(web: http.Client) -> None:
    cid = create(web)
    turns = [f"Câu hỏi số {n}" for n in range(1, 101)] + ["Hôm nay thời tiết thế nào?"]
    runs = []
    # For a chronological history, submit each question after the preceding answer.
    for n, question in enumerate(turns):
        run = ask(web, cid, question, f"turn-{n}").json()["run_id"]
        runs.append(run)
        completed = events(web, run)[-1]
        assert completed["event"] == "run.completed"
    assert completed["status"] == "ABSTAINED"
    history = web.get(f"conversations/{cid}/messages").json()
    assert len(history) == 200
    expected = [(run, role) for run in runs[1:] for role in ("user", "assistant")]
    assert [(m["run_id"], m["role"]) for m in history] == expected
    assert [m["text"] for m in history if m["role"] == "user"] == turns[1:]
    latest = history[-1]
    assert latest["execution"] == "completed" and latest["status"] == "ABSTAINED"
    assert latest["abstain_reason"] == "out_of_scope"
    assert all(m["execution"] == "completed" for m in history)
    assert [m["created_at"] for m in history] == sorted(m["created_at"] for m in history)


@pytest.mark.parametrize("first_read", ["missing", "cancel", "export"])
def test_failed_run_is_reconciled_even_if_the_next_read_is_not_found(
    first_read: str, web: http.Client, stack: tuple[str, str, DockerContainer]
) -> None:
    _, owner, _ = stack
    cid = create(web)
    with psycopg.connect(owner, autocommit=True) as db:
        # Both the answer and the failure mark are rejected, as during a database outage.
        db.execute(
            "ALTER TABLE app.messages ADD CONSTRAINT test_answer_down CHECK (role='user') NOT VALID"
        )
        db.execute(
            """ALTER TABLE app.runs ADD CONSTRAINT test_mark_down
               CHECK (execution <> 'failed') NOT VALID"""
        )
        try:
            run = ask(web, cid, "Chào bạn").json()["run_id"]
            assert events(web, run)[-1]["event"] == "error"
        finally:
            db.execute("ALTER TABLE app.runs DROP CONSTRAINT test_mark_down")
            db.execute("ALTER TABLE app.messages DROP CONSTRAINT test_answer_down")
    if first_read == "export":
        exported = web.get("me/conversations/export", params={"conversation_id": cid}).json()
        assert [m["execution"] for m in exported[0]["messages"]] == ["failed"]
    if first_read == "cancel":
        assert web.post(f"runs/{run}/cancel").json()["execution"] == "failed"
    # The database is back. The owner's next read targets something that does not exist.
    assert web.get(f"conversations/{uuid4()}/messages").status_code == 404
    assert web.get(f"runs/{run}").json()["execution"] == "failed"
    history = web.get(f"conversations/{cid}/messages").json()
    assert [m["execution"] for m in history] == ["failed"]


def test_unusable_last_event_id_replays_the_whole_run(web: http.Client) -> None:
    cid = create(web)
    run = ask(web, cid, "Xin chào").json()["run_id"]
    for value in (b"\xb2", b"0000000002", b"1000000000", b"9" * 5000):
        response = web.get(f"runs/{run}/events", headers={b"Last-Event-ID": value})
        assert response.status_code == 200
        assert response.text.count("event: run.started") == 1
        assert response.text.count("event: run.completed") == 1


def test_short_lived_stream_keeps_the_saved_result(web: http.Client) -> None:
    cid = create(web)
    run = ask(web, cid, "Xin chào").json()["run_id"]
    assert events(web, run)[-1]["status"] == "ANSWERED"
    before = web.get(f"conversations/{cid}/messages").json()
    sleep(2.2)
    closed = web.get(f"runs/{run}/events")
    assert closed.status_code == 410 and closed.json()["request_id"]
    assert web.get(f"conversations/{cid}/messages").json() == before


def test_runtime_preserves_cancelled_error() -> None:
    started = asyncio.Event()

    class HangingModel:
        profile = "hang-v1"

        async def generate(self, question: str, *, max_tokens: int) -> str:
            started.set()
            await asyncio.sleep(60)
            return INTRO

        async def structured(
            self, task: str, messages: object, schema: dict[str, object], *, max_tokens: int
        ) -> object:
            raise NotImplementedError(task)

    async def exercise() -> None:
        runtime = Runtime(HangingModel())
        run = public.Run(
            str(uuid4()), uuid4(), uuid4(), public.UserContext(uuid4()), "Xin chào", date.today()
        )

        async def consume() -> None:
            async for _ in runtime.start_run(run):
                pass

        task = asyncio.create_task(consume())
        await started.wait()
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task

    asyncio.run(exercise())


def test_mark_failed_crash_and_cancel_do_not_leak_timers_or_break_taskgroup() -> None:
    # Create an isolated fresh Postgres container for fast in-process Runs lifecycle tests.
    with PostgresContainer("postgres:17.11-bookworm", dbname="ctu", driver=None) as pg:
        admin_dsn = pg.get_connection_url()
        api_pw = token_urlsafe(24)
        install(admin_dsn, api_pw, "admin@example.org", PASSWORD)
        api_dsn = make_conninfo(admin_dsn, user="ctu_api", password=api_pw)
        with psycopg.connect(admin_dsn) as db:
            u1 = db.execute("SELECT id FROM app.users WHERE email='admin@example.org'").fetchone()
            assert u1
            user1: UUID = u1[0]
            u2 = db.execute(
                """INSERT INTO app.users (email, password_hash, role, terms_accepted_at)
                   SELECT 'u2@example.org', password_hash, 'USER', now()
                   FROM app.users WHERE id=%s RETURNING id""",
                (user1,),
            ).fetchone()
            assert u2
            user2: UUID = u2[0]
            c1 = db.execute(
                "INSERT INTO app.conversations (user_id) VALUES (%s) RETURNING conversation_id",
                (user1,),
            ).fetchone()
            c2 = db.execute(
                "INSERT INTO app.conversations (user_id) VALUES (%s) RETURNING conversation_id",
                (user2,),
            ).fetchone()
            assert c1 and c2
            cid1, cid2 = c1[0], c2[0]
            sessions = issue_sessions(db)

        async def exercise() -> None:
            cipher = AESGCM(token_bytes(32))
            with ConnectionPool[identity.DB](
                api_dsn, min_size=1, max_size=4, kwargs={"row_factory": dict_row}
            ) as pool:
                gate = asyncio.Event()

                class SlowModel:
                    profile = "slow-v1"

                    async def generate(self, question: str, *, max_tokens: int) -> str:
                        if question == "Xin chào":
                            await gate.wait()
                        return INTRO

                    async def structured(
                        self,
                        task: str,
                        messages: object,
                        schema: dict[str, object],
                        *,
                        max_tokens: int,
                    ) -> object:
                        raise NotImplementedError(task)

                async with asyncio.TaskGroup() as tasks:
                    runs = conversations.Runs(pool, cipher, Runtime(SlowModel()), tasks, 30)
                    original_save = runs.save
                    original_mark = runs.mark_failed
                    broken_run = uuid4()

                    def flaky_save(
                        run: public.Run, answer: public.Answer, progress: float | None, start: float
                    ) -> None:
                        if run.run_id == broken_run:
                            raise RuntimeError("DB_POOL_CLOSED")
                        original_save(run, answer, progress, start)

                    def flaky_mark(run: public.Run, start: float, progress: float | None) -> None:
                        if run.run_id == broken_run:
                            raise RuntimeError("DB_POOL_CLOSED")
                        original_mark(run, start, progress)

                    runs.save = flaky_save  # type: ignore[method-assign]
                    runs.mark_failed = flaky_mark  # type: ignore[method-assign]

                    r1 = public.Run(
                        str(uuid4()),
                        broken_run,
                        cid1,
                        public.UserContext(user1),
                        "Bạn làm được gì?",
                        date.today(),
                    )
                    r2 = public.Run(
                        str(uuid4()),
                        uuid4(),
                        cid2,
                        public.UserContext(user2),
                        "Xin chào",
                        date.today(),
                    )
                    await runs.submit(r1, identity.digest("k1"), sessions[user1])
                    await runs.submit(r2, identity.digest("k2"), sessions[user2])

                    # R1 fails in both save() and mark_failed(), must still emit error and NOT crash R2!
                    r1_events = []
                    async for ev in runs.streams[r1.run_id].subscribe():
                        r1_events.append(ev)
                    assert r1_events[-1].event == "error"

                    # R2 must still finish cleanly inside the same TaskGroup.
                    gate.set()
                    r2_events = []
                    async for ev in runs.streams[r2.run_id].subscribe():
                        r2_events.append(ev)
                    assert r2_events[-1].event == "run.completed"

                    # Restore DB write path and verify R1 recovers from 'running' -> 'failed'.
                    runs.mark_failed = original_mark  # type: ignore[method-assign]
                    runs.reconcile_failed(user1)
                    with pool.connection() as db:
                        row = db.execute(
                            "SELECT execution FROM app.runs WHERE run_id=%s", (r1.run_id,)
                        ).fetchone()
                        assert row and row["execution"] == "failed"

                    # Verify Stream close wakes waiting subscribers cleanly with no leaked timer.
                    stream = Stream()
                    stream.emit(Started(run_id=uuid4()))
                    sub_task = asyncio.create_task(anext(stream.subscribe(), None))
                    await asyncio.sleep(0)
                    stream.close()
                    assert stream.closed
                    assert await asyncio.wait_for(sub_task, timeout=1) is not None
                    assert (
                        await asyncio.wait_for(anext(stream.subscribe(1), None), timeout=1) is None
                    )

                    # Verify CancelledError on produce() preserves cancellation and records pending failure.
                    cancel_run = public.Run(
                        str(uuid4()),
                        uuid4(),
                        cid1,
                        public.UserContext(user1),
                        "Xin chào",
                        date.today(),
                    )
                    gate.clear()
                    await runs.submit(cancel_run, identity.digest("k-cancel"), sessions[user1])
                    cancel_stream = runs.streams[cancel_run.run_id]
                    # Cancel the producer directly via a standalone produce call on a fresh stream.
                    direct_run = public.Run(
                        str(uuid4()),
                        uuid4(),
                        cid1,
                        public.UserContext(user1),
                        "Xin chào",
                        date.today(),
                    )
                    conversations.record_question(
                        pool, cipher, direct_run, identity.digest("k-direct"), sessions[user1]
                    )
                    direct_stream = Stream()
                    direct_stream.emit(Started(run_id=direct_run.run_id))
                    gate.set()
                    # Wait for cancel_run first so lock is free, then test direct produce cancellation.
                    async for _ in cancel_stream.subscribe():
                        pass
                    gate.clear()
                    prod_task = asyncio.create_task(runs.produce(direct_run, direct_stream, 0.0))
                    await asyncio.sleep(0.05)
                    prod_task.cancel()
                    with pytest.raises(asyncio.CancelledError):
                        await prod_task
                    assert direct_stream.closed
                    runs.reconcile_failed(user1)
                    with pool.connection() as db:
                        row = db.execute(
                            "SELECT execution FROM app.runs WHERE run_id=%s", (direct_run.run_id,)
                        ).fetchone()
                        assert row and row["execution"] == "failed"

        asyncio.run(exercise())


def test_two_users_submit_concurrently_without_global_lock(monkeypatch: pytest.MonkeyPatch) -> None:
    with PostgresContainer("postgres:17.11-bookworm", dbname="ctu", driver=None) as pg:
        admin_dsn = pg.get_connection_url()
        api_pw = token_urlsafe(24)
        install(admin_dsn, api_pw, "admin@example.org", PASSWORD)
        api_dsn = make_conninfo(admin_dsn, user="ctu_api", password=api_pw)
        with psycopg.connect(admin_dsn) as db:
            u1 = db.execute("SELECT id FROM app.users WHERE email='admin@example.org'").fetchone()
            assert u1
            user1: UUID = u1[0]
            u2 = db.execute(
                """INSERT INTO app.users (email, password_hash, role, terms_accepted_at)
                   SELECT 'peer@example.org', password_hash, 'USER', now()
                   FROM app.users WHERE id=%s RETURNING id""",
                (user1,),
            ).fetchone()
            assert u2
            user2: UUID = u2[0]
            c1 = db.execute(
                "INSERT INTO app.conversations (user_id) VALUES (%s) RETURNING conversation_id",
                (user1,),
            ).fetchone()
            c2 = db.execute(
                "INSERT INTO app.conversations (user_id) VALUES (%s) RETURNING conversation_id",
                (user2,),
            ).fetchone()
            assert c1 and c2
            cid1, cid2 = c1[0], c2[0]
            sessions = issue_sessions(db)

        entered = ThreadEvent()
        release = ThreadEvent()
        real_record = conversations.record_question

        def blocking_record(
            pool: identity.Pool, cipher: AESGCM, run: public.Run, key: bytes, login_session_id: UUID
        ) -> public.Run:
            result = real_record(pool, cipher, run, key, login_session_id)
            if run.conversation_id == cid1:
                entered.set()
                assert release.wait(timeout=5)
            return result

        monkeypatch.setattr(conversations, "record_question", blocking_record)

        async def exercise() -> None:
            cipher = AESGCM(token_bytes(32))
            with ConnectionPool[identity.DB](
                api_dsn, min_size=2, max_size=4, kwargs={"row_factory": dict_row}
            ) as pool:
                async with asyncio.TaskGroup() as tasks:
                    runs = conversations.Runs(pool, cipher, Runtime(None), tasks, 30)
                    r1 = public.Run(
                        str(uuid4()),
                        uuid4(),
                        cid1,
                        public.UserContext(user1),
                        "Xin chào",
                        date.today(),
                    )
                    r2 = public.Run(
                        str(uuid4()),
                        uuid4(),
                        cid2,
                        public.UserContext(user2),
                        "Xin chào",
                        date.today(),
                    )
                    first = asyncio.create_task(
                        runs.submit(r1, identity.digest("u1"), sessions[user1])
                    )
                    await asyncio.to_thread(entered.wait, 5)
                    # User 2 must not be blocked while User 1 is paused inside DB admission.
                    second_id = await asyncio.wait_for(
                        runs.submit(r2, identity.digest("u2"), sessions[user2]), timeout=2
                    )
                    assert second_id == r2.run_id
                    # Reconcile can see the commit before the submitting thread returns.
                    app = FastAPI()
                    app.state.pool = pool
                    app.state.runs = runs
                    owner = identity.UserProfile(
                        id=user1,
                        email="admin@example.org",
                        role="ADMIN",
                        terms_accepted_at=None,
                        login_session_id=sessions[user1],
                        unit=None,
                        position=None,
                        form_of_address="Anh/Chị",
                        version=1,
                    )
                    request = Request({"type": "http", "app": app})
                    try:
                        receipt = conversations.reconcile(
                            request, owner, "u1", "send_message", cid1
                        )
                        assert isinstance(receipt, conversations.Recorded)
                        assert receipt.run_id == r1.run_id
                        result = await conversations.cancel(request, owner, r1.run_id)
                        assert result.execution == "cancelled"
                        stream = runs.streams[r1.run_id]
                        assert [item.event async for item in stream.subscribe()] == [
                            "run.started",
                            "run.cancelled",
                        ]
                    finally:
                        release.set()
                    assert await first == r1.run_id
                    # Cancel after create_task but before the first dispatch tick with a full slot.
                    runs.active[uuid4()] = uuid4()
                    pending = public.Run(
                        str(uuid4()), uuid4(), cid1, public.UserContext(user1), "Hi", date.today()
                    )
                    await runs.submit(pending, identity.digest("pending"), sessions[user1])
                    runs.cancel(pending.run_id)
                    await asyncio.sleep(0)
                    assert pending.run_id not in runs.waiting

        asyncio.run(exercise())


def test_upgrade_002_preserves_existing_conversations_and_run() -> None:
    with PostgresContainer("postgres:17.11-bookworm", dbname="ctu", driver=None) as pg:
        dsn = pg.get_connection_url()
        user, cid, run = uuid4(), uuid4(), uuid4()
        key, content = token_bytes(32), token_bytes(64)
        with psycopg.connect(dsn) as db:
            db.execute("CREATE ROLE ctu_api")
            for migration in ("001_identity", "002_conversations"):
                db.execute(Path(f"migrations/{migration}.sql").read_text(encoding="utf-8"))
            db.execute(
                """INSERT INTO app.users (id, email, password_hash, role)
                   VALUES (%s, 'old@example.org', 'fixture', 'USER')""",
                (user,),
            )
            db.execute(
                "INSERT INTO app.conversations (conversation_id,user_id) VALUES (%s,%s),(%s,%s)",
                (cid, user, uuid4(), user),
            )
            db.execute(
                """INSERT INTO app.runs (run_id,conversation_id,request_id,key_hash,as_of,
                                         execution,status)
                   VALUES (%s,%s,%s,%s,current_date,'completed','ANSWERED')""",
                (run, cid, uuid4(), key),
            )
            db.execute(
                "INSERT INTO app.messages (run_id,role,content) VALUES (%s,'user',%s)",
                (run, content),
            )
        for _ in range(2):
            install(dsn, PASSWORD, "admin@example.org", PASSWORD)
        with psycopg.connect(dsn) as db:
            assert db.execute(
                "SELECT creation_hash, created_at FROM app.conversations WHERE user_id=%s", (user,)
            ).fetchall() == [(None, None), (None, None)]
            assert db.execute(
                """SELECT conversation_id, execution, status, key_hash, content
                   FROM app.runs JOIN app.messages USING (run_id) WHERE run_id=%s""",
                (run,),
            ).fetchone() == (cid, "completed", "ANSWERED", key, content)


def test_concurrent_creation_returns_original_receipt(
    web: http.Client, stack: tuple[str, str, DockerContainer]
) -> None:
    url, _, _ = stack
    headers = {"Idempotency-Key": token_urlsafe()}
    with browser(url) as peer, ThreadPoolExecutor(max_workers=2) as workers:
        peer.headers["Authorization"] = web.headers["Authorization"]
        requests = [
            workers.submit(client.post, "conversations", headers=headers, json={})
            for client in (web, peer)
        ]
        first, second = [r.result() for r in requests]
    assert first.status_code == second.status_code == 201
    assert first.json() == second.json()
    assert web.get("conversations").json() == [first.json()]
    assert web.post("conversations", json={}).status_code == 422
    cid = first.json()["conversation_id"]
    assert ask(web, cid, "Xin chào", headers["Idempotency-Key"]).status_code == 409
    events(web, ask(web, cid, "Xin chào").json()["run_id"])
    assert web.post("conversations", headers=headers, json={}).json() == first.json()


def test_reconcile_records_only_committed_owned_transactions(
    web: http.Client, stack: tuple[str, str, DockerContainer]
) -> None:
    url, owner, api = stack
    path = "requests/reconcile"
    create_headers = {"Idempotency-Key": token_urlsafe(), "X-Operation": "create_conversation"}
    unknown = {"status": "unknown"}
    assert web.get(path, headers=create_headers).json() == unknown
    assert web.get("conversations").json() == []
    cid = web.post("conversations", json={}, headers=create_headers).json()["conversation_id"]
    recorded = {"status": "recorded", "conversation_id": cid}
    assert web.get(path, headers=create_headers).json() == recorded
    headers = {"Idempotency-Key": token_urlsafe(), "X-Operation": "send_message"}
    assert web.get(path, headers=headers).status_code == 422
    headers["X-Conversation-ID"] = cid
    assert web.get(path, headers=headers).json() == unknown
    assert web.get(f"conversations/{cid}/messages").json() == []
    run = ask(web, cid, "Xin chào", headers["Idempotency-Key"]).json()["run_id"]
    assert web.get(path, headers=headers).json() == {**recorded, "run_id": run}
    assert web.get(path, headers={**headers, "X-Conversation-ID": create(web)}).json() == unknown
    with browser(url) as peer:
        assert peer.get(path, headers=headers).status_code == 401
        sign_in(peer, owner, "ADMIN")
        assert peer.get(path, headers=headers).status_code == 403
        assert peer.post("me/terms", json={"accepted": True}).is_success
        for lookup in (headers, create_headers):
            assert peer.get(path, headers=lookup).json() == unknown
            assert lookup["Idempotency-Key"].encode() not in b"".join(api.get_logs())
        other = peer.post("conversations", headers=create_headers, json={}).json()[
            "conversation_id"
        ]
        assert other != cid
        assert ask(peer, other, "Xin chào", headers["Idempotency-Key"]).json()["run_id"] != run


def model_count(api: DockerContainer, event: str = "call") -> int:
    return b"".join(api.get_logs()).count(f"test-model:{event}".encode())


def wait_count(api: DockerContainer, count: int, event: str = "call") -> None:
    for _ in range(100):
        if model_count(api, event) >= count:
            break
        sleep(0.05)
    assert model_count(api, event) == count


def test_two_sends_one_model_cancel_and_ignore_late_answer(
    web: http.Client, stack: tuple[str, str, DockerContainer]
) -> None:
    url, owner, api = stack
    cid, key = create(web), token_urlsafe()
    before = model_count(api)
    cancelled, late = model_count(api, "cancel"), model_count(api, "late")
    with browser(url) as peer, ThreadPoolExecutor(max_workers=2) as workers:
        peer.headers["Authorization"] = web.headers["Authorization"]
        sends = [workers.submit(ask, client, cid, "Chào trợ lý", key) for client in (web, peer)]
        first, second = [s.result() for s in sends]
        assert first.status_code == second.status_code == 202
        assert first.json() == second.json()
        run = first.json()["run_id"]
        wait_count(api, before + 1)
        assert ask(web, cid, "Xin chào", key).status_code == 409
        peer.headers.pop("Authorization")
        sign_in(peer, owner, "ADMIN")
        assert peer.post("me/terms", json={"accepted": True}).is_success
        assert peer.post(f"runs/{run}/cancel").status_code == 404
        assert peer.get(f"runs/{run}/events").status_code == 404
        for _ in range(2):
            result = web.post(f"runs/{run}/cancel")
            assert result.status_code == 200
            assert result.json()["execution"] == "cancelled"
            assert result.json()["status"] is None
        wait_count(api, cancelled + 1, "cancel")
        wait_count(api, late + 1, "late")
        stream = events(web, run)
        assert stream[-1]["event"] == "run.cancelled"
        assert all(e["event"] not in ("answer.delta", "run.completed") for e in stream)
        rows = web.get(f"conversations/{cid}/messages").json()
        assert [(m["run_id"], m["execution"]) for m in rows] == [(run, "cancelled")]
        assert ask(web, cid, "Chào trợ lý", key).json() == first.json()
        assert model_count(api) == before + 1
        with psycopg.connect(owner) as db:
            assert db.execute(
                "SELECT count(*) FROM app.runs WHERE conversation_id=%s", (cid,)
            ).fetchone() == (1,)
        done = ask(web, cid, "Xin chào").json()["run_id"]
        assert events(web, done)[-1]["status"] == "ANSWERED"
        assert web.post(f"runs/{done}/cancel").json()["execution"] == "completed"


def test_queue_cancellation_full_timeout_and_release(
    web: http.Client, stack: tuple[str, str, DockerContainer]
) -> None:
    _, _, api = stack
    before = model_count(api)
    cid = create(web)
    running = ask(web, cid, "Chào trợ lý").json()["run_id"]
    wait_count(api, before + 1)
    try:
        waiting = [ask(web, cid, "Xin chào", str(n)).json()["run_id"] for n in range(4)]
        assert web.get(f"runs/{waiting[0]}").json()["queued"] is True
        other = create(web)
        full = ask(web, other, "Xin chào")
        assert full.status_code == 202
        rejected = full.json()["run_id"]
        assert events(web, rejected)[-1]["status"] == "UNAVAILABLE"
        assert "đang bận" in web.get(f"conversations/{other}/messages").json()[1]["text"]
        assert ask(web, other, "Xin chào").json() == full.json()
        for run in waiting:
            assert web.post(f"runs/{run}/cancel").json()["execution"] == "cancelled"
        expired = ask(web, other, "Xin chào", "next").json()["run_id"]
        result = events(web, expired)
        assert result[1]["stage"] == "queued"
        assert result[-1]["status"] == "UNAVAILABLE"
        assert result[-1]["abstain_reason"] == "queue_timeout"
        timed = web.get(f"runs/{expired}").json()
        assert timed["first_progress_ms"] < timed["duration_ms"] - 5000
        for earlier in waiting:
            assert web.get(f"runs/{earlier}").json()["first_progress_ms"] is not None
        assert web.get(f"runs/{rejected}").json()["first_progress_ms"] is None
        assert model_count(api) == before + 1
    finally:
        web.post(f"runs/{running}/cancel")
    last = ask(web, cid, "Xin chào", "last").json()["run_id"]
    assert events(web, last)[-1]["status"] == "ANSWERED"
    assert model_count(api) == before + 2


def test_restart_interrupts_only_orphans_keeps_history(
    web: http.Client, stack: tuple[str, str, DockerContainer]
) -> None:
    _, _, api = stack
    cid = create(web)
    done = ask(web, cid, "Xin chào").json()["run_id"]
    assert events(web, done)[-1]["status"] == "ANSWERED"
    saved = web.get(f"conversations/{cid}/messages").json()
    before = model_count(api)
    live = ask(web, cid, "Chào trợ lý", "live").json()["run_id"]
    wait_count(api, before + 1)
    queued = ask(web, cid, "Xin chào", "queue").json()["run_id"]
    container = api.get_wrapped_container()
    container.kill()
    container.start()
    for _ in range(100):
        if web.get(f"runs/{live}").status_code == 200:
            break
        sleep(0.1)
    for run in (live, queued):
        info = web.get(f"runs/{run}").json()
        assert info["execution"] == "interrupted" and info["status"] is None
        assert web.get(f"runs/{run}/events").status_code == 410
    result = web.get(f"conversations/{cid}/messages").json()
    assert result[:2] == saved
    assert [row["execution"] for row in result[2:]] == ["interrupted", "interrupted"]
    assert ask(web, cid, "Chào trợ lý", "live").json()["run_id"] == live
    assert model_count(api) == before + 1


def test_live_replay_across_tabs_no_gap_no_duplicate(
    web: http.Client, stack: tuple[str, str, DockerContainer]
) -> None:
    url, _, api = stack
    cid = create(web)
    before = model_count(api)
    run = ask(web, cid, "Chào bạn").json()["run_id"]
    with web.stream("GET", f"runs/{run}/events") as response:
        ids = []
        for line in response.iter_lines():
            if line.startswith("id: "):
                ids.append(int(line[4:]))
            if len(ids) == 2 and line.startswith("data: "):
                break
    assert ids == [1, 2]
    with browser(url) as peer, ThreadPoolExecutor(max_workers=1) as pool:
        peer.headers["Authorization"] = web.headers["Authorization"]
        live = pool.submit(events, peer, run)
        resumed = events(web, run, last_event_id="2")
        whole = [e for e in live.result() if "id" in e]
    assert [e for e in resumed if "id" in e] == whole[2:]
    assert whole[-1]["event"] == "run.completed"
    assert model_count(api) == before + 1
    assert web.get(f"runs/{run}/events", headers={"Last-Event-ID": "999"}).status_code == 410
    assert events(web, run, last_event_id="000000002") == whole[2:]
    oversized = web.get(f"runs/{run}/events", headers={"Last-Event-ID": "999999999"})
    assert oversized.status_code == 410


def test_rollback_does_not_create_receipt(
    web: http.Client, stack: tuple[str, str, DockerContainer]
) -> None:
    _, owner, api = stack
    before = model_count(api)
    for table, operation in (
        ("conversations", "create_conversation"),
        ("messages", "send_message"),
    ):
        headers = {"Idempotency-Key": token_urlsafe(), "X-Operation": operation}
        path = "conversations"
        body: dict[str, str] = {}
        if table == "messages":
            cid = create(web)
            headers["X-Conversation-ID"] = cid
            path, body = f"conversations/{cid}/messages", {"question": "Xin chào"}
        with psycopg.connect(owner, autocommit=True) as db:
            db.execute(
                f"ALTER TABLE app.{table} ADD CONSTRAINT test_reject CHECK (false) NOT VALID"
            )
            try:
                assert web.post(path, json=body, headers=headers).status_code == 500
            finally:
                db.execute(f"ALTER TABLE app.{table} DROP CONSTRAINT test_reject")
        assert web.get("requests/reconcile", headers=headers).json() == {"status": "unknown"}
        assert web.get(path).json() == []
        assert model_count(api) == before


def test_cancel_vs_commit_only_one_result(
    web: http.Client, stack: tuple[str, str, DockerContainer]
) -> None:
    url, owner, _ = stack
    cid = create(web)
    with psycopg.connect(owner, autocommit=True) as db, browser(url) as peer:
        peer.headers["Authorization"] = web.headers["Authorization"]
        db.execute("""CREATE FUNCTION test_pause_save() RETURNS trigger LANGUAGE plpgsql AS $$
                   BEGIN PERFORM pg_advisory_xact_lock(40404); RETURN NEW; END $$""")
        db.execute("""CREATE TRIGGER test_pause_save BEFORE INSERT ON app.messages
                   FOR EACH ROW WHEN (NEW.role='assistant') EXECUTE FUNCTION test_pause_save()""")
        try:
            db.execute("SELECT pg_advisory_lock(40404)")
            run = ask(web, cid, "Xin chào").json()["run_id"]
            with ThreadPoolExecutor(max_workers=1) as pool:
                try:
                    for _ in range(100):
                        if db.execute(
                            "SELECT 1 FROM pg_locks WHERE objid=40404 AND NOT granted"
                        ).fetchone():
                            break
                        sleep(0.02)
                    else:
                        pytest.fail("Save did not reach the transaction barrier")
                    stop = pool.submit(peer.post, f"runs/{run}/cancel")
                    sleep(0.1)
                finally:
                    db.execute("SELECT pg_advisory_unlock(40404)")
                state = stop.result().json()["execution"]
            assert state in ("completed", "cancelled")
            stream = events(web, run)
            terminal = [
                i["event"]
                for i in stream
                if i["event"] in ("run.completed", "run.cancelled", "error")
            ]
            assert terminal == ["run." + state]
            rows = web.get(f"conversations/{cid}/messages").json()
            assert len(rows) == (2 if state == "completed" else 1)
            assert all(r["execution"] == state for r in rows)
        finally:
            db.execute("DROP FUNCTION test_pause_save() CASCADE")


def test_lookup_outside_recent_page_without_reposting(
    web: http.Client, stack: tuple[str, str, DockerContainer]
) -> None:
    _, owner, api = stack
    key = token_urlsafe()
    headers = {"Idempotency-Key": key, "X-Operation": "create_conversation"}
    before = model_count(api)
    cid = web.post("conversations", headers=headers, json={}).json()["conversation_id"]
    with psycopg.connect(owner) as db:
        db.execute(
            """INSERT INTO app.conversations (user_id)
                      SELECT user_id FROM app.conversations CROSS JOIN generate_series(1,101)
                      WHERE conversation_id=%s""",
            (cid,),
        )
    recent = web.get("conversations").json()
    assert len(recent) == 100 and all(c["conversation_id"] != cid for c in recent)
    assert web.get("requests/reconcile", headers=headers).json() == {
        "status": "recorded",
        "conversation_id": cid,
    }
    assert web.get(f"conversations/{cid}/messages").json() == []
    assert model_count(api) == before


def test_queued_cancel_committing_during_slot_release(
    web: http.Client, stack: tuple[str, str, DockerContainer]
) -> None:
    url, owner, api = stack
    cid = create(web)
    before = model_count(api)
    first = ask(web, cid, "Chào trợ lý").json()["run_id"]
    wait_count(api, before + 1)
    queued = ask(web, cid, "Xin chào", "waiting").json()["run_id"]
    assert web.get(f"runs/{queued}").json()["queued"]
    with browser(url) as peer, psycopg.connect(owner) as db, ThreadPoolExecutor(1) as pool:
        peer.headers["Authorization"] = web.headers["Authorization"]
        # Hold the queued row until the first task releases its slot.
        db.execute("SELECT 1 FROM app.runs WHERE run_id=%s FOR UPDATE", (queued,))
        cancel = pool.submit(peer.post, f"runs/{queued}/cancel")
        try:
            for _ in range(100):
                if db.execute(
                    "SELECT 1 FROM pg_locks WHERE locktype='transactionid' AND NOT granted"
                ).fetchone():
                    break
                sleep(0.02)
            else:
                pytest.fail("Cancellation did not reach the row lock")
            assert web.post(f"runs/{first}/cancel").json()["execution"] == "cancelled"
            for _ in range(100):
                if not web.get(f"runs/{queued}").json()["queued"]:
                    break
                sleep(0.02)
            else:
                pytest.fail("The first run did not release its slot")
        finally:
            db.rollback()
        assert cancel.result().json()["execution"] == "cancelled"
        assert events(web, queued)[-1]["event"] == "run.cancelled"
        assert model_count(api) == before + 1


def test_same_key_racing_between_creation_and_send(
    web: http.Client, stack: tuple[str, str, DockerContainer]
) -> None:
    url, _, api = stack
    before = model_count(api)
    cid, key = create(web), token_urlsafe()
    headers = {"Idempotency-Key": key}
    with browser(url) as peer, ThreadPoolExecutor(2) as pool:
        peer.headers["Authorization"] = web.headers["Authorization"]
        creating = pool.submit(peer.post, "conversations", headers=headers, json={})
        sending = pool.submit(ask, web, cid, "Xin chào", key)
        created, sent = creating.result(), sending.result()
    assert (created.status_code, sent.status_code) in {(201, 409), (409, 202)}
    if sent.status_code == 202:
        assert events(web, sent.json()["run_id"])[-1]["status"] == "ANSWERED"
    assert len(web.get("conversations").json()) == (2 if created.is_success else 1)
    assert len(web.get(f"conversations/{cid}/messages").json()) == (2 if sent.is_success else 0)
    assert model_count(api) == before + int(sent.is_success)


def test_read_receipts_during_and_after_commit_without_post_replay(
    web: http.Client, stack: tuple[str, str, DockerContainer]
) -> None:
    url, owner, api = stack
    before = model_count(api)
    create_headers = {"Idempotency-Key": token_urlsafe(), "X-Operation": "create_conversation"}
    lookup = "requests/reconcile"
    # Deliberately discard both POST bodies. Only the owner GET may supply either ID.
    assert web.post("conversations", headers=create_headers, json={}).status_code == 201
    cid = web.get(lookup, headers=create_headers).json()["conversation_id"]
    headers = {
        "Idempotency-Key": token_urlsafe(),
        "X-Operation": "send_message",
        "X-Conversation-ID": cid,
    }
    assert model_count(api) == before
    with browser(url) as peer, psycopg.connect(owner) as db, ThreadPoolExecutor(1) as pool:
        peer.headers["Authorization"] = web.headers["Authorization"]
        # One transaction has written the run but cannot insert its question yet.
        db.execute("LOCK TABLE app.messages IN SHARE MODE")
        send = pool.submit(ask, peer, cid, "Xin chào", headers["Idempotency-Key"])
        try:
            for _ in range(100):
                if db.execute(
                    "SELECT 1 FROM pg_locks WHERE relation='app.messages'::regclass AND NOT granted"
                ).fetchone():
                    break
                sleep(0.02)
            else:
                pytest.fail("Message insert never blocked")
            assert web.get(lookup, headers=headers).json() == {"status": "unknown"}
            assert web.get(f"conversations/{cid}/messages").json() == []
            assert model_count(api) == before
        finally:
            db.rollback()
        assert send.result().status_code == 202
        record = web.get(lookup, headers=headers).json()
        assert record["status"] == "recorded" and record["conversation_id"] == cid
        assert events(web, record["run_id"])[-1]["status"] == "ANSWERED"
        assert web.get(lookup, headers=headers).json() == record
        assert len(web.get("conversations").json()) == 1
        assert db.execute(
            """SELECT count(DISTINCT run_id), count(*) FILTER (WHERE role='user'),
                      count(*) FILTER (WHERE role='assistant')
               FROM app.runs JOIN app.messages USING (run_id) WHERE conversation_id=%s""",
            (cid,),
        ).fetchone() == (1, 1, 1)
        assert model_count(api) == before + 1


def test_sse_ends_on_revocation_without_cancelling_run(
    web: http.Client, stack: tuple[str, str, DockerContainer]
) -> None:
    url, _, _ = stack
    email = web.get("me").json()["email"]
    run = ask(web, create(web), "Chào bạn").json()["run_id"]
    with browser(url) as peer:
        peer.headers["Authorization"] = web.headers["Authorization"]
        with web.stream("GET", f"runs/{run}/events") as response:
            seen = []
            for line in response.iter_lines():
                if not line.startswith("data: "):
                    continue
                item = json.loads(line[6:])
                seen.append(item["event"])
                if item.get("stage") == "generating":
                    assert peer.post("auth/logout").status_code == 204
            assert "progress" in seen
            assert not {"heartbeat", "answer.delta", "run.completed"}.intersection(seen)
    assert web.get(f"runs/{run}/events").status_code == 401
    logged = web.post("auth/login", json={"email": email, "password": PASSWORD})
    web.headers["Authorization"] = "Bearer " + logged.json()["access_token"]
    for _ in range(50):
        result = web.get(f"runs/{run}").json()
        if result["execution"] != "running":
            break
        sleep(0.1)
    assert result["execution"] == "completed"


def test_runtime_receives_distinct_account_only_hints(monkeypatch: pytest.MonkeyPatch) -> None:
    observed: list[public.UserContext] = []
    original = Runtime.start_run

    async def capture(
        self: Runtime, run: public.Run
    ) -> AsyncIterator[public.Stage | public.ClarificationRequest | public.Answer]:
        observed.append(run.user_context)
        async for event in original(self, run):
            yield event

    monkeypatch.setattr(Runtime, "start_run", capture)
    with PostgresContainer("postgres:17.11-bookworm", driver=None) as pg:
        owner = pg.get_connection_url()
        password = token_urlsafe()
        install(owner, password, "admin@example.org", PASSWORD)
        app = create_app(
            make_conninfo(owner, user="ctu_api", password=password),
            message_key=token_bytes(32),
            session_key=token_bytes(32),
        )
        with TestClient(
            app, base_url=ORIGIN + "/api/v1/", headers={"Origin": ORIGIN, "X-CTU-Client": "web"}
        ) as client:
            expected = []
            for i in range(2):
                email = f"person{i}@example.org"
                with psycopg.connect(owner) as db:
                    row = db.execute(
                        """WITH unit AS (
                        INSERT INTO app.account_units(name,normalized_name) VALUES (%s,%s) RETURNING id)
                        INSERT INTO app.users(email,password_hash,role,unit_id,position,
                                              terms_accepted_at,form_of_address)
                        SELECT %s,password_hash,'USER',unit.id,%s,now(),%s FROM app.users CROSS JOIN unit
                        WHERE role='ADMIN' RETURNING id,unit_id""",
                        (
                            f"Unit{i}",
                            f"unit{i}",
                            email,
                            f"Job{i}",
                            "Thầy/Cô" if i else "Trung tính",
                        ),
                    ).fetchone()
                    assert row
                    expected.append((row[0], row[1], f"Job{i}"))
                logged = client.post("auth/login", json={"email": email, "password": PASSWORD})
                client.headers["Authorization"] = "Bearer " + logged.json()["access_token"]
                headers = {"Idempotency-Key": "create"}
                cid = client.post("conversations", headers=headers, json={}).json()[
                    "conversation_id"
                ]
                path = f"conversations/{cid}/messages"
                body = {"question": "Xin chào"}
                headers = {"Idempotency-Key": "ask"}
                forged = client.post(
                    path, headers=headers, json={**body, "user_context": {"position": "Fake"}}
                )
                assert forged.status_code == 422
                run = client.post(path, headers=headers, json=body).json()["run_id"]
                stream = client.get(f"runs/{run}/events")
                assert stream.status_code == 200
                greeting = "Xin chào Thầy/Cô!" if i else "Xin chào!"
                assert greeting in stream.text
                assert greeting in client.get(path).json()[-1]["text"]
            assert [(u.user_id, u.account_unit_id, u.position) for u in observed] == expected
            assert all(u.org_id is None for u in observed)


def test_pending_message_cannot_commit_after_logout(
    web: http.Client, stack: tuple[str, str, DockerContainer]
) -> None:
    url, owner, _ = stack
    cid = create(web)
    with (
        browser(url) as peer,
        ThreadPoolExecutor(max_workers=1) as pool,
        psycopg.connect(owner) as db,
    ):
        peer.headers["Authorization"] = web.headers["Authorization"]
        db.execute("SELECT 1 FROM app.conversations WHERE conversation_id=%s FOR UPDATE", (cid,))
        send = pool.submit(ask, peer, cid, "Xin chào")
        for _ in range(100):
            if db.execute(
                "SELECT 1 FROM pg_stat_activity WHERE pg_backend_pid() = ANY(pg_blocking_pids(pid))"
            ).fetchone():
                break
            db.execute("SELECT pg_stat_clear_snapshot()")
            sleep(0.02)
        else:
            pytest.fail("Message did not reach admission")
        assert web.post("auth/logout").status_code == 204
        db.commit()
        assert send.result().status_code == 401
        assert not db.execute("SELECT 1 FROM app.runs WHERE conversation_id=%s", (cid,)).fetchone()


def test_admin_audit_via_proxy_survives_rollback_without_private_data(
    stack: tuple[str, str, DockerContainer], web: http.Client
) -> None:
    url, owner, api = stack
    with browser(url) as admin, psycopg.connect(owner, autocommit=True) as db:
        sign_in(admin, owner, "ADMIN")
        actor = admin.post("me/terms", json={"accepted": True}).json()["id"]
        target = web.get("me").json()
        path = "admin/users/" + target["id"]
        cid = create(web)
        question = "Câu hỏi riêng " + token_urlsafe()
        events(web, ask(web, cid, question).json()["run_id"])
        answer = web.get(f"conversations/{cid}/messages").json()[1]["text"]
        private = [
            target["email"],
            "0900000038",
            "000038000038",
            "0000380000380000",
            question,
            answer,
            "memory-" + token_urlsafe(),
            "api-key-" + token_urlsafe(),
            PASSWORD,
            web.headers["Authorization"].split()[1],
            web.cookies[identity.COOKIE],
            web.get("me/session-key").json()["key"],
        ]
        # Even a valid bearer accompanying a failed login cannot identify the actor.
        login = admin.post("auth/login", json={"email": target["email"], "password": "wrong"})
        assert login.status_code == 401
        rejected = admin.post("admin/users", json={"extra": private})
        assert rejected.status_code == 422
        # Reject at COMMIT, after both the business update and the success audit INSERT.
        db.execute("""CREATE FUNCTION fail_lock() RETURNS trigger LANGUAGE plpgsql AS $$
                   BEGIN RAISE EXCEPTION 'test rollback'; END $$""")
        try:
            db.execute("""CREATE CONSTRAINT TRIGGER fail_lock AFTER INSERT ON app.audit_log
                       DEFERRABLE INITIALLY DEFERRED FOR EACH ROW
                       WHEN (NEW.action='lock_user' AND NEW.result='success')
                       EXECUTE FUNCTION fail_lock()""")
            lock = admin.patch(path, json={"version": target["version"], "locked": True})
            assert lock.status_code == 500
            assert web.get("me").json() == target
        finally:
            db.execute("DROP FUNCTION fail_lock() CASCADE")
        surfaces = [login.text, rejected.text, lock.text]
        for response, who, action in [(login, "anonymous", "login"), (lock, actor, "lock_user")]:
            key = response.headers["X-Request-ID"]
            detail = admin.get("admin/audit/" + key)
            page = admin.post("admin/audit/search", json={"request_id": key})
            assert detail.status_code == page.status_code == 200
            assert page.json()["items"] == [detail.json()]
            assert detail.json()["actor"] == who and detail.json()["target"] == target["id"]
            assert detail.json()["action"] == action and detail.json()["result"] == "failure"
            surfaces.extend([detail.text, page.text])
        logs = b"".join(api.get_logs()).decode()
        assert lock.headers["X-Request-ID"] in logs
        surfaces.extend([logs, str(db.execute("TABLE app.audit_log").fetchall())])
        if any(marker in surface for marker in private for surface in surfaces):
            pytest.fail("Private data in audit, error response or application log")


@pytest.mark.parametrize("role", ["LEGAL_OFFICER", "ADMIN"])
def test_phone_rejects_privileged_login_through_proxy(
    stack: tuple[str, str, DockerContainer], role: str
) -> None:
    url, owner, _ = stack
    email = create_account(owner, role)
    with browser(url) as phone:
        for channel in ("mobile-web", "android"):
            phone.headers["X-CTU-Client"] = channel
            if channel == "android":
                del phone.headers["Origin"]
            response = phone.post("auth/login", json={"email": email, "password": PASSWORD})
            assert response.status_code == 403 and "access_token" not in response.json()
            assert "set-cookie" not in response.headers and "x-ctu-refresh" not in response.headers


def test_android_personal_routes_through_proxy(
    stack: tuple[str, str, DockerContainer],
) -> None:
    url, owner, _ = stack
    with browser(url) as phone:
        del phone.headers["Origin"]
        phone.headers["X-CTU-Client"] = "android"
        sign_in(phone, owner, "USER")
        phone.headers["Origin"] = "https://ctu.localhost"
        assert phone.post("me/terms", json={"accepted": True}).is_success
        cid = create(phone)
        run = ask(phone, cid, "Xin chào").json()["run_id"]
        stream = events(phone, run)
        assert any(event["event"] == "progress" for event in stream)
        assert [event["text"] for event in stream if event["event"] == "answer.delta"] == [INTRO]
        assert events(phone, run, last_event_id="1") == stream[1:]
        saved = phone.get(f"conversations/{cid}/messages")
        assert saved.headers["access-control-allow-origin"] == "https://ctu.localhost"
        assert saved.json()[1]["text"] == INTRO
        export = "me/conversations/export"
        allowed = phone.options(
            export,
            headers={
                "Access-Control-Request-Method": "GET",
                "Access-Control-Request-Headers": "authorization,x-ctu-client",
            },
        )
        assert allowed.status_code == 200
        assert allowed.headers["access-control-allow-origin"] == "https://ctu.localhost"
        for params in ({"conversation_id": cid}, {}):
            response = phone.get(export, params=params)
            assert response.status_code == 200
            assert response.headers["access-control-allow-origin"] == "https://ctu.localhost"
            assert [c["conversation_id"] for c in response.json()] == [cid]
            assert response.json()[0]["messages"] == saved.json()
        headers = {
            "Idempotency-Key": "first",
            "X-Operation": "send_message",
            "X-Conversation-ID": cid,
        }
        assert phone.get("requests/reconcile", headers=headers).json()["run_id"] == run
        assert ask(phone, cid, "Xin chào").json()["run_id"] == run
        outside = ask(phone, cid, "Hôm nay thời tiết thế nào?", "second").json()["run_id"]
        final = events(phone, outside)[-1]
        assert final["status"] == "ABSTAINED" and final["abstain_reason"] == "out_of_scope"
        pending = ask(phone, cid, "Chào trợ lý", "third").json()["run_id"]
        assert phone.post(f"runs/{pending}/cancel").json()["execution"] == "cancelled"
        del phone.headers["X-CTU-Client"]
        preflight = phone.options(
            "admin/users/search",
            headers={
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "authorization,x-ctu-client",
            },
        )
        assert "access-control-allow-origin" not in preflight.headers
