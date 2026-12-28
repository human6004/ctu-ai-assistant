"""Seam 1 tests for Ticket 19: clarification, encrypted checkpoint, resume, target pin, and races."""

from __future__ import annotations

import asyncio
import json
import math
import socket
from collections.abc import Callable, Iterator, Sequence
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from datetime import date
from hashlib import sha256
from pathlib import Path
from secrets import token_bytes, token_urlsafe
from threading import Event
from time import sleep
from typing import Any, TypedDict
from uuid import UUID, uuid4

import psycopg
import pytest
from api.test_contact_guidance import seed_contacts
from fastapi.testclient import TestClient
from fixtures.builder import API_PASSWORD, BUILDER_PASSWORD, PASSWORD, login, worker_dsn
from fixtures.intake import decode
from langchain_core.runnables import RunnableConfig
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt
from neo4j import Driver
from psycopg import sql
from psycopg.conninfo import make_conninfo
from psycopg.types.json import Jsonb
from testcontainers.community.neo4j import Neo4jContainer
from testcontainers.community.postgres import PostgresContainer

from ctu_assistant import worker
from ctu_assistant.ai import memory
from ctu_assistant.ai.retrieval import BudgetConfig, RetrievalConfig
from ctu_assistant.api import create_app
from ctu_assistant.backend.limits import Limits
from ctu_assistant.bootstrap import install
from ctu_assistant.models import ChatMessage, EmbeddingProfile

TENURE_TEXT_V1 = (
    "Viên chức giảng dạy có thâm niên từ đủ 5 năm trở lên và không trong thời gian tập sự "
    "được hưởng phụ cấp thâm niên là 1.000.000 đồng mỗi tháng."
)
TENURE_TEXT_V2 = (
    "Viên chức giảng dạy có thâm niên từ đủ 5 năm trở lên và không trong thời gian tập sự "
    "được hưởng phụ cấp thâm niên là 1.500.000 đồng mỗi tháng theo bản mới."
)
TENURE_COND = "có thâm niên từ đủ 5 năm trở lên và không trong thời gian tập sự"
FREETEXT_TEXT = (
    "Giảng viên được Hội đồng khoa học đánh giá xuất sắc được thưởng hội đồng 1.800.000 đồng."
)
FREETEXT_COND = "được Hội đồng khoa học đánh giá xuất sắc"
TRANS_V1_TEXT = "Hồ sơ xét duyệt đề cương được cấp kinh phí 2.000.000 đồng theo quy định cũ."
TRANS_V2_TEXT = "Hồ sơ xét duyệt đề cương được cấp kinh phí 3.500.000 đồng theo quy định mới."
TRANS_CLAUSE_TEXT = (
    "Hồ sơ xét duyệt đề cương đã nộp trước ngày 01/04/2026 tiếp tục áp dụng mức kinh phí cũ "
    "đến hết tháng 6 năm 2026."
)
SIMPLE_TEXT_V1 = (
    "Quy định chung CTU bản 1: mức hỗ trợ in ấn giáo trình chuẩn là 200.000 đồng mỗi học kỳ."
)
SIMPLE_TEXT_V2 = (
    "Quy định chung CTU bản 2: mức hỗ trợ in ấn giáo trình chuẩn là 350.000 đồng mỗi học kỳ."
)
MISSING_REF_TEXT = (
    "Chế độ thanh toán công tác phí nước ngoài thực hiện theo quy định tại Thông tư 99/2026/TT-BTC."
)


class ControlledEmbeddings:
    def __init__(self, model_id: str = "trial-embed-19") -> None:
        self.profile = EmbeddingProfile.model_validate(
            {"model_id": model_id, "dimension": 6, "normalization": "l2"}
        )

    def _vector(self, text: str) -> list[float]:
        low = text.casefold()
        raw = [0.05, 0.05, 0.05, 0.05, 0.05, 0.05]
        if any(k in low for k in ("phụ cấp thâm niên", "thâm niên", "tập sự")):
            raw[0] = 1.0
        elif any(k in low for k in ("đề cương", "kinh phí", "2.000.000", "3.500.000")):
            raw[1] = 1.0
        elif any(k in low for k in ("thưởng hội đồng", "hội đồng khoa học")):
            raw[2] = 1.0
        elif any(k in low for k in ("in ấn giáo trình", "giáo trình chuẩn")):
            raw[3] = 1.0
        elif any(k in low for k in ("công tác phí nước ngoài", "99/2026/tt-btc")):
            raw[4] = 1.0
        else:
            raw[5] = 1.0
        norm = math.sqrt(sum(v * v for v in raw))
        return [v / norm for v in raw]

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [self._vector(t) for t in texts]


type StructuredHandler = Callable[[str, dict[str, Any]], object]


class ScriptedChatModel:
    profile = "trial-chat-19"

    def __init__(self, handler: StructuredHandler | None = None) -> None:
        self.calls: list[tuple[str, dict[str, Any]]] = []
        self.handler = handler

    async def generate(self, question: str, *, max_tokens: int) -> str:
        from ctu_assistant.ai.runtime import INTRO

        return INTRO

    async def structured(
        self,
        task: str,
        messages: Sequence[ChatMessage],
        schema: dict[str, Any],
        *,
        max_tokens: int,
    ) -> object:
        payload = json.loads(messages[1].content)
        self.calls.append((task, payload))
        if self.handler is None:
            raise AssertionError(f"Unexpected structured call: {task}")
        return self.handler(task, payload)


def put(root: Path, text: str) -> str:
    data = text.encode("utf-8")
    digest = sha256(data).hexdigest()
    (root / digest).write_bytes(data)
    return digest


def build_ticket19_snapshot(root: Path, *, variant: str = "v1") -> str:
    tenure_text = TENURE_TEXT_V1 if variant == "v1" else TENURE_TEXT_V2
    simple_text = SIMPLE_TEXT_V1 if variant == "v1" else SIMPLE_TEXT_V2
    ctu_pages = (tenure_text, FREETEXT_TEXT, simple_text, MISSING_REF_TEXT)
    tr_new_pages = (TRANS_V2_TEXT, TRANS_CLAUSE_TEXT)
    records: list[dict[str, Any]] = [
        {
            "key": "D_CTU",
            "kind": "Decision",
            "number": "01/2026/QĐ-ĐHCT",
            "title": f"Quy định chế độ phụ cấp CTU ({variant})",
            "issuer": "Trường Đại học Cần Thơ",
            "issued": "2026-01-01",
            "effective_from": "2026-01-02",
            "document_class": "ADMINISTRATIVE",
            "issuer_level": "UNIVERSITY",
            "issuer_scope": "CTU",
            "legal_rank": 10,
            "authority_verified": True,
            "organizations": [
                {
                    "key": "CTU",
                    "name": "Trường Đại học Cần Thơ",
                    "verified": True,
                    "is_general": True,
                    "source": "u-tenure",
                    "effective_from": "2025-01-01",
                },
                {
                    "key": "CNTT",
                    "name": "Khoa Công nghệ Thông tin",
                    "parent": "CTU",
                    "verified": True,
                    "source": "u-tenure",
                    "effective_from": "2025-01-01",
                },
            ],
            "units": [
                {
                    "text": tenure_text,
                    "page": 1,
                    "location": "Điều 6",
                    "key": "u-tenure",
                    "number": "6",
                    "kind": "ARTICLE",
                    "application": {
                        "verified": True,
                        "topic": "Phụ cấp thâm niên",
                        "organization": "CTU",
                        "subjects": {"occupation": "Giảng viên", "employment": "Viên chức"},
                        "condition": TENURE_COND,
                        "condition_expr": {
                            "exclude": {
                                "base": {"fact_key": "years_of_service", "op": "gte", "value": 5},
                                "exception": {
                                    "fact_key": "on_probation",
                                    "op": "eq",
                                    "value": True,
                                },
                            }
                        },
                        "norm_aspect": "tenure_allowance",
                        "norm_value": "1000000" if variant == "v1" else "1500000",
                    },
                },
                {
                    "text": FREETEXT_TEXT,
                    "page": 2,
                    "location": "Điều 7",
                    "key": "u-freetext",
                    "number": "7",
                    "kind": "ARTICLE",
                    "application": {
                        "verified": True,
                        "topic": "Thưởng hội đồng",
                        "organization": "CTU",
                        "subjects": {"occupation": "Giảng viên"},
                        "condition": FREETEXT_COND,
                        "norm_aspect": "council_bonus",
                        "norm_value": "1800000",
                    },
                },
                {
                    "text": simple_text,
                    "page": 3,
                    "location": "Điều 12",
                    "key": "u-print",
                    "number": "12",
                    "kind": "ARTICLE",
                    "application": {
                        "verified": True,
                        "topic": "In ấn giáo trình",
                        "organization": "CTU",
                        "norm_aspect": "print_cap",
                        "norm_value": "200000" if variant == "v1" else "350000",
                    },
                },
                {
                    "text": MISSING_REF_TEXT,
                    "page": 4,
                    "location": "Điều 15",
                    "key": "u-missing-ref",
                    "number": "15",
                    "kind": "ARTICLE",
                },
            ],
            "relations": [
                {
                    "source_label": "Dẫn chiếu điều khoản",
                    "source": "u-missing-ref",
                    "target": "EXT_TT99",
                    "location": "Điều 1",
                    "external_number": "99/2026/TT-BTC",
                    "external_title": "Thông tư hướng dẫn công tác phí nước ngoài",
                    "verified": True,
                }
            ],
            "method": "manual",
            "source_hash": put(root, "\f".join(ctu_pages)),
            "distribution": "all",
            "publish_metadata": True,
        },
        {
            "key": "D_TR",
            "kind": "Decision",
            "number": "16/2026/QĐ-ĐHCT",
            "title": "Quy định kinh phí xét duyệt đề cương",
            "issuer": "Trường Đại học Cần Thơ",
            "issued": "2026-01-01",
            "effective_from": "2026-01-02",
            "units": [
                {
                    "text": TRANS_V1_TEXT,
                    "page": 1,
                    "location": "Khoản 1 Điều 1",
                    "key": "dt-k1",
                    "number": "1",
                    "kind": "CLAUSE",
                }
            ],
            "method": "manual",
            "source_hash": put(root, TRANS_V1_TEXT),
            "distribution": "all",
            "publish_metadata": True,
        },
        {
            "key": "D_TR_NEW",
            "kind": "Decision",
            "number": "17/2026/QĐ-ĐHCT",
            "title": "Quyết định nâng mức kinh phí đề cương có điều khoản chuyển tiếp",
            "issuer": "Trường Đại học Cần Thơ",
            "issued": "2026-03-20",
            "effective_from": "2026-04-01",
            "units": [
                {
                    "text": TRANS_V2_TEXT,
                    "page": 1,
                    "location": "Khoản 1 Điều 1",
                    "key": "dt-k1-v2",
                    "number": "1",
                    "kind": "CLAUSE",
                    "amends": {
                        "document": "D_TR",
                        "unit": "dt-k1",
                        "verified": True,
                        "effect": "REPLACE",
                    },
                },
                {
                    "text": TRANS_CLAUSE_TEXT,
                    "page": 2,
                    "location": "Khoản 2 Điều 10",
                    "key": "dt-trans",
                    "number": "2",
                    "kind": "CLAUSE",
                },
            ],
            "relations": [
                {
                    "source_label": "Chuyển tiếp",
                    "source": "dt-trans",
                    "target": "D_TR",
                    "unit": "dt-k1",
                    "before": "2026-04-01",
                    "effective_from": "2026-04-01",
                    "effective_to": "2026-07-01",
                    "verified": True,
                }
            ],
            "method": "manual",
            "source_hash": put(root, "\f".join(tr_new_pages)),
            "distribution": "all",
            "publish_metadata": True,
        },
    ]
    return put(root, json.dumps({"version": "v1", "records": records}, ensure_ascii=False))


def parse_sse_with_ids(text: str) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for block in text.replace("\r\n", "\n").split("\n\n"):
        if not block or block.startswith(":"):
            continue
        parsed_lines = dict(line.split(": ", 1) for line in block.splitlines())
        payload: dict[str, Any] = {
            "event": parsed_lines["event"],
            **json.loads(parsed_lines["data"]),
        }
        if "id" in parsed_lines:
            payload["id"] = int(parsed_lines["id"])
        items.append(payload)
    return items


def login_account(web: TestClient, email: str, password: str = PASSWORD) -> dict[str, Any]:
    resp = web.post("auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    web.headers["Authorization"] = "Bearer " + resp.json()["access_token"]
    terms = web.post("me/terms", json={"accepted": True})
    assert terms.status_code == 200, terms.text
    return dict(terms.json())


def make_client(
    owner: str,
    *,
    message_key: bytes,
    session_key: bytes,
    model: ScriptedChatModel | None,
    embeddings: ControlledEmbeddings | None,
    graphs: dict[str, Driver] | None,
    clock: Callable[[], date] | None = None,
    budget_config: BudgetConfig | None = None,
    retrieval_config: RetrievalConfig | None = None,
    clarify_timeout: float = 30.0,
    concurrency: int = 1,
) -> TestClient:
    origin = "https://localhost:8443"
    app = create_app(
        make_conninfo(owner, user="ctu_api", password=API_PASSWORD),
        message_key=message_key,
        session_key=session_key,
        model=model,
        embeddings=embeddings,
        graphs=graphs,
        clock=clock,
        budget_config=budget_config,
        retrieval_config=retrieval_config,
        clarify_timeout=clarify_timeout,
        concurrency=concurrency,
        limits=Limits(ip_limit=1000, account_limit=1000),
    )
    return TestClient(
        app, base_url=origin + "/api/v1/", headers={"Origin": origin, "X-CTU-Client": "web"}
    )


def test_encrypted_postgres_checkpointer_roundtrip_and_zero_plaintext() -> None:
    password = token_urlsafe(24)
    api_password = token_urlsafe(24)
    message_key = token_bytes(32)
    secret_question = "BÍ_MẬT_CÂU_HỎI_" + token_urlsafe(12)
    secret_reply = "BÍ_MẬT_TRẢ_LỜI_" + token_urlsafe(12)
    secret_fact = "BÍ_MẬT_ĐƠN_VỊ_" + token_urlsafe(12)

    with PostgresContainer("postgres:17.11-bookworm", dbname="ctu", driver=None) as pg:
        owner_dsn = pg.get_connection_url()
        install(owner_dsn, api_password, "admin@example.org", password)
        install(owner_dsn, api_password, "admin@example.org", password)
        api_dsn = make_conninfo(owner_dsn, user="ctu_api", password=api_password)

        class DemoState(TypedDict, total=False):
            question: str
            reply: str
            facts: dict[str, str]

        def pause(state: DemoState) -> DemoState:
            ans = interrupt({"prompt": secret_question, "missing": ["years_of_service"]})
            return {"reply": str(ans), "facts": {"unit": secret_fact}}

        builder = StateGraph(DemoState)
        builder.add_node("pause", pause)
        builder.add_edge(START, "pause")
        builder.add_edge("pause", END)

        thread_id = str(uuid4())
        cfg: RunnableConfig = {"configurable": {"thread_id": thread_id}}

        async def exercise() -> tuple[list[Any], list[Any]]:
            async with memory.open_checkpointer(api_dsn, message_key=message_key) as checkpointer:
                graph = builder.compile(checkpointer=checkpointer)
                wave1: list[Any] = [
                    ev
                    async for ev in graph.astream(
                        {"question": secret_question, "facts": {"unit": secret_fact}},
                        cfg,
                        stream_mode=["updates"],
                    )
                ]
                assert await checkpointer.aget_tuple(cfg) is not None
                resume_cmd: Command[Any] = Command(resume=secret_reply)
                wave2: list[Any] = [
                    ev
                    async for ev in graph.astream(
                        resume_cmd,
                        cfg,
                        stream_mode=["updates"],
                    )
                ]
                return wave1, wave2

        wave1, wave2 = asyncio.run(exercise())
        assert any("__interrupt__" in chunk for _, chunk in wave1)
        assert any(
            isinstance(chunk, dict) and chunk.get("pause", {}).get("reply") == secret_reply
            for _, chunk in wave2
        )

        with psycopg.connect(owner_dsn) as db:
            checkpoints = db.execute(
                "SELECT thread_id, checkpoint, metadata FROM ai.checkpoints WHERE thread_id=%s",
                (thread_id,),
            ).fetchall()
            blobs = db.execute(
                "SELECT channel, type, blob FROM ai.checkpoint_blobs WHERE thread_id=%s",
                (thread_id,),
            ).fetchall()
            writes = db.execute(
                "SELECT channel, type, blob FROM ai.checkpoint_writes WHERE thread_id=%s",
                (thread_id,),
            ).fetchall()

        assert checkpoints and blobs and writes
        assert all(row[0] == thread_id for row in checkpoints)
        assert all(not (row[1].get("channel_values") or {}) for row in checkpoints)
        assert all(row[1].endswith("+aesgcm") for row in blobs if row[1] != "empty")
        assert all(row[1].endswith("+aesgcm") for row in writes if row[1] not in (None, "empty"))
        for secret in (secret_question, secret_reply, secret_fact):
            raw = secret.encode("utf-8")
            assert all(
                secret not in str(row[1]) and secret not in str(row[2]) for row in checkpoints
            )
            assert all(row[2] is None or raw not in bytes(row[2]) for row in blobs)
            assert all(row[2] is None or raw not in bytes(row[2]) for row in writes)


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


@pytest.fixture(scope="module")
def dual_infra() -> Iterator[
    tuple[str, dict[str, Neo4jContainer], dict[str, Driver], bytes, bytes]
]:
    message_key = token_bytes(32)
    session_key = token_bytes(32)
    with ExitStack() as stack:
        env = stack.enter_context(pytest.MonkeyPatch.context())
        env.setenv("CTU_GRAPH_CONTROL", str(Path("src/ctu_assistant/graph/control.py").resolve()))
        pg = stack.enter_context(PostgresContainer("postgres:17.11-bookworm", driver=None))
        owner = pg.get_connection_url()
        install(owner, API_PASSWORD, "admin@example.org", PASSWORD)
        with psycopg.connect(owner) as db:
            verifier = db.pgconn.encrypt_password(BUILDER_PASSWORD.encode(), b"ctu_builder")
            db.execute(
                sql.SQL("ALTER ROLE ctu_builder LOGIN PASSWORD {}").format(verifier.decode())
            )
            db.execute(
                """INSERT INTO app.users (email, password_hash, role)
                   SELECT 'legal_officer@example.org', password_hash, 'LEGAL_OFFICER'
                   FROM app.users WHERE role='ADMIN'"""
            )
        containers: dict[str, Neo4jContainer] = {}
        drivers: dict[str, Driver] = {}
        for color in ("blue", "green"):
            name = f"neo4j-{color}"
            container = Neo4jContainer("neo4j:5.26-community", password="ctu" + token_urlsafe(24))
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
                    "INSERT INTO app.graph_targets(target,database_id) VALUES (%s,%s)", (name, dbid)
                )
        yield owner, containers, drivers, message_key, session_key


def build_and_approve_release(
    owner: str,
    web: TestClient,
    root: Path,
    drivers: dict[str, Driver],
    embedder: ControlledEmbeddings,
    *,
    variant: str,
) -> tuple[str, str]:
    manifest_hash = build_ticket19_snapshot(root, variant=variant)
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
    assert web.post(f"releases/{release_id}/approve").status_code == 200
    return release_id, str(snapshot)


@pytest.fixture(scope="module")
def seeded_dual_releases(
    dual_infra: tuple[str, dict[str, Neo4jContainer], dict[str, Driver], bytes, bytes],
    tmp_path_factory: pytest.TempPathFactory,
) -> dict[str, Any]:
    owner, _, drivers, message_key, session_key = dual_infra
    root = tmp_path_factory.mktemp("ticket19-releases")
    embedder = ControlledEmbeddings()
    with make_client(
        owner,
        message_key=message_key,
        session_key=session_key,
        model=None,
        embeddings=embedder,
        graphs=drivers,
    ) as web:
        rel1, snap1 = build_and_approve_release(owner, web, root, drivers, embedder, variant="v1")
        login(web, "ADMIN")
        assert web.post(f"releases/{rel1}/activate").status_code == 200
        rel2, snap2 = build_and_approve_release(owner, web, root, drivers, embedder, variant="v2")
        login(web, "ADMIN")
        unit_id: str | None = None
        for email, position in (
            ("user_a@example.org", "Viên chức giảng dạy"),
            ("user_b@example.org", "Viên chức giảng dạy"),
        ):
            payload: dict[str, Any] = {
                "email": email,
                "password": PASSWORD,
                "role": "USER",
                "position": position,
            }
            if unit_id is None:
                payload["unit_name"] = "Khoa Công nghệ Thông tin"
            else:
                payload["unit_id"] = unit_id
            r = web.post("admin/users", json=payload)
            assert r.status_code == 201, r.text
            if unit_id is None:
                unit_id = str(r.json()["unit"]["id"])
    return {
        "rel1": rel1,
        "rel2": rel2,
        "snap1": snap1,
        "snap2": snap2,
        "embedder": embedder,
    }


def make_qa_handler(*, wrong_first_tenure: bool = False) -> StructuredHandler:
    attempts = {"tenure": 0}

    def handle(task: str, payload: dict[str, Any]) -> object:
        if task == "rewrite":
            return {"question": None}
        if task == "router":
            return {
                "intents": ["entitlement_condition"],
                "complexity": "simple",
                "out_of_scope": False,
            }
        if task == "answer":
            evs = payload["evidence"]
            if not evs:
                return {
                    "gaps": [
                        {
                            "gap_id": "g1",
                            "description": "Thiếu văn bản",
                            "source_gap": "missing_data",
                        }
                    ]
                }
            # Missing external document case: emit gap only, NEVER ask user.
            if any("99/2026/TT-BTC" in e["quote"] for e in evs):
                return {
                    "gaps": [
                        {
                            "gap_id": "g-ext",
                            "description": "Thiếu Thông tư 99/2026/TT-BTC",
                            "source_gap": "missing_data",
                        }
                    ]
                }
            first = evs[0]
            if "thâm niên" in first["quote"].casefold():
                if payload.get("user_facts"):
                    attempts["tenure"] += 1
                if wrong_first_tenure and attempts["tenure"] == 1:
                    # Deliberately wrong amount -> H1 MUST reject before emitting answer.delta!
                    return {
                        "claims": [
                            {
                                "claim_id": "c1",
                                "text": "Phụ cấp thâm niên là 9.999.999 đồng mỗi tháng.",
                                "evidence_refs": [first["version_id"]],
                            }
                        ]
                    }
                return {
                    "claims": [
                        {
                            "claim_id": "c1",
                            "text": first["quote"],
                            "evidence_refs": [first["version_id"]],
                        }
                    ]
                }
            if len(evs) >= 2 and any(
                "chuyển tiếp" in (e.get("temporal_note") or "").casefold() for e in evs
            ):
                return {
                    "claims": [
                        {
                            "claim_id": "c1",
                            "text": evs[0]["quote"],
                            "evidence_refs": [evs[0]["version_id"]],
                        },
                        {
                            "claim_id": "c2",
                            "text": evs[1]["quote"],
                            "evidence_refs": [evs[1]["version_id"]],
                        },
                    ]
                }
            return {
                "claims": [
                    {
                        "claim_id": "c1",
                        "text": first["quote"],
                        "evidence_refs": [first["version_id"]],
                    }
                ]
            }
        if task == "verifier":
            return {
                "verdicts": [
                    {"claim_id": c["claim_id"], "support_status": "SUPPORTED"}
                    for c in payload["claims"]
                ]
            }
        raise AssertionError((task, payload))

    return handle


def test_ac1_ac3_clarify_resume_h1_event_ids_transition_and_limit(
    dual_infra: tuple[str, dict[str, Neo4jContainer], dict[str, Driver], bytes, bytes],
    seeded_dual_releases: dict[str, Any],
) -> None:
    owner, _, drivers, message_key, session_key = dual_infra
    rel1 = seeded_dual_releases["rel1"]
    embedder = seeded_dual_releases["embedder"]
    model = ScriptedChatModel(make_qa_handler(wrong_first_tenure=True))

    with make_client(
        owner,
        message_key=message_key,
        session_key=session_key,
        model=model,
        embeddings=embedder,
        graphs=drivers,
        clock=lambda: date(2026, 5, 1),
        retrieval_config=RetrievalConfig(structured_conditions_enabled=True),
        budget_config=BudgetConfig(max_clarify_per_turn=1, max_regenerations=2),
    ) as web:
        login_account(web, "user_a@example.org")

        # 1. Already states tenure + not on probation -> NEVER clarifies, directly ANSWERED!
        cid_known = web.post(
            "conversations", json={}, headers={"Idempotency-Key": str(uuid4())}
        ).json()["conversation_id"]
        run_known = web.post(
            f"conversations/{cid_known}/messages",
            headers={"Idempotency-Key": str(uuid4())},
            json={
                "question": "Tôi có thâm niên 6 năm và đã hết tập sự thì hưởng phụ cấp thâm niên bao nhiêu?"
            },
        ).json()["run_id"]
        sse_known = parse_sse_with_ids(web.get(f"runs/{run_known}/events").text)
        assert all(e["event"] != "clarify" for e in sse_known), sse_known
        assert sse_known[-1]["status"] == "ANSWERED", sse_known

        # 2. Missing source document -> NEVER asks user to compensate for missing source!
        cid_miss = web.post(
            "conversations", json={}, headers={"Idempotency-Key": str(uuid4())}
        ).json()["conversation_id"]
        run_miss = web.post(
            f"conversations/{cid_miss}/messages",
            headers={"Idempotency-Key": str(uuid4())},
            json={
                "question": "Chế độ thanh toán công tác phí nước ngoài theo Thông tư 99/2026/TT-BTC là gì?"
            },
        ).json()["run_id"]
        sse_miss = parse_sse_with_ids(web.get(f"runs/{run_miss}/events").text)
        assert all(e["event"] != "clarify" for e in sse_miss)
        assert sse_miss[-1]["status"] == "ABSTAINED"
        assert sse_miss[-1]["abstain_reason"] == "missing_data"

        # 3. Missing tenure -> emits clarify with missing_facts & options, NO answer.delta, ends CLARIFY.
        before_run = len(model.calls)
        cid = web.post("conversations", json={}, headers={"Idempotency-Key": str(uuid4())}).json()[
            "conversation_id"
        ]
        run_id = web.post(
            f"conversations/{cid}/messages",
            headers={"Idempotency-Key": str(uuid4())},
            json={"question": "Mức phụ cấp thâm niên hiện nay là bao nhiêu?"},
        ).json()["run_id"]
        wave1 = parse_sse_with_ids(web.get(f"runs/{run_id}/events").text)
        clarify_ev = next(e for e in wave1 if e["event"] == "clarify")
        assert all(e["event"] != "answer.delta" for e in wave1)
        assert "years_of_service" in clarify_ev["missing_facts"]
        assert clarify_ev["options"]
        assert "1.000.000" not in clarify_ev["question"]
        assert wave1[-1]["event"] == "run.completed"
        assert wave1[-1]["status"] == "CLARIFY"
        assert wave1[-1]["abstain_reason"] == "missing_fact"
        clarify_id = clarify_ev["clarification_id"]
        wave1_last_id = wave1[-1]["id"]

        info1 = web.get(f"runs/{run_id}").json()
        assert info1["execution"] == "waiting_clarification"
        assert info1["status"] == "CLARIFY"
        assert info1["clarification_id"] == clarify_id
        assert info1["release_id"] == rel1

        # 4. Resume on SAME run_id & release -> IDs continue increasing, H1 rejects bad draft, ANSWERED!
        sleep(0.5)  # The run's latency includes the wait. Its inference budget does not.
        resumed = web.post(
            f"runs/{run_id}/clarification",
            json={
                "clarification_id": clarify_id,
                "answer": "Tôi có thâm niên 6 năm và đã hết tập sự",
            },
        )
        assert resumed.status_code == 202, resumed.text
        assert resumed.json()["run_id"] == run_id
        wave2 = parse_sse_with_ids(
            web.get(f"runs/{run_id}/events", headers={"Last-Event-ID": str(wave1_last_id)}).text
        )
        assert wave2[0]["id"] == wave1_last_id + 1
        assert [e["id"] for e in wave2 if "id" in e] == list(
            range(wave1_last_id + 1, wave1_last_id + 1 + len([e for e in wave2 if "id" in e]))
        )
        assert any(e["event"] == "progress" and e["stage"] == "understanding" for e in wave2)
        assert all("9.999.999" not in json.dumps(e) for e in wave2)
        assert wave2[-1]["event"] == "run.completed"
        assert wave2[-1]["status"] == "ANSWERED"
        info2 = web.get(f"runs/{run_id}").json()
        assert info2["first_progress_ms"] == info1["first_progress_ms"]
        assert info2["duration_ms"] >= info2["first_content_ms"] >= info1["duration_ms"] + 500
        end_trace = info2["trace"]
        assert end_trace["regenerations"] == 1
        assert end_trace["tool_calls"] > info1["trace"]["tool_calls"]
        assert end_trace["model_calls"] == len(model.calls) - before_run
        routed = [
            payload["question"] for task, payload in model.calls[before_run:] if task == "router"
        ]
        assert "6 năm" in routed[-1] and "đã hết tập sự" in routed[-1]

        msgs = web.get(f"conversations/{cid}/messages").json()
        assert [(m["role"], m["message_kind"]) for m in msgs] == [
            ("user", "question"),
            ("assistant", "clarify"),
            ("user", "clarification_reply"),
            ("assistant", "answer"),
        ]
        assert all(m["run_id"] == run_id for m in msgs)
        assert msgs[1]["clarification_id"] == msgs[2]["clarification_id"] == clarify_id
        assert "1.000.000" in msgs[3]["text"]
        assert msgs[3]["release_id"] == rel1

        greeting = web.post(
            f"conversations/{cid}/messages",
            headers={"Idempotency-Key": str(uuid4())},
            json={"question": "Xin chào"},
        ).json()["run_id"]
        web.get(f"runs/{greeting}/events")
        trace = web.get(f"runs/{greeting}").json()["trace"]
        assert trace["route_path"] == "meta"
        assert trace["allowlist_version"] is None and trace["fulltext_variant"] is None
        assert not trace["reranker_used"] and not trace["reranker_fallback"]

        # 5. TransitionRule missing filing date -> CLARIFY -> resume with date -> TRANSITION_APPLIED!
        cid_tr = web.post(
            "conversations", json={}, headers={"Idempotency-Key": str(uuid4())}
        ).json()["conversation_id"]
        run_tr = web.post(
            f"conversations/{cid_tr}/messages",
            headers={"Idempotency-Key": str(uuid4())},
            json={"question": "Mức kinh phí xét duyệt đề cương hiện nay là bao nhiêu?"},
        ).json()["run_id"]
        tr_w1 = parse_sse_with_ids(web.get(f"runs/{run_tr}/events").text)
        tr_cl = next(e for e in tr_w1 if e["event"] == "clarify")
        assert tr_cl["missing_facts"] == ["event_date"]
        assert "3.500.000" not in tr_cl["question"]
        tr_res = web.post(
            f"runs/{run_tr}/clarification",
            json={
                "clarification_id": tr_cl["clarification_id"],
                "answer": "Tôi nộp hồ sơ ngày 15/03/2026",
            },
        )
        assert tr_res.status_code == 202
        tr_w2 = parse_sse_with_ids(web.get(f"runs/{run_tr}/events").text)
        assert tr_w2[0]["id"] > tr_w1[-1]["id"]
        assert tr_w2[-1]["status"] == "ANSWERED"
        tr_msgs = web.get(f"conversations/{cid_tr}/messages").json()
        assert "2.000.000" in tr_msgs[-1]["text"], tr_msgs[-1]
        assert "chuyển tiếp" in tr_msgs[-1]["text"].casefold(), tr_msgs[-1]

        # 6. Exhausted clarification limit (max_clarify_per_turn=1): vague answer -> NO second wait loop!
        seed_contacts(owner, rel1, "CNTT", topics=("đào tạo",))
        cid_lim = web.post(
            "conversations", json={}, headers={"Idempotency-Key": str(uuid4())}
        ).json()["conversation_id"]
        run_lim = web.post(
            f"conversations/{cid_lim}/messages",
            headers={"Idempotency-Key": str(uuid4())},
            json={"question": "Mức phụ cấp thâm niên hiện nay là bao nhiêu?"},
        ).json()["run_id"]
        lim_w1 = parse_sse_with_ids(web.get(f"runs/{run_lim}/events").text)
        lim_cl = next(e for e in lim_w1 if e["event"] == "clarify")
        assert (
            web.post(
                f"runs/{run_lim}/clarification",
                json={
                    "clarification_id": lim_cl["clarification_id"],
                    "answer": "Tôi không nhớ rõ, cần hỏi thêm về đào tạo",
                },
            ).status_code
            == 202
        )
        lim_w2 = parse_sse_with_ids(web.get(f"runs/{run_lim}/events").text)
        assert all(e["event"] != "clarify" for e in lim_w2)
        assert lim_w2[-1]["status"] == "ABSTAINED"
        assert lim_w2[-1]["contact_guidance"]["kind"] == "suggested"
        assert lim_w2[-1]["contact_guidance"]["units"][0]["org_id"] == "CNTT"
        assert web.get(f"runs/{run_lim}").json()["execution"] == "completed"


def test_cancel_during_admission_skips_model(
    dual_infra: tuple[str, dict[str, Neo4jContainer], dict[str, Driver], bytes, bytes],
    seeded_dual_releases: dict[str, Any],
) -> None:
    owner, _, drivers, message_key, session_key = dual_infra
    model = ScriptedChatModel(make_qa_handler())
    entered, proceed = Event(), Event()
    execute = psycopg.Connection.execute

    def delay_read(conn: Any, query: Any, *args: Any, **kwargs: Any) -> Any:
        result = execute(conn, query, *args, **kwargs)
        if "r.last_event_id > 0" in str(query):
            entered.set()
            assert proceed.wait(10)
        return result

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(psycopg.Connection, "execute", delay_read)
        with make_client(
            owner,
            message_key=message_key,
            session_key=session_key,
            model=model,
            embeddings=seeded_dual_releases["embedder"],
            graphs=drivers,
        ) as web:
            login_account(web, "user_a@example.org")
            cid = web.post(
                "conversations", json={}, headers={"Idempotency-Key": str(uuid4())}
            ).json()["conversation_id"]
            run = web.post(
                f"conversations/{cid}/messages",
                headers={"Idempotency-Key": str(uuid4())},
                json={"question": "Mức phụ cấp thâm niên hiện nay là bao nhiêu?"},
            ).json()["run_id"]
            try:
                assert entered.wait(10)
                assert web.post(f"runs/{run}/cancel").json()["execution"] == "cancelled"
            finally:
                proceed.set()
    assert not model.calls


def test_queued_question_cannot_replace_the_waiting_checkpoint(
    dual_infra: tuple[str, dict[str, Neo4jContainer], dict[str, Driver], bytes, bytes],
    seeded_dual_releases: dict[str, Any],
) -> None:
    owner, _, drivers, message_key, session_key = dual_infra
    entered, proceed = Event(), Event()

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

    with make_client(
        owner,
        message_key=message_key,
        session_key=session_key,
        model=PausedModel(make_qa_handler()),
        embeddings=seeded_dual_releases["embedder"],
        graphs=drivers,
        clock=lambda: date(2026, 3, 15),
        retrieval_config=RetrievalConfig(structured_conditions_enabled=True),
    ) as web:
        login_account(web, "user_a@example.org")
        cid = web.post("conversations", json={}, headers={"Idempotency-Key": str(uuid4())}).json()[
            "conversation_id"
        ]

        def ask(question: str) -> str:
            return str(
                web.post(
                    f"conversations/{cid}/messages",
                    headers={"Idempotency-Key": str(uuid4())},
                    json={"question": question},
                ).json()["run_id"]
            )

        first = ask("Mức phụ cấp thâm niên hiện nay là bao nhiêu?")
        try:
            assert entered.wait(10)
            second = ask("Mức hỗ trợ in ấn giáo trình chuẩn hiện nay là bao nhiêu?")
        finally:
            proceed.set()
        events = parse_sse_with_ids(web.get(f"runs/{first}/events").text)
        prompt = next(e for e in events if e["event"] == "clarify")
        queued = parse_sse_with_ids(web.get(f"runs/{second}/events").text)
        assert queued[-1]["status"] == "UNAVAILABLE"
        resumed = web.post(
            f"runs/{first}/clarification",
            json={"clarification_id": prompt["clarification_id"], "answer": "6 năm, đã hết tập sự"},
        )
        assert resumed.status_code == 202
        assert parse_sse_with_ids(web.get(f"runs/{first}/events").text)[-1]["status"] == "ANSWERED"
        follow = ask("Mức phụ cấp thâm niên hiện nay là bao nhiêu?")
        continued = parse_sse_with_ids(web.get(f"runs/{follow}/events").text)
        assert continued[-1]["status"] == "ANSWERED", continued[-1]
        assert "6 năm" in str(continued) and "1.000.000" in str(continued)


@pytest.mark.parametrize(
    ("partial", "missing", "final"),
    [
        ("Tôi có thâm niên 6 năm", "on_probation", "Đã hết tập sự"),
        ("Thâm niên dưới 10 năm, đã hết tập sự", "years_of_service", "6 năm"),
    ],
)
def test_ac4_rejects_other_account_forged_state_stale_duplicate_and_thread_conflict(
    dual_infra: tuple[str, dict[str, Neo4jContainer], dict[str, Driver], bytes, bytes],
    seeded_dual_releases: dict[str, Any],
    partial: str,
    missing: str,
    final: str,
) -> None:
    owner, _, drivers, message_key, session_key = dual_infra
    embedder = seeded_dual_releases["embedder"]
    model = ScriptedChatModel(make_qa_handler())

    with (
        make_client(
            owner,
            message_key=message_key,
            session_key=session_key,
            model=model,
            embeddings=embedder,
            graphs=drivers,
            clock=lambda: date(2026, 3, 15),
            retrieval_config=RetrievalConfig(structured_conditions_enabled=True),
            budget_config=BudgetConfig(max_clarify_per_turn=2, max_tool_calls=32),
        ) as client_a,
        make_client(
            owner,
            message_key=message_key,
            session_key=session_key,
            model=model,
            embeddings=embedder,
            graphs=drivers,
            clock=lambda: date(2026, 3, 15),
            retrieval_config=RetrievalConfig(structured_conditions_enabled=True),
            budget_config=BudgetConfig(max_clarify_per_turn=2, max_tool_calls=32),
        ) as client_b,
    ):
        login_account(client_a, "user_a@example.org")
        login_account(client_b, "user_b@example.org")

        cid = client_a.post(
            "conversations", json={}, headers={"Idempotency-Key": str(uuid4())}
        ).json()["conversation_id"]
        run_id = client_a.post(
            f"conversations/{cid}/messages",
            headers={"Idempotency-Key": str(uuid4())},
            json={"question": "Mức phụ cấp thâm niên hiện nay là bao nhiêu?"},
        ).json()["run_id"]
        wave1 = parse_sse_with_ids(client_a.get(f"runs/{run_id}/events").text)
        cl1 = next(e for e in wave1 if e["event"] == "clarify")["clarification_id"]
        assert (
            client_a.post(
                f"runs/{run_id}/cancel", params={"clarification_id": "not-an-id"}
            ).status_code
            == 422
        )

        # 1. Other account rejected with 404.
        assert (
            client_b.post(
                f"runs/{run_id}/clarification",
                json={"clarification_id": cl1, "answer": "6 năm, hết tập sự"},
            ).status_code
            == 404
        )
        # 2. Forged state / extra fields rejected with 422.
        for bad_field in ("state", "user_facts", "user_context", "release_id", "thread_id"):
            assert (
                client_a.post(
                    f"runs/{run_id}/clarification",
                    json={
                        "clarification_id": cl1,
                        "answer": "6 năm",
                        bad_field: {"years_of_service": 10},
                    },
                ).status_code
                == 422
            )
        # 3. Wrong/stale clarification_id rejected with 409.
        assert (
            client_a.post(
                f"runs/{run_id}/clarification",
                json={"clarification_id": "999999", "answer": "6 năm"},
            ).status_code
            == 409
        )
        # 4. New question on SAME thread while waiting -> 409 conflict!
        conflict = client_a.post(
            f"conversations/{cid}/messages",
            headers={"Idempotency-Key": str(uuid4())},
            json={"question": "Mức hỗ trợ in ấn giáo trình?"},
        )
        assert conflict.status_code == 409

        # 5. Round 2 asks only for the fact still unresolved.
        #    Fire TWO concurrent identical resume requests: strictly ONE gets 202, other gets 409!
        with ThreadPoolExecutor(max_workers=2) as pool:
            f1 = pool.submit(
                client_a.post,
                f"runs/{run_id}/clarification",
                json={"clarification_id": cl1, "answer": partial},
            )
            f2 = pool.submit(
                client_a.post,
                f"runs/{run_id}/clarification",
                json={"clarification_id": cl1, "answer": partial},
            )
            codes = sorted([f1.result().status_code, f2.result().status_code])
        assert codes == [202, 409]
        wave2 = parse_sse_with_ids(client_a.get(f"runs/{run_id}/events").text)
        assert wave2[-1].get("status") == "CLARIFY", wave2[-1]
        cl2_ev = next(e for e in wave2 if e["event"] == "clarify")
        assert cl2_ev["missing_facts"] == [missing]
        cl2 = cl2_ev["clarification_id"]
        assert int(cl2) > int(cl1)

        # 6. Stale round-1 clarification_id rejected while round 2 is active -> 409!
        assert (
            client_a.post(f"runs/{run_id}/cancel", params={"clarification_id": cl1}).status_code
            == 409
        )
        assert client_a.get(f"runs/{run_id}").json()["clarification_id"] == cl2
        assert (
            client_a.post(
                f"runs/{run_id}/clarification",
                json={"clarification_id": cl1, "answer": "Đã hết tập sự"},
            ).status_code
            == 409
        )
        # 7. Valid round-2 answer completes the run cleanly, duplicate after completion rejected 409.
        assert (
            client_a.post(
                f"runs/{run_id}/clarification",
                json={"clarification_id": cl2, "answer": final},
            ).status_code
            == 202
        )
        wave3 = parse_sse_with_ids(client_a.get(f"runs/{run_id}/events").text)
        assert wave3[-1]["status"] == "ANSWERED"
        stale = client_a.get(
            f"runs/{run_id}/events", headers={"Last-Event-ID": str(wave1[-1]["id"])}
        )
        assert stale.status_code == 410
        assert (
            client_a.post(
                f"runs/{run_id}/clarification",
                json={"clarification_id": cl2, "answer": "Đã hết tập sự"},
            ).status_code
            == 409
        )


def start_wait(web: TestClient) -> tuple[str, str]:
    cid = web.post("conversations", json={}, headers={"Idempotency-Key": str(uuid4())}).json()[
        "conversation_id"
    ]
    run = web.post(
        f"conversations/{cid}/messages",
        headers={"Idempotency-Key": str(uuid4())},
        json={"question": "Mức phụ cấp thâm niên hiện nay là bao nhiêu?"},
    ).json()["run_id"]
    events = parse_sse_with_ids(web.get(f"runs/{run}/events").text)
    assert events[-1]["status"] == "CLARIFY"
    return run, next(e["clarification_id"] for e in events if e["event"] == "clarify")


@pytest.mark.parametrize("action", ["cancel", "clarification"])
def test_resume_blocked_until_after_deadline(
    dual_infra: tuple[str, dict[str, Neo4jContainer], dict[str, Driver], bytes, bytes],
    seeded_dual_releases: dict[str, Any],
    action: str,
) -> None:
    owner, _, drivers, message_key, session_key = dual_infra
    with make_client(
        owner,
        message_key=message_key,
        session_key=session_key,
        model=ScriptedChatModel(make_qa_handler()),
        embeddings=seeded_dual_releases["embedder"],
        graphs=drivers,
        clock=lambda: date(2026, 3, 15),
        clarify_timeout=2,
        retrieval_config=RetrievalConfig(structured_conditions_enabled=True),
    ) as web:
        login_account(web, "user_a@example.org")
        run, prompt = start_wait(web)
        with psycopg.connect(owner) as db, ThreadPoolExecutor(max_workers=1) as pool:
            db.execute("SELECT 1 FROM app.runs WHERE run_id=%s FOR UPDATE", (run,))
            body = {"clarification_id": prompt, "answer": "6 năm, đã hết tập sự"}
            command = pool.submit(
                web.post, f"runs/{run}/{action}", json=body if action == "clarification" else None
            )
            sleep(2.3)
            db.rollback()
            assert command.result().status_code == (409 if action == "clarification" else 200)
        assert web.get(f"runs/{run}").json()["execution"] == "expired"


def test_previous_wave_cannot_release_a_cancelled_reader(
    dual_infra: tuple[str, dict[str, Neo4jContainer], dict[str, Driver], bytes, bytes],
    seeded_dual_releases: dict[str, Any],
) -> None:
    owner, _, drivers, message_key, session_key = dual_infra
    resume_started, finish = Event(), Event()
    previous, unblock, released = Event(), Event(), Event()
    execute = psycopg.Connection.execute

    def delay_cleanup(conn: Any, query: Any, *args: Any, **kwargs: Any) -> Any:
        if "SET draining=false WHERE run_id" in str(query) and not unblock.is_set():
            previous.set()
            assert unblock.wait(15)
            result = execute(conn, query, *args, **kwargs)
            released.set()
            return result
        return execute(conn, query, *args, **kwargs)

    class DrainingModel(ScriptedChatModel):
        async def structured(
            self,
            task: str,
            messages: Sequence[ChatMessage],
            schema: dict[str, Any],
            *,
            max_tokens: int,
        ) -> object:
            if task == "router" and self.calls:
                resume_started.set()
                try:
                    await asyncio.sleep(30)
                finally:
                    await asyncio.to_thread(finish.wait, 10)
            return await super().structured(task, messages, schema, max_tokens=max_tokens)

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(psycopg.Connection, "execute", delay_cleanup)
        with make_client(
            owner,
            message_key=message_key,
            session_key=session_key,
            model=DrainingModel(make_qa_handler()),
            embeddings=seeded_dual_releases["embedder"],
            graphs=drivers,
            clock=lambda: date(2026, 3, 15),
            retrieval_config=RetrievalConfig(structured_conditions_enabled=True),
        ) as web:
            try:
                login_account(web, "user_a@example.org")
                run, prompt = start_wait(web)
                previous.wait(1)
                assert (
                    web.post(
                        f"runs/{run}/clarification",
                        json={"clarification_id": prompt, "answer": "6 năm"},
                    ).status_code
                    == 202
                )
                assert resume_started.wait(5)
                assert web.post(f"runs/{run}/cancel").json()["execution"] == "cancelled"
                unblock.set()
                if previous.is_set():
                    assert released.wait(3)
                with psycopg.connect(owner) as db:
                    assert db.execute(
                        "SELECT draining FROM app.runs WHERE run_id=%s FOR UPDATE", (run,)
                    ).fetchone() == (True,)
            finally:
                unblock.set()
                finish.set()


def test_foreign_reads_do_not_lock_overdue_runs(
    dual_infra: tuple[str, dict[str, Neo4jContainer], dict[str, Driver], bytes, bytes],
    seeded_dual_releases: dict[str, Any],
) -> None:
    owner, _, drivers, message_key, session_key = dual_infra
    with make_client(
        owner,
        message_key=message_key,
        session_key=session_key,
        model=ScriptedChatModel(make_qa_handler()),
        embeddings=seeded_dual_releases["embedder"],
        graphs=drivers,
        clock=lambda: date(2026, 3, 15),
        retrieval_config=RetrievalConfig(structured_conditions_enabled=True),
    ) as web:
        login_account(web, "user_a@example.org")
        run, _ = start_wait(web)
        cid = web.get("conversations").json()[0]["conversation_id"]
        login_account(web, "user_b@example.org")
        with psycopg.connect(owner) as db, ThreadPoolExecutor(max_workers=1) as pool:
            db.execute("UPDATE app.runs SET clarify_expires_at=now() WHERE run_id=%s", (run,))
            db.commit()
            db.execute("SELECT 1 FROM app.runs WHERE run_id=%s FOR UPDATE", (run,))
            try:
                assert pool.submit(web.get, f"runs/{run}").result(timeout=2).status_code == 404
                export = pool.submit(web.get, "me/conversations/export").result(timeout=2)
                assert export.is_success and cid not in export.text
                assert (
                    pool.submit(web.post, f"runs/{run}/cancel").result(timeout=2).status_code == 404
                )
            finally:
                db.rollback()
        login_account(web, "user_a@example.org")
        item = web.get("me/conversations/export", params={"conversation_id": cid}).json()[0]
        assert item["messages"][-1]["execution"] == "expired"
        assert item["messages"] == web.get(f"conversations/{cid}/messages").json()


def test_restart_expires_wait_without_a_client_read(
    dual_infra: tuple[str, dict[str, Neo4jContainer], dict[str, Driver], bytes, bytes],
    seeded_dual_releases: dict[str, Any],
) -> None:
    owner, _, drivers, message_key, session_key = dual_infra

    def client() -> TestClient:
        return make_client(
            owner,
            message_key=message_key,
            session_key=session_key,
            model=ScriptedChatModel(make_qa_handler()),
            embeddings=seeded_dual_releases["embedder"],
            graphs=drivers,
            clock=lambda: date(2026, 3, 15),
            clarify_timeout=3,
            retrieval_config=RetrievalConfig(structured_conditions_enabled=True),
        )

    with client() as web:
        login_account(web, "user_a@example.org")
        run, _ = start_wait(web)

    with client() as restarted:
        login_account(restarted, "user_a@example.org")
        assert restarted.get(f"runs/{run}").json()["execution"] == "waiting_clarification"
        sleep(3.5)
        # A read must not need to perform lazy expiry (which needs a row lock).
        with psycopg.connect(owner) as db, ThreadPoolExecutor(max_workers=1) as pool:
            db.execute("SELECT 1 FROM app.runs WHERE run_id=%s FOR UPDATE", (run,))
            try:
                result = pool.submit(restarted.get, f"runs/{run}").result(timeout=2)
                assert result.json()["execution"] == "expired"
            finally:
                db.rollback()


def wait_stopped(owner: str, containers: dict[str, Neo4jContainer], target: str) -> None:
    for _ in range(400):
        box = containers[target].get_wrapped_container()
        box.reload()
        if box.status != "running":
            # Docker exits just before stop_idle commits and releases the exclusive GraphLock.
            with psycopg.connect(owner) as db:
                db.execute("SELECT pg_advisory_xact_lock(707,hashtext(%s))", (target,))
            return
        sleep(0.1)
    pytest.fail(f"Idle target {target} still running")


def test_ac2_ac5_slot_release_target_pin_restart_recovery_cancel_expire_and_races(
    dual_infra: tuple[str, dict[str, Neo4jContainer], dict[str, Driver], bytes, bytes],
    seeded_dual_releases: dict[str, Any],
) -> None:
    owner, containers, drivers, message_key, session_key = dual_infra
    rel1 = seeded_dual_releases["rel1"]
    rel2 = seeded_dual_releases["rel2"]
    snap1 = seeded_dual_releases["snap1"]
    embedder = seeded_dual_releases["embedder"]
    model = ScriptedChatModel(make_qa_handler())

    # --- Phase A: Slot release, no idle-in-transaction, ADMIN switches release, API restarts ---
    with make_client(
        owner,
        message_key=message_key,
        session_key=session_key,
        model=model,
        embeddings=embedder,
        graphs=drivers,
        clock=lambda: date(2026, 3, 15),
        retrieval_config=RetrievalConfig(structured_conditions_enabled=True),
        clarify_timeout=30.0,
        concurrency=1,
    ) as app1:
        login_account(app1, "user_a@example.org")
        cid_a = app1.post(
            "conversations", json={}, headers={"Idempotency-Key": str(uuid4())}
        ).json()["conversation_id"]
        run_a = app1.post(
            f"conversations/{cid_a}/messages",
            headers={"Idempotency-Key": str(uuid4())},
            json={"question": "Mức phụ cấp thâm niên hiện nay là bao nhiêu?"},
        ).json()["run_id"]
        w1 = parse_sse_with_ids(app1.get(f"runs/{run_a}/events").text)
        cl_a = next(e for e in w1 if e["event"] == "clarify")["clarification_id"]
        w1_last_id = w1[-1]["id"]

        # Slot released (concurrency=1): another user completes immediately while Run A waits!
        login_account(app1, "user_b@example.org")
        cid_b = app1.post(
            "conversations", json={}, headers={"Idempotency-Key": str(uuid4())}
        ).json()["conversation_id"]
        run_b = app1.post(
            f"conversations/{cid_b}/messages",
            headers={"Idempotency-Key": str(uuid4())},
            json={"question": "Mức hỗ trợ in ấn giáo trình chuẩn hiện nay là bao nhiêu?"},
        ).json()["run_id"]
        assert parse_sse_with_ids(app1.get(f"runs/{run_b}/events").text)[-1]["status"] == "ANSWERED"

        # No open SQL transactions left idle while waiting for user clarification,
        # and encrypted LangGraph checkpoint stores zero plaintext for thread_id == cid_a.
        with psycopg.connect(owner) as db:
            idle_tx = db.execute(
                """SELECT count(*) FROM pg_stat_activity
                   WHERE usename='ctu_api' AND state LIKE 'idle in transaction%'"""
            ).fetchone()
            assert idle_tx == (0,)
            cp_rows = db.execute(
                "SELECT checkpoint, metadata FROM ai.checkpoints WHERE thread_id=%s", (cid_a,)
            ).fetchall()
            blob_rows = db.execute(
                "SELECT type, blob FROM ai.checkpoint_blobs WHERE thread_id=%s", (cid_a,)
            ).fetchall()
            write_rows = db.execute(
                "SELECT type, blob FROM ai.checkpoint_writes WHERE thread_id=%s", (cid_a,)
            ).fetchall()
            assert cp_rows and blob_rows and write_rows
            assert all(not (row[0].get("channel_values") or {}) for row in cp_rows)
            for probe in ("phụ cấp thâm niên", "years_of_service", "1.000.000"):
                raw_probe = probe.encode("utf-8")
                assert all(probe not in str(r[0]) and probe not in str(r[1]) for r in cp_rows)
                assert all(r[1] is None or raw_probe not in bytes(r[1]) for r in blob_rows)
                assert all(r[1] is None or raw_probe not in bytes(r[1]) for r in write_rows)

        # ADMIN activates Release 2 on neo4j-green while Run A is waiting on neo4j-blue!
        login(app1, "ADMIN")
        assert app1.post(f"releases/{rel2}/activate").status_code == 200
        # Builder CANNOT reclaim neo4j-blue and stop_idle CANNOT stop it while Run A waits!
        assert app1.post("releases/jobs", json={"snapshot_id": snap1}).status_code == 409
        blue_box = containers["neo4j-blue"].get_wrapped_container()
        blue_box.reload()
        assert blue_box.status == "running"

    # --- Phase B: API restart recovers unexpired waiting link BEFORE Builder can claim target! ---
    with make_client(
        owner,
        message_key=message_key,
        session_key=session_key,
        model=model,
        embeddings=embedder,
        graphs=drivers,
        clock=lambda: date(2026, 3, 15),
        retrieval_config=RetrievalConfig(structured_conditions_enabled=True),
        clarify_timeout=30.0,
        concurrency=1,
    ) as app2:
        login(app2, "LEGAL_OFFICER")
        assert app2.post("releases/jobs", json={"snapshot_id": snap1}).status_code == 409

        # Resume Run A after API restart: stays on Release 1 (1.000.000, NOT Release 2's 1.500.000!), IDs keep increasing!
        login_account(app2, "user_a@example.org")
        info_after_restart = app2.get(f"runs/{run_a}").json()
        assert info_after_restart["execution"] == "waiting_clarification"
        assert info_after_restart["release_id"] == rel1
        assert info_after_restart["clarification_id"] == cl_a

        # Hold the reply insert across the deadline. The Builder still sees the
        # committed wait until resume commits, never a free target between states.
        with psycopg.connect(owner) as db, ThreadPoolExecutor(max_workers=1) as pool:
            db.execute(
                "UPDATE app.runs SET clarify_expires_at=clock_timestamp() + interval '3 seconds' WHERE run_id=%s",
                (run_a,),
            )
            db.commit()
            db.execute("LOCK TABLE app.messages IN SHARE MODE")
            future = pool.submit(
                app2.post,
                f"runs/{run_a}/clarification",
                json={
                    "clarification_id": cl_a,
                    "answer": "Tôi có thâm niên 6 năm và đã hết tập sự",
                },
            )
            try:
                sleep(3.3)
                assert not future.done()
                with psycopg.connect(worker_dsn(owner)) as builder:
                    assert not builder.execute(
                        "SELECT FROM app.writable_graphs WHERE target='neo4j-blue'"
                    ).fetchall()
            finally:
                db.rollback()
            resumed = future.result()
        assert resumed.status_code == 202, resumed.text
        w2 = parse_sse_with_ids(app2.get(f"runs/{run_a}/events").text)
        assert w2[0]["id"] == w1_last_id + 1
        assert w2[-1]["status"] == "ANSWERED"
        msgs_a = app2.get(f"conversations/{cid_a}/messages").json()
        assert "1.000.000" in msgs_a[-1]["text"]
        assert "1.500.000" not in msgs_a[-1]["text"]
        assert msgs_a[-1]["release_id"] == rel1
        # Once Run A finishes on retired neo4j-blue, stop_idle releases and stops neo4j-blue.
        wait_stopped(owner, containers, "neo4j-blue")

        # Next independent turn on SAME thread now uses current active Release 2 (350.000)!
        run_next = app2.post(
            f"conversations/{cid_a}/messages",
            headers={"Idempotency-Key": str(uuid4())},
            json={"question": "Mức hỗ trợ in ấn giáo trình chuẩn hiện nay là bao nhiêu?"},
        ).json()["run_id"]
        assert (
            parse_sse_with_ids(app2.get(f"runs/{run_next}/events").text)[-1]["status"] == "ANSWERED"
        )
        msgs_a2 = app2.get(f"conversations/{cid_a}/messages").json()
        assert "350.000" in msgs_a2[-1]["text"]
        assert msgs_a2[-1]["release_id"] == rel2

        # --- Phase C: Cancel while waiting releases target, preserves history, rejects late reply ---
        cid_c = app2.post(
            "conversations", json={}, headers={"Idempotency-Key": str(uuid4())}
        ).json()["conversation_id"]
        run_c = app2.post(
            f"conversations/{cid_c}/messages",
            headers={"Idempotency-Key": str(uuid4())},
            json={"question": "Mức phụ cấp thâm niên hiện nay là bao nhiêu?"},
        ).json()["run_id"]
        wc = parse_sse_with_ids(app2.get(f"runs/{run_c}/events").text)
        cl_c = next(e for e in wc if e["event"] == "clarify")["clarification_id"]

        # Race cancel vs resume under PostgreSQL row lock: strictly ONE wins!
        with psycopg.connect(owner) as lock_db, ThreadPoolExecutor(max_workers=2) as pool:
            lock_db.execute("SELECT 1 FROM app.runs WHERE run_id=%s FOR UPDATE", (run_c,))
            f_cancel = pool.submit(app2.post, f"runs/{run_c}/cancel")
            f_resume = pool.submit(
                app2.post,
                f"runs/{run_c}/clarification",
                json={
                    "clarification_id": cl_c,
                    "answer": "Tôi có thâm niên 6 năm và đã hết tập sự",
                },
            )
            sleep(0.15)
            lock_db.rollback()
            r_cancel = f_cancel.result()
            r_resume = f_resume.result()
        assert r_cancel.status_code == 200
        if r_resume.status_code == 202:
            # Resume won: completes cleanly and cancel saw non-waiting state.
            assert (
                parse_sse_with_ids(app2.get(f"runs/{run_c}/events").text)[-1]["status"]
                == "ANSWERED"
            )
        else:
            # Cancel won: resume got 409, history kept, late reply rejected.
            assert r_resume.status_code == 409
            assert r_cancel.json()["execution"] == "cancelled"
            assert len(app2.get(f"conversations/{cid_c}/messages").json()) == 2

        # Deterministic cancel test: cancel waiting run -> preserves history, rejects late reply, allows new turn.
        cid_d = app2.post(
            "conversations", json={}, headers={"Idempotency-Key": str(uuid4())}
        ).json()["conversation_id"]
        run_d = app2.post(
            f"conversations/{cid_d}/messages",
            headers={"Idempotency-Key": str(uuid4())},
            json={"question": "Mức phụ cấp thâm niên hiện nay là bao nhiêu?"},
        ).json()["run_id"]
        wd = parse_sse_with_ids(app2.get(f"runs/{run_d}/events").text)
        cl_d = next(e for e in wd if e["event"] == "clarify")["clarification_id"]
        cancelled = app2.post(f"runs/{run_d}/cancel", params={"clarification_id": cl_d})
        assert cancelled.status_code == 200 and cancelled.json()["execution"] == "cancelled"
        assert (
            app2.post(
                f"runs/{run_d}/clarification",
                json={"clarification_id": cl_d, "answer": "6 năm, hết tập sự"},
            ).status_code
            == 409
        )
        assert len(app2.get(f"conversations/{cid_d}/messages").json()) == 2
        # New question on same thread succeeds after cancel!
        run_d2 = app2.post(
            f"conversations/{cid_d}/messages",
            headers={"Idempotency-Key": str(uuid4())},
            json={"question": "Mức hỗ trợ in ấn giáo trình chuẩn hiện nay là bao nhiêu?"},
        )
        assert run_d2.status_code == 202
        assert (
            parse_sse_with_ids(app2.get(f"runs/{run_d2.json()['run_id']}/events").text)[-1][
                "status"
            ]
            == "ANSWERED"
        )

    # --- Phase D: Clarify timeout expiry releases retired target, keeps history, rejects late reply ---
    # Neo4j JVM restart during rollback takes ~15-20s on Windows, so keep timeout safely above that.
    with make_client(
        owner,
        message_key=message_key,
        session_key=session_key,
        model=model,
        embeddings=embedder,
        graphs=drivers,
        clock=lambda: date(2026, 3, 15),
        retrieval_config=RetrievalConfig(structured_conditions_enabled=True),
        clarify_timeout=35.0,
        concurrency=1,
    ) as app_short:
        login_account(app_short, "user_a@example.org")
        cid_e = app_short.post(
            "conversations", json={}, headers={"Idempotency-Key": str(uuid4())}
        ).json()["conversation_id"]
        run_e = app_short.post(
            f"conversations/{cid_e}/messages",
            headers={"Idempotency-Key": str(uuid4())},
            json={"question": "Mức phụ cấp thâm niên hiện nay là bao nhiêu?"},
        ).json()["run_id"]
        we = parse_sse_with_ids(app_short.get(f"runs/{run_e}/events").text)
        cl_e = next(e for e in we if e["event"] == "clarify")["clarification_id"]

        # Switch back to rel1 (rollback) while run_e waits on neo4j-green!
        # Wait for app_short's initial background reconcile_graphs sweep on already-stopped neo4j-blue.
        with psycopg.connect(owner) as db:
            db.execute("SELECT pg_advisory_xact_lock(707, hashtext('neo4j-blue'))")
        login(app_short, "ADMIN")
        rb = app_short.post(f"releases/{rel1}/rollback")
        assert rb.status_code == 200, (rb.status_code, rb.text)
        # While run_e is unexpired on green, Builder CANNOT claim green and container stays running!
        blocked_job = app_short.post("releases/jobs", json={"snapshot_id": snap1})
        assert blocked_job.status_code == 409, (blocked_job.status_code, blocked_job.text)
        green_box = containers["neo4j-green"].get_wrapped_container()
        green_box.reload()
        assert green_box.status == "running"

        # Wait right up to expiry under row lock so resume races directly against the expiry timer:
        # strictly ONE wins (expiry wins at/past deadline -> late resume rejected 409).
        with psycopg.connect(owner) as db:
            rem_row = db.execute(
                "SELECT GREATEST(0, EXTRACT(EPOCH FROM clarify_expires_at - clock_timestamp())) FROM app.runs WHERE run_id=%s",
                (run_e,),
            ).fetchone()
            rem = float(rem_row[0]) if rem_row and rem_row[0] is not None else 0.0
        login_account(app_short, "user_a@example.org")
        with psycopg.connect(owner) as lock_db, ThreadPoolExecutor(max_workers=1) as pool:
            lock_db.execute("SELECT 1 FROM app.runs WHERE run_id=%s FOR UPDATE", (run_e,))
            sleep(rem + 0.6)
            f_late = pool.submit(
                app_short.post,
                f"runs/{run_e}/clarification",
                json={"clarification_id": cl_e, "answer": "6 năm, hết tập sự"},
            )
            sleep(0.15)
            lock_db.rollback()
            r_late = f_late.result()
        assert r_late.status_code == 409
        info_exp = app_short.get(f"runs/{run_e}").json()
        assert info_exp["execution"] == "expired"
        assert app_short.post(f"runs/{run_e}/cancel").json()["execution"] == "expired"
        assert len(app_short.get(f"conversations/{cid_e}/messages").json()) == 2

        # Subsequent independent turn on same thread uses current active Release 1 (200.000)!
        run_after_exp = app_short.post(
            f"conversations/{cid_e}/messages",
            headers={"Idempotency-Key": str(uuid4())},
            json={"question": "Mức hỗ trợ in ấn giáo trình chuẩn hiện nay là bao nhiêu?"},
        )
        assert run_after_exp.status_code == 202
        assert (
            parse_sse_with_ids(app_short.get(f"runs/{run_after_exp.json()['run_id']}/events").text)[
                -1
            ]["status"]
            == "ANSWERED"
        )
        assert "200.000" in app_short.get(f"conversations/{cid_e}/messages").json()[-1]["text"]

        # Once run_e expires on retired neo4j-green, stop_idle stops neo4j-green and frees it for Builder!
        wait_stopped(owner, containers, "neo4j-green")
        login(app_short, "LEGAL_OFFICER")
        reclaimed = app_short.post("releases/jobs", json={"snapshot_id": snap1})
        assert reclaimed.status_code == 202, reclaimed.text

    # --- Phase E: Waiting run expires WHILE API is down -> startup recovery marks expired & frees target ---
    # Cancel the staged job from Phase D so both targets are clean, then create a waiting run on active rel1 (blue).
    with psycopg.connect(owner) as db:
        db.execute("UPDATE app.build_jobs SET state='Failed' WHERE state='Draft'")
    with make_client(
        owner,
        message_key=message_key,
        session_key=session_key,
        model=model,
        embeddings=embedder,
        graphs=drivers,
        clock=lambda: date(2026, 3, 15),
        retrieval_config=RetrievalConfig(structured_conditions_enabled=True),
        clarify_timeout=0.5,
        concurrency=1,
    ) as app_down:
        login_account(app_down, "user_a@example.org")
        cid_f = app_down.post(
            "conversations", json={}, headers={"Idempotency-Key": str(uuid4())}
        ).json()["conversation_id"]
        run_f = app_down.post(
            f"conversations/{cid_f}/messages",
            headers={"Idempotency-Key": str(uuid4())},
            json={"question": "Mức phụ cấp thâm niên hiện nay là bao nhiêu?"},
        ).json()["run_id"]
        wf = parse_sse_with_ids(app_down.get(f"runs/{run_f}/events").text)
        cl_f = next(e for e in wf if e["event"] == "clarify")["clarification_id"]
    # API is stopped while waiting run expires.
    sleep(0.8)
    with make_client(
        owner,
        message_key=message_key,
        session_key=session_key,
        model=model,
        embeddings=embedder,
        graphs=drivers,
        clock=lambda: date(2026, 3, 15),
        retrieval_config=RetrievalConfig(structured_conditions_enabled=True),
        clarify_timeout=30.0,
        concurrency=1,
    ) as app_up:
        login_account(app_up, "user_a@example.org")
        assert app_up.get(f"runs/{run_f}").json()["execution"] == "expired"
        assert (
            app_up.post(
                f"runs/{run_f}/clarification",
                json={"clarification_id": cl_f, "answer": "6 năm, hết tập sự"},
            ).status_code
            == 409
        )

        # --- Phase F: Unreadable checkpoint (e.g. rotated message_key) marks waiting run interrupted ---
        cid_g = app_up.post(
            "conversations", json={}, headers={"Idempotency-Key": str(uuid4())}
        ).json()["conversation_id"]
        run_g = app_up.post(
            f"conversations/{cid_g}/messages",
            headers={"Idempotency-Key": str(uuid4())},
            json={"question": "Mức phụ cấp thâm niên hiện nay là bao nhiêu?"},
        ).json()["run_id"]
        assert any(
            e["event"] == "clarify"
            for e in parse_sse_with_ids(app_up.get(f"runs/{run_g}/events").text)
        )

    with make_client(
        owner,
        message_key=token_bytes(32),
        session_key=session_key,
        model=model,
        embeddings=embedder,
        graphs=drivers,
        clock=lambda: date(2026, 3, 15),
        retrieval_config=RetrievalConfig(structured_conditions_enabled=True),
        clarify_timeout=30.0,
        concurrency=1,
    ) as app_rotated:
        login_account(app_rotated, "user_a@example.org")
        assert app_rotated.get(f"runs/{run_g}").json()["execution"] == "interrupted"
