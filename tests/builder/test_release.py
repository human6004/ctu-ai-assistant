import asyncio
import json
from collections.abc import AsyncIterator, Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from pathlib import Path
from secrets import token_urlsafe
from threading import Event
from time import perf_counter, sleep
from uuid import UUID, uuid4

import psycopg
import pytest
from builder.test_staging import document, put
from fakes.models import Embeddings
from fastapi import FastAPI
from fastapi.testclient import TestClient
from fixtures.builder import login, worker_dsn
from fixtures.intake import decode
from psycopg.types.json import Jsonb
from testcontainers.community.neo4j import Neo4jContainer

from ctu_assistant import worker
from ctu_assistant.ai import public
from ctu_assistant.ai.runtime import INTRO, Runtime


@pytest.mark.parametrize("action", ["activate", "rollback"])
def test_switch_requires_admin(web: TestClient, action: str) -> None:
    release = str(uuid4())
    path = f"releases/{release}/{action}"
    for role in ("USER", "LEGAL_OFFICER"):
        actor = login(web, role)
        denied = web.post(path)
        assert denied.status_code == 403, denied.text
        login(web)
        event = web.get("admin/audit/" + denied.headers["x-request-id"]).json()
        assert event["actor"] == actor and event["target"] == release
        assert event["action"] == action + "_release" and event["result"] == "failure"
    assert web.post(path).status_code == 404


@pytest.fixture(scope="module")
def targets(owner: str) -> Iterator[dict[str, Neo4jContainer]]:
    with ExitStack() as stack:
        env = stack.enter_context(pytest.MonkeyPatch.context())
        env.setenv("CTU_GRAPH_CONTROL", str(Path("src/ctu_assistant/graph/control.py").resolve()))
        graphs = {}
        for color in ("blue", "green"):
            name = "neo4j-" + color
            container = Neo4jContainer("neo4j:5.26-community", password="ctu" + token_urlsafe(24))
            container.with_env("NEO4J_server_memory_heap_max__size", "512m")
            container.with_env("NEO4J_server_memory_pagecache_size", "128m")
            stack.enter_context(container)
            graphs[name] = container
            env.setenv(f"CTU_{color.upper()}_CONTAINER", container.get_wrapped_container().id)
            env.setenv(f"CTU_{color.upper()}_PASSWORD", container.password)
            with container.get_driver() as driver, psycopg.connect(owner) as db:
                dbid = driver.execute_query("CALL db.info() YIELD id RETURN id").records[0][0]
                db.execute(
                    "INSERT INTO app.graph_targets(target,database_id) VALUES (%s,%s)", (name, dbid)
                )
        yield graphs


@pytest.fixture(autouse=True)
def clean_registry(owner: str) -> None:
    with psycopg.connect(owner) as db:
        db.execute("DELETE FROM app.build_jobs")
        db.execute("DELETE FROM app.build_settings")


def prepare_release(
    owner: str, web: TestClient, root: Path, targets: dict[str, Neo4jContainer], color: str
) -> str:
    doc = document(root, 1, "Văn bản " + color)
    doc["issuer"] = "Đơn vị " + color
    snapshot = uuid4()
    digest = put(root, json.dumps({"version": "v1", "records": [doc]}))
    fake = Embeddings(model=color)
    with psycopg.connect(owner) as db:
        db.execute("INSERT INTO app.data_snapshots VALUES (%s,%s)", (snapshot, digest))
        db.execute(
            """INSERT INTO app.build_settings(version,embedding) VALUES ('v1',%s)
                   ON CONFLICT(singleton) DO UPDATE SET embedding=excluded.embedding""",
            (Jsonb(fake.profile.model_dump()),),
        )
    created = web.post("releases/jobs", json={"snapshot_id": str(snapshot)})
    assert created.status_code == 202, created.text
    job = UUID(created.json()["job_id"])
    dsn = worker_dsn(owner)
    target = "neo4j-" + color
    with targets[target].get_driver() as driver:
        assert worker.run_once(dsn, root, decode)
        assert worker.stage(dsn, root, decode, job, {target: driver}, fake)
        assert worker.verify_release(dsn, root, decode, job, {target: driver})
    verified = web.get(f"releases/jobs/{job}").json()
    assert verified["state"] == "Verified", verified
    return str(verified["staging"]["release_id"])


def test_activate(
    owner: str, web: TestClient, tmp_path: Path, targets: dict[str, Neo4jContainer]
) -> None:
    actor = login(web)
    release = prepare_release(owner, web, tmp_path, targets, "blue")
    path = f"releases/{release}/activate"
    assert web.post(path).status_code == 409
    approved = web.post(f"releases/{release}/approve")
    assert approved.status_code == 200
    response = web.post(path)
    assert response.status_code == 200, response.text
    active = response.json()
    assert active["state"] == "Active"
    info = active["staging"]
    assert info["approved_by"] == actor and info["approved_at"]
    assert info["history"] == [
        {"action": "activate", "actor": actor, "at": info["history"][0]["at"]}
    ]
    assert info["history"][0]["at"] >= info["approved_at"]
    for attempt, action in ((approved, "approve_release"), (response, "activate_release")):
        event = web.get("admin/audit/" + attempt.headers["x-request-id"]).json()
        assert event["action"] == action and event["target"] == release and event["actor"] == actor
        assert event["result"] == "success" and event["occurred_at"]
    assert web.post(path).status_code == 409
    assert web.post(f"releases/{release}/rollback").status_code == 409
    with psycopg.connect(owner) as db:
        assert db.execute("SELECT active_release FROM app.build_settings").fetchone() == (
            UUID(release),
        )
        assert db.execute("SELECT org_id,name FROM app.active_organizations").fetchall() == [
            (info["organizations"][0]["org_id"], "Đơn vị blue")
        ]


def test_reject_mismatched_target(
    owner: str,
    web: TestClient,
    tmp_path: Path,
    targets: dict[str, Neo4jContainer],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    login(web)
    release = prepare_release(owner, web, tmp_path, targets, "blue")
    approved = web.post(f"releases/{release}/approve").json()
    path = f"releases/{release}/activate"
    with targets["neo4j-blue"].get_driver() as driver:
        driver.execute_query("MATCH (n:LegalUnitVersion) SET n.text='khác'")
    assert web.post(path).status_code == 409
    monkeypatch.delenv("CTU_GRAPH_CONTROL")
    assert web.post(path).status_code == 503
    assert web.get("releases/jobs/" + approved["job_id"]).json() == approved
    # Ticket 09 trial releases predate graph_hash: rebuild them instead of trusting the target.
    with psycopg.connect(owner) as db:
        db.execute(
            "UPDATE app.build_jobs SET staging=staging-'graph_hash' WHERE release_id=%s",
            (release,),
        )
    assert web.post(path).status_code == 409
    with psycopg.connect(owner) as db:
        assert db.execute("SELECT active_release FROM app.build_settings").fetchone() == (None,)


def running(container: Neo4jContainer) -> bool:
    docker = container.get_wrapped_container()
    docker.reload()
    return bool(docker.status == "running")


def wait_stopped(owner: str, targets: dict[str, Neo4jContainer], target: str) -> None:
    for _ in range(400):
        if not running(targets[target]):
            # Docker exits just before the controller returns and releases GraphLock.
            with psycopg.connect(owner) as db:
                db.execute("SELECT pg_advisory_xact_lock(707,hashtext(%s))", (target,))
            return
        sleep(0.1)
    pytest.fail("Idle target still running")


class SlowChat:
    def __init__(self) -> None:
        self.entered = Event()
        self.resume = Event()

    profile = "trial"

    async def generate(self, question: str, *, max_tokens: int) -> str:
        self.entered.set()
        assert await asyncio.to_thread(self.resume.wait, 25)
        return INTRO

    async def structured(
        self, task: str, messages: object, schema: dict[str, object], *, max_tokens: int
    ) -> object:
        raise NotImplementedError(task)


class ObservedRuntime(Runtime):
    def __init__(self, model: SlowChat):
        super().__init__(model)
        self.observed: list[public.Run] = []

    async def start_run(
        self, run: public.Run
    ) -> AsyncIterator[public.Stage | public.ClarificationRequest | public.Answer]:
        self.observed.append(run)
        async for event in super().start_run(run):
            yield event


def wait_for_lock(owner: str, statement: str) -> None:
    with psycopg.connect(owner, autocommit=True) as probe:
        for _ in range(200):
            if probe.execute(
                """SELECT 1 FROM pg_stat_activity WHERE wait_event_type='Lock'
                             AND query LIKE %s""",
                (statement + "%",),
            ).fetchone():
                return
            sleep(0.05)
    pytest.fail("No waiting " + statement)


def ask(web: TestClient, cid: str, key: str) -> str:
    response = web.post(
        f"conversations/{cid}/messages",
        headers={"Idempotency-Key": key},
        json={"question": "Xin chào"},
    )
    assert response.status_code == 202, response.text
    return str(response.json()["run_id"])


def test_pin(
    owner: str, web: TestClient, tmp_path: Path, targets: dict[str, Neo4jContainer]
) -> None:
    login(web)
    chat = SlowChat()
    assert isinstance(web.app, FastAPI)
    runtime = ObservedRuntime(chat)
    web.app.state.runs.ai = runtime
    blue = prepare_release(owner, web, tmp_path, targets, "blue")
    assert web.post(f"releases/{blue}/approve").is_success
    assert web.post(f"releases/{blue}/activate").is_success
    green = prepare_release(owner, web, tmp_path, targets, "green")
    assert web.post(f"releases/{green}/approve").is_success
    cid = web.post("conversations", json={}, headers={"Idempotency-Key": str(uuid4())}).json()[
        "conversation_id"
    ]
    try:
        with ThreadPoolExecutor(2) as pool, psycopg.connect(owner) as db:
            db.execute("SELECT * FROM app.build_settings FOR UPDATE")
            sending = pool.submit(ask, web, cid, "first")
            wait_for_lock(owner, "SELECT app.hold_pointer")
            switching = pool.submit(web.post, f"releases/{green}/activate")
            wait_for_lock(owner, "SELECT app.switch_release")
            db.commit()
            old = sending.result()
            switched = switching.result()
            assert switched.is_success, switched.text
        assert chat.entered.wait(5)
        new = ask(web, cid, "second")
        assert ask(web, cid, "first") == old
        assert web.get(f"runs/{old}").json()["release_id"] == blue
        assert web.get(f"runs/{new}").json()["release_id"] == green
        with psycopg.connect(owner) as db:
            snapshot = db.execute(
                "SELECT snapshot_id FROM app.build_jobs WHERE release_id=%s", (blue,)
            ).fetchone()
            assert snapshot
        body = {"snapshot_id": str(snapshot[0]), "replace_backup": blue}
        assert web.post("releases/jobs", json=body).status_code == 409
        assert running(targets["neo4j-blue"])
    finally:
        chat.resume.set()
    for run, release in ((old, blue), (new, green)):
        stream = web.get(f"runs/{run}/events")
        assert "neo4j-" not in stream.text
        events = [
            json.loads(line[6:]) for line in stream.text.splitlines() if line.startswith("data: ")
        ]
        assert events[0] == {"event": "run.started", "run_id": run, "release_id": release}
        assert events[-1]["event"] == "run.completed"
    answers = [
        m for m in web.get(f"conversations/{cid}/messages").json() if m["role"] == "assistant"
    ]
    assert [(m["run_id"], m["release_id"]) for m in answers] == [(old, blue), (new, green)]
    assert [r.release for r in runtime.observed] == [
        public.GraphRelease(UUID(blue), "neo4j-blue", Embeddings("blue").profile),
        public.GraphRelease(UUID(green), "neo4j-green", Embeddings("green").profile),
    ]
    wait_stopped(owner, targets, "neo4j-blue")
    assert web.post("releases/jobs", json={"snapshot_id": body["snapshot_id"]}).status_code == 409
    assert web.post("releases/jobs", json={**body, "replace_backup": green}).status_code == 409
    pending = web.post("releases/jobs", json=body)
    assert pending.status_code == 202, pending.text
    assert running(targets["neo4j-blue"])
    assert web.post(f"releases/{blue}/rollback").status_code == 409
    replacement = UUID(pending.json()["job_id"])
    dsn = worker_dsn(owner)
    with targets["neo4j-blue"].get_driver() as driver:
        drivers = {"neo4j-blue": driver}
        assert worker.run_once(dsn, tmp_path, decode)
        assert worker.stage(dsn, tmp_path, decode, replacement, drivers, Embeddings("green"))
        assert worker.verify_release(dsn, tmp_path, decode, replacement, drivers)
    rebuilt = web.get(f"releases/jobs/{replacement}").json()
    assert rebuilt["state"] == "Verified", rebuilt
    assert rebuilt["staging"]["release_id"] != blue
    assert web.post(f"releases/{blue}/rollback").status_code == 409


def test_rollback(
    owner: str, web: TestClient, tmp_path: Path, targets: dict[str, Neo4jContainer]
) -> None:
    actor = login(web)
    blue = prepare_release(owner, web, tmp_path, targets, "blue")
    assert web.post(f"releases/{blue}/approve").is_success
    original = web.post(f"releases/{blue}/activate").json()
    green = prepare_release(owner, web, tmp_path, targets, "green")
    assert web.post(f"releases/{green}/approve").is_success
    with psycopg.connect(owner, autocommit=True) as db:
        db.execute("""ALTER TABLE app.audit_log ADD CONSTRAINT reject_switch
            CHECK (action <> 'activate_release' OR result <> 'success') NOT VALID""")
        try:
            failed = web.post(f"releases/{green}/activate")
            assert failed.status_code == 500, failed.text
            assert (
                web.get("admin/audit/" + failed.headers["x-request-id"]).json()["result"]
                == "failure"
            )
            assert web.get("releases/jobs/" + original["job_id"]).json() == original
            assert db.execute(
                "SELECT release_id,name FROM app.active_organizations"
            ).fetchall() == [(UUID(blue), "Đơn vị blue")]
        finally:
            db.execute("ALTER TABLE app.audit_log DROP CONSTRAINT reject_switch")
    current = web.post(f"releases/{green}/activate").json()
    wait_stopped(owner, targets, "neo4j-blue")
    cid = web.post("conversations", json={}, headers={"Idempotency-Key": str(uuid4())}).json()[
        "conversation_id"
    ]
    run = ask(web, cid, "trial")
    assert "run.completed" in web.get(f"runs/{run}/events").text
    with psycopg.connect(owner) as db:
        assert db.execute("SELECT org_id,name FROM app.active_organizations").fetchall() == [
            (current["staging"]["organizations"][0]["org_id"], "Đơn vị green")
        ]
    start = perf_counter()
    response = web.post(f"releases/{blue}/rollback")
    print(f"rollback elapsed {perf_counter() - start:.3f}s")
    assert response.status_code == 200, response.text
    restored = response.json()
    history = restored["staging"]["history"]
    assert [e["action"] for e in history] == ["activate", "retire", "rollback"]
    assert history[-1]["actor"] == actor and history[-1]["at"]
    assert restored["staging"] == {**original["staging"], "history": history}
    assert web.get("releases/jobs/" + current["job_id"]).json()["state"] == "Retired"
    assert (
        web.get("admin/audit/" + response.headers["x-request-id"]).json()["action"]
        == "rollback_release"
    )
    assert running(targets["neo4j-blue"])
    wait_stopped(owner, targets, "neo4j-green")
    messages = web.get(f"conversations/{cid}/messages")
    assert messages.is_success, messages.text
    assert messages.json()[-1]["needs_review"]
    with psycopg.connect(owner) as db:
        assert db.execute("SELECT release_id,name FROM app.active_organizations").fetchall() == [
            (UUID(blue), "Đơn vị blue")
        ]
        assert db.execute("SELECT count(*) FROM app.build_jobs").fetchone() == (2,)
    with psycopg.connect(worker_dsn(owner), autocommit=True) as builder:
        for sql, params in [
            ("UPDATE app.build_jobs SET staging=staging WHERE release_id=%s", (blue,)),
            ("UPDATE app.build_jobs SET staging=staging WHERE release_id=%s", (green,)),
            ("SELECT app.switch_release(%s,%s,false)", (green, actor)),
        ]:
            with pytest.raises(psycopg.errors.InsufficientPrivilege):
                builder.execute(sql, params)


def test_approved_target_reassigned(
    owner: str, web: TestClient, tmp_path: Path, targets: dict[str, Neo4jContainer]
) -> None:
    login(web)
    blue = prepare_release(owner, web, tmp_path, targets, "blue")
    approved = web.post(f"releases/{blue}/approve").json()
    path = f"releases/{blue}/activate"
    with psycopg.connect(owner) as db:
        db.execute("SELECT pg_advisory_xact_lock(707,hashtext('neo4j-blue'))")
        assert web.post(path).status_code == 409
        snapshot = db.execute(
            "SELECT snapshot_id FROM app.build_jobs WHERE release_id=%s", (blue,)
        ).fetchone()
        assert snapshot
    # No graph writes yet: the digest still matches. Only ownership disqualifies this job.
    next_job = web.post("releases/jobs", json={"snapshot_id": str(snapshot[0])})
    assert next_job.status_code == 202
    assert web.post(path).status_code == 409
    assert web.get("releases/jobs/" + approved["job_id"]).json() == approved
    with psycopg.connect(owner) as db:
        assert db.execute("SELECT active_release FROM app.build_settings").fetchone() == (None,)


def test_misconfigured_idle_container(
    owner: str,
    web: TestClient,
    tmp_path: Path,
    targets: dict[str, Neo4jContainer],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    login(web)
    blue = prepare_release(owner, web, tmp_path, targets, "blue")
    assert web.post(f"releases/{blue}/approve").is_success
    assert web.post(f"releases/{blue}/activate").is_success
    green = prepare_release(owner, web, tmp_path, targets, "green")
    assert web.post(f"releases/{green}/approve").is_success
    container = targets["neo4j-green"]
    monkeypatch.setenv("CTU_BLUE_CONTAINER", container.get_wrapped_container().id)
    monkeypatch.setenv("CTU_BLUE_PASSWORD", container.password)
    assert web.post(f"releases/{green}/activate").is_success
    assert running(container), "Stopped the new active instead of the retired database"
    monkeypatch.undo()
    with targets["neo4j-blue"].get_driver() as driver:
        driver.execute_query("MATCH (n:LegalUnitVersion) SET n.text='drift'")
    assert web.post(f"releases/{blue}/rollback").status_code == 409
    wait_stopped(owner, targets, "neo4j-blue")
    assert running(container)


def test_cancelling_reader(
    owner: str, web: TestClient, tmp_path: Path, targets: dict[str, Neo4jContainer]
) -> None:
    class CancellingChat(SlowChat):
        async def generate(self, question: str, *, max_tokens: int) -> str:
            self.entered.set()
            try:
                await asyncio.sleep(30)
            finally:
                await asyncio.to_thread(self.resume.wait, 15)
            return INTRO

    login(web)
    chat = CancellingChat()
    assert isinstance(web.app, FastAPI)
    web.app.state.runs.ai = Runtime(chat)
    blue = prepare_release(owner, web, tmp_path, targets, "blue")
    assert web.post(f"releases/{blue}/approve").is_success
    assert web.post(f"releases/{blue}/activate").is_success
    green = prepare_release(owner, web, tmp_path, targets, "green")
    assert web.post(f"releases/{green}/approve").is_success
    cid = web.post("conversations", json={}, headers={"Idempotency-Key": str(uuid4())}).json()[
        "conversation_id"
    ]
    old = ask(web, cid, "cancel")
    try:
        assert chat.entered.wait(5)
        assert web.post(f"releases/{green}/activate").is_success
        assert web.post(f"runs/{old}/cancel").json()["execution"] == "cancelled"
        with psycopg.connect(owner) as db:
            snapshot = db.execute(
                "SELECT snapshot_id FROM app.build_jobs WHERE release_id=%s", (blue,)
            ).fetchone()
            assert snapshot
        pending = web.post("releases/jobs", json={"snapshot_id": str(snapshot[0])})
        assert pending.status_code == 409, pending.text
    finally:
        chat.resume.set()
    wait_stopped(owner, targets, "neo4j-blue")


def test_idle_after_failed_build(
    owner: str, targets: dict[str, Neo4jContainer], web: TestClient, tmp_path: Path
) -> None:
    login(web)
    snapshot = uuid4()
    with psycopg.connect(owner) as db:
        db.execute(
            "INSERT INTO app.data_snapshots VALUES (%s,%s)", (snapshot, put(tmp_path, "invalid"))
        )
        db.execute("INSERT INTO app.build_settings(version) VALUES ('v1')")
    created = web.post("releases/jobs", json={"snapshot_id": str(snapshot)})
    assert created.status_code == 202, created.text
    assert worker.run_once(worker_dsn(owner), tmp_path, decode)
    assert web.get("releases/jobs/" + created.json()["job_id"]).json()["state"] == "Failed"
    wait_stopped(owner, targets, "neo4j-blue")
