"""Seam 1 tests for Ticket 16: 4-channel Hybrid Retrieval, RRF, Decision Policy, Budget, and flags."""

from __future__ import annotations

import json
import math
import threading
import time
from collections.abc import Callable, Iterator, Sequence
from contextlib import ExitStack
from hashlib import sha256
from pathlib import Path
from secrets import token_bytes, token_urlsafe
from typing import Any
from uuid import UUID, uuid4

import psycopg
import pytest
from fastapi.testclient import TestClient
from fixtures.builder import API_PASSWORD, BUILDER_PASSWORD, PASSWORD, login, worker_dsn
from fixtures.intake import decode
from neo4j import Driver
from psycopg import sql
from psycopg.conninfo import make_conninfo
from psycopg.types.json import Jsonb
from testcontainers.community.neo4j import Neo4jContainer
from testcontainers.community.postgres import PostgresContainer

from ctu_assistant import worker
from ctu_assistant.ai.retrieval import (
    BudgetConfig,
    BudgetExceededError,
    RetrievalConfig,
    build_fulltext_query,
)
from ctu_assistant.api import create_app
from ctu_assistant.backend.limits import Limits
from ctu_assistant.bootstrap import install
from ctu_assistant.graph import queries
from ctu_assistant.models import ChatMessage, EmbeddingProfile

CHAPTER_TEXT = "Chương II. Chế độ giảng dạy và công tác phí"
ARTICLE_TEXT = "Điều 5. Chế độ giảng dạy và thanh toán"
PHRASE_TEXT = (
    "Định mức giờ chuẩn của giảng viên là 270 giờ chuẩn mỗi năm học và chế độ bồi dưỡng của trường."
)
SCATTERED_TEXT = (
    "Định mức chi tiêu và quy định về giờ làm việc theo chuẩn phòng ban hành chính không áp dụng."
)
CITE_IN_GRAPH_TEXT = "Chế độ thanh toán tiền lưu trú công tác được thực hiện theo Khoản 1 Điều 8 của 02/2026/QĐ-ĐHCT."
TRAVERSED_TARGET_TEXT = "Hạn mức phòng nghỉ qua đêm tối đa là 450.000 đồng mỗi đêm."
MISSING_EXT_TEXT = (
    "Hỗ trợ đi lại nội tỉnh là 200.000 đồng mỗi chuyến; "
    "phần phụ cấp công tác nước ngoài thực hiện theo Điều 10 Nghị định 99/2025/NĐ-CP."
)
UNRESOLVED_REF_TEXT = (
    "Hỗ trợ tài liệu là 300.000 đồng mỗi học kỳ; "
    "việc miễn giảm giờ chuẩn trong trường hợp đặc biệt thực hiện theo quy định hiện hành."
)
OLD_V1_TEXT = "Phụ cấp thu hút đặc thù thời kỳ cũ là 1.000.000 đồng mỗi tháng."
NEW_V2_TEXT = "Khoản hỗ trợ giữ chân nhân sự giai đoạn mới là 1.800.000 đồng mỗi tháng."
UNCLASSIFIED_SECRET_TEXT = (
    "Nội dung nối bằng cạnh chưa phân loại có mức 9.999.000 đồng không được duyệt qua traversal."
)
POINT_TEXT = "Điểm a về quy đổi thực hành phòng thí nghiệm là 15 tiết chuẩn."
GUIDE_DOC_TEXT = "Văn bản hướng dẫn kỹ thuật thí nghiệm và sửa đổi điều khoản hành chính."


class ControlledEmbeddings:
    """Deterministic EmbeddingPort where phrase-only and graph-only units have orthogonal vectors."""

    def __init__(
        self,
        model_id: str = "trial-embed-16",
        dimension: int = 5,
        normalization: str = "l2",
    ) -> None:
        self.profile = EmbeddingProfile.model_validate(
            {"model_id": model_id, "dimension": dimension, "normalization": normalization}
        )
        self.calls: list[list[str]] = []
        self.fail_with: Exception | None = None

    def _vector(self, text: str) -> list[float]:
        lowered = text.casefold()
        # Deliberately keep PHRASE_TEXT and TRAVERSED_TARGET_TEXT negatively aligned / orthogonal
        # to their test queries so PHRASE_TEXT is only found by Full-text and TRAVERSED_TARGET_TEXT by Traversal.
        if "phòng nghỉ" in lowered:
            raw = [-0.2, -0.2, 0.0, 0.0, 1.0]
        elif "270 giờ chuẩn" in lowered or "theo chuẩn phòng ban" in lowered:
            raw = [-0.5, 0.0, 0.0, 0.0, 1.0]
        elif "định mức giờ chuẩn" in lowered:
            raw = [1.0, 0.0, 0.0, 0.0, 0.0]
        elif any(k in lowered for k in ("tiền lưu trú", "lưu trú công tác")):
            raw = [0.0, 1.0, 0.0, 0.0, 0.0]
        elif any(k in lowered for k in ("đi lại nội tỉnh", "công tác nước ngoài", "99/2025")):
            raw = [0.0, 0.0, 1.0, 0.0, 0.0]
        elif any(k in lowered for k in ("miễn giảm giờ chuẩn", "hỗ trợ tài liệu")):
            raw = [0.0, 0.0, 0.0, 1.0, 0.0]
        elif any(k in lowered for k in ("thu hút đặc thù", "giữ chân nhân sự")):
            raw = [0.0, 0.3, 0.3, 0.3, 0.5]
        else:
            raw = [0.0, 0.0, 0.0, 0.0, 1.0]
        if self.profile.normalization == "l2":
            norm = math.sqrt(sum(v * v for v in raw))
            return [v / norm for v in raw]
        return raw

    def embed(self, texts: list[str]) -> list[list[float]]:
        self.calls.append(list(texts))
        if self.fail_with is not None:
            raise self.fail_with
        return [self._vector(t) for t in texts]


type StructuredHandler = Callable[[str, dict[str, Any]], object]


class ScriptedChatModel:
    profile = "trial-chat-16"

    def __init__(self, handler: StructuredHandler | None = None) -> None:
        self.generate_calls: list[str] = []
        self.structured_calls: list[tuple[str, dict[str, Any]]] = []
        self.max_tokens_seen: list[tuple[str, int]] = []
        self.handler = handler

    async def generate(self, question: str, *, max_tokens: int) -> str:
        self.generate_calls.append(question)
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
        assert messages[0].role == "system" and messages[1].role == "user"
        payload = json.loads(messages[1].content)
        self.structured_calls.append((task, payload))
        self.max_tokens_seen.append((task, max_tokens))
        if self.handler is None:
            raise AssertionError(f"Unexpected structured call: {task}")
        return self.handler(task, payload)


def put(root: Path, text: str) -> str:
    data = text.encode("utf-8")
    digest = sha256(data).hexdigest()
    (root / digest).write_bytes(data)
    return digest


def build_hybrid_snapshot(root: Path) -> str:
    doc1_pages = (
        CHAPTER_TEXT,
        ARTICLE_TEXT,
        PHRASE_TEXT,
        SCATTERED_TEXT,
        CITE_IN_GRAPH_TEXT,
        MISSING_EXT_TEXT,
        UNRESOLVED_REF_TEXT,
        OLD_V1_TEXT,
        POINT_TEXT,
    )
    doc1_source = "\f".join(doc1_pages)
    doc2_source = f"{TRAVERSED_TARGET_TEXT}\f{NEW_V2_TEXT}"
    doc3_source = UNCLASSIFIED_SECRET_TEXT
    doc4_source = GUIDE_DOC_TEXT
    records = [
        {
            "key": "D1",
            "kind": "Decision",
            "number": "01/2026/QĐ-ĐHCT",
            "title": "Quy định định mức giờ chuẩn và chế độ công tác",
            "issuer": "Trường Đại học Cần Thơ",
            "issued": "2026-01-01",
            "effective_from": "2026-01-02",
            "units": [
                {
                    "text": CHAPTER_TEXT,
                    "page": 1,
                    "location": "Chương II",
                    "key": "c2",
                    "number": "II",
                    "kind": "CHAPTER",
                },
                {
                    "text": ARTICLE_TEXT,
                    "page": 2,
                    "location": "Điều 5",
                    "key": "d5",
                    "number": "5",
                    "kind": "ARTICLE",
                    "parent": "c2",
                },
                {
                    "text": PHRASE_TEXT,
                    "page": 3,
                    "location": "Khoản 1 Điều 5",
                    "key": "d5-k1",
                    "number": "1",
                    "kind": "CLAUSE",
                    "parent": "d5",
                },
                {
                    "text": SCATTERED_TEXT,
                    "page": 4,
                    "location": "Khoản 2 Điều 5",
                    "key": "d5-k2",
                    "number": "2",
                    "kind": "CLAUSE",
                    "parent": "d5",
                },
                {
                    "text": CITE_IN_GRAPH_TEXT,
                    "page": 5,
                    "location": "Khoản 3 Điều 5",
                    "key": "d5-k3",
                    "number": "3",
                    "kind": "CLAUSE",
                    "parent": "d5",
                },
                {
                    "text": MISSING_EXT_TEXT,
                    "page": 6,
                    "location": "Khoản 1 Điều 6",
                    "key": "d6-k1",
                    "number": "1",
                    "kind": "CLAUSE",
                    "parent": "d5",
                },
                {
                    "text": UNRESOLVED_REF_TEXT,
                    "page": 7,
                    "location": "Khoản 2 Điều 6",
                    "key": "d6-k2",
                    "number": "2",
                    "kind": "CLAUSE",
                    "parent": "d5",
                },
                {
                    "text": OLD_V1_TEXT,
                    "page": 8,
                    "location": "Khoản 1 Điều 7",
                    "key": "d7-k1",
                    "number": "1",
                    "kind": "CLAUSE",
                    "parent": "d5",
                },
                {
                    "text": POINT_TEXT,
                    "page": 9,
                    "location": "Điểm a Khoản 1 Điều 5",
                    "key": "d5-k1-a",
                    "number": "a",
                    "kind": "POINT",
                    "parent": "d5-k1",
                },
            ],
            "relations": [
                {
                    "source_label": "Dẫn chiếu điều khoản",
                    "source": "d5-k3",
                    "target": "D2",
                    "unit": "d8-k1",
                    "verified": True,
                },
                {
                    "source_label": "Liên quan nội bộ",
                    "source": "d5-k3",
                    "target": "D3",
                    "verified": True,
                },
                {
                    "source_label": "Dẫn chiếu điều khoản",
                    "source": "d6-k1",
                    "target": "EXT_ND99",
                    "location": "Điều 10",
                    "external_number": "99/2025/NĐ-CP",
                    "external_title": "Nghị định quy định chế độ công tác phí nước ngoài",
                    "verified": True,
                },
                {
                    "source_label": "Dẫn chiếu",
                    "source": "d6-k2",
                    "target": "EXT_UNRESOLVED",
                    "unresolved": True,
                    "reference_text": "theo quy định hiện hành",
                    "verified": True,
                },
            ],
            "method": "manual",
            "source_hash": put(root, doc1_source),
            "distribution": "all",
            "publish_metadata": True,
        },
        {
            "key": "D2",
            "kind": "Decision",
            "number": "02/2026/QĐ-ĐHCT",
            "title": "Quy định mức phụ cấp lưu trú và sửa đổi phụ cấp",
            "issuer": "Trường Đại học Cần Thơ",
            "issued": "2026-01-20",
            "effective_from": "2026-02-01",
            "units": [
                {
                    "text": TRAVERSED_TARGET_TEXT,
                    "page": 1,
                    "location": "Khoản 1 Điều 8",
                    "key": "d8-k1",
                    "number": "1",
                    "kind": "CLAUSE",
                },
                {
                    "text": NEW_V2_TEXT,
                    "page": 2,
                    "location": "Khoản 1 Điều 7",
                    "key": "d7-k1-v2",
                    "number": "1",
                    "kind": "CLAUSE",
                    "amends": {
                        "document": "D1",
                        "unit": "d7-k1",
                        "verified": True,
                        "effect": "REPLACE",
                    },
                },
            ],
            "method": "manual",
            "source_hash": put(root, doc2_source),
            "distribution": "all",
            "publish_metadata": True,
        },
        {
            "key": "D3",
            "kind": "Decision",
            "number": "03/2026/QĐ-ĐHCT",
            "title": "Văn bản nối bằng cạnh chưa phân loại",
            "issuer": "Trường Đại học Cần Thơ",
            "issued": "2026-01-01",
            "effective_from": "2026-01-02",
            "units": [
                {
                    "text": UNCLASSIFIED_SECRET_TEXT,
                    "page": 1,
                    "location": "Khoản 1 Điều 9",
                    "key": "d9-k1",
                    "number": "1",
                    "kind": "CLAUSE",
                }
            ],
            "method": "manual",
            "source_hash": put(root, doc3_source),
            "distribution": "all",
            "publish_metadata": True,
        },
        {
            "key": "D4",
            "kind": "Decision",
            "number": "04/2026/QĐ-ĐHCT",
            "title": "Văn bản hướng dẫn đơn vị và sửa đổi cấp văn bản",
            "issuer": "Trường Đại học Cần Thơ",
            "issued": "2026-01-25",
            "effective_from": "2026-02-01",
            "units": [
                {
                    "text": GUIDE_DOC_TEXT,
                    "page": 1,
                    "location": "Khoản 1 Điều 10",
                    "key": "d10-k1",
                    "number": "1",
                    "kind": "CLAUSE",
                }
            ],
            "relations": [
                {
                    "source_label": "Hướng dẫn thi hành",
                    "source": "d10-k1",
                    "target": "D1",
                    "unit": "d5-k1-a",
                    "verified": True,
                },
                {
                    "source_label": "Sửa đổi",
                    "source": "d10-k1",
                    "target": "D1",
                    "effective_from": "2026-02-01",
                    "verified": True,
                },
            ],
            "method": "manual",
            "source_hash": put(root, doc4_source),
            "distribution": "all",
            "publish_metadata": True,
        },
    ]
    return put(root, json.dumps({"version": "v1", "records": records}, ensure_ascii=False))


def parse_sse(text: str) -> list[dict[str, Any]]:
    return [json.loads(line[6:]) for line in text.splitlines() if line.startswith("data: ")]


def ask_and_read(
    web: TestClient, question: str
) -> tuple[str, list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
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
    return run_id, parse_sse(stream.text), messages.json(), run_info.json()


def make_client(
    owner: str,
    *,
    model: ScriptedChatModel | None,
    embeddings: ControlledEmbeddings | None,
    graphs: dict[str, Driver] | None,
    **kwargs: Any,
) -> TestClient:
    origin = "https://localhost:8443"
    app = create_app(
        make_conninfo(owner, user="ctu_api", password=API_PASSWORD),
        message_key=token_bytes(32),
        session_key=token_bytes(32),
        model=model,
        embeddings=embeddings,
        graphs=graphs,
        limits=Limits(ip_limit=1000, account_limit=1000),
        **kwargs,
    )
    return TestClient(
        app, base_url=origin + "/api/v1/", headers={"Origin": origin, "X-CTU-Client": "web"}
    )


@pytest.fixture(scope="module")
def infra() -> Iterator[tuple[str, dict[str, Driver]]]:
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
            for role in ("USER", "LEGAL_OFFICER"):
                db.execute(
                    """INSERT INTO app.users (email, password_hash, role)
                       SELECT %s, password_hash, %s FROM app.users WHERE role='ADMIN'""",
                    (role.lower() + "@example.org", role),
                )
        container = Neo4jContainer("neo4j:5.26-community", password="ctu" + token_urlsafe(24))
        container.with_env("NEO4J_server_memory_heap_max__size", "512m")
        container.with_env("NEO4J_server_memory_pagecache_size", "128m")
        stack.enter_context(container)
        env.setenv("CTU_BLUE_CONTAINER", container.get_wrapped_container().id)
        env.setenv("CTU_BLUE_PASSWORD", container.password)
        driver = stack.enter_context(container.get_driver())
        dbid = driver.execute_query("CALL db.info() YIELD id RETURN id").records[0][0]
        with psycopg.connect(owner) as db:
            db.execute(
                "INSERT INTO app.graph_targets(target,database_id) VALUES (%s,%s)",
                ("neo4j-blue", dbid),
            )
        yield owner, {"neo4j-blue": driver}


@pytest.fixture(scope="module")
def active_release(
    infra: tuple[str, dict[str, Driver]],
    tmp_path_factory: pytest.TempPathFactory,
) -> tuple[str, dict[str, str]]:
    owner, drivers = infra
    root = tmp_path_factory.mktemp("hybrid-release")
    embedder = ControlledEmbeddings()
    manifest_hash = build_hybrid_snapshot(root)
    snapshot = uuid4()
    with psycopg.connect(owner) as db:
        db.execute("INSERT INTO app.data_snapshots VALUES (%s,%s)", (snapshot, manifest_hash))
        db.execute(
            """INSERT INTO app.build_settings(version,embedding) VALUES ('v1',%s)
               ON CONFLICT(singleton) DO UPDATE SET embedding=excluded.embedding""",
            (Jsonb(embedder.profile.model_dump()),),
        )
    with make_client(owner, model=None, embeddings=embedder, graphs=drivers) as web:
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
        login(web, "ADMIN")
        assert web.post(f"releases/{release_id}/activate").status_code == 200

    rows = (
        drivers["neo4j-blue"]
        .execute_query(
            """MATCH (u:LegalUnit)-[:HAS_VERSION]->(v:LegalUnitVersion)
               WHERE v.release_id = $release_id
               RETURN u.key AS unit_key, v.effective_from AS valid_from, v.id AS version_id""",
            parameters_={"release_id": release_id},
        )
        .records
    )
    versions = {f"{r['unit_key']}@{r['valid_from']}": str(r["version_id"]) for r in rows}
    return release_id, versions


def test_ac1_fulltext_f06_phrase_priority_diacritics_stopwords_and_traversal_channel(
    infra: tuple[str, dict[str, Driver]],
    active_release: tuple[str, dict[str, str]],
) -> None:
    owner, drivers = infra
    release_id, versions = active_release
    embedder = ControlledEmbeddings()
    captured_evidence: dict[str, list[dict[str, Any]]] = {}

    # 1. Verify declared F-06 analyzer directly on real Neo4j: syllable, diacritics, no stop-words.
    driver = drivers["neo4j-blue"]
    idx = driver.execute_query(
        "SHOW INDEXES YIELD name, options WHERE name='unit_text' RETURN options"
    ).records[0]["options"]
    assert idx["indexConfig"]["fulltext.analyzer"] == "standard-no-stop-words"

    # Diacritics kept: accented term hits, unaccented does not; stop-words 'của'/'và' retained.
    assert len(queries.fulltext_search(driver, release_id=release_id, query="định", top_k=5)) >= 1
    assert len(queries.fulltext_search(driver, release_id=release_id, query="dinh", top_k=5)) == 0
    assert len(queries.fulltext_search(driver, release_id=release_id, query="của", top_k=5)) >= 1
    assert len(queries.fulltext_search(driver, release_id=release_id, query="và", top_k=5)) >= 1
    ft_q = build_fulltext_query("Định mức giờ chuẩn giảng viên", variant="f06")
    assert ft_q is not None
    ft_hits = queries.fulltext_search(driver, release_id=release_id, query=ft_q, top_k=5)
    assert ft_hits[0]["matched_version_id"] == versions["d5-k1@2026-01-02"]
    assert all(
        ft_hits.index(h) > 0
        for h in ft_hits
        if h["matched_version_id"] == versions["d5-k2@2026-01-02"]
    )

    # 2. Through Seam 1: phrase-only unit ranks #1 via F-06 Full-text above scattered distractor,
    #    preserving exact original text and returning parent chapter & article context.
    def handle(task: str, payload: dict[str, Any]) -> object:
        if task == "router":
            return {"intents": ["amount_limit"], "complexity": "simple", "out_of_scope": False}
        if task == "answer":
            q = payload["question"]
            q_low = q.casefold()
            captured_evidence[q] = payload["evidence"]
            if "định mức giờ chuẩn" in q_low:
                target = next(e for e in payload["evidence"] if "270 giờ chuẩn" in e["quote"])
                return {
                    "claims": [
                        {
                            "claim_id": "c1",
                            "text": "Định mức giờ chuẩn của giảng viên là 270 giờ chuẩn mỗi năm học.",
                            "evidence_refs": [target["version_id"]],
                        }
                    ]
                }
            if "tiền lưu trú công tác" in q_low:
                target = next(e for e in payload["evidence"] if "450.000" in e["quote"])
                basis = next(e for e in payload["evidence"] if e["quote"] == CITE_IN_GRAPH_TEXT)
                return {
                    "claims": [
                        {
                            "claim_id": "c1",
                            "text": "Hạn mức phòng nghỉ qua đêm tối đa là 450.000 đồng mỗi đêm.",
                            "evidence_refs": [target["version_id"]],
                        },
                        {
                            "claim_id": "c2",
                            "text": "Chi trả tiền lưu trú công tác thực hiện theo Khoản 1 Điều 8 của 02/2026/QĐ-ĐHCT.",
                            "evidence_refs": [basis["version_id"]],
                        },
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

    chat_model = ScriptedChatModel(handle)
    q_phrase = "Định mức giờ chuẩn giảng viên là bao nhiêu?"
    q_graph = "Chế độ thanh toán tiền lưu trú công tác hiện nay thế nào?"

    with make_client(owner, model=chat_model, embeddings=embedder, graphs=drivers) as web:
        login(web, "USER")
        _, sse_phrase, saved_phrase, run_phrase = ask_and_read(web, q_phrase)
        _, sse_graph, saved_graph, run_graph = ask_and_read(web, q_graph)

    # Phrase-only evidence retrieved solely via Full-text, ranked strictly above scattered distractor.
    assert sse_phrase[-1] == {
        "event": "run.completed",
        "status": "ANSWERED",
        "abstain_reason": None,
    }, sse_phrase
    ev_phrase = captured_evidence[q_phrase]
    ids_phrase = [e["version_id"] for e in ev_phrase]
    assert versions["d5-k1@2026-01-02"] in ids_phrase, ev_phrase
    if versions["d5-k2@2026-01-02"] in ids_phrase:
        assert ids_phrase.index(versions["d5-k1@2026-01-02"]) < ids_phrase.index(
            versions["d5-k2@2026-01-02"]
        )
    phrase_ev = next(e for e in ev_phrase if e["version_id"] == versions["d5-k1@2026-01-02"])
    assert phrase_ev["quote"] == PHRASE_TEXT
    assert phrase_ev["chapter"] == CHAPTER_TEXT
    assert phrase_ev["parent_article"] == ARTICLE_TEXT
    assert saved_phrase[1]["citations"][0]["quote"] == PHRASE_TEXT
    assert saved_phrase[1]["citations"][0]["chapter"] == CHAPTER_TEXT
    assert saved_phrase[1]["citations"][0]["parent_article"] == ARTICLE_TEXT
    assert "fulltext" in run_phrase["trace"]["channels_used"]
    assert "vector" in run_phrase["trace"]["channels_used"]
    assert run_phrase["trace"]["fulltext_variant"] == "f06"

    # Graph-traversal-only unit reached via allowlisted CITES edge; UNCLASSIFIED edge NOT traversed.
    assert sse_graph[-1] == {"event": "run.completed", "status": "ANSWERED", "abstain_reason": None}
    ev_graph = captured_evidence[q_graph]
    assert any(e["version_id"] == versions["d8-k1@2026-02-01"] for e in ev_graph)
    assert all("9.999.000" not in e["quote"] for e in ev_graph)
    assert saved_graph[1]["citations"][0]["version"]["version_id"] == versions["d8-k1@2026-02-01"]
    assert saved_graph[1]["citations"][1]["quote"] == CITE_IN_GRAPH_TEXT
    assert "traversal" in run_graph["trace"]["channels_used"]
    assert run_graph["trace"]["allowlist_version"] == queries.TRAVERSAL_ALLOWLIST_VERSION


def test_ac2_two_step_temporal_rrf_dedup_and_allowlist_enforcement(
    infra: tuple[str, dict[str, Driver]],
    active_release: tuple[str, dict[str, str]],
) -> None:
    owner, drivers = infra
    release_id, versions = active_release
    driver = drivers["neo4j-blue"]
    embedder = ControlledEmbeddings()

    # 1. Disallowed edge outside allowlist MUST be rejected before any Cypher runs.
    with pytest.raises(ValueError, match="allowlist"):
        queries.traverse_one_hop(
            driver,
            release_id=release_id,
            seed_unit_ids=["any-unit"],
            relations=["UNCLASSIFIED"],
            depth=1,
            limit=5,
        )
    with pytest.raises(ValueError, match="allowlist"):
        queries.traverse_one_hop(
            driver,
            release_id=release_id,
            seed_unit_ids=["any-unit"],
            relations=["CITES]->(x) DELETE x //"],
            depth=1,
            limit=5,
        )

    # 2. Two-step temporal: query uses OLD V1 phrasing ('phụ cấp thu hút đặc thù'),
    #    as_of=2026-03-01 resolves to active V2 (1.800.000 đồng) with parent context and no duplicate citations.
    captured: list[dict[str, Any]] = []

    def handle(task: str, payload: dict[str, Any]) -> object:
        if task == "router":
            return {"intents": ["amount_limit"], "complexity": "simple", "out_of_scope": False}
        if task == "answer":
            captured.extend(payload["evidence"])
            v2_id = versions["d7-k1@2026-02-01"]
            assert any(e["version_id"] == v2_id for e in payload["evidence"])
            # Ensure no duplicate unit_id even when matched across multiple channels.
            unit_ids = [e["unit_id"] for e in payload["evidence"]]
            assert len(unit_ids) == len(set(unit_ids))
            return {
                "claims": [
                    {
                        "claim_id": "c1",
                        "text": "Khoản hỗ trợ giữ chân nhân sự giai đoạn mới là 1.800.000 đồng mỗi tháng.",
                        "evidence_refs": [v2_id],
                    }
                ]
            }
        if task == "verifier":
            return {"verdicts": [{"claim_id": "c1", "support_status": "SUPPORTED"}]}
        raise AssertionError((task, payload))

    with make_client(
        owner, model=ScriptedChatModel(handle), embeddings=embedder, graphs=drivers
    ) as web:
        login(web, "USER")
        _, sse, saved, run_info = ask_and_read(
            web, "Phụ cấp thu hút đặc thù theo 01/2026/QĐ-ĐHCT tại ngày 01/03/2026 là bao nhiêu?"
        )

    assert sse[-1] == {"event": "run.completed", "status": "ANSWERED", "abstain_reason": None}
    assert saved[1]["as_of"] == "2026-03-01"
    assert len(saved[1]["citations"]) == 1
    cit = saved[1]["citations"][0]
    assert cit["version"]["version_id"] == versions["d7-k1@2026-02-01"]
    assert cit["quote"] == NEW_V2_TEXT
    assert cit["chapter"] == CHAPTER_TEXT
    assert cit["parent_article"] == ARTICLE_TEXT
    assert cit["source"]["fragment_id"]
    assert run_info["policy_version"] == "1"
    assert run_info["policy_action"] == "ANSWER"
    assert "exact" in run_info["trace"]["channels_used"]
    assert "fulltext" in run_info["trace"]["channels_used"]
    assert "vector" in run_info["trace"]["channels_used"]


def test_ac3_targeted_retrieve_more_h1_answer_and_verified_missing_reference(
    infra: tuple[str, dict[str, Driver]],
    active_release: tuple[str, dict[str, str]],
) -> None:
    owner, drivers = infra
    _, versions = active_release
    embedder = ControlledEmbeddings()
    answer_rounds: dict[str, int] = {}

    def handle(task: str, payload: dict[str, Any]) -> object:
        if task == "router":
            return {"intents": ["amount_limit"], "complexity": "simple", "out_of_scope": False}
        if task == "answer":
            q = payload["question"]
            q_low = q.casefold()
            answer_rounds[q] = answer_rounds.get(q, 0) + 1
            ev_ids = {e["version_id"] for e in payload["evidence"]}
            if "tiền lưu trú công tác" in q_low:
                if versions["d8-k1@2026-02-01"] not in ev_ids:
                    return {
                        "claims": [],
                        "gaps": [
                            {
                                "gap_id": "g1",
                                "description": "Cần nội dung Khoản 1 Điều 8 của 02/2026/QĐ-ĐHCT",
                                "source_gap": "insufficient_evidence",
                                "retrieval_target": "Khoản 1 Điều 8 02/2026/QĐ-ĐHCT",
                            }
                        ],
                    }
                return {
                    "claims": [
                        {
                            "claim_id": "c1",
                            "text": "Hạn mức phòng nghỉ qua đêm tối đa là 450.000 đồng mỗi đêm.",
                            "evidence_refs": [versions["d8-k1@2026-02-01"]],
                        }
                    ]
                }
            if "công tác nước ngoài" in q_low:
                # Even if LLM inserts bogus text in gap.description, runtime must only emit
                # verified Neo4j ExternalReference data, never hallucinated content.
                return {
                    "claims": [],
                    "gaps": [
                        {
                            "gap_id": "g1",
                            "description": "KHONG_DUOC_LO: Bịa mức 8.888.000 đồng từ Nghị định 00/FAKE",
                            "source_gap": "missing_data",
                            "retrieval_target": "Điều 10 99/2025/NĐ-CP",
                        }
                    ],
                }
        if task == "verifier":
            return {"verdicts": [{"claim_id": "c1", "support_status": "SUPPORTED"}]}
        raise AssertionError((task, payload))

    # Cap round-1 RRF to top-1 so d5-k3 arrives first and triggers targeted RETRIEVE_MORE for d8-k1.
    with make_client(
        owner,
        model=ScriptedChatModel(handle),
        embeddings=embedder,
        graphs=drivers,
        retrieval_config=RetrievalConfig(rrf_top_k=1),
    ) as web:
        login(web, "USER")
        q_targeted = "Chế độ thanh toán tiền lưu trú công tác theo quy định là bao nhiêu?"
        _, sse_ok, saved_ok, run_ok = ask_and_read(web, q_targeted)

        q_missing = "Mức phụ cấp công tác nước ngoài theo văn bản dẫn chiếu là bao nhiêu?"
        _, sse_miss, saved_miss, run_miss = ask_and_read(web, q_missing)

    # 1. Targeted retrieval found d8-k1 on iteration 1, passed H1, emitted ANSWERED.
    assert answer_rounds[q_targeted] == 2
    stages = [e["stage"] for e in sse_ok if e["event"] == "progress"]
    assert stages.count("retrieving") == 2
    assert sse_ok[-1] == {"event": "run.completed", "status": "ANSWERED", "abstain_reason": None}
    assert saved_ok[1]["citations"][0]["version"]["version_id"] == versions["d8-k1@2026-02-01"]
    assert run_ok["trace"]["retrieval_iterations"] == 1
    assert run_ok["policy_version"] == "1"
    assert run_ok["policy_action"] == "ANSWER"

    # 2. Exhausted search for missing external doc: only verified graph citation, advises official doc, no fabrication.
    assert sse_miss[-1] == {
        "event": "run.completed",
        "status": "ABSTAINED",
        "abstain_reason": "missing_data",
        "contact_guidance": {"kind": "unknown", "units": []},
    }
    assert saved_miss[1]["status"] == "ABSTAINED"
    assert saved_miss[1]["abstain_reason"] == "missing_data"
    assert saved_miss[1]["policy_version"] == "1"
    assert saved_miss[1]["citations"] == []
    text = saved_miss[1]["text"]
    assert "99/2025/NĐ-CP" in text
    assert "Điều 10" in text
    assert "01/2026/QĐ-ĐHCT" in text
    assert "tra cứu bản chính thức" in text
    assert "KHONG_DUOC_LO" not in text
    assert "8.888.000" not in text
    assert "00/FAKE" not in text
    assert run_miss["status"] == "ABSTAINED"
    assert run_miss["abstain_reason"] == "missing_data"
    assert run_miss["policy_version"] == "1"
    assert run_miss["policy_action"] == "ABSTAIN"
    assert run_miss["trace"]["retrieval_iterations"] == 1


def test_h1_rejects_removed_condition_but_keeps_the_independent_clause(
    infra: tuple[str, dict[str, Driver]],
    active_release: tuple[str, dict[str, str]],
) -> None:
    owner, drivers = infra
    _, versions = active_release
    ref = versions["d6-k2@2026-01-02"]
    independent = "Hỗ trợ tài liệu là 300.000 đồng mỗi học kỳ."
    stripped = "Việc miễn giảm giờ chuẩn thực hiện theo quy định hiện hành."

    def handle(task: str, payload: dict[str, Any]) -> object:
        if task == "router":
            return {"intents": ["amount_limit"], "complexity": "simple", "out_of_scope": False}
        if task == "answer":
            return {
                "claims": [
                    {"claim_id": "a", "text": independent, "evidence_refs": [ref]},
                    {"claim_id": "b", "text": stripped, "evidence_refs": [ref]},
                    {"claim_id": "c", "text": "Thời hạn nộp là 19 ngày.", "evidence_refs": [ref]},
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
        owner, model=ScriptedChatModel(handle), embeddings=ControlledEmbeddings(), graphs=drivers
    ) as web:
        login(web, "USER")
        _, events, saved, _ = ask_and_read(
            web, "Mức hỗ trợ tài liệu kèm miễn giảm giờ chuẩn đặc biệt thế nào?"
        )
    assert events[-1]["status"] == saved[1]["status"] == "PARTIAL"
    assert [c["text"] for c in saved[1]["claims"]] == [independent]
    assert "điều kiện áp dụng" in saved[1]["text"]
    assert "thời hạn" in saved[1]["text"]
    assert "19 ngày" not in str(events) + str(saved)
    assert stripped not in str(events) + str(saved)


def test_ac4_partial_abstained_reasons_unavailable_and_trace_consistency(
    infra: tuple[str, dict[str, Driver]],
    active_release: tuple[str, dict[str, str]],
) -> None:
    owner, drivers = infra
    _, versions = active_release
    embedder = ControlledEmbeddings()

    def handle(task: str, payload: dict[str, Any]) -> object:
        if task == "router":
            q = payload["question"].casefold()
            if "nhà hàng ngon" in q:
                return {"intents": [], "complexity": "simple", "out_of_scope": True}
            return {"intents": ["amount_limit"], "complexity": "simple", "out_of_scope": False}
        if task == "answer":
            q = payload["question"].casefold()
            if "đi lại nội tỉnh" in q:
                return {
                    "claims": [
                        {
                            "claim_id": "c1",
                            "text": "Hỗ trợ đi lại nội tỉnh là 200.000 đồng mỗi chuyến.",
                            "evidence_refs": [versions["d6-k1@2026-01-02"]],
                        }
                    ],
                    "gaps": [
                        {
                            "gap_id": "g1",
                            "description": "Thiếu văn bản công tác nước ngoài",
                            "source_gap": "missing_data",
                            "retrieval_target": "Điều 10 99/2025/NĐ-CP",
                        }
                    ],
                }
            if "miễn giảm giờ chuẩn" in q and "hỗ trợ tài liệu" in q:
                return {
                    "claims": [
                        {
                            "claim_id": "c1",
                            "text": "Hỗ trợ tài liệu là 300.000 đồng mỗi học kỳ.",
                            "evidence_refs": [versions["d6-k2@2026-01-02"]],
                        }
                    ],
                    "gaps": [
                        {
                            "gap_id": "g1",
                            "description": "Dẫn chiếu chưa xác định",
                            "source_gap": "unresolved_reference",
                        }
                    ],
                }
            if "miễn giảm giờ chuẩn" in q:
                return {
                    "claims": [],
                    "gaps": [
                        {
                            "gap_id": "g1",
                            "description": "Dẫn chiếu chưa xác định",
                            "source_gap": "unresolved_reference",
                        }
                    ],
                }
            if "công tác nước ngoài" in q:
                return {
                    "claims": [],
                    "gaps": [
                        {
                            "gap_id": "g1",
                            "description": "Thiếu nghị định dẫn chiếu",
                            "source_gap": "missing_data",
                        }
                    ],
                }
            if "chưa đủ căn cứ" in q:
                return {
                    "claims": [],
                    "gaps": [
                        {
                            "gap_id": "g1",
                            "description": "Không đủ căn cứ kết luận",
                            "source_gap": "insufficient_evidence",
                        }
                    ],
                }
        if task == "verifier":
            return {"verdicts": [{"claim_id": "c1", "support_status": "SUPPORTED"}]}
        raise AssertionError((task, payload))

    run_ids_and_questions: list[tuple[str, str]] = []
    with make_client(
        owner, model=ScriptedChatModel(handle), embeddings=embedder, graphs=drivers
    ) as web:
        login(web, "USER")
        cases = [
            (
                "Hỗ trợ đi lại nội tỉnh kèm chế độ công tác nước ngoài thế nào?",
                "PARTIAL",
                "missing_data",
                "PARTIAL",
                1,
            ),
            (
                "Mức hỗ trợ tài liệu kèm miễn giảm giờ chuẩn đặc biệt thế nào?",
                "PARTIAL",
                "unresolved_reference",
                "PARTIAL",
                1,
            ),
            (
                "Phụ cấp công tác nước ngoài theo văn bản dẫn chiếu là bao nhiêu?",
                "ABSTAINED",
                "missing_data",
                "ABSTAIN",
                0,
            ),
            (
                "Miễn giảm giờ chuẩn đặc biệt thực hiện ra sao?",
                "ABSTAINED",
                "unresolved_reference",
                "ABSTAIN",
                0,
            ),
            (
                "Quy định về học bổng trao đổi quốc tế chưa đủ căn cứ thế nào?",
                "ABSTAINED",
                "insufficient_evidence",
                "ABSTAIN",
                0,
            ),
            (
                "Quán ăn nhà hàng ngon gần trường ở đâu?",
                "ABSTAINED",
                "out_of_scope",
                "ABSTAIN",
                0,
            ),
        ]
        for question, expected_status, expected_reason, expected_action, expected_cits in cases:
            run_id, sse, saved, run_info = ask_and_read(web, question)
            run_ids_and_questions.append((run_id, question))
            assert sse[-1] == {
                "event": "run.completed",
                "status": expected_status,
                "abstain_reason": expected_reason,
                **(
                    {"contact_guidance": {"kind": "unknown", "units": []}}
                    if expected_reason != "out_of_scope"
                    else {}
                ),
            }, (question, sse[-1])
            assistant = saved[1]
            assert assistant["status"] == expected_status
            assert assistant["abstain_reason"] == expected_reason
            assert assistant["policy_version"] == "1"
            assert len(assistant["citations"]) == expected_cits
            assert run_info["status"] == expected_status
            assert run_info["abstain_reason"] == expected_reason
            assert run_info["policy_version"] == "1"
            assert run_info["policy_action"] == expected_action
            assert run_info["trace"] is not None
            if expected_status == "PARTIAL":
                delta = next(e for e in sse if e["event"] == "answer.delta")
                assert delta["claim_ids"] == ["c1"]
                assert any(e["event"] == "citations" for e in sse)
                if expected_reason == "missing_data":
                    assert "200.000 đồng" in assistant["text"]
                    assert "99/2025/NĐ-CP" in assistant["text"]
                elif expected_reason == "unresolved_reference":
                    assert "300.000 đồng" in assistant["text"]
                    assert "theo quy định hiện hành" in assistant["text"]

    # Source failure MUST be UNAVAILABLE with Decision Policy v1 recorded.
    broken = ControlledEmbeddings()
    broken.fail_with = RuntimeError("EMBED_DOWN")
    with make_client(
        owner, model=ScriptedChatModel(handle), embeddings=broken, graphs=drivers
    ) as web:
        login(web, "USER")
        run_id, sse_err, saved_err, run_err = ask_and_read(
            web, "Hỗ trợ đi lại nội tỉnh là bao nhiêu?"
        )
        run_ids_and_questions.append((run_id, "Hỗ trợ đi lại nội tỉnh là bao nhiêu?"))
    assert sse_err[-1] == {
        "event": "run.completed",
        "status": "UNAVAILABLE",
        "abstain_reason": "source_unavailable",
    }
    assert saved_err[1]["status"] == "UNAVAILABLE"
    assert saved_err[1]["abstain_reason"] == "source_unavailable"
    assert saved_err[1]["policy_version"] == "1"
    assert run_err["status"] == "UNAVAILABLE"
    assert run_err["abstain_reason"] == "source_unavailable"
    assert run_err["policy_version"] == "1"
    assert run_err["policy_action"] == "UNAVAILABLE"

    # Verify technical trace in app.runs never stores question or answer text.
    with psycopg.connect(owner) as db:
        for run_id, question in run_ids_and_questions:
            row = db.execute(
                "SELECT row_to_json(r) FROM app.runs r WHERE run_id=%s", (run_id,)
            ).fetchone()
            assert row is not None
            serialized = json.dumps(row[0], ensure_ascii=False)
            assert question not in serialized
            assert "200.000" not in serialized
            assert "99/2025/NĐ-CP" not in serialized
            assert "EMBED_DOWN" not in serialized


class FakeReranker:
    profile = "trial-reranker-v1"

    def __init__(
        self,
        *,
        scores: Callable[[str, Sequence[str]], list[float]] | None = None,
        fail_with: Exception | None = None,
    ) -> None:
        self.calls: list[tuple[str, list[str]]] = []
        self.scores = scores
        self.fail_with = fail_with

    def rerank(self, query: str, documents: Sequence[str]) -> list[float]:
        self.calls.append((query, list(documents)))
        if self.fail_with is not None:
            raise self.fail_with
        if self.scores is not None:
            return self.scores(query, documents)
        return [float(len(documents) - i) for i in range(len(documents))]


def test_ac5_shared_budget_all_bounds_and_no_unverified_leak(
    infra: tuple[str, dict[str, Driver]],
    active_release: tuple[str, dict[str, str]],
) -> None:
    owner, drivers = infra
    _, versions = active_release

    # 1. Default max_graph_depth is 1; deeper traversal and excessive clarifications are blocked.
    default_budget = BudgetConfig().create()
    assert default_budget.max_graph_depth == 1
    with pytest.raises(BudgetExceededError, match="max_graph_depth"):
        default_budget.check_graph_depth(2)
    default_budget.consume_clarification()
    assert default_budget.clarifications_remaining() == 0
    with pytest.raises(BudgetExceededError, match="max_clarify_per_turn"):
        default_budget.consume_clarification()

    # 2. max_tool_calls exhausted before retrieval finishes -> ABSTAINED, no unverified leak.
    def handle_normal(task: str, payload: dict[str, Any]) -> object:
        if task == "router":
            return {"intents": ["amount_limit"], "complexity": "simple", "out_of_scope": False}
        if task == "answer":
            return {
                "claims": [
                    {
                        "claim_id": "c1",
                        "text": "NHAP_CHUA_KIEM: Định mức giờ chuẩn là 270 giờ chuẩn.",
                        "evidence_refs": [versions["d5-k1@2026-01-02"]],
                    }
                ]
            }
        if task == "verifier":
            return {"verdicts": [{"claim_id": "c1", "support_status": "SUPPORTED"}]}
        raise AssertionError((task, payload))

    with make_client(
        owner,
        model=ScriptedChatModel(handle_normal),
        embeddings=ControlledEmbeddings(),
        graphs=drivers,
        budget_config=BudgetConfig(max_tool_calls=2),
    ) as web:
        login(web, "USER")
        _, sse_tool, saved_tool, run_tool = ask_and_read(
            web, "Định mức giờ chuẩn giảng viên là bao nhiêu?"
        )
    assert sse_tool[-1] == {
        "event": "run.completed",
        "status": "ABSTAINED",
        "abstain_reason": "insufficient_evidence",
        "contact_guidance": {"kind": "unknown", "units": []},
    }
    assert run_tool["trace"]["tool_calls"] <= 2
    assert run_tool["trace"]["budget_exhausted"] == "max_tool_calls"
    assert "NHAP_CHUA_KIEM" not in saved_tool[1]["text"]

    # 3. max_model_calls=1 allows router only, blocks generator before LLM call.
    chat_mc = ScriptedChatModel(handle_normal)
    with make_client(
        owner,
        model=chat_mc,
        embeddings=ControlledEmbeddings(),
        graphs=drivers,
        budget_config=BudgetConfig(max_model_calls=1),
    ) as web:
        login(web, "USER")
        _, sse_mc, saved_mc, run_mc = ask_and_read(
            web, "Định mức giờ chuẩn giảng viên là bao nhiêu?"
        )
    assert sse_mc[-1]["status"] == "ABSTAINED"
    assert run_mc["trace"]["model_calls"] == 1
    assert run_mc["trace"]["budget_exhausted"] == "max_model_calls"
    assert [t for t, _ in chat_mc.structured_calls] == ["router"]
    assert "NHAP_CHUA_KIEM" not in saved_mc[1]["text"]

    # 4. max_iterations=0 stops targeted RETRIEVE_MORE cleanly with 0 iterations.
    def handle_gap(task: str, payload: dict[str, Any]) -> object:
        if task == "router":
            return {"intents": ["amount_limit"], "complexity": "simple", "out_of_scope": False}
        if task == "answer":
            return {
                "claims": [],
                "gaps": [
                    {
                        "gap_id": "g1",
                        "description": "Cần tra cứu thêm",
                        "source_gap": "insufficient_evidence",
                        "retrieval_target": "Khoản 1 Điều 8 02/2026/QĐ-ĐHCT",
                    }
                ],
            }
        raise AssertionError((task, payload))

    with make_client(
        owner,
        model=ScriptedChatModel(handle_gap),
        embeddings=ControlledEmbeddings(),
        graphs=drivers,
        retrieval_config=RetrievalConfig(rrf_top_k=1),
        budget_config=BudgetConfig(max_iterations=0),
    ) as web:
        login(web, "USER")
        _, sse_iter, _, run_iter = ask_and_read(
            web, "Chế độ thanh toán tiền lưu trú công tác theo quy định là bao nhiêu?"
        )
    assert sse_iter[-1]["status"] == "ABSTAINED"
    assert run_iter["trace"]["retrieval_iterations"] == 0

    # 5. max_candidates_per_channel=2 caps every channel AND max_output_tokens=128 is enforced.
    chat_cap = ScriptedChatModel(handle_normal)
    with make_client(
        owner,
        model=chat_cap,
        embeddings=ControlledEmbeddings(),
        graphs=drivers,
        budget_config=BudgetConfig(
            max_candidates_per_channel=2, max_output_tokens=128, max_parallel_tasks=1
        ),
    ) as web:
        login(web, "USER")
        _, sse_cap, _, run_cap = ask_and_read(web, "Định mức giờ chuẩn giảng viên là bao nhiêu?")
    assert sse_cap[-1]["status"] == "ANSWERED"
    assert all(count <= 2 for count in run_cap["trace"]["candidates_by_channel"].values())
    assert all(tokens <= 128 for _, tokens in chat_cap.max_tokens_seen)

    # 6. max_context_tokens blocks oversized prompt BEFORE calling LLM (both router and generator).
    chat_ctx_router = ScriptedChatModel(handle_normal)
    with make_client(
        owner,
        model=chat_ctx_router,
        embeddings=ControlledEmbeddings(),
        graphs=drivers,
        budget_config=BudgetConfig(max_context_tokens=200),
    ) as web:
        login(web, "USER")
        _, sse_ctx_r, saved_ctx_r, run_ctx_r = ask_and_read(
            web, "Định mức giờ chuẩn giảng viên là bao nhiêu?"
        )
    assert sse_ctx_r[-1]["status"] == "ABSTAINED"
    assert run_ctx_r["trace"]["budget_exhausted"] == "max_context_tokens"
    assert chat_ctx_router.structured_calls == []
    assert "NHAP_CHUA_KIEM" not in saved_ctx_r[1]["text"]

    chat_ctx = ScriptedChatModel(handle_normal)
    with make_client(
        owner,
        model=chat_ctx,
        embeddings=ControlledEmbeddings(),
        graphs=drivers,
        budget_config=BudgetConfig(max_context_tokens=1000),
    ) as web:
        login(web, "USER")
        _, sse_ctx, saved_ctx, run_ctx = ask_and_read(
            web, "Định mức giờ chuẩn giảng viên là bao nhiêu?"
        )
    assert sse_ctx[-1]["status"] == "ABSTAINED"
    assert run_ctx["trace"]["budget_exhausted"] == "max_context_tokens"
    assert [t for t, _ in chat_ctx.structured_calls] == ["router"]
    assert "NHAP_CHUA_KIEM" not in saved_ctx[1]["text"]

    # 7. max_regenerations=0 blocks retry on H1 failure and never leaks bad draft.
    bad_attempts = 0

    def handle_bad_draft(task: str, payload: dict[str, Any]) -> object:
        nonlocal bad_attempts
        if task == "router":
            return {"intents": ["amount_limit"], "complexity": "simple", "out_of_scope": False}
        if task == "answer":
            bad_attempts += 1
            return {
                "claims": [
                    {
                        "claim_id": "c1",
                        "text": "NHAP_SAI_REGEN: Định mức giờ chuẩn là 999 giờ chuẩn.",
                        "evidence_refs": [versions["d5-k1@2026-01-02"]],
                    }
                ]
            }
        raise AssertionError((task, payload))

    with make_client(
        owner,
        model=ScriptedChatModel(handle_bad_draft),
        embeddings=ControlledEmbeddings(),
        graphs=drivers,
        budget_config=BudgetConfig(max_regenerations=0),
    ) as web:
        login(web, "USER")
        _, sse_reg, saved_reg, run_reg = ask_and_read(
            web, "Định mức giờ chuẩn giảng viên là bao nhiêu?"
        )
    assert bad_attempts == 1
    assert sse_reg[-1]["status"] == "ABSTAINED"
    assert run_reg["trace"]["regenerations"] == 0
    assert run_reg["trace"]["budget_exhausted"] == "max_regenerations"
    assert "NHAP_SAI_REGEN" not in json.dumps(sse_reg, ensure_ascii=False)
    assert "NHAP_SAI_REGEN" not in saved_reg[1]["text"]

    # 8. deadline_ms exhausted stops cleanly without leaking unverified content.
    class SlowEmbeddings(ControlledEmbeddings):
        def embed(self, texts: list[str]) -> list[list[float]]:
            time.sleep(0.05)
            return super().embed(texts)

    with make_client(
        owner,
        model=ScriptedChatModel(handle_normal),
        embeddings=SlowEmbeddings(),
        graphs=drivers,
        budget_config=BudgetConfig(deadline_ms=10),
    ) as web:
        login(web, "USER")
        _, sse_dl, saved_dl, run_dl = ask_and_read(
            web, "Định mức giờ chuẩn giảng viên là bao nhiêu?"
        )
    assert sse_dl[-1]["status"] == "ABSTAINED"
    assert run_dl["trace"]["budget_exhausted"] == "deadline_ms"
    assert "NHAP_CHUA_KIEM" not in saved_dl[1]["text"]

    # 9. max_parallel_tasks=1 strictly serializes concurrent tool executions.
    peak = 0
    active_count = 0
    guard = threading.Lock()

    class TrackedEmbeddings(ControlledEmbeddings):
        def embed(self, texts: list[str]) -> list[list[float]]:
            nonlocal peak, active_count
            with guard:
                active_count += 1
                peak = max(peak, active_count)
            try:
                time.sleep(0.02)
                return super().embed(texts)
            finally:
                with guard:
                    active_count -= 1

    with make_client(
        owner,
        model=ScriptedChatModel(handle_normal),
        embeddings=TrackedEmbeddings(),
        graphs=drivers,
        budget_config=BudgetConfig(max_parallel_tasks=1),
    ) as web:
        login(web, "USER")
        _, sse_par, _, _ = ask_and_read(web, "Định mức giờ chuẩn giảng viên là bao nhiêu?")
    assert sse_par[-1]["status"] == "ANSWERED"
    assert peak == 1


def test_ac6_reranker_port_fallback_and_fulltext_variant_toggle(
    infra: tuple[str, dict[str, Driver]],
    active_release: tuple[str, dict[str, str]],
) -> None:
    owner, drivers = infra
    _, versions = active_release
    captured_orders: list[list[str]] = []

    def handle(task: str, payload: dict[str, Any]) -> object:
        if task == "router":
            return {"intents": ["amount_limit"], "complexity": "simple", "out_of_scope": False}
        if task == "answer":
            captured_orders.append([e["version_id"] for e in payload["evidence"]])
            target = next(e for e in payload["evidence"] if "270 giờ chuẩn" in e["quote"])
            return {
                "claims": [
                    {
                        "claim_id": "c1",
                        "text": "Định mức giờ chuẩn của giảng viên là 270 giờ chuẩn mỗi năm học.",
                        "evidence_refs": [target["version_id"]],
                    }
                ]
            }
        if task == "verifier":
            return {"verdicts": [{"claim_id": "c1", "support_status": "SUPPORTED"}]}
        raise AssertionError((task, payload))

    q = "Định mức giờ chuẩn giảng viên là bao nhiêu?"

    # 1. Reranker disabled -> FakeReranker is NOT called, baseline RRF order kept.
    reranker_off = FakeReranker(fail_with=RuntimeError("MUST_NOT_RUN"))
    with make_client(
        owner,
        model=ScriptedChatModel(handle),
        embeddings=ControlledEmbeddings(),
        graphs=drivers,
        reranker=reranker_off,
        retrieval_config=RetrievalConfig(reranker_enabled=False),
    ) as web:
        login(web, "USER")
        _, sse_off, _, run_off = ask_and_read(web, q)
    assert sse_off[-1]["status"] == "ANSWERED"
    assert reranker_off.calls == []
    assert run_off["trace"]["reranker_enabled"] is False
    assert run_off["trace"]["reranker_used"] is False
    assert run_off["trace"]["reranker_fallback"] is False
    rrf_baseline = captured_orders[-1]

    # 2. Reranker enabled & fails -> gracefully keeps exact RRF order and sets reranker_fallback=True.
    reranker_err = FakeReranker(fail_with=RuntimeError("RERANKER_DOWN"))
    with make_client(
        owner,
        model=ScriptedChatModel(handle),
        embeddings=ControlledEmbeddings(),
        graphs=drivers,
        reranker=reranker_err,
        retrieval_config=RetrievalConfig(reranker_enabled=True),
    ) as web:
        login(web, "USER")
        _, sse_err, _, run_err = ask_and_read(web, q)
    assert sse_err[-1]["status"] == "ANSWERED"
    assert len(reranker_err.calls) == 1
    assert captured_orders[-1] == rrf_baseline
    assert run_err["trace"]["reranker_enabled"] is True
    assert run_err["trace"]["reranker_used"] is False
    assert run_err["trace"]["reranker_fallback"] is True

    # 3. Reranker enabled & valid -> reorders candidates (putting PHRASE_TEXT first).
    reranker_ok = FakeReranker(
        scores=lambda _q, docs: [10.0 if "270 giờ chuẩn" in d else 1.0 for d in docs]
    )
    with make_client(
        owner,
        model=ScriptedChatModel(handle),
        embeddings=ControlledEmbeddings(),
        graphs=drivers,
        reranker=reranker_ok,
        retrieval_config=RetrievalConfig(reranker_enabled=True),
    ) as web:
        login(web, "USER")
        _, sse_ok, _, run_ok = ask_and_read(web, q)
    assert sse_ok[-1]["status"] == "ANSWERED"
    assert captured_orders[-1][0] == versions["d5-k1@2026-01-02"]
    assert run_ok["trace"]["reranker_used"] is True
    assert run_ok["trace"]["reranker_fallback"] is False

    # 4. Full-text experimental variant toggled on vs turned off returns to F-06 phrase priority.
    assert '"' not in (build_fulltext_query(q, variant="syllable_only") or "")
    assert '"định mức giờ chuẩn"' in (build_fulltext_query(q, variant="f06") or "")

    with make_client(
        owner,
        model=ScriptedChatModel(handle),
        embeddings=ControlledEmbeddings(),
        graphs=drivers,
        retrieval_config=RetrievalConfig(fulltext_variant="syllable_only"),
    ) as web:
        login(web, "USER")
        _, _, _, run_exp = ask_and_read(web, q)
    assert run_exp["trace"]["fulltext_variant"] == "syllable_only"

    with make_client(
        owner,
        model=ScriptedChatModel(handle),
        embeddings=ControlledEmbeddings(),
        graphs=drivers,
        retrieval_config=RetrievalConfig(),  # default: experimental off -> F-06
    ) as web:
        login(web, "USER")
        _, sse_f06, _, run_f06 = ask_and_read(web, q)
    assert sse_f06[-1]["status"] == "ANSWERED"
    assert run_f06["trace"]["fulltext_variant"] == "f06"


def test_regression_policy_consistency_gap_note_and_template_boundary(
    infra: tuple[str, dict[str, Driver]],
    active_release: tuple[str, dict[str, str]],
) -> None:
    from ctu_assistant.ai.retrieval import ExternalRef
    from ctu_assistant.ai.runtime import _build_gap_note

    owner, drivers = infra
    _, versions = active_release

    # 1. Source reference text containing "Anh/Chị" must NEVER be rewritten by address_template,
    #    and mismatched ExternalRef status must NEVER leak into a different reason's note.
    ref_with_pronoun = ExternalRef(
        source_doc_id="D1",
        source_doc_number="01/2026/QĐ-ĐHCT",
        source_doc_title="Quy định thử",
        source_unit_id="u1",
        source_unit_path="Khoản 1 Điều 6",
        source_version_id="v1",
        ref_id="r1",
        status="MISSING_DOCUMENT",
        target_doc_number="99/2025/NĐ-CP",
        target_doc_title="Hướng dẫn cho Anh/Chị viên chức",
        target_unit_location="Điều 10",
    )
    rendered_neutral = _build_gap_note(
        "missing_data", [ref_with_pronoun], partial=True, address="Trung tính"
    )
    assert "Hướng dẫn cho Anh/Chị viên chức" in rendered_neutral
    assert "Vui lòng tra cứu bản chính thức." in rendered_neutral

    rendered_thay_co = _build_gap_note(
        "missing_data", [ref_with_pronoun], partial=True, address="Thầy/Cô"
    )
    assert "Hướng dẫn cho Anh/Chị viên chức" in rendered_thay_co
    assert "Thầy/Cô vui lòng tra cứu bản chính thức." in rendered_thay_co

    rendered_mismatch = _build_gap_note(
        "unresolved_reference", [ref_with_pronoun], partial=True, address="Anh/Chị"
    )
    assert "99/2025/NĐ-CP" not in rendered_mismatch

    rendered_insufficient = _build_gap_note(
        "insufficient_evidence", [ref_with_pronoun], partial=True, address="Anh/Chị"
    )
    assert "99/2025/NĐ-CP" not in rendered_insufficient

    # Ticket 21 keeps c1 after H1 and records a matching PARTIAL action, even without retries.
    def handle(task: str, payload: dict[str, Any]) -> object:
        if task == "router":
            return {"intents": ["amount_limit"], "complexity": "simple", "out_of_scope": False}
        if task == "answer":
            q = payload["question"].casefold()
            if "hai nhận định" in q:
                return {
                    "claims": [
                        {
                            "claim_id": "c1",
                            "text": "Định mức giờ chuẩn của giảng viên là 270 giờ chuẩn mỗi năm học.",
                            "evidence_refs": [versions["d5-k1@2026-01-02"]],
                        },
                        {
                            "claim_id": "c2",
                            "text": "Giảng viên được miễn toàn bộ 270 giờ chuẩn.",
                            "evidence_refs": [versions["d5-k1@2026-01-02"]],
                        },
                    ]
                }
            if "trùng mã gap" in q:
                return {
                    "claims": [
                        {
                            "claim_id": "c1",
                            "text": "Hỗ trợ đi lại nội tỉnh là 200.000 đồng mỗi chuyến.",
                            "evidence_refs": [versions["d6-k1@2026-01-02"]],
                        }
                    ],
                    "gaps": [
                        {
                            "gap_id": "c1",
                            "description": "Thiếu văn bản công tác nước ngoài",
                            "source_gap": "missing_data",
                        }
                    ],
                }
        if task == "verifier":
            if len(payload["claims"]) == 2:
                return {
                    "verdicts": [
                        {"claim_id": "c1", "support_status": "SUPPORTED"},
                        {"claim_id": "c2", "support_status": "UNSUPPORTED"},
                    ]
                }
            return {"verdicts": [{"claim_id": "c1", "support_status": "SUPPORTED"}]}
        raise AssertionError((task, payload))

    with make_client(
        owner,
        model=ScriptedChatModel(handle),
        embeddings=ControlledEmbeddings(),
        graphs=drivers,
        budget_config=BudgetConfig(max_regenerations=0),
    ) as web:
        login(web, "USER")
        _, sse_fail, saved_fail, run_fail = ask_and_read(
            web, "Thử hai nhận định về định mức giờ chuẩn giảng viên?"
        )
        _, sse_col, saved_col, run_col = ask_and_read(
            web, "Thử trùng mã gap cho hỗ trợ đi lại nội tỉnh và công tác nước ngoài?"
        )

    assert sse_fail[-1] == {
        "event": "run.completed",
        "status": "PARTIAL",
        "abstain_reason": "insufficient_evidence",
        "contact_guidance": {"kind": "unknown", "units": []},
    }
    assert [c["claim_id"] for c in saved_fail[1]["claims"]] == ["c1"]
    assert [c["claim_id"] for c in saved_fail[1]["citations"]] == ["c1"]
    assert "miễn toàn bộ" not in str(sse_fail) + str(saved_fail)
    assert run_fail["status"] == "PARTIAL"
    assert run_fail["policy_version"] == "1"
    assert run_fail["policy_action"] == "PARTIAL"

    assert sse_col[-1] == {
        "event": "run.completed",
        "status": "PARTIAL",
        "abstain_reason": "missing_data",
        "contact_guidance": {"kind": "unknown", "units": []},
    }
    assert len(saved_col[1]["citations"]) == 1
    assert run_col["policy_action"] == "PARTIAL"


def test_regression_budget_validation_deadline_and_exhaustion_trace(
    infra: tuple[str, dict[str, Driver]],
    active_release: tuple[str, dict[str, str]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    owner, drivers = infra
    _, versions = active_release

    # 1. BudgetConfig must reject out-of-range bounds up front instead of failing mid-run.
    for bad_kwargs in (
        {"max_candidates_per_channel": 0},
        {"max_candidates_per_channel": 25},
        {"max_parallel_tasks": 0},
        {"max_graph_depth": 0},
        {"deadline_ms": 0},
        {"max_iterations": -1},
    ):
        with pytest.raises(ValueError):
            BudgetConfig(**bad_kwargs)

    # 2. Expired deadline_ms must report 0 retrievals_remaining and 0 clarifications_remaining.
    expired_budget = BudgetConfig(max_iterations=3, max_clarify_per_turn=2, deadline_ms=5).create()
    time.sleep(0.02)
    assert expired_budget.retrievals_remaining() == 0
    assert expired_budget.clarifications_remaining() == 0

    # 3. max_iterations=0 blocking RETRIEVE_MORE records trace.budget_exhausted == "max_iterations".
    def handle_gap(task: str, payload: dict[str, Any]) -> object:
        if task == "router":
            return {"intents": ["amount_limit"], "complexity": "simple", "out_of_scope": False}
        if task == "answer":
            return {
                "claims": [],
                "gaps": [
                    {
                        "gap_id": "g1",
                        "description": "Cần tra cứu thêm",
                        "source_gap": "insufficient_evidence",
                        "retrieval_target": "Khoản 1 Điều 8 02/2026/QĐ-ĐHCT",
                    }
                ],
            }
        raise AssertionError((task, payload))

    with make_client(
        owner,
        model=ScriptedChatModel(handle_gap),
        embeddings=ControlledEmbeddings(),
        graphs=drivers,
        retrieval_config=RetrievalConfig(rrf_top_k=1),
        budget_config=BudgetConfig(max_iterations=0),
    ) as web:
        login(web, "USER")
        _, sse_iter, _, run_iter = ask_and_read(
            web, "Chế độ thanh toán tiền lưu trú công tác theo quy định là bao nhiêu?"
        )
    assert sse_iter[-1]["status"] == "ABSTAINED"
    assert run_iter["trace"]["budget_exhausted"] == "max_iterations"

    # 4. Regeneration skipped due to max_model_calls=3 (router + answer + verifier) records max_model_calls.
    def handle_semantic_fail(task: str, payload: dict[str, Any]) -> object:
        if task == "router":
            return {"intents": ["amount_limit"], "complexity": "simple", "out_of_scope": False}
        if task == "answer":
            return {
                "claims": [
                    {
                        "claim_id": "c1",
                        "text": "Giảng viên được miễn 270 giờ chuẩn.",
                        "evidence_refs": [versions["d5-k1@2026-01-02"]],
                    }
                ]
            }
        if task == "verifier":
            return {"verdicts": [{"claim_id": "c1", "support_status": "UNSUPPORTED"}]}
        raise AssertionError((task, payload))

    with make_client(
        owner,
        model=ScriptedChatModel(handle_semantic_fail),
        embeddings=ControlledEmbeddings(),
        graphs=drivers,
        budget_config=BudgetConfig(max_model_calls=3, max_regenerations=2),
    ) as web:
        login(web, "USER")
        _, sse_mc, _, run_mc = ask_and_read(web, "Định mức giờ chuẩn giảng viên là bao nhiêu?")
    assert sse_mc[-1]["status"] == "ABSTAINED"
    assert run_mc["trace"]["regenerations"] == 0
    assert run_mc["trace"]["budget_exhausted"] == "max_model_calls"

    # 5. True multi-channel concurrency check: embed and fulltext_search must NOT overlap when max_parallel_tasks=1.
    peak = 0
    active_count = 0
    guard = threading.Lock()
    orig_ft = queries.fulltext_search

    def tracked_ft(*args: Any, **kwargs: Any) -> list[dict[str, Any]]:
        nonlocal peak, active_count
        with guard:
            active_count += 1
            peak = max(peak, active_count)
        try:
            time.sleep(0.03)
            return orig_ft(*args, **kwargs)
        finally:
            with guard:
                active_count -= 1

    class TrackedEmbed(ControlledEmbeddings):
        def embed(self, texts: list[str]) -> list[list[float]]:
            nonlocal peak, active_count
            with guard:
                active_count += 1
                peak = max(peak, active_count)
            try:
                time.sleep(0.03)
                return super().embed(texts)
            finally:
                with guard:
                    active_count -= 1

    def handle_ok(task: str, payload: dict[str, Any]) -> object:
        if task == "router":
            return {"intents": ["amount_limit"], "complexity": "simple", "out_of_scope": False}
        if task == "answer":
            return {
                "claims": [
                    {
                        "claim_id": "c1",
                        "text": "Định mức giờ chuẩn của giảng viên là 270 giờ chuẩn mỗi năm học.",
                        "evidence_refs": [versions["d5-k1@2026-01-02"]],
                    }
                ]
            }
        if task == "verifier":
            return {"verdicts": [{"claim_id": "c1", "support_status": "SUPPORTED"}]}
        raise AssertionError((task, payload))

    monkeypatch.setattr(queries, "fulltext_search", tracked_ft)
    with make_client(
        owner,
        model=ScriptedChatModel(handle_ok),
        embeddings=TrackedEmbed(),
        graphs=drivers,
        budget_config=BudgetConfig(max_parallel_tasks=1),
    ) as web:
        login(web, "USER")
        _, sse_par, _, _ = ask_and_read(web, "Định mức giờ chuẩn giảng viên là bao nhiêu?")
    assert sse_par[-1]["status"] == "ANSWERED"
    assert peak == 1


def test_regression_traversal_dedup_targeted_vector_and_four_level_ancestors(
    infra: tuple[str, dict[str, Driver]],
    active_release: tuple[str, dict[str, str]],
    tmp_path: Path,
) -> None:
    from ctu_assistant.builder import intake, plan

    owner, drivers = infra
    release_id, versions = active_release
    driver = drivers["neo4j-blue"]

    # 1. Builder rejects 2-node HAS_CHILD cycle (u1 -> u2 -> u1).
    cyclic_src = put(tmp_path, "Nội dung một.\fNội dung hai.")
    cyclic_doc = intake.Document.model_validate(
        {
            "key": "DC",
            "kind": "Decision",
            "number": "99/2026/QĐ-CYCLE",
            "title": "Văn bản vòng lặp cha con",
            "issuer": "Trường Đại học Cần Thơ",
            "issued": "2026-01-01",
            "effective_from": "2026-01-02",
            "units": [
                {
                    "text": "Nội dung một.",
                    "page": 1,
                    "location": "Điều 1",
                    "key": "u1",
                    "kind": "ARTICLE",
                    "parent": "u2",
                },
                {
                    "text": "Nội dung hai.",
                    "page": 2,
                    "location": "Khoản 1 Điều 1",
                    "key": "u2",
                    "kind": "CLAUSE",
                    "parent": "u1",
                },
            ],
            "method": "manual",
            "source_hash": cyclic_src,
            "distribution": "all",
            "publish_metadata": True,
        }
    )
    with pytest.raises(plan.BuildError, match="parent_cycle"):
        plan.build(tmp_path, {1: cyclic_doc})

    # Resolve real LegalUnit IDs for traversal and ancestor assertions.
    urows = driver.execute_query(
        "MATCH (u:LegalUnit {release_id: $r}) RETURN u.key AS k, u.id AS id",
        parameters_={"r": release_id},
    ).records
    units = {str(r["k"]): str(r["id"]) for r in urows}

    # 2. traverse_one_hop deduplicates targets reached via multiple allowlisted relations
    #    (d8-k1 reached by BOTH CITES from d5-k3 and EFFECT_TARGET from d7-k1).
    t_rows = queries.traverse_one_hop(
        driver,
        release_id=release_id,
        seed_unit_ids=[units["d5-k3"], units["d7-k1"]],
        relations=("CITES", "EFFECT_TARGET"),
        depth=1,
        limit=5,
    )
    t_unit_ids = [str(r["unit_id"]) for r in t_rows]
    assert units["d8-k1"] in t_unit_ids
    assert len(t_unit_ids) == len(set(t_unit_ids)), t_rows

    # 3. traverse_one_hop follows unit-targeted GUIDES (D4 -> d5-k1-a) and doc-level EFFECT_TARGET (D4 -> D1).
    guide_rows = queries.traverse_one_hop(
        driver,
        release_id=release_id,
        seed_unit_ids=[units["d10-k1"]],
        relations=("GUIDES",),
        depth=1,
        limit=5,
    )
    assert units["d5-k1-a"] in [str(r["unit_id"]) for r in guide_rows]

    doc_eff_rows = queries.traverse_one_hop(
        driver,
        release_id=release_id,
        seed_unit_ids=[units["d5-k1"]],
        relations=("EFFECT_TARGET",),
        depth=1,
        limit=5,
    )
    assert units["d10-k1"] in [str(r["unit_id"]) for r in doc_eff_rows]

    # 4. 4-level hierarchy Chương -> Điều -> Khoản -> Điểm returns BOTH chapter and parent_article.
    with make_client(owner, model=None, embeddings=None, graphs=drivers) as web:
        login(web, "USER")
        _, sse_pt, saved_pt, _ = ask_and_read(web, "Xem Điểm a Khoản 1 Điều 5 của 01/2026/QĐ-ĐHCT")
    assert sse_pt[-1]["status"] == "ANSWERED"
    pt_cit = saved_pt[1]["citations"][0]
    assert pt_cit["chapter"] == CHAPTER_TEXT
    assert pt_cit["parent_article"] == ARTICLE_TEXT

    # 5. targeted_retrieve still invokes Vector when traversal only returns an already-known seed,
    #    and tried_targets normalizes case/whitespace so variants do not cause duplicate iterations.
    class TargetVectorEmbeddings(ControlledEmbeddings):
        def _vector(self, text: str) -> list[float]:
            if "trợ cấp phòng lab" in text.casefold():
                return [0.0, 0.0, 0.0, 1.0, 0.0]  # aligns with d6-k2 (no lexical overlap)
            return super()._vector(text)

    rounds = 0

    def handle_targeted_vector(task: str, payload: dict[str, Any]) -> object:
        nonlocal rounds
        if task == "router":
            return {"intents": ["amount_limit"], "complexity": "simple", "out_of_scope": False}
        if task == "answer":
            q = payload["question"].casefold()
            ev_ids = {e["version_id"] for e in payload["evidence"]}
            if "trợ cấp phòng lab" in q or "tiền lưu trú công tác" in q:
                if versions["d6-k2@2026-01-02"] not in ev_ids:
                    return {
                        "claims": [],
                        "gaps": [
                            {
                                "gap_id": "g1",
                                "description": "Cần thêm căn cứ trợ cấp phòng lab",
                                "source_gap": "insufficient_evidence",
                                "retrieval_target": "trợ cấp phòng lab",
                            }
                        ],
                    }
                return {
                    "claims": [
                        {
                            "claim_id": "c1",
                            "text": "Hỗ trợ tài liệu là 300.000 đồng mỗi học kỳ.",
                            "evidence_refs": [versions["d6-k2@2026-01-02"]],
                        }
                    ]
                }
            if "trùng mục tiêu" in q:
                rounds += 1
                target = "Điều 10 99/2025/NĐ-CP" if rounds == 1 else "  điều 10   99/2025/nđ-cp  "
                return {
                    "claims": [],
                    "gaps": [
                        {
                            "gap_id": "g1",
                            "description": "Thiếu nghị định",
                            "source_gap": "missing_data",
                            "retrieval_target": target,
                        }
                    ],
                }
        if task == "verifier":
            return {"verdicts": [{"claim_id": "c1", "support_status": "SUPPORTED"}]}
        raise AssertionError((task, payload))

    with make_client(
        owner,
        model=ScriptedChatModel(handle_targeted_vector),
        embeddings=TargetVectorEmbeddings(),
        graphs=drivers,
        retrieval_config=RetrievalConfig(rrf_top_k=2),
        budget_config=BudgetConfig(max_iterations=2),
    ) as web:
        login(web, "USER")
        _, sse_tv, saved_tv, run_tv = ask_and_read(
            web, "Chế độ thanh toán tiền lưu trú công tác có thêm trợ cấp nào?"
        )
        _, sse_dup, _, run_dup = ask_and_read(
            web, "Thử trùng mục tiêu phụ cấp công tác nước ngoài theo văn bản dẫn chiếu?"
        )

    assert sse_tv[-1]["status"] == "ANSWERED"
    assert saved_tv[1]["citations"][0]["version"]["version_id"] == versions["d6-k2@2026-01-02"]
    assert run_tv["trace"]["retrieval_iterations"] == 1
    assert sse_dup[-1] == {
        "event": "run.completed",
        "status": "ABSTAINED",
        "abstain_reason": "missing_data",
        "contact_guidance": {"kind": "unknown", "units": []},
    }
    assert run_dup["trace"]["retrieval_iterations"] == 1
