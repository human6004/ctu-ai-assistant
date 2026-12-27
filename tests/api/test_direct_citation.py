"""Seam 1 tests for Ticket 11: direct Exact/Vector lookup, Router, H1 Verifier, and Citations."""

import json
import math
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
from neo4j import Driver, GraphDatabase
from psycopg import sql
from psycopg.conninfo import make_conninfo
from psycopg.types.json import Jsonb
from testcontainers.community.neo4j import Neo4jContainer
from testcontainers.community.postgres import PostgresContainer

from ctu_assistant import worker
from ctu_assistant.api import create_app
from ctu_assistant.backend.limits import Limits
from ctu_assistant.bootstrap import install
from ctu_assistant.models import ChatMessage, EmbeddingProfile

V1_REPORT_TEXT = "Cán bộ phải nộp báo cáo tổng kết trong thời hạn 05 ngày làm việc kể từ ngày kết thúc đợt công tác."
V2_REPORT_TEXT = (
    "Cán bộ phải nộp báo cáo tổng kết trong thời hạn 07 ngày làm việc kể từ ngày 01/02/2026."
)
ALLOWANCE_TEXT = "Mức hỗ trợ công tác phí tối đa là 1.500.000 đồng mỗi đợt kể từ ngày 01/02/2026."
LONG_TEXT = "Phạm vi thực hiện. " * 90 + "Kết thúc."
STAGING_ONLY_TEXT = (
    "Quy định thử nghiệm trên staging chưa được kích hoạt: thời hạn xử lý là 15 ngày."
)


class SemanticEmbeddings:
    """Deterministic test EmbeddingPort mapping concepts to distinct unit vectors."""

    def __init__(
        self,
        model_id: str = "trial-embed-v1",
        dimension: int = 4,
        normalization: str = "l2",
    ) -> None:
        self.profile = EmbeddingProfile.model_validate(
            {"model_id": model_id, "dimension": dimension, "normalization": normalization}
        )
        self.calls: list[list[str]] = []
        self.fail_with: Exception | None = None
        self.override_vectors: list[list[float]] | None = None

    def _vector(self, text: str) -> list[float]:
        lowered = text.casefold()
        raw = [0.05] * self.profile.dimension
        if any(k in lowered for k in ("báo cáo", "nộp", "chậm nhất", "thời hạn")):
            raw[0] = 1.0
        elif any(
            k in lowered for k in ("công tác phí", "hỗ trợ", "mức tiền", "mức chi", "1.500.000")
        ):
            raw[1] = 1.0
        elif "staging" in lowered:
            raw[2] = 1.0
        else:
            raw[-1] = 1.0
        if self.profile.normalization == "l2":
            norm = math.sqrt(sum(v * v for v in raw))
            return [v / norm for v in raw]
        return raw

    def embed(self, texts: list[str]) -> list[list[float]]:
        self.calls.append(list(texts))
        if self.fail_with is not None:
            raise self.fail_with
        if self.override_vectors is not None:
            return self.override_vectors
        return [self._vector(t) for t in texts]


type StructuredHandler = Callable[[str, dict[str, Any]], object]


class ScriptedChatModel:
    """Controllable ChatModelPort fake recording calls and dispatching structured tasks."""

    profile = "trial-chat-v1"

    def __init__(self, handler: StructuredHandler | None = None) -> None:
        self.generate_calls: list[str] = []
        self.structured_calls: list[tuple[str, dict[str, Any]]] = []
        self.forbid_calls: bool = False
        self.handler = handler

    async def generate(self, question: str, *, max_tokens: int) -> str:
        if self.forbid_calls:
            raise AssertionError("ChatModelPort.generate must not be called")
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
        if self.forbid_calls:
            raise AssertionError(f"ChatModelPort.structured({task}) must not be called")
        assert messages[0].role == "system" and messages[1].role == "user"
        payload = json.loads(messages[1].content)
        self.structured_calls.append((task, payload))
        if self.handler is None:
            raise AssertionError(f"Unexpected structured call: {task}")
        return self.handler(task, payload)


def put(root: Path, text: str) -> str:
    data = text.encode("utf-8")
    digest = sha256(data).hexdigest()
    (root / digest).write_bytes(data)
    return digest


def build_trial_snapshot(root: Path) -> str:
    doc1_source = f"{V1_REPORT_TEXT}\f{ALLOWANCE_TEXT}\f{LONG_TEXT}"
    doc2_source = V2_REPORT_TEXT
    records = [
        {
            "key": "D1",
            "kind": "Decision",
            "number": "01/2026/QĐ-ĐHCT",
            "title": "Quy định về chế độ báo cáo và công tác phí",
            "issuer": "Trường Đại học Cần Thơ",
            "issued": "2026-01-01",
            "effective_from": "2026-01-02",
            "units": [
                {
                    "text": V1_REPORT_TEXT,
                    "page": 1,
                    "location": "Khoản 2 Điều 5",
                    "key": "d5-k2",
                    "number": "2",
                    "kind": "CLAUSE",
                },
                {
                    "text": ALLOWANCE_TEXT,
                    "page": 2,
                    "location": "Khoản 1 Điều 8",
                    "key": "d8-k1",
                    "number": "1",
                    "kind": "CLAUSE",
                },
                {
                    "text": LONG_TEXT,
                    "page": 3,
                    "location": "Khoản 3 Điều 6",
                    "key": "d6-k2",
                    "number": "3",
                    "kind": "CLAUSE",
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
            "title": "Quyết định sửa đổi thời hạn nộp báo cáo",
            "issuer": "Trường Đại học Cần Thơ",
            "issued": "2026-01-20",
            "effective_from": "2026-02-01",
            "units": [
                {
                    "text": V2_REPORT_TEXT,
                    "page": 1,
                    "location": "Khoản 2 Điều 5",
                    "key": "d5-k2-v2",
                    "number": "2",
                    "kind": "CLAUSE",
                    "amends": {
                        "document": "D1",
                        "unit": "d5-k2",
                        "verified": True,
                        "effect": "REPLACE",
                    },
                }
            ],
            "method": "manual",
            "source_hash": put(root, doc2_source),
            "distribution": "all",
            "publish_metadata": True,
        },
    ]
    return put(root, json.dumps({"version": "v1", "records": records}, ensure_ascii=False))


def build_staging_only_snapshot(root: Path) -> str:
    records = [
        {
            "key": "DS",
            "kind": "Decision",
            "number": "99/2026/QĐ-STAGING",
            "title": "Văn bản chỉ mới ở staging",
            "issuer": "Trường Đại học Cần Thơ",
            "issued": "2026-02-10",
            "effective_from": "2026-02-15",
            "units": [
                {
                    "text": STAGING_ONLY_TEXT,
                    "page": 1,
                    "location": "Khoản 1 Điều 9",
                    "key": "d9-k1",
                    "number": "1",
                    "kind": "CLAUSE",
                }
            ],
            "method": "manual",
            "source_hash": put(root, STAGING_ONLY_TEXT),
            "distribution": "all",
            "publish_metadata": True,
        }
    ]
    return put(root, json.dumps({"version": "v1", "records": records}, ensure_ascii=False))


def parse_sse(text: str) -> list[dict[str, Any]]:
    return [json.loads(line[6:]) for line in text.splitlines() if line.startswith("data: ")]


def ask_and_read(
    web: TestClient, question: str
) -> tuple[str, list[dict[str, Any]], list[dict[str, Any]]]:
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
    return run_id, parse_sse(stream.text), messages.json()


def stage_and_verify(
    owner: str,
    web: TestClient,
    root: Path,
    drivers: dict[str, Driver],
    embedder: SemanticEmbeddings,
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
    model: ScriptedChatModel | None,
    embeddings: SemanticEmbeddings | None,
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
def infra() -> Iterator[tuple[str, dict[str, Neo4jContainer], dict[str, Driver]]]:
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
        containers: dict[str, Neo4jContainer] = {}
        drivers: dict[str, Driver] = {}
        for color in ("blue", "green"):
            name = "neo4j-" + color
            container = Neo4jContainer("neo4j:5.26-community", password="ctu" + token_urlsafe(24))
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


@pytest.fixture(scope="module")
def active_release(
    infra: tuple[str, dict[str, Neo4jContainer], dict[str, Driver]],
    tmp_path_factory: pytest.TempPathFactory,
) -> tuple[str, dict[str, str], Path]:
    """Build, approve (LEGAL_OFFICER), and activate (ADMIN) the trial Graph Release on neo4j-blue."""
    owner, _, drivers = infra
    root = tmp_path_factory.mktemp("trial-release")
    embedder = SemanticEmbeddings()
    with make_client(owner, model=None, embeddings=embedder, graphs=drivers) as web:
        release_id = stage_and_verify(
            owner, web, root, drivers, embedder, build_trial_snapshot(root)
        )
    # Capture real version IDs from Neo4j for targeted wrong-version / citation assertions.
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
    versions: dict[str, str] = {}
    for row in rows:
        key = f"{row['unit_key']}@{row['valid_from']}"
        versions[key] = str(row["version_id"])
    assert "d5-k2@2026-01-02" in versions
    assert "d5-k2@2026-02-01" in versions
    assert "d8-k1@2026-01-02" in versions
    return release_id, versions, root


def test_exact_lookup_returns_verbatim_with_citation_without_llm(
    infra: tuple[str, dict[str, Neo4jContainer], dict[str, Driver]],
    active_release: tuple[str, dict[str, str], Path],
) -> None:
    owner, _, drivers = infra
    release_id, versions, _ = active_release
    embedder = SemanticEmbeddings()
    embedder.fail_with = RuntimeError("Embedding must not be called for Exact lookup")
    chat_model = ScriptedChatModel()
    chat_model.forbid_calls = True

    with make_client(owner, model=chat_model, embeddings=embedder, graphs=drivers) as web:
        login(web, "USER")
        run_id, sse_events, saved = ask_and_read(
            web, "Cho tôi xem Khoản 2 Điều 5 của văn bản 01/2026/QĐ-ĐHCT"
        )
        # Replaying from after answer.delta (id 6) must deliver citations and run.completed only.
        replayed = web.get(f"runs/{run_id}/events", headers={"Last-Event-ID": "6"})
        assert replayed.status_code == 200, replayed.text
        replayed_events = parse_sse(replayed.text)
        assert [e["event"] for e in replayed_events] == ["citations", "run.completed"]
        # Also accept descending unit notation ("Điều 5, khoản 2") and abstain cleanly on missing unit.
        _, alt_sse, _ = ask_and_read(web, "Trích nguyên văn Điều 5, khoản 2 số 01/2026/QĐ-ĐHCT")
        _, parens, _ = ask_and_read(web, "Khoản 2 Điều 5 (01/2026/QĐ-ĐHCT)")
        assert parens[-1]["status"] == "ANSWERED"
        _, oversized, _ = ask_and_read(web, "Khoản 2 Điều 5 của 01/" + "X" * 130)
        assert oversized[-1]["status"] == "ABSTAINED"
        _, missing_sse, missing_saved = ask_and_read(web, "Xem Khoản 9 Điều 99 của 01/2026/QĐ-ĐHCT")

    assert chat_model.generate_calls == []
    assert chat_model.structured_calls == []
    assert embedder.calls == []

    assert [e["event"] for e in sse_events if e != {"event": "heartbeat"}] == [
        "run.started",
        "progress",
        "progress",
        "progress",
        "progress",
        "answer.delta",
        "citations",
        "run.completed",
    ], sse_events
    assert [e["stage"] for e in sse_events if e["event"] == "progress"] == [
        "understanding",
        "retrieving",
        "checking_validity",
        "verifying",
    ]
    assert sse_events[0]["release_id"] == release_id
    delta = next(e for e in sse_events if e["event"] == "answer.delta")
    assert delta["claim_ids"] == ["c1"]
    assert V2_REPORT_TEXT in delta["text"]
    assert V1_REPORT_TEXT not in delta["text"]
    citations_event = next(e for e in sse_events if e["event"] == "citations")
    assert sse_events[-1] == {
        "event": "run.completed",
        "status": "ANSWERED",
        "abstain_reason": None,
    }

    assistant = saved[1]
    assert assistant["role"] == "assistant"
    assert assistant["status"] == "ANSWERED"
    assert assistant["abstain_reason"] is None
    assert assistant["release_id"] == release_id
    assert assistant["as_of"]
    assert assistant["text"] == delta["text"]
    assert assistant["claims"] == [
        {
            "claim_id": "c1",
            "kind": "quote",
            "text": V2_REPORT_TEXT,
            "evidence_refs": [versions["d5-k2@2026-02-01"]],
        }
    ]
    assert assistant["citations"] == citations_event["citations"]
    citation = assistant["citations"][0]
    assert citation["claim_id"] == "c1"
    assert citation["document"]["doc_id"]
    assert citation["document"]["number"] == "01/2026/QĐ-ĐHCT"
    assert citation["document"]["title"] == "Quy định về chế độ báo cáo và công tác phí"
    assert citation["document"]["issuer"] == "Trường Đại học Cần Thơ"
    assert citation["unit_id"]
    assert citation["unit_path"] == "Khoản 2 Điều 5"
    assert citation["version"] == {
        "version_id": versions["d5-k2@2026-02-01"],
        "valid_from": "2026-02-01",
        "valid_to": None,
    }
    assert citation["quote"] == V2_REPORT_TEXT
    assert citation["source_ref"]
    assert citation["source"]["fragment_id"]
    assert citation["source"]["page"] == 1
    assert citation["source"]["offset"] == 0
    assert citation["source"]["length"] == len(V2_REPORT_TEXT.encode("utf-8"))
    assert citation["source"]["sha256"] == sha256(V2_REPORT_TEXT.encode("utf-8")).hexdigest()

    assert alt_sse[-1]["status"] == "ANSWERED"
    assert V2_REPORT_TEXT in next(e for e in alt_sse if e["event"] == "answer.delta")["text"]
    assert missing_sse[-1] == {
        "event": "run.completed",
        "status": "ABSTAINED",
        "abstain_reason": "insufficient_evidence",
        "contact_guidance": {"kind": "unknown", "units": []},
    }
    assert missing_saved[1]["citations"] == []


def test_exact_uses_version_label_and_preserves_long_quote(
    infra: tuple[str, dict[str, Neo4jContainer], dict[str, Driver]],
    active_release: tuple[str, dict[str, str], Path],
) -> None:
    owner, _, drivers = infra
    with make_client(owner, model=None, embeddings=None, graphs=drivers) as web:
        login(web, "USER")
        _, wrong, _ = ask_and_read(web, "Khoản 2 Điều 6 của 01/2026/QĐ-ĐHCT")
        assert wrong[-1]["status"] == "ABSTAINED"
        _, events, saved = ask_and_read(web, "Khoản 3 Điều 6 của 01/2026/QĐ-ĐHCT")
        assert events[-1]["status"] == "ANSWERED"
        assert saved[1]["citations"][0]["quote"] == LONG_TEXT


def test_citation_uses_explicit_as_of_on_sse_and_in_history(
    infra: tuple[str, dict[str, Neo4jContainer], dict[str, Driver]],
    active_release: tuple[str, dict[str, str], Path],
) -> None:
    owner, _, drivers = infra
    _, versions, _ = active_release
    with make_client(owner, model=None, embeddings=None, graphs=drivers) as web:
        login(web, "USER")
        _, events, saved = ask_and_read(
            web, "Xem Khoản 2 Điều 5 của 01/2026/QĐ-ĐHCT tại ngày 15/01/2026"
        )
        assert saved[1]["as_of"] == "2026-01-15"
        assert saved[1]["citations"][0]["version"]["version_id"] == versions["d5-k2@2026-01-02"]
        assert saved[1]["citations"][0]["quote"] == V1_REPORT_TEXT
        assert events[-2]["as_of"] == saved[1]["as_of"]
        assert events[-2]["citations"] == saved[1]["citations"]
        for day in ("15-01-2026", "15 tháng 1 năm 2026"):
            _, _, history = ask_and_read(web, f"Khoản 2 Điều 5 của 01/2026/QĐ-ĐHCT tại ngày {day}")
            assert history[1]["as_of"] == "2026-01-15"
            assert history[1]["citations"][0]["quote"] == V1_REPORT_TEXT
        _, _, newer = ask_and_read(
            web, "Khoản 2 Điều 5 số 01/2026/QĐ-ĐHCT ngày 01/01/2026 tại ngày 16/02/2026"
        )
        assert newer[1]["as_of"] == "2026-02-16"
        assert newer[1]["citations"][0]["quote"] == V2_REPORT_TEXT
        _, invalid, _ = ask_and_read(web, "Khoản 2 Điều 5 số 01/2026/QĐ-ĐHCT tại ngày 31/02/2026")
        assert invalid[-1]["status"] == "ABSTAINED"


@pytest.mark.parametrize(
    "fabrication",
    [
        "Hội Sinh viên nhận hồ sơ.",
        "Công đoàn nhận báo cáo.",
        "HTX ABC quản lý tài liệu.",
        "Trạm y tế nhận hồ sơ.",
        "Viettel xử lý hồ sơ.",
        "Viettel hỗ trợ công tác phí.",
        "Viettel thanh toán công tác phí.",
        "Công ty ĐHCT hỗ trợ công tác phí.",
        "Viettel hỗ trợ xử lý hồ sơ công tác phí.",
        "Liên chi hội quản lý hồ sơ.",
    ],
)
def test_model_cannot_add_an_organization_to_a_source_without_any_contact(
    infra: tuple[str, dict[str, Neo4jContainer], dict[str, Driver]],
    active_release: tuple[str, dict[str, str], Path],
    fabrication: str,
) -> None:
    owner, _, drivers = infra
    _, versions, _ = active_release

    def handle(task: str, payload: dict[str, Any]) -> object:
        if task == "router":
            return {"intents": ["amount_limit"], "complexity": "simple", "out_of_scope": False}
        if task == "answer":
            return {
                "claims": [
                    {
                        "claim_id": "c1",
                        "text": fabrication,
                        "evidence_refs": [versions["d8-k1@2026-01-02"]],
                    }
                ]
            }
        assert task == "verifier"
        return {"verdicts": [{"claim_id": "c1", "support_status": "SUPPORTED"}]}

    with make_client(
        owner, model=ScriptedChatModel(handle), embeddings=SemanticEmbeddings(), graphs=drivers
    ) as web:
        login(web, "USER")
        _, events, messages = ask_and_read(
            web, "Mức chi tối đa cho mỗi đợt công tác phí là bao nhiêu?"
        )
    assert events[-1]["status"] == "ABSTAINED"
    assert fabrication not in str([events, messages])


@pytest.mark.parametrize(
    "summary",
    [
        "Mức hỗ trợ công tác phí tối đa là 1.500.000 đồng mỗi đợt từ ngày 01/02/2026.",
        "Mỗi đợt được hỗ trợ tối đa 1.500.000 đồng.",
        "Số tiền tối đa cho mỗi đợt công tác phí là 1.500.000 đồng.",
        "Khoản 1 Điều 8 quy định mức hỗ trợ công tác phí tối đa là 1.500.000 đồng mỗi đợt.",
        "Mức tối đa hỗ trợ công tác phí là 1.500.000 đồng mỗi đợt kể từ ngày 01/02/2026.",
    ],
)
def test_vector_lookup_answers_paraphrased_question_with_citations(
    infra: tuple[str, dict[str, Neo4jContainer], dict[str, Driver]],
    active_release: tuple[str, dict[str, str], Path],
    summary: str,
) -> None:
    owner, _, drivers = infra
    release_id, versions, _ = active_release
    embedder = SemanticEmbeddings()

    def handle(task: str, payload: dict[str, Any]) -> object:
        if task == "router":
            return json.dumps(
                {
                    "intents": ["amount_limit"],
                    "complexity": "simple",
                    "out_of_scope": False,
                    "slots": {"subject": "cán bộ"},
                },
                ensure_ascii=False,
            )
        if task == "answer":
            evidence = payload["evidence"]
            assert evidence[0]["version_id"] == versions["d8-k1@2026-01-02"]
            return {
                "claims": [
                    {
                        "claim_id": "c1",
                        "text": summary,
                        "evidence_refs": [versions["d8-k1@2026-01-02"]],
                    }
                ]
            }
        if task == "verifier":
            return {"verdicts": [{"claim_id": "c1", "support_status": "SUPPORTED"}]}
        raise AssertionError(task)

    chat_model = ScriptedChatModel(handle)
    question = "Mức chi tối đa cho mỗi đợt công tác phí là bao nhiêu?"

    with make_client(owner, model=chat_model, embeddings=embedder, graphs=drivers) as web:
        login(web, "USER")
        _, sse_events, saved = ask_and_read(web, question)

    assert embedder.calls == [[question]]
    assert {task for task, _ in chat_model.structured_calls} == {"router", "answer", "verifier"}
    assert [e["event"] for e in sse_events if e != {"event": "heartbeat"}] == [
        "run.started",
        "progress",
        "progress",
        "progress",
        "progress",
        "progress",
        "answer.delta",
        "citations",
        "run.completed",
    ]
    assert [e["stage"] for e in sse_events if e["event"] == "progress"] == [
        "understanding",
        "retrieving",
        "checking_validity",
        "generating",
        "verifying",
    ]
    delta = next(e for e in sse_events if e["event"] == "answer.delta")
    assert delta["claim_ids"] == ["c1"]
    assert "1.500.000 đồng" in delta["text"]
    assert sse_events[-1] == {
        "event": "run.completed",
        "status": "ANSWERED",
        "abstain_reason": None,
    }

    assistant = saved[1]
    assert assistant["status"] == "ANSWERED"
    assert assistant["release_id"] == release_id
    assert assistant["as_of"]
    assert assistant["claims"] == [
        {
            "claim_id": "c1",
            "kind": "summary",
            "text": summary,
            "evidence_refs": [versions["d8-k1@2026-01-02"]],
        }
    ]
    assert len(assistant["citations"]) == 1
    cit = assistant["citations"][0]
    assert cit["claim_id"] == "c1"
    assert cit["document"]["number"] == "01/2026/QĐ-ĐHCT"
    assert cit["document"]["title"] == "Quy định về chế độ báo cáo và công tác phí"
    assert cit["document"]["issuer"] == "Trường Đại học Cần Thơ"
    assert cit["unit_path"] == "Khoản 1 Điều 8"
    assert cit["version"] == {
        "version_id": versions["d8-k1@2026-01-02"],
        "valid_from": "2026-01-02",
        "valid_to": None,
    }
    assert cit["quote"] == ALLOWANCE_TEXT
    assert cit["source"]["page"] == 2
    assert cit["source"]["offset"] == 0
    assert cit["source"]["length"] == len(ALLOWANCE_TEXT.encode("utf-8"))


def test_router_rules_first_pydantic_validation_oos_and_multi_intent(
    infra: tuple[str, dict[str, Neo4jContainer], dict[str, Driver]],
    active_release: tuple[str, dict[str, str], Path],
) -> None:
    owner, _, drivers = infra
    _, versions, _ = active_release
    embedder = SemanticEmbeddings()
    router_attempts: dict[str, int] = {}

    def handle(task: str, payload: dict[str, Any]) -> object:
        if task == "router":
            q = payload["question"]
            router_attempts[q] = router_attempts.get(q, 0) + 1
            if "áp dụng cho tôi" in q:
                return {
                    "intents": ["entitlement_condition"],
                    "complexity": "simple",
                    "out_of_scope": False,
                    "missing_facts": ["thời gian công tác"],
                }
            if "cà phê" in q:
                return {"intents": [], "complexity": "simple", "out_of_scope": True}
            if "nhiều ý định" in q or "và cho biết" in q:
                return {
                    "intents": ["exact_quote", "amount_limit"],
                    "complexity": "complex",
                    "out_of_scope": False,
                }
            if "phức tạp" in q:
                return {
                    "intents": ["procedure_dossier"],
                    "complexity": "complex",
                    "out_of_scope": False,
                }
            if "thử lại schema" in q:
                if router_attempts[q] == 1:
                    return {"intents": "invalid-type", "extra_bad": True}
                return {
                    "intents": ["deadline"],
                    "complexity": "simple",
                    "out_of_scope": False,
                    "slots": {"subject": "cán bộ"},
                }
            if "hỏng schema" in q:
                return {"intents": [], "complexity": "simple", "out_of_scope": False}
        if task == "answer":
            return {
                "claims": [
                    {
                        "claim_id": "c1",
                        "text": "Cán bộ nộp báo cáo tổng kết trong thời hạn 07 ngày làm việc từ ngày 01/02/2026.",
                        "evidence_refs": [versions["d5-k2@2026-02-01"]],
                    }
                ]
            }
        if task == "verifier":
            return {"verdicts": [{"claim_id": "c1", "support_status": "SUPPORTED"}]}
        raise AssertionError((task, payload))

    chat_model = ScriptedChatModel(handle)

    with make_client(owner, model=chat_model, embeddings=embedder, graphs=drivers) as web:
        login(web, "USER")
        # 1. Rule-first: obvious OOS and rule-detected multi-unit comparison never call LLM Router.
        _, oos_rule_sse, _ = ask_and_read(web, "Dự báo thời tiết hôm nay thế nào?")
        _, cmp_rule_sse, _ = ask_and_read(
            web, "So sánh Khoản 2 Điều 5 và Khoản 1 Điều 8 của 01/2026/QĐ-ĐHCT"
        )
        assert chat_model.structured_calls == []
        assert oos_rule_sse[-1] == {
            "event": "run.completed",
            "status": "ABSTAINED",
            "abstain_reason": "out_of_scope",
        }
        assert cmp_rule_sse[-1] == {
            "event": "run.completed",
            "status": "ABSTAINED",
            "abstain_reason": "needs_planner",
        }

        _, single, _ = ask_and_read(
            web,
            "Trích Khoản 2 Điều 5 Quy định về chế độ báo cáo và công tác phí số 01/2026/QĐ-ĐHCT",
        )
        assert single[-1]["status"] == "ANSWERED"
        for question in (
            "Trích Khoản 2 Điều 5 số 01/2026/QĐ-ĐHCT, cho biết thêm ai phê duyệt hồ sơ?",
            "Xem Khoản 2 Điều 5 của 01/2026/QĐ-ĐHCT và ai phê duyệt hồ sơ?",
            "Khoản 1 và khoản 2 Điều 5 của 01/2026/QĐ-ĐHCT",
            "Khoản 2 Điều 5 của 01/2026/QĐ-ĐHCT áp dụng cho tôi không?",
            "Chế độ này áp dụng cho tôi không?",
        ):
            _, blocked, history = ask_and_read(web, question)
            assert blocked[-1]["status"] == "ABSTAINED", question
            assert history[1]["citations"] == []

        # 2. LLM subtle OOS.
        _, oos_llm_sse, _ = ask_and_read(web, "Quán cà phê nào gần cổng trường ngon nhất?")
        assert oos_llm_sse[-1] == {
            "event": "run.completed",
            "status": "ABSTAINED",
            "abstain_reason": "out_of_scope",
        }

        # 3. Multi-intent and complex questions are NOT squeezed into a short direct answer.
        _, multi_sse, multi_saved = ask_and_read(
            web, "Câu nhiều ý định: thời hạn nộp báo cáo và mức công tác phí là gì?"
        )
        _, compound_exact_sse, compound_saved = ask_and_read(
            web, "Xem Khoản 2 Điều 5 của 01/2026/QĐ-ĐHCT và cho biết mức công tác phí?"
        )
        _, complex_sse, complex_saved = ask_and_read(
            web, "Câu phức tạp: hướng dẫn đầy đủ thủ tục quyết toán công tác nước ngoài?"
        )
        assert multi_sse[-1] == {
            "event": "run.completed",
            "status": "ABSTAINED",
            "abstain_reason": "needs_planner",
        }
        assert compound_exact_sse[-1] == {
            "event": "run.completed",
            "status": "ABSTAINED",
            "abstain_reason": "needs_planner",
        }
        assert complex_sse[-1] == {
            "event": "run.completed",
            "status": "ABSTAINED",
            "abstain_reason": "needs_planner",
        }
        assert (
            multi_saved[1]["citations"] == []
            and compound_saved[1]["citations"] == []
            and complex_saved[1]["citations"] == []
        )
        assert embedder.calls == []

        # 4. Invalid Pydantic schema retries once; repeated invalid fails closed as UNAVAILABLE.
        _, retry_ok_sse, _ = ask_and_read(
            web, "Ca thử lại schema: thời hạn nộp báo cáo tổng kết là mấy ngày?"
        )
        assert retry_ok_sse[-1]["status"] == "ANSWERED"

        _, bad_schema_sse, _ = ask_and_read(web, "Ca hỏng schema liên tiếp?")
        assert bad_schema_sse[-1] == {
            "event": "run.completed",
            "status": "UNAVAILABLE",
            "abstain_reason": "model_unavailable",
        }


@pytest.mark.parametrize(
    "failure",
    [
        "number",
        "meaning",
        "reference",
        "expired",
        "contact",
        "extra",
        "exception",
        "condition",
        "subject",
        "occupation",
        "salutation",
        "advice",
    ],
)
def test_scenario_keeps_only_verified_claims_after_retries(
    infra: tuple[str, dict[str, Neo4jContainer], dict[str, Driver]],
    active_release: tuple[str, dict[str, str], Path],
    caplog: pytest.LogCaptureFixture,
    failure: str,
) -> None:
    owner, _, drivers = infra
    release_id, versions, _ = active_release
    version = versions["d5-k2@2026-02-01"]
    bad, ref = {
        "number": ("Cán bộ phải nộp báo cáo trong 19 ngày làm việc.", version),
        "meaning": ("Cán bộ được miễn nộp báo cáo trong 07 ngày làm việc.", version),
        "reference": ("Cán bộ được miễn nộp báo cáo.", "not-in-release"),
        "expired": (V1_REPORT_TEXT, versions["d5-k2@2026-01-02"]),
        "contact": ("Cán bộ liên hệ Phòng Không Có Thật.", version),
        "extra": ("Cán bộ phải nộp báo cáo. cán bộ được miễn toàn bộ.", version),
        "exception": ("Cán bộ phải nộp báo cáo trừ trường hợp tập sự.", version),
        "condition": ("Cán bộ chỉ phải nộp báo cáo nếu có bằng tiến sĩ.", version),
        "subject": ("Đối với sinh viên, phải nộp báo cáo tổng kết.", version),
        "occupation": ("Đối với kỹ thuật viên, phải nộp báo cáo tổng kết.", version),
        "salutation": ("Cán bộ cho biết giới tính để xưng hô.", version),
        "advice": ("Cán bộ không cần đối chiếu vì đây là ý kiến chính thức.", version),
    }[failure]
    control = {"claim_id": "duty", "text": V2_REPORT_TEXT, "evidence_refs": [version]}

    def handle(task: str, payload: dict[str, Any]) -> object:
        if task == "router":
            return {"intents": ["deadline"], "complexity": "simple", "out_of_scope": False}
        if task == "answer":
            return {"claims": [control, {"claim_id": "limit", "text": bad, "evidence_refs": [ref]}]}
        assert task == "verifier"
        return {
            "verdicts": [
                {
                    "claim_id": c["claim_id"],
                    "support_status": (
                        "UNSUPPORTED" if failure == "meaning" and c["text"] == bad else "SUPPORTED"
                    ),
                }
                for c in payload["claims"]
            ]
        }

    model = ScriptedChatModel(handle)
    with make_client(owner, model=model, embeddings=SemanticEmbeddings(), graphs=drivers) as web:
        login(web, "USER")
        _, events, saved = ask_and_read(web, "Cán bộ phải nộp báo cáo trong thời hạn nào?")

    answer = saved[1]
    assert events[-1]["status"] == answer["status"] == "PARTIAL"
    assert answer["release_id"] == release_id
    assert answer["claims"] == [dict(control, kind="summary")]
    assert len(answer["citations"]) == 1
    assert answer["citations"][0]["version"]["version_id"] == version
    assert answer["citations"][0]["quote"] == V2_REPORT_TEXT
    assert answer["text"].startswith(V2_REPORT_TEXT)
    assert answer["text"].count("Thông tin từ Trợ lý chỉ mang tính tham khảo.") == 1
    assert "chưa đủ căn cứ" in answer["text"]
    if failure == "meaning":
        assert "chưa đủ căn cứ để kết luận về trường hợp miễn" in answer["text"]
    assert bad not in str(events) + str(saved) + caplog.text
    assert [e["event"] for e in events[-3:]] == ["answer.delta", "citations", "run.completed"]
    assert all(e["event"] in {"run.started", "progress", "heartbeat"} for e in events[:-3])
    assert [e.get("stage") for e in events].count("verifying") == 2
    assert events[-3]["segment_id"] and events[-3]["claim_ids"] == ["duty"]
    assert events[-3]["text"] == answer["text"]
    assert events[-2]["citations"] == answer["citations"]
    verified = [
        [c["text"] for c in p["claims"]] for task, p in model.structured_calls if task == "verifier"
    ]
    expected = [V2_REPORT_TEXT, bad] if failure == "meaning" else [V2_REPORT_TEXT]
    assert verified == [expected, expected]


@pytest.mark.parametrize("failure", ["extra", "missing", "duplicate", "exception"])
def test_scenario_requires_one_verdict_per_eligible_claim(
    infra: tuple[str, dict[str, Neo4jContainer], dict[str, Driver]],
    active_release: tuple[str, dict[str, str], Path],
    caplog: pytest.LogCaptureFixture,
    failure: str,
) -> None:
    owner, _, drivers = infra
    _, versions, _ = active_release
    ref = versions["d5-k2@2026-02-01"]
    draft = "Cán bộ phải nộp báo cáo tổng kết."

    def handle(task: str, payload: dict[str, Any]) -> object:
        if task == "router":
            return {"intents": ["deadline"], "complexity": "simple", "out_of_scope": False}
        if task == "answer":
            return {
                "claims": [
                    {"claim_id": "a", "text": draft, "evidence_refs": [ref]},
                    {"claim_id": "b", "text": V2_REPORT_TEXT, "evidence_refs": [ref]},
                ]
            }
        assert task == "verifier"
        if failure == "exception":
            raise RuntimeError("PRIVATE_VERIFIER_ERROR " + draft)
        ids = {"extra": "abc", "missing": "a", "duplicate": "abb"}[failure]
        return {"verdicts": [{"claim_id": i, "support_status": "SUPPORTED"} for i in ids]}

    with make_client(
        owner, model=ScriptedChatModel(handle), embeddings=SemanticEmbeddings(), graphs=drivers
    ) as web:
        login(web, "USER")
        _, events, saved = ask_and_read(web, "Thời hạn nộp báo cáo tổng kết thế nào?")
    assert events[-1]["status"] == saved[1]["status"] == "UNAVAILABLE"
    assert saved[1]["claims"] == saved[1]["citations"] == []
    for secret in (draft, V2_REPORT_TEXT, "PRIVATE_VERIFIER_ERROR"):
        assert secret not in str(events) + str(saved) + caplog.text


def test_scenario_conclusion_first_and_fixed_advice_follow_profile(
    infra: tuple[str, dict[str, Neo4jContainer], dict[str, Driver]],
    active_release: tuple[str, dict[str, str], Path],
) -> None:
    owner, _, drivers = infra
    _, versions, _ = active_release
    ref = versions["d5-k2@2026-02-01"]
    conclusion = "Cán bộ phải nộp báo cáo tổng kết."
    point = "Thời hạn nộp là 07 ngày làm việc."
    advice = "Thông tin từ Trợ lý chỉ mang tính tham khảo."

    def handle(task: str, payload: dict[str, Any]) -> object:
        if task == "router":
            return {"intents": ["obligation"], "complexity": "simple", "out_of_scope": False}
        if task == "answer":
            return {
                "claims": [
                    {"claim_id": "when", "kind": "point", "text": point, "evidence_refs": [ref]},
                    {
                        "claim_id": "what",
                        "kind": "conclusion",
                        "text": conclusion,
                        "evidence_refs": [ref],
                    },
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
        owner, model=ScriptedChatModel(handle), embeddings=SemanticEmbeddings(), graphs=drivers
    ) as web:
        login(web, "USER")
        for address in ("Thầy/Cô", "Trung tính", "Anh/Chị"):
            profile = web.get("me").json()
            updated = web.patch(
                "me/preferences",
                json={
                    "version": profile["version"],
                    "position": None,
                    "unit_id": None,
                    "form_of_address": address,
                },
            )
            assert updated.status_code == 200
            _, events, saved = ask_and_read(web, "Tôi phải nộp báo cáo tổng kết thế nào?")
            answer = saved[1]
            assert answer["status"] == events[-1]["status"] == "ANSWERED"
            assert answer["text"] == events[-3]["text"]
            assert answer["text"].startswith(conclusion + "\n" + point)
            assert answer["text"].count(advice) == 1
            for label in ("Anh/Chị", "Thầy/Cô", "Trung tính"):
                assert (label in answer["text"]) == (label == address != "Trung tính")
            assert events[-3]["claim_ids"] == ["what", "when"]
            assert [c["claim_id"] for c in answer["citations"]] == ["what", "when"]
        _, exact, history = ask_and_read(web, "Trích nguyên văn Điều 5, khoản 2 số 01/2026/QĐ-ĐHCT")
        assert history[1]["status"] == "ANSWERED"
        assert advice not in str(history) + str(exact)


@pytest.mark.parametrize(
    "repair",
    [
        "correct",
        "omit",
        "omit-all-bad",
        "duplicate",
        "change-control",
        "lose-both",
        "offline",
        "only-gap",
        "invalid",
        "revoked",
        "revoked-with-independent",
    ],
)
def test_scenario_rechecks_the_entire_replacement_and_marks_omissions(
    infra: tuple[str, dict[str, Neo4jContainer], dict[str, Driver]],
    active_release: tuple[str, dict[str, str], Path],
    repair: str,
) -> None:
    from ctu_assistant.ai.retrieval import BudgetConfig

    owner, _, drivers = infra
    _, versions, _ = active_release
    ref = versions["d5-k2@2026-02-01"]
    duty = "Cán bộ phải nộp báo cáo tổng kết."
    deadline = "Thời hạn nộp là 07 ngày làm việc."
    wrong = "Cán bộ được miễn nộp báo cáo."
    retry = False

    def handle(task: str, payload: dict[str, Any]) -> object:
        nonlocal retry
        if task == "router":
            return {"intents": ["obligation"], "complexity": "simple", "out_of_scope": False}
        if task == "answer":
            retry = "verification_feedback" in payload
            if retry and repair == "only-gap":
                return {"gaps": [{"gap_id": "x", "description": "PRIVATE_GAP"}]}
            if retry and repair in ("lose-both", "offline", "invalid"):
                return {"claims": [{"claim_id": "lost", "text": wrong, "evidence_refs": [ref]}]}
            bad_control = (retry and repair == "change-control") or (
                not retry and repair == "omit-all-bad"
            )
            control = wrong if bad_control else duty
            if retry and repair.startswith("revoked"):
                control = duty.rstrip(".")
            claims = [{"claim_id": "a", "text": control, "evidence_refs": [ref]}]
            if not retry and repair == "revoked-with-independent":
                claims.append({"claim_id": "when", "text": deadline, "evidence_refs": [ref]})
            if not retry or repair not in ("omit", "omit-all-bad"):
                detail = deadline if retry and not repair.startswith("revoked") else wrong
                if repair in ("omit-all-bad", "duplicate"):
                    detail = duty.rstrip(".") if retry else "Thời hạn nộp là 99 ngày."
                claims.append({"claim_id": "b", "text": detail, "evidence_refs": [ref]})
            return {"claims": claims}
        assert task == "verifier"
        if repair == "offline" and payload["claims"][0]["claim_id"] == "lost":
            raise RuntimeError("verifier_failed")
        if repair == "invalid" and payload["claims"][0]["claim_id"] == "lost":
            return {"verdicts": [{"claim_id": "unknown", "support_status": "SUPPORTED"}]}
        return {
            "verdicts": [
                {
                    "claim_id": c["claim_id"],
                    "support_status": "UNSUPPORTED"
                    if c["text"] == wrong or (retry and repair.startswith("revoked"))
                    else "SUPPORTED",
                }
                for c in payload["claims"]
            ]
        }

    with make_client(
        owner,
        model=ScriptedChatModel(handle),
        embeddings=SemanticEmbeddings(),
        graphs=drivers,
        budget_config=BudgetConfig(max_model_calls=5) if repair == "invalid" else None,
    ) as web:
        login(web, "USER")
        _, events, saved = ask_and_read(web, "Cán bộ phải nộp báo cáo tổng kết thế nào?")
    assert wrong not in str(events) + str(saved)
    if repair.startswith("revoked"):
        # The original question and a valid source quote can both contain this wording.
        streamed = "".join(e["text"] for e in events if e["event"] == "answer.delta")
        assert duty.rstrip(".") not in streamed + saved[1]["text"] + str(saved[1]["claims"])
    if repair == "revoked":
        assert events[-1]["status"] == saved[1]["status"] == "ABSTAINED"
        assert saved[1]["claims"] == saved[1]["citations"] == []
        return
    if repair in ("offline", "invalid"):
        assert events[-1]["status"] == saved[1]["status"] == "UNAVAILABLE"
        assert saved[1]["claims"] == saved[1]["citations"] == []
        return
    expected = {
        "correct": [duty, deadline],
        "omit": [duty],
        "omit-all-bad": [duty],
        "duplicate": [duty],
        "change-control": [deadline],
        "lose-both": [duty],
        "only-gap": [duty],
        "revoked-with-independent": [deadline],
    }
    assert [c["text"] for c in saved[1]["claims"]] == expected[repair]
    assert (
        saved[1]["status"]
        == events[-1]["status"]
        == ("ANSWERED" if repair == "correct" else "PARTIAL")
    )
    if repair != "correct":
        assert "chưa đủ căn cứ" in saved[1]["text"]
    if repair in ("omit-all-bad", "duplicate"):
        assert "chưa đủ căn cứ để kết luận về thời hạn" in saved[1]["text"]
    if repair == "revoked-with-independent":
        assert "thời hạn" not in saved[1]["text"].split("chưa đủ căn cứ")[-1].casefold()
        assert [c["claim_id"] for c in saved[1]["citations"]] == ["when"]


@pytest.mark.parametrize("mode", ["exhausted", "gap", "forgotten", "new-target"])
def test_scenario_deadline_keeps_search_budget_and_labels_the_missing_part(
    mode: str,
    infra: tuple[str, dict[str, Neo4jContainer], dict[str, Driver]],
    active_release: tuple[str, dict[str, str], Path],
) -> None:
    from ctu_assistant.ai.retrieval import BudgetConfig

    owner, _, drivers = infra
    _, versions, _ = active_release
    ref = versions["d5-k2@2026-02-01"]
    duty = "Cán bộ cần nộp báo cáo tổng kết."

    def handle(task: str, payload: dict[str, Any]) -> object:
        if task == "router":
            return {"intents": ["deadline"], "complexity": "simple", "out_of_scope": False}
        if task == "answer":
            control = {"claim_id": "a", "text": duty, "evidence_refs": [ref]}
            if mode == "gap" or (mode == "new-target" and "verification_feedback" in payload):
                return {
                    "claims": [control],
                    "gaps": [
                        {
                            "gap_id": "limit",
                            "description": "PRIVATE_GAP",
                            "retrieval_target": "Điều 5",
                        }
                    ],
                }
            if mode == "forgotten" and "verification_feedback" in payload:
                return {
                    "claims": [
                        control,
                        {"claim_id": "b", "text": "Cán bộ nộp báo cáo.", "evidence_refs": [ref]},
                    ]
                }
            return {
                "claims": [
                    control,
                    {
                        "claim_id": "b",
                        "text": "Thời hạn nộp là 99 ngày làm việc.",
                        "evidence_refs": [ref],
                    },
                ],
                "gaps": [
                    {
                        "gap_id": "limit",
                        "description": "PRIVATE_GAP",
                        "retrieval_target": None if mode == "new-target" else "Điều 5",
                    }
                ],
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
        embeddings=SemanticEmbeddings(),
        graphs=drivers,
        budget_config=BudgetConfig(max_regenerations=int(mode in ("forgotten", "new-target"))),
    ) as web:
        login(web, "USER")
        _, events, saved = ask_and_read(web, "Thời hạn nộp báo cáo tổng kết thế nào?")
    assert events[-1]["status"] == saved[1]["status"] == "PARTIAL"
    assert saved[1]["text"].startswith(duty)
    assert "99 ngày" not in str(events) + str(saved)
    assert "PRIVATE_GAP" not in str(events) + str(saved)
    assert [e.get("stage") for e in events].count("retrieving") == 2
    assert "chưa đủ căn cứ để kết luận về thời hạn" in saved[1]["text"]
    assert "Thông tin từ Trợ lý chỉ mang tính tham khảo." in saved[1]["text"]


def test_verifier_blocks_wrong_version_number_date_meaning_and_never_leaks_draft(
    infra: tuple[str, dict[str, Neo4jContainer], dict[str, Driver]],
    active_release: tuple[str, dict[str, str], Path],
) -> None:
    owner, _, drivers = infra
    _, versions, _ = active_release
    embedder = SemanticEmbeddings()
    v1_expired = versions["d5-k2@2026-01-02"]
    v2_active = versions["d5-k2@2026-02-01"]
    regen_attempts = 0

    def handle(task: str, payload: dict[str, Any]) -> object:
        nonlocal regen_attempts
        if task == "router":
            return {"intents": ["deadline"], "complexity": "simple", "out_of_scope": False}
        if task == "answer":
            q = payload["question"]
            if "sai phiên bản" in q:
                return {
                    "claims": [
                        {
                            "claim_id": "c1",
                            "text": "NHAP_SAI_PHIEN_BAN: Cán bộ nộp báo cáo trong 05 ngày làm việc.",
                            "evidence_refs": [v1_expired],
                        }
                    ]
                }
            if "sai số" in q:
                return {
                    "claims": [
                        {
                            "claim_id": "c1",
                            "text": "NHAP_SAI_SO: Cán bộ nộp báo cáo trong 12 ngày làm việc.",
                            "evidence_refs": [v2_active],
                        }
                    ]
                }
            if "sai ngày ban hành" in q or "sai dấu" in q or "sai thập phân" in q:
                value = (
                    "07 ngày từ 01/01/2026"
                    if "ban hành" in q
                    else "- 07 ngày"
                    if "dấu" in q
                    else "0,007 ngày"
                )
                return {
                    "claims": [
                        {
                            "claim_id": "c1",
                            "text": f"NHAP_KIEM: Nộp trong {value}.",
                            "evidence_refs": [v2_active],
                        }
                    ]
                }
            if "sai ngày" in q:
                return {
                    "claims": [
                        {
                            "claim_id": "c1",
                            "text": "NHAP_SAI_NGAY: Thời hạn nộp 07 ngày áp dụng từ ngày 01/09/2026.",
                            "evidence_refs": [v2_active],
                        }
                    ]
                }
            if "sai nghĩa" in q:
                return {
                    "claims": [
                        {
                            "claim_id": "c1",
                            "text": "NHAP_SAI_NGHIA: Cán bộ được miễn nộp báo cáo trong 07 ngày làm việc từ 01/02/2026.",
                            "evidence_refs": [v2_active],
                        }
                    ]
                }
            if "lỗi verifier" in q:
                return {
                    "claims": [
                        {
                            "claim_id": "c1",
                            "text": "NHAP_VERIFIER_LOI: Nộp báo cáo trong 07 ngày làm việc từ 01/02/2026.",
                            "evidence_refs": [v2_active],
                        }
                    ]
                }
            if "câu thừa" in q:
                return {
                    "claims": [
                        {
                            "claim_id": "c1",
                            "text": "Nộp báo cáo trong 07 ngày làm việc từ 01/02/2026.",
                            "evidence_refs": [v2_active],
                        }
                    ],
                    "answer_text": "Nộp báo cáo trong 07 ngày làm việc từ 01/02/2026.\nNHAP_CAU_THUA: Được thưởng 9 triệu.",
                }
            if "hai nhận định" in q:
                return {
                    "claims": [
                        {"claim_id": "c1", "text": V2_REPORT_TEXT, "evidence_refs": [v2_active]},
                        {
                            "claim_id": "c2",
                            "text": "NHAP_HAI: Cán bộ được miễn nộp báo cáo.",
                            "evidence_refs": [v2_active],
                        },
                    ]
                }
            if "vượt ngữ cảnh" in q:
                return {
                    "claims": [
                        {"claim_id": "c1", "text": "NHAP_DAI " * 3000, "evidence_refs": [v2_active]}
                    ]
                }
            if "quá nhiều" in q:
                return {
                    "claims": [
                        {
                            "claim_id": f"c{i}",
                            "text": "NHAP_REF_LA",
                            "evidence_refs": [f"{i}-{j}" for j in range(7)],
                        }
                        for i in range(3)
                    ]
                }
            if "tham chiếu lạ" in q:
                return {
                    "claims": [
                        {
                            "claim_id": "c1",
                            "text": "NHAP_REF_LA: Nộp báo cáo trong 07 ngày.",
                            "evidence_refs": ["nonexistent-version-id"],
                        }
                    ]
                }
            if "sửa lần hai" in q:
                regen_attempts += 1
                if regen_attempts == 1:
                    return {
                        "claims": [
                            {
                                "claim_id": "c1",
                                "text": "NHAP_LAN_MOT: Cán bộ nộp báo cáo trong 99 ngày làm việc.",
                                "evidence_refs": [v2_active],
                            }
                        ]
                    }
                return {
                    "claims": [
                        {
                            "claim_id": "c1",
                            "text": "Cán bộ nộp báo cáo tổng kết trong thời hạn 07 ngày làm việc từ ngày 01/02/2026.",
                            "evidence_refs": [v2_active],
                        }
                    ]
                }
        if task == "verifier":
            if len(payload["claims"]) == 2:
                return {
                    "verdicts": [
                        {"claim_id": "c1", "support_status": "SUPPORTED"},
                        {"claim_id": "c2", "support_status": "UNSUPPORTED"},
                    ]
                }
            claim_text = payload["claims"][0]["text"]
            if "NHAP_SAI_NGHIA" in claim_text:
                return {
                    "verdicts": [
                        {
                            "claim_id": "c1",
                            "support_status": "UNSUPPORTED",
                            "reason": "Đảo ngược nghĩa vụ thành miễn trừ",
                        }
                    ]
                }
            if "NHAP_VERIFIER_LOI" in claim_text:
                raise RuntimeError("VERIFIER_BACKEND_DOWN")
            # Even if LLM verifier erroneously reports SUPPORTED, deterministic checks still block!
            return {"verdicts": [{"claim_id": "c1", "support_status": "SUPPORTED"}]}
        raise AssertionError((task, payload))

    chat_model = ScriptedChatModel(handle)

    with make_client(owner, model=chat_model, embeddings=embedder, graphs=drivers) as web:
        login(web, "USER")
        for label, secret, expected_status, expected_reason in (
            (
                "Thử sai phiên bản về thời hạn nộp báo cáo?",
                "NHAP_SAI_PHIEN_BAN",
                "ABSTAINED",
                "insufficient_evidence",
            ),
            (
                "Thử sai số về thời hạn nộp báo cáo?",
                "NHAP_SAI_SO",
                "ABSTAINED",
                "insufficient_evidence",
            ),
            ("Thử sai ngày ban hành?", "NHAP_KIEM", "ABSTAINED", "insufficient_evidence"),
            ("Thử sai dấu?", "NHAP_KIEM", "ABSTAINED", "insufficient_evidence"),
            ("Thử sai thập phân?", "NHAP_KIEM", "ABSTAINED", "insufficient_evidence"),
            (
                "Thử sai ngày về thời hạn nộp báo cáo?",
                "NHAP_SAI_NGAY",
                "ABSTAINED",
                "insufficient_evidence",
            ),
            (
                "Thử sai nghĩa về thời hạn nộp báo cáo?",
                "NHAP_SAI_NGHIA",
                "ABSTAINED",
                "insufficient_evidence",
            ),
            (
                "Thử lỗi verifier về thời hạn nộp báo cáo?",
                "NHAP_VERIFIER_LOI",
                "UNAVAILABLE",
                "model_unavailable",
            ),
            (
                "Thử câu thừa về thời hạn nộp báo cáo?",
                "NHAP_CAU_THUA",
                "ABSTAINED",
                "insufficient_evidence",
            ),
            ("Thử vượt ngữ cảnh?", "NHAP_DAI", "UNAVAILABLE", "model_unavailable"),
            ("Thử quá nhiều tham chiếu?", "NHAP_REF_LA", "ABSTAINED", "insufficient_evidence"),
            (
                "Thử tham chiếu lạ về thời hạn nộp báo cáo?",
                "NHAP_REF_LA",
                "ABSTAINED",
                "insufficient_evidence",
            ),
        ):
            _, sse, saved = ask_and_read(web, label)
            assert secret not in json.dumps(sse, ensure_ascii=False)
            assert secret not in json.dumps(saved, ensure_ascii=False)
            assert all(e["event"] != "citations" for e in sse)
            assert sse[-1] == {
                "event": "run.completed",
                "status": expected_status,
                "abstain_reason": expected_reason,
                **(
                    {"contact_guidance": {"kind": "unknown", "units": []}}
                    if expected_status == "ABSTAINED"
                    else {}
                ),
            }
            assert saved[1]["status"] == expected_status
            assert saved[1]["claims"] == []
            assert V2_REPORT_TEXT not in json.dumps(sse, ensure_ascii=False)
            assert saved[1]["citations"] == []

        # Ticket 21 retains the independently verified part of a mixed draft.
        _, mixed, history = ask_and_read(web, "Thử hai nhận định?")
        assert mixed[-1]["status"] == history[1]["status"] == "PARTIAL"
        assert "NHAP_HAI" not in str(mixed) + str(history)
        assert [c["claim_id"] for c in history[1]["claims"]] == ["c1"]
        assert [c["claim_id"] for c in history[1]["citations"]] == ["c1"]

        # Bounded regeneration: attempt 1 draft is never leaked; verified attempt 2 is emitted/saved.
        _, regen_sse, regen_saved = ask_and_read(web, "Thử sửa lần hai về thời hạn nộp báo cáo?")
        assert regen_attempts == 2
        assert "NHAP_LAN_MOT" not in json.dumps(regen_sse, ensure_ascii=False)
        assert "NHAP_LAN_MOT" not in json.dumps(regen_saved, ensure_ascii=False)
        assert regen_sse[-1] == {
            "event": "run.completed",
            "status": "ANSWERED",
            "abstain_reason": None,
        }
        assert "07 ngày" in regen_saved[1]["text"]
        assert len(regen_saved[1]["citations"]) == 1


def test_inconsistent_source_fragment_is_unavailable(
    infra: tuple[str, dict[str, Neo4jContainer], dict[str, Driver]],
    active_release: tuple[str, dict[str, str], Path],
) -> None:
    owner, _, drivers = infra
    release_id, _, _ = active_release

    # Inject a storage fault only in the disposable fixture.
    def set_fragment(text: str) -> None:
        drivers["neo4j-blue"].execute_query(
            """MATCH (v:LegalUnitVersion {release_id: $release, text: $quote})
               -[:SOURCED_FROM]->(f:SourceFragment) SET f.text = $text""",
            release=release_id,
            quote=V2_REPORT_TEXT,
            text=text,
        )

    try:
        set_fragment("KHONG_KHOP")
        with make_client(owner, model=None, embeddings=None, graphs=drivers) as web:
            login(web, "USER")
            _, events, saved = ask_and_read(web, "Khoản 2 Điều 5 của 01/2026/QĐ-ĐHCT")
            assert events[-1]["status"] == "UNAVAILABLE"
            assert saved[1]["abstain_reason"] == "source_unavailable"
            assert not saved[1]["citations"]
    finally:
        set_fragment(V2_REPORT_TEXT)


def test_wrong_graph_target_is_unavailable_not_a_negative_search_result(
    infra: tuple[str, dict[str, Neo4jContainer], dict[str, Driver]],
    active_release: tuple[str, dict[str, str], Path],
) -> None:
    owner, _, drivers = infra
    with make_client(
        owner, model=None, embeddings=None, graphs={"neo4j-blue": drivers["neo4j-green"]}
    ) as web:
        login(web, "USER")
        _, events, saved = ask_and_read(web, "Khoản 2 Điều 5 của 01/2026/QĐ-ĐHCT")
        assert events[-1]["status"] == "UNAVAILABLE"
        assert saved[1]["abstain_reason"] == "source_unavailable"
        assert not saved[1]["citations"]


def test_source_embedding_failure_and_staging_isolation(
    infra: tuple[str, dict[str, Neo4jContainer], dict[str, Driver]],
    active_release: tuple[str, dict[str, str], Path],
) -> None:
    owner, _, drivers = infra
    _, _, root = active_release

    # 1. Stage a second release on neo4j-green (Verified, NOT Active). Active stays blue (R1).
    embedder = SemanticEmbeddings()
    with make_client(owner, model=None, embeddings=embedder, graphs=drivers) as admin_web:
        stage_and_verify(
            owner,
            admin_web,
            root,
            drivers,
            embedder,
            build_staging_only_snapshot(root),
            approve=True,
            activate=False,
        )

    def router_deadline(task: str, payload: dict[str, Any]) -> object:
        if task == "router":
            return {"intents": ["deadline"], "complexity": "simple", "out_of_scope": False}
        raise AssertionError(f"LLM must not answer when source/embedding fails: {task}")

    # 2. Querying the staging-only clause on green must NEVER read staging!
    chat_staging = ScriptedChatModel()
    chat_staging.forbid_calls = True
    with make_client(owner, model=chat_staging, embeddings=embedder, graphs=drivers) as web:
        login(web, "USER")
        _, staging_sse, staging_saved = ask_and_read(
            web, "Xem Khoản 1 Điều 9 của 99/2026/QĐ-STAGING"
        )
    assert STAGING_ONLY_TEXT not in json.dumps(staging_sse, ensure_ascii=False)
    assert staging_sse[-1] == {
        "event": "run.completed",
        "status": "ABSTAINED",
        "abstain_reason": "insufficient_evidence",
        "contact_guidance": {"kind": "unknown", "units": []},
    }
    assert staging_saved[1]["citations"] == []

    # 3. Embedding failure -> Vector returns UNAVAILABLE, Exact STILL works!
    broken_embed = SemanticEmbeddings()
    broken_embed.fail_with = RuntimeError("EMBEDDING_SERVER_DOWN")
    with make_client(
        owner, model=ScriptedChatModel(router_deadline), embeddings=broken_embed, graphs=drivers
    ) as web:
        login(web, "USER")
        _, vec_fail_sse, vec_fail_saved = ask_and_read(
            web, "Thời hạn nộp báo cáo tổng kết là mấy ngày?"
        )
        _, exact_ok_sse, _ = ask_and_read(web, "Xem Khoản 2 Điều 5 của 01/2026/QĐ-ĐHCT")
    assert vec_fail_sse[-1] == {
        "event": "run.completed",
        "status": "UNAVAILABLE",
        "abstain_reason": "source_unavailable",
    }
    assert "EMBEDDING_SERVER_DOWN" not in json.dumps(vec_fail_saved, ensure_ascii=False)
    assert exact_ok_sse[-1]["status"] == "ANSWERED"

    # 4. Invalid vector (all zeros) -> UNAVAILABLE.
    zero_embed = SemanticEmbeddings()
    zero_embed.override_vectors = [[0.0, 0.0, 0.0, 0.0]]
    with make_client(
        owner, model=ScriptedChatModel(router_deadline), embeddings=zero_embed, graphs=drivers
    ) as web:
        login(web, "USER")
        _, zero_sse, _ = ask_and_read(web, "Thời hạn nộp báo cáo tổng kết là mấy ngày?")
    assert zero_sse[-1] == {
        "event": "run.completed",
        "status": "UNAVAILABLE",
        "abstain_reason": "source_unavailable",
    }

    # 5. Embedding profile mismatch (model_id differs from active release) -> UNAVAILABLE.
    wrong_profile_embed = SemanticEmbeddings(model_id="different-model", dimension=4)
    with make_client(
        owner,
        model=ScriptedChatModel(router_deadline),
        embeddings=wrong_profile_embed,
        graphs=drivers,
    ) as web:
        login(web, "USER")
        _, mismatch_sse, _ = ask_and_read(web, "Thời hạn nộp báo cáo tổng kết là mấy ngày?")
    assert mismatch_sse[-1] == {
        "event": "run.completed",
        "status": "UNAVAILABLE",
        "abstain_reason": "source_unavailable",
    }
    assert wrong_profile_embed.calls == []

    # 6. Unreachable Neo4j driver -> BOTH Exact and Vector return UNAVAILABLE, never infer via LLM!
    with (
        GraphDatabase.driver(
            "bolt://127.0.0.1:1", auth=("neo4j", "invalid"), connection_timeout=1
        ) as bad_driver,
        make_client(
            owner,
            model=ScriptedChatModel(router_deadline),
            embeddings=SemanticEmbeddings(),
            graphs={"neo4j-blue": bad_driver},
        ) as web,
    ):
        login(web, "USER")
        _, bad_exact_sse, _ = ask_and_read(web, "Xem Khoản 2 Điều 5 của 01/2026/QĐ-ĐHCT")
        _, bad_vec_sse, _ = ask_and_read(web, "Thời hạn nộp báo cáo tổng kết là mấy ngày?")
    assert bad_exact_sse[-1] == {
        "event": "run.completed",
        "status": "UNAVAILABLE",
        "abstain_reason": "source_unavailable",
    }
    assert bad_vec_sse[-1] == {
        "event": "run.completed",
        "status": "UNAVAILABLE",
        "abstain_reason": "source_unavailable",
    }


def test_no_active_release_never_uses_staging(
    infra: tuple[str, dict[str, Neo4jContainer], dict[str, Driver]],
    active_release: tuple[str, dict[str, str], Path],
) -> None:
    owner, _, drivers = infra
    release_id, _, _ = active_release
    with psycopg.connect(owner) as db:
        db.execute("UPDATE app.build_settings SET active_release=NULL, active_target=NULL")
        db.execute("UPDATE app.build_jobs SET state='Approved' WHERE state='Active'")
    try:
        no_active_chat = ScriptedChatModel()
        no_active_chat.forbid_calls = True
        with make_client(
            owner, model=no_active_chat, embeddings=SemanticEmbeddings(), graphs=drivers
        ) as web:
            login(web, "USER")
            _, no_active_exact, _ = ask_and_read(web, "Xem Khoản 2 Điều 5 của 01/2026/QĐ-ĐHCT")
            _, no_active_vec, _ = ask_and_read(web, "Thời hạn nộp báo cáo tổng kết là mấy ngày?")
        assert no_active_exact[-1] == {
            "event": "run.completed",
            "status": "UNAVAILABLE",
            "abstain_reason": "source_unavailable",
        }
        assert no_active_vec[-1] == {
            "event": "run.completed",
            "status": "UNAVAILABLE",
            "abstain_reason": "source_unavailable",
        }
        assert no_active_chat.structured_calls == []
    finally:
        with psycopg.connect(owner) as db:
            db.execute(
                "UPDATE app.build_jobs SET state='Active' WHERE release_id=%s", (release_id,)
            )
            db.execute(
                "UPDATE app.build_settings SET active_release=%s, active_target='neo4j-blue'",
                (release_id,),
            )
