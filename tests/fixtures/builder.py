import json
import socket
from collections.abc import Iterator
from contextlib import ExitStack, contextmanager
from hashlib import sha256
from pathlib import Path
from secrets import token_bytes, token_urlsafe
from typing import Any
from uuid import UUID, uuid4

import psycopg
import pytest
from fastapi.testclient import TestClient
from fixtures.intake import decode
from neo4j import Driver
from psycopg import sql
from psycopg.conninfo import make_conninfo
from psycopg.types.json import Jsonb
from testcontainers.community.neo4j import Neo4jContainer
from testcontainers.community.postgres import PostgresContainer

from ctu_assistant import worker
from ctu_assistant.api import create_app
from ctu_assistant.backend.limits import Limits
from ctu_assistant.bootstrap import install
from ctu_assistant.models import ChatModelPort, EmbeddingPort

SOURCE = b"CTU06-ONLY-IN-TESTS"
PASSWORD = token_urlsafe(24)
BUILDER_PASSWORD = token_urlsafe(24)
API_PASSWORD = token_urlsafe(24)


def install_trial(dsn: str, roles: tuple[str, ...]) -> None:
    install(dsn, API_PASSWORD, "admin@example.org", PASSWORD)
    with psycopg.connect(dsn) as db:
        verifier = db.pgconn.encrypt_password(BUILDER_PASSWORD.encode(), b"ctu_builder")
        db.execute(sql.SQL("ALTER ROLE ctu_builder LOGIN PASSWORD {}").format(verifier.decode()))
        for role in roles:
            db.execute(
                """INSERT INTO app.users (email, password_hash, role)
                   SELECT %s, password_hash, %s FROM app.users WHERE role='ADMIN'""",
                (role.lower() + "@example.org", role),
            )


@pytest.fixture(scope="module")
def owner() -> Iterator[str]:
    with PostgresContainer("postgres:17.11-bookworm", driver=None) as pg:
        dsn = pg.get_connection_url()
        install_trial(dsn, ("USER", "LEGAL_OFFICER"))
        yield dsn


def worker_dsn(owner: str) -> str:
    return make_conninfo(owner, user="ctu_builder", password=BUILDER_PASSWORD)


def prepare(owner: str, digest: str, active_target: str = "neo4j-blue") -> tuple[UUID, UUID]:
    snapshot, active = uuid4(), uuid4()
    with psycopg.connect(owner) as db:
        db.execute("DELETE FROM app.build_jobs")
        db.execute("DELETE FROM app.build_settings")
        db.execute("INSERT INTO app.data_snapshots VALUES (%s,%s)", (snapshot, digest))
        db.execute(
            """INSERT INTO app.build_settings (active_target, active_release, version)
                      VALUES (%s, %s, 'v1')""",
            (active_target, active),
        )
    return snapshot, active


def record(number: int = 1) -> dict[str, object]:
    return {
        "key": f"D{number}",
        "kind": "Decision",
        "number": f"TEST/{number}",
        "title": f"Văn bản thử {number}",
        "issuer": "Đơn vị thử",
        "issued": "2026-01-01",
        "effective_from": "2026-01-02",
        "units": [{"text": "CTU06-ONLY-IN-TESTS", "page": 1, "location": "Điều 1"}],
        "method": "manual",
        "source_hash": sha256(SOURCE).hexdigest(),
        "distribution": "all",
        "publish_metadata": True,
    }


ORIGIN = "https://localhost:8443"


@pytest.fixture
def web(owner: str) -> Iterator[TestClient]:
    with make_client(owner, model=None, embeddings=None, graphs=None) as client:
        yield client


def login(web: TestClient, role: str = "ADMIN") -> str:
    body = {"email": role.lower() + "@example.org", "password": PASSWORD}
    token = web.post("auth/login", json=body).json()["access_token"]
    web.headers["Authorization"] = "Bearer " + token
    return str(web.post("me/terms", json={"accepted": True}).json()["id"])


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


@contextmanager
def graph_stack(
    *, dual: bool = False, user: bool = True, fixed_ports: bool = False, existing: str | None = None
) -> Iterator[tuple[str, dict[str, Neo4jContainer], dict[str, Driver]]]:
    with ExitStack() as stack:
        env = stack.enter_context(pytest.MonkeyPatch.context())
        env.setenv("CTU_GRAPH_CONTROL", str(Path("src/ctu_assistant/graph/control.py").resolve()))
        owner = existing
        if owner is None:
            pg = stack.enter_context(PostgresContainer("postgres:17.11-bookworm", driver=None))
            owner = pg.get_connection_url()
            install_trial(owner, ("USER", "LEGAL_OFFICER") if user else ("LEGAL_OFFICER",))
        containers: dict[str, Neo4jContainer] = {}
        drivers: dict[str, Driver] = {}
        for color in ("blue", "green") if dual else ("blue",):
            name = "neo4j-" + color
            container = Neo4jContainer("neo4j:5.26-community", password="ctu" + token_urlsafe(24))
            if fixed_ports:
                container.with_bind_ports(7687, _free_port())
            container.with_env("NEO4J_server_memory_heap_max__size", "512m")
            container.with_env("NEO4J_server_memory_pagecache_size", "128m")
            stack.enter_context(container)
            containers[name] = container
            env.setenv(f"CTU_{color.upper()}_CONTAINER", container.get_wrapped_container().id)
            env.setenv(f"CTU_{color.upper()}_PASSWORD", container.password)
            driver = stack.enter_context(container.get_driver())
            drivers[name] = driver
            dbid = driver.execute_query("CALL db.info() YIELD id RETURN id").records[0][0]
            with psycopg.connect(owner) as db:
                db.execute(
                    "INSERT INTO app.graph_targets(target,database_id) VALUES (%s,%s)",
                    (name, dbid),
                )
        yield owner, containers, drivers


def stage_and_verify(
    owner: str,
    web: TestClient,
    root: Path,
    drivers: dict[str, Driver],
    embedder: EmbeddingPort,
    manifest_hash: str,
    *,
    approve: bool = True,
    activate: bool = True,
) -> str:
    snapshot = uuid4()
    with psycopg.connect(owner) as db:
        db.execute("INSERT INTO app.data_snapshots VALUES (%s,%s)", (snapshot, manifest_hash))
        db.execute(
            """INSERT INTO app.build_settings(version,embedding) VALUES ('v1',%s)
               ON CONFLICT(singleton) DO UPDATE SET embedding=excluded.embedding""",
            (Jsonb(embedder.profile.model_dump()),),
        )
    login(web, "LEGAL_OFFICER")
    created = web.post("releases/jobs", json={"snapshot_id": str(snapshot)})
    assert created.status_code == 202, created.text
    job_id = UUID(created.json()["job_id"])
    dsn = worker_dsn(owner)
    assert worker.run_once(dsn, root, decode)
    assert worker.stage(dsn, root, decode, job_id, drivers, embedder)
    assert worker.verify_release(dsn, root, decode, job_id, drivers)
    verified = web.get(f"releases/jobs/{job_id}").json()
    assert verified["state"] == "Verified", verified
    release_id = str(verified["staging"]["release_id"])
    if approve:
        assert web.post(f"releases/{release_id}/approve").status_code == 200
    if activate:
        login(web, "ADMIN")
        assert web.post(f"releases/{release_id}/activate").status_code == 200
    return release_id


def make_client(
    owner: str,
    *,
    model: ChatModelPort | None,
    embeddings: EmbeddingPort | None,
    graphs: dict[str, Driver] | None,
    message_key: bytes | None = None,
    session_key: bytes | None = None,
    **kwargs: Any,
) -> TestClient:

    app = create_app(
        make_conninfo(owner, user="ctu_api", password=API_PASSWORD),
        message_key=message_key if message_key is not None else token_bytes(32),
        session_key=session_key if session_key is not None else token_bytes(32),
        model=model,
        embeddings=embeddings,
        graphs=graphs,
        limits=Limits(ip_limit=1000, account_limit=1000),
        **kwargs,
    )
    return TestClient(
        app, base_url=ORIGIN + "/api/v1/", headers={"Origin": ORIGIN, "X-CTU-Client": "web"}
    )


def put(root: Path, text: str) -> str:
    data = text.encode("utf-8")
    digest = sha256(data).hexdigest()
    (root / digest).write_bytes(data)
    return digest


def login_account(web: TestClient, email: str, password: str = PASSWORD) -> dict[str, Any]:
    resp = web.post("auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    web.headers["Authorization"] = "Bearer " + resp.json()["access_token"]
    terms = web.post("me/terms", json={"accepted": True})
    assert terms.status_code == 200, terms.text
    return dict(terms.json())


def parse_sse(text: str) -> list[dict[str, Any]]:
    return [json.loads(line[6:]) for line in text.splitlines() if line.startswith("data: ")]


def ask_with_history(
    web: TestClient, question: str
) -> tuple[str, str, list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
    cid = web.post("conversations", json={}, headers={"Idempotency-Key": str(uuid4())}).json()[
        "conversation_id"
    ]
    sent = web.post(
        f"conversations/{cid}/messages",
        headers={"Idempotency-Key": str(uuid4())},
        json={"question": question},
    )
    assert sent.status_code == 202, sent.text
    run_id = sent.json()["run_id"]
    stream = web.get(f"runs/{run_id}/events")
    assert stream.status_code == 200, stream.text
    messages = web.get(f"conversations/{cid}/messages")
    assert messages.status_code == 200, messages.text
    run_info = web.get(f"runs/{run_id}")
    assert run_info.status_code == 200, run_info.text
    return cid, run_id, parse_sse(stream.text), messages.json(), run_info.json()


def document(root: Path, number: int, text: str) -> dict[str, Any]:
    return {
        **record(number),
        "source_hash": put(root, text),
        "units": [{"text": text, "page": 1, "location": "Điều 1", "key": "a", "number": "1"}],
    }


def ask_and_read(
    web: TestClient, question: str
) -> tuple[str, list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
    return ask_with_history(web, question)[1:]


@pytest.fixture(scope="module")
def graph_infra() -> Iterator[tuple[str, dict[str, Driver]]]:
    with graph_stack() as (owner, _, drivers):
        yield owner, drivers
