"""Ticket 22 · owner-scoped history over the Public API."""

from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from time import sleep
from uuid import uuid4

import psycopg
import pytest
from api import test_direct_citation as trial
from fakes.models import ScriptedChatModel
from fastapi.testclient import TestClient
from fixtures import builder
from fixtures.builder import make_client, parse_sse, stage_and_verify
from neo4j import Driver
from testcontainers.community.neo4j import Neo4jContainer

owner = builder.owner
infra = trial.infra
active_release = trial.active_release


@pytest.fixture(scope="module")
def client(owner: str) -> Iterator[TestClient]:
    with make_client(owner, model=ScriptedChatModel(), embeddings=None, graphs=None) as web:
        yield web


def create(web: TestClient) -> str:
    result = web.post("conversations", headers={"Idempotency-Key": str(uuid4())}, json={})
    assert result.status_code == 201
    return str(result.json()["conversation_id"])


def test_rename_survives_login_and_rejects_invalid_titles(client: TestClient) -> None:
    builder.login(client, "USER")
    cid = create(client)
    path = f"conversations/{cid}"
    renamed = client.patch(path, json={"title": "  Hồ sơ năm 2026  "})
    assert renamed.status_code == 200, renamed.text
    assert renamed.json()["title"] == "Hồ sơ năm 2026"
    for invalid in (" ", "X" * 121):
        assert client.patch(path, json={"title": invalid}).status_code == 422
    builder.login(client, "USER")
    assert client.get("conversations").json()[0] == renamed.json()


def test_list_pages_keep_their_position_when_the_anchor_is_renamed(client: TestClient) -> None:
    builder.login(client, "LEGAL_OFFICER")
    previous = client.get("conversations").json()
    ids = [create(client) for _ in range(3)]
    first = client.get("conversations", params={"limit": 2})
    assert [c["conversation_id"] for c in first.json()] == ids[:0:-1]
    cursor = first.headers["x-next-cursor"]
    assert client.patch(f"conversations/{ids[1]}", json={"title": "Đã cập nhật"}).is_success
    last = client.get("conversations", params={"limit": 2, "cursor": cursor})
    assert last.json()[0]["conversation_id"] == ids[0]
    assert last.json()[1:] == previous
    assert "x-next-cursor" not in last.headers
    assert client.get("conversations?limit=0").status_code == 422


def test_search_matches_titles_from_beyond_the_first_page(client: TestClient) -> None:
    builder.login(client, "USER")
    ids = []
    for title in ("Kế hoạch 01", "Kế hoạch 02", "Nội dung khác"):
        cid = create(client)
        ids.append(cid)
        assert client.patch(f"conversations/{cid}", json={"title": title}).status_code == 200
    body = {"query": " KẾ   hoạch ", "limit": 1}
    first = client.post("conversations/search", json=body)
    assert first.status_code == 200
    assert [c["conversation_id"] for c in first.json()] == [ids[1]]
    second = client.post(
        "conversations/search", json={**body, "cursor": first.headers["x-next-cursor"]}
    )
    assert [c["conversation_id"] for c in second.json()] == [ids[0]]
    assert "x-next-cursor" not in second.headers
    assert client.post("conversations/search", json={"query": "%"}).json() == []


def ask(web: TestClient, cid: str, question: str) -> str:
    sent = web.post(
        f"conversations/{cid}/messages",
        headers={"Idempotency-Key": str(uuid4())},
        json={"question": question},
    )
    assert sent.status_code == 202
    run_id = str(sent.json()["run_id"])
    assert parse_sse(web.get(f"runs/{run_id}/events").text)[-1]["event"] == "run.completed"
    return run_id


def test_message_cursor_splits_a_pair_but_never_crosses_conversations(client: TestClient) -> None:
    builder.login(client, "USER")
    cid, other = create(client), create(client)
    first = ask(client, cid, "Xin chào")
    ask(client, other, "Thời tiết hôm nay thế nào?")
    second = ask(client, cid, "Trợ lý làm được gì?")
    path = f"conversations/{cid}/messages"
    recent = client.get(path, params={"limit": 3})
    assert [(m["run_id"], m["role"]) for m in recent.json()] == [
        (first, "assistant"),
        (second, "user"),
        (second, "assistant"),
    ]
    cursor = recent.headers["x-next-cursor"]
    assert cursor == recent.json()[0]["message_id"]
    older = client.get(path, params={"cursor": cursor})
    assert "x-next-cursor" not in older.headers
    assert [(m["run_id"], m["text"]) for m in older.json()] == [(first, "Xin chào")]
    assert client.get(f"conversations/{other}/messages?cursor={cursor}").status_code == 404
    found = client.post("conversations/search", json={"query": "xin chào"}).json()
    assert [c["conversation_id"] for c in found] == [cid]


def test_export_one_contains_only_the_selected_saved_history(client: TestClient) -> None:
    builder.login(client, "USER")
    cid = create(client)
    ask(client, cid, "Xin chào!")
    assert client.patch(f"conversations/{cid}", json={"title": "Bản riêng"}).is_success
    saved = client.get(f"conversations/{cid}/messages").json()
    item = client.get("conversations").json()[0]
    create(client)
    export = client.get("me/conversations/export", params={"conversation_id": cid})
    assert export.status_code == 200, export.text
    assert export.headers["content-disposition"].startswith("attachment;")
    assert export.headers["cache-control"] == "no-store"
    assert export.json() == [{**item, "messages": saved}]


def test_export_all_includes_empty_and_older_pages_without_internal_state(
    client: TestClient,
) -> None:
    builder.login(client, "ADMIN")
    previous = client.get("conversations").json()
    cid = create(client)
    runs = [ask(client, cid, f"Xin chào {i}") for i in range(101)]
    path = f"conversations/{cid}/messages"
    recent = client.get(path)
    assert len(recent.json()) == 200
    older = client.get(path, params={"cursor": recent.headers["x-next-cursor"]})
    assert len(older.json()) == 2
    empty = [create(client) for _ in range(100)]
    assert len(client.get("conversations").json()) == 100
    export = client.get("me/conversations/export")
    assert export.status_code == 200, export.text
    items = export.json()
    assert [item["conversation_id"] for item in items] == [
        *reversed(empty),
        cid,
        *(c["conversation_id"] for c in previous),
    ]
    assert all(not item["messages"] for item in items[: len(empty)])
    long_chat = items[len(empty)]
    assert set(long_chat) == {"conversation_id", "updated_at", "title", "messages"}
    messages = long_chat["messages"]
    assert messages == older.json() + recent.json()
    assert [m["run_id"] for m in messages[::2]] == runs
    assert not {"checkpoint", "events", "trace", "memory_context", "memory"} & set(messages[0])


def test_answer_and_original_citations_survive_release_switch_without_inference(
    infra: tuple[str, dict[str, Neo4jContainer], dict[str, Driver]],
    active_release: tuple[str, dict[str, str], Path],
) -> None:
    dsn, _, drivers = infra
    original, versions, root = active_release
    model, embedder = ScriptedChatModel(), trial.SemanticEmbeddings()
    with make_client(dsn, model=model, embeddings=embedder, graphs=drivers) as web:
        builder.login(web, "USER")
        _, events, saved = trial.ask_and_read(
            web, "Cho tôi xem Khoản 2 Điều 5 của văn bản 01/2026/QĐ-ĐHCT"
        )
        cid = web.get("conversations").json()[0]["conversation_id"]
        answer = saved[-1]
        assert answer["release_id"] == original == events[0]["release_id"]
        assert answer["status"] == events[-1]["status"] == "ANSWERED"
        assert answer["text"] == next(e["text"] for e in events if e["event"] == "answer.delta")
        assert answer["citations"] == next(
            e["citations"] for e in events if e["event"] == "citations"
        )
        assert answer["citations"][0]["quote"] == trial.V2_REPORT_TEXT
        assert answer["claims"][0]["evidence_refs"] == [versions["d5-k2@2026-02-01"]]
        assert answer["release_changed"] is False
        assert datetime.fromisoformat(answer["release_activated_at"]) <= datetime.fromisoformat(
            answer["created_at"]
        )
        new = stage_and_verify(
            dsn, web, root, drivers, embedder, trial.build_staging_only_snapshot(root)
        )
        assert new != original
        builder.login(web, "USER")
        embedder.calls.clear()
        reopened = web.get(f"conversations/{cid}/messages").json()
        assert reopened == [saved[0], {**answer, "release_changed": True}]
        assert not (model.generate_calls or model.structured_calls or embedder.calls)
        # A single history can span releases. Only the new question may invoke the model.
        ask(web, cid, "Xin chào")
        assert model.generate_calls == ["Xin chào"]
        mixed = web.get(f"conversations/{cid}/messages").json()
        assert mixed[:2] == reopened
        assert mixed[-1]["release_id"] == new
        assert mixed[-1]["release_changed"] is False
        for params in ({"conversation_id": cid}, {}):
            exported = web.get("me/conversations/export", params=params).json()
            assert exported[0]["messages"] == mixed
        assert model.generate_calls == ["Xin chào"]
        assert not (model.structured_calls or embedder.calls)


@pytest.mark.parametrize("role", ["LEGAL_OFFICER", "ADMIN"])
def test_other_accounts_cannot_read_or_modify_history(
    client: TestClient, role: str, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level("INFO", logger="ctu.requests")
    builder.login(client, "USER")
    create(client)
    cid = create(client)
    title = f"private-title-{uuid4()}"
    question = f"private-question-{uuid4()}"
    run = ask(client, cid, question)
    path = f"conversations/{cid}"
    assert client.patch(path, json={"title": title}).is_success
    saved = client.get(f"{path}/messages").json()
    cursor = client.get("conversations?limit=1").headers["x-next-cursor"]
    trace = client.get(f"runs/{run}")
    assert trace.is_success
    assert (
        client.post("conversations/search", json={"query": title}).json()[0]["conversation_id"]
        == cid
    )
    builder.login(client, role)
    other = create(client)
    assert client.post("conversations/search", json={"query": title}).json() == []
    for result in (
        client.get(f"{path}/messages"),
        client.get("conversations", params={"cursor": cursor}),
        client.post("conversations/search", json={"query": title, "cursor": cursor}),
        client.get(f"conversations/{other}/messages", params={"cursor": saved[0]["message_id"]}),
        client.patch(path, json={"title": "Changed"}),
        client.get("me/conversations/export", params={"conversation_id": cid}),
        client.get(f"runs/{run}"),
    ):
        assert result.status_code == 404
    all_data = client.get("me/conversations/export")
    assert all_data.is_success and other in all_data.text and cid not in all_data.text
    builder.login(client, "USER")
    assert client.get("conversations").json()[0]["title"] == title
    assert client.get(f"{path}/messages").json() == saved
    assert "ctu.requests" in caplog.text
    for marker in (title, question):
        assert marker not in all_data.text + trace.text + caplog.text


@pytest.mark.parametrize("operation", ["list", "search", "history", "export"])
def test_logout_while_history_read_waits_prevents_disclosure(
    owner: str, client: TestClient, operation: str
) -> None:
    builder.login(client, "USER")
    cid = create(client)
    paths = {
        "list": "conversations",
        "search": "conversations/search",
        "history": f"conversations/{cid}/messages",
        "export": "me/conversations/export",
    }
    with psycopg.connect(owner) as db, ThreadPoolExecutor(1) as pool:
        db.execute("LOCK TABLE app.messages IN ACCESS EXCLUSIVE MODE")
        pending = (
            pool.submit(client.post, paths[operation], json={"query": "trống"})
            if operation == "search"
            else pool.submit(client.get, paths[operation])
        )
        try:
            for _ in range(150):
                if db.execute(
                    "SELECT 1 FROM pg_locks WHERE relation='app.messages'::regclass AND NOT granted"
                ).fetchone():
                    break
                sleep(0.02)
            else:
                pytest.fail("The public history read did not reach the locked table")
            assert client.post("auth/logout").status_code == 204
        finally:
            db.rollback()
        assert pending.result().status_code == 401
