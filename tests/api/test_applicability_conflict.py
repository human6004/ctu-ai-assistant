"""Seam 1 tests for Ticket 18: two real Ticket 29 accounts, colleague ask, applicability & conflicts."""

from __future__ import annotations

import json
import math
from collections.abc import Callable, Iterator, Sequence
from contextlib import ExitStack
from datetime import date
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
from ctu_assistant.ai.retrieval import BudgetConfig, RetrievalConfig
from ctu_assistant.api import create_app
from ctu_assistant.backend.limits import Limits
from ctu_assistant.bootstrap import install
from ctu_assistant.models import ChatMessage, EmbeddingProfile

# Scenario 1: Complementary CTU general + Unit specific (CNTT vs KT) + mismatched audience
CTU_GEN_GV = "Quy định chung CTU: mức hỗ trợ tài liệu bồi dưỡng cho viên chức giảng dạy là 500.000 đồng mỗi học kỳ."
CTU_GEN_CV = (
    "Quy định chung CTU: mức hỗ trợ bồi dưỡng nghiệp vụ cho chuyên viên là 400.000 đồng mỗi học kỳ."
)
CNTT_SUP_GV = (
    "Quy định riêng Khoa Công nghệ Thông tin: bổ sung phụ cấp thiết bị thực hành cho giảng viên 300.000 đồng mỗi học kỳ. "
    "Khoa Công nghệ Thông tin phụ trách cấp thiết bị thực hành."
)
KT_SUP_CV = "Quy định riêng Khoa Kinh tế: bổ sung hỗ trợ số hóa hồ sơ cho chuyên viên 250.000 đồng mỗi học kỳ."

# Scenario 2: Structured condition (tenure >= 5 EXCLUDE probation) + unencoded free-text condition
TENURE_TEXT = (
    "Viên chức giảng dạy có thâm niên từ đủ 5 năm trở lên và không trong thời gian tập sự "
    "được hưởng phụ cấp thâm niên là 1.000.000 đồng mỗi tháng."
)
TENURE_COND = "có thâm niên từ đủ 5 năm trở lên và không trong thời gian tập sự"
FREETEXT_TEXT = (
    "Giảng viên được Hội đồng khoa học đánh giá xuất sắc được thưởng hội đồng 1.500.000 đồng."
)
FREETEXT_COND = "được Hội đồng khoa học đánh giá xuất sắc"

# Scenario 3: Conflict resolved by verified, versioned, release-bound PrecedenceRule + delegation
CTU_CONF_TEXT = "Quy định chung CTU: mức hỗ trợ dự hội thảo khoa học là 500.000 đồng mỗi đợt."
CTU_DELEG_TEXT = "Trưởng đơn vị được phân cấp ban hành mức hỗ trợ dự hội thảo khoa học riêng phù hợp nguồn thu hợp pháp."
CTU_RULE_TEXT = (
    "Khi có căn cứ phân cấp hợp lệ, quy định riêng của đơn vị ưu tiên áp dụng cho cán bộ đơn vị đó."
)
CNTT_CONF_TEXT = "Quy định riêng Khoa Công nghệ Thông tin: mức hỗ trợ dự hội thảo khoa học cho giảng viên là 800.000 đồng mỗi đợt."

# Scenario 4: Unresolved conflict (no verified precedence rule) + independent verified provision
PUB_DUTIES = (
    ("KT", "Khoa Kinh tế phụ trách bước 1 đồng thời tiếp nhận hồ sơ theo Mẫu 01A tại phòng 101A."),
    ("CNTT", "Khoa Công nghệ Thông tin chỉ tiếp nhận hồ sơ có mức hỗ trợ 2.000.000 đ."),
    ("CNTT", "Khoa Công nghệ Thông tin chỉ tiếp nhận hồ sơ có mức hỗ trợ 2 triệu đồng."),
    ("CNTT", "Khoa Công nghệ Thông tin chỉ tiếp nhận hồ sơ có khoản 2000000 đồng."),
)
CTU_PUB_TEXT = (
    "Quy định chung CTU: mức hỗ trợ công bố bài báo quốc tế là 2.000.000 đồng mỗi bài. "
    + " ".join(text for _, text in PUB_DUTIES)
)
CNTT_PUB_TEXT = "Quy định riêng Khoa Công nghệ Thông tin: mức hỗ trợ công bố bài báo quốc tế là 3.500.000 đồng mỗi bài."
CTU_PRINT_TEXT = "Quy định chung CTU: mức hỗ trợ in ấn giáo trình chuẩn là 200.000 đồng mỗi học kỳ."


class ControlledEmbeddings:
    def __init__(self) -> None:
        self.profile = EmbeddingProfile.model_validate(
            {"model_id": "trial-embed-18", "dimension": 6, "normalization": "l2"}
        )

    def _vector(self, text: str) -> list[float]:
        low = text.casefold()
        raw = [0.05, 0.05, 0.05, 0.05, 0.05, 0.05]
        if any(k in low for k in ("bồi dưỡng", "thiết bị thực hành", "số hóa hồ sơ")):
            raw[0] = 1.0
        elif any(k in low for k in ("phụ cấp thâm niên", "thâm niên", "tập sự")):
            raw[1] = 1.0
        elif any(k in low for k in ("thưởng hội đồng", "hội đồng khoa học")):
            raw[2] = 1.0
        elif any(k in low for k in ("hội thảo khoa học", "hội thảo")):
            raw[3] = 1.0
        elif any(k in low for k in ("công bố bài báo", "bài báo quốc tế")):
            raw[4] = 1.0
        if any(k in low for k in ("in ấn giáo trình", "giáo trình chuẩn")):
            raw[5] = 1.0
        norm = math.sqrt(sum(v * v for v in raw))
        return [v / norm for v in raw]

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [self._vector(t) for t in texts]


type StructuredHandler = Callable[[str, dict[str, Any]], object]


class ScriptedChatModel:
    profile = "trial-chat-18"

    def __init__(self, handler: StructuredHandler | None = None) -> None:
        self.structured_calls: list[tuple[str, dict[str, Any]]] = []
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
        self.structured_calls.append((task, payload))
        if self.handler is None:
            raise AssertionError(f"Unexpected structured call: {task}")
        return self.handler(task, payload)


def put(root: Path, text: str) -> str:
    data = text.encode("utf-8")
    digest = sha256(data).hexdigest()
    (root / digest).write_bytes(data)
    return digest


def build_ticket18_snapshot(root: Path) -> str:
    ctu_pages = (
        CTU_GEN_GV,
        CTU_GEN_CV,
        TENURE_TEXT,
        FREETEXT_TEXT,
        CTU_CONF_TEXT,
        CTU_DELEG_TEXT,
        CTU_RULE_TEXT,
        CTU_PUB_TEXT,
        CTU_PRINT_TEXT,
    )
    cntt_pages = (CNTT_SUP_GV, CNTT_CONF_TEXT, CNTT_PUB_TEXT)
    kt_pages = (KT_SUP_CV,)

    records: list[dict[str, Any]] = [
        {
            "key": "D_CTU",
            "kind": "Decision",
            "number": "01/2026/QĐ-ĐHCT",
            "title": "Quy định chung về chế độ hỗ trợ và phụ cấp tại Trường Đại học Cần Thơ",
            "issuer": "Trường Đại học Cần Thơ",
            "issued": "2026-01-01",
            "effective_from": "2026-01-02",
            "document_class": "ADMINISTRATIVE",
            "issuer_level": "UNIVERSITY",
            "issuer_scope": "CTU",
            "legal_rank": 10,
            "authority_verified": True,
            # Deliberately mismatched document-level audience to prove audience is hint-only (AC3).
            "audience": ["Sinh viên"],
            "organizations": [
                {
                    "key": "CTU",
                    "name": "Trường Đại học Cần Thơ",
                    "verified": True,
                    "is_general": True,
                    "source": "u-ctu-gv",
                    "effective_from": "2025-01-01",
                },
                {
                    "key": "CNTT",
                    "name": "Khoa Công nghệ Thông tin",
                    "parent": "CTU",
                    "verified": True,
                    "source": "u-ctu-gv",
                    "effective_from": "2025-01-01",
                },
                {
                    "key": "KT",
                    "name": "Khoa Kinh tế",
                    "parent": "CTU",
                    "verified": True,
                    "source": "u-ctu-cv",
                    "effective_from": "2025-01-01",
                },
            ],
            "functions": [
                {
                    "organization": organization,
                    "source": "u-ctu-pub",
                    "topic": "Công bố quốc tế",
                    "text": duty,
                    "verified": True,
                    "effective_from": "2026-01-02",
                }
                for organization, duty in PUB_DUTIES
            ],
            "units": [
                {
                    "text": CTU_GEN_GV,
                    "page": 1,
                    "location": "Khoản 1 Điều 5",
                    "key": "u-ctu-gv",
                    "number": "1",
                    "kind": "CLAUSE",
                    "application": {
                        "verified": True,
                        "topic": "Bồi dưỡng",
                        "organization": "CTU",
                        "subjects": {"occupation": "Giảng viên", "employment": "Viên chức"},
                        "norm_aspect": "base_support",
                        "norm_value": "500000",
                    },
                },
                {
                    "text": CTU_GEN_CV,
                    "page": 2,
                    "location": "Khoản 2 Điều 5",
                    "key": "u-ctu-cv",
                    "number": "2",
                    "kind": "CLAUSE",
                    "application": {
                        "verified": True,
                        "topic": "Bồi dưỡng",
                        "organization": "CTU",
                        "subjects": {"occupation": "Chuyên viên"},
                        "norm_aspect": "base_support",
                        "norm_value": "400000",
                    },
                },
                {
                    "text": TENURE_TEXT,
                    "page": 3,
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
                        "norm_value": "1000000",
                    },
                },
                {
                    "text": FREETEXT_TEXT,
                    "page": 4,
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
                        "norm_value": "1500000",
                    },
                },
                {
                    "text": CTU_CONF_TEXT,
                    "page": 5,
                    "location": "Khoản 1 Điều 8",
                    "key": "u-ctu-conf",
                    "number": "1",
                    "kind": "CLAUSE",
                    "application": {
                        "verified": True,
                        "topic": "Hội thảo khoa học",
                        "organization": "CTU",
                        "norm_aspect": "conference_cap",
                        "norm_value": "500000",
                    },
                },
                {
                    "text": CTU_DELEG_TEXT,
                    "page": 6,
                    "location": "Điều 9",
                    "key": "u-ctu-deleg",
                    "number": "9",
                    "kind": "ARTICLE",
                },
                {
                    "text": CTU_RULE_TEXT,
                    "page": 7,
                    "location": "Điều 10",
                    "key": "u-ctu-rule",
                    "number": "10",
                    "kind": "ARTICLE",
                },
                {
                    "text": CTU_PUB_TEXT,
                    "page": 8,
                    "location": "Khoản 1 Điều 11",
                    "key": "u-ctu-pub",
                    "number": "1",
                    "kind": "CLAUSE",
                    "application": {
                        "verified": True,
                        "topic": "Công bố quốc tế",
                        "organization": "CTU",
                        "norm_aspect": "BASE_SUPPORT",
                        "norm_value": "2.000.000",
                    },
                },
                {
                    "text": CTU_PRINT_TEXT,
                    "page": 9,
                    "location": "Khoản 1 Điều 12",
                    "key": "u-ctu-print",
                    "number": "1",
                    "kind": "CLAUSE",
                    "application": {
                        "verified": True,
                        "topic": "In ấn giáo trình",
                        "organization": "CTU",
                        "norm_aspect": "print_cap",
                        "norm_value": "200000",
                    },
                },
            ],
            "precedence_rules": [
                {
                    "rule_id": "pr-deleg-ctu",
                    "version": "1.0",
                    "strategy": "DELEGATED_UNIT_SPECIFIC",
                    "topic": "Hội thảo khoa học",
                    "requires_delegation": True,
                    "description": "Quy định riêng của đơn vị được phân cấp hợp lệ ưu tiên áp dụng cho cán bộ đơn vị.",
                    "source": "u-ctu-rule",
                    "verified": True,
                    "effective_from": "2026-02-01",
                    "effective_to": "2026-06-30",
                }
            ],
            "method": "manual",
            "source_hash": put(root, "\f".join(ctu_pages)),
            "distribution": "all",
            "publish_metadata": True,
        },
        {
            "key": "D_CNTT",
            "kind": "Decision",
            "number": "10/2026/QĐ-CNTT",
            "title": "Quy định riêng của Khoa Công nghệ Thông tin về bồi dưỡng, hội thảo và công bố",
            "issuer": "Khoa Công nghệ Thông tin",
            "issued": "2026-01-25",
            "effective_from": "2026-02-01",
            "document_class": "ADMINISTRATIVE",
            "issuer_level": "UNIT",
            "issuer_scope": "UNIT",
            "legal_rank": 5,
            "authority_verified": True,
            "audience": ["Giảng viên"],
            "functions": [
                {
                    "organization": "CNTT",
                    "source": "u-cntt-sup",
                    "topic": "cấp thiết bị thực hành",
                    "text": "Khoa Công nghệ Thông tin phụ trách cấp thiết bị thực hành.",
                    "verified": True,
                    "effective_from": "2026-02-01",
                }
            ],
            "units": [
                {
                    "text": CNTT_SUP_GV,
                    "page": 1,
                    "location": "Điều 2",
                    "key": "u-cntt-sup",
                    "number": "2",
                    "kind": "ARTICLE",
                    "application": {
                        "verified": True,
                        "topic": "Bồi dưỡng",
                        "organization": "CNTT",
                        "subjects": {"occupation": "Giảng viên"},
                        "norm_aspect": "unit_extra_support",
                        "norm_value": "300000",
                        "complementary_to": ["D_CTU:u-ctu-gv"],
                    },
                },
                {
                    "text": CNTT_CONF_TEXT,
                    "page": 2,
                    "location": "Điều 3",
                    "key": "u-cntt-conf",
                    "number": "3",
                    "kind": "ARTICLE",
                    "application": {
                        "verified": True,
                        "topic": "Hội thảo khoa học",
                        "organization": "CNTT",
                        "subjects": {"occupation": "Giảng viên"},
                        "norm_aspect": "conference_cap",
                        "norm_value": "800000",
                        "delegation_doc": "D_CTU",
                        "delegation_unit": "u-ctu-deleg",
                    },
                },
                {
                    "text": CNTT_PUB_TEXT,
                    "page": 3,
                    "location": "Điều 4",
                    "key": "u-cntt-pub",
                    "number": "4",
                    "kind": "ARTICLE",
                    "application": {
                        "verified": True,
                        "topic": "Công bố quốc tế",
                        "organization": "CNTT",
                        "norm_aspect": "base_support",
                        "norm_value": "3500000",
                    },
                },
            ],
            "method": "manual",
            "source_hash": put(root, "\f".join(cntt_pages)),
            "distribution": "all",
            "publish_metadata": True,
        },
        {
            "key": "D_KT",
            "kind": "Decision",
            "number": "11/2026/QĐ-KT",
            "title": "Quy định riêng của Khoa Kinh tế về hỗ trợ bồi dưỡng chuyên viên",
            "issuer": "Khoa Kinh tế",
            "issued": "2026-01-25",
            "effective_from": "2026-02-01",
            "document_class": "ADMINISTRATIVE",
            "issuer_level": "UNIT",
            "issuer_scope": "UNIT",
            "legal_rank": 5,
            "authority_verified": True,
            "audience": ["Chuyên viên"],
            "units": [
                {
                    "text": KT_SUP_CV,
                    "page": 1,
                    "location": "Điều 2",
                    "key": "u-kt-sup",
                    "number": "2",
                    "kind": "ARTICLE",
                    "application": {
                        "verified": True,
                        "topic": "Bồi dưỡng",
                        "organization": "KT",
                        "subjects": {"occupation": "Chuyên viên"},
                        "norm_aspect": "unit_extra_support",
                        "norm_value": "250000",
                        "complementary_to": ["D_CTU:u-ctu-cv"],
                    },
                }
            ],
            "method": "manual",
            "source_hash": put(root, "\f".join(kt_pages)),
            "distribution": "all",
            "publish_metadata": True,
        },
    ]
    return put(root, json.dumps({"version": "v1", "records": records}, ensure_ascii=False))


def parse_sse(text: str) -> list[dict[str, Any]]:
    return [json.loads(line[6:]) for line in text.splitlines() if line.startswith("data: ")]


def login_account(web: TestClient, email: str, password: str = PASSWORD) -> dict[str, Any]:
    resp = web.post("auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    web.headers["Authorization"] = "Bearer " + resp.json()["access_token"]
    terms = web.post("me/terms", json={"accepted": True})
    assert terms.status_code == 200, terms.text
    return dict(terms.json())


def ask_and_read(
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


def make_client(
    owner: str,
    *,
    model: ScriptedChatModel | None,
    embeddings: ControlledEmbeddings | None,
    graphs: dict[str, Driver] | None,
    clock: Callable[[], date] | None = None,
    budget_config: BudgetConfig | None = None,
    retrieval_config: RetrievalConfig | None = None,
) -> TestClient:
    origin = "https://localhost:8443"
    app = create_app(
        make_conninfo(owner, user="ctu_api", password=API_PASSWORD),
        message_key=token_bytes(32),
        session_key=token_bytes(32),
        model=model,
        embeddings=embeddings,
        graphs=graphs,
        clock=clock,
        budget_config=budget_config,
        retrieval_config=retrieval_config,
        limits=Limits(ip_limit=1000, account_limit=1000),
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
            db.execute(
                """INSERT INTO app.users (email, password_hash, role)
                   SELECT 'legal_officer@example.org', password_hash, 'LEGAL_OFFICER'
                   FROM app.users WHERE role='ADMIN'"""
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
def active_release_and_accounts(
    infra: tuple[str, dict[str, Driver]],
    tmp_path_factory: pytest.TempPathFactory,
) -> tuple[str, dict[str, str]]:
    owner, drivers = infra
    root = tmp_path_factory.mktemp("ticket18-release")
    embedder = ControlledEmbeddings()
    manifest_hash = build_ticket18_snapshot(root)
    snapshot = uuid4()
    with psycopg.connect(owner) as db:
        db.execute("INSERT INTO app.data_snapshots VALUES (%s,%s)", (snapshot, manifest_hash))
        db.execute(
            """INSERT INTO app.build_settings(version,embedding) VALUES ('v1',%s)
               ON CONFLICT(singleton) DO UPDATE SET embedding=excluded.embedding""",
            (Jsonb(embedder.profile.model_dump()),),
        )
    with make_client(owner, model=None, embeddings=embedder, graphs=drivers) as web:
        # 1. Build, verify, approve, activate Graph Release fixture.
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

        # 2. Provision real Ticket 29 accounts via ADMIN API (/admin/users):
        #    - Account A: USER, Khoa Công nghệ Thông tin, Viên chức giảng dạy
        #    - Account B: LEGAL_OFFICER, Khoa Kinh tế, Chuyên viên
        #    - Account C: USER, Tổ dự án chưa xác minh (account-only local unit), Viên chức giảng dạy
        for email, role, unit_name, position in (
            ("user_cntt@example.org", "USER", "Khoa Công nghệ Thông tin", "Viên chức giảng dạy"),
            ("officer_kt@example.org", "LEGAL_OFFICER", "Khoa Kinh tế", "Chuyên viên"),
            ("user_local@example.org", "USER", "Tổ dự án chưa xác minh", "Viên chức giảng dạy"),
        ):
            r = web.post(
                "admin/users",
                json={
                    "email": email,
                    "password": PASSWORD,
                    "role": role,
                    "unit_name": unit_name,
                    "position": position,
                },
            )
            assert r.status_code == 201, r.text

    rows = (
        drivers["neo4j-blue"]
        .execute_query(
            """MATCH (u:LegalUnit)-[:HAS_VERSION]->(v:LegalUnitVersion)
               WHERE v.release_id = $release_id
               RETURN u.key AS unit_key, v.id AS version_id""",
            parameters_={"release_id": release_id},
        )
        .records
    )
    versions = {str(r["unit_key"]): str(r["version_id"]) for r in rows}
    return release_id, versions


def test_s1_two_accounts_isolation_assumptions_colleague_override_and_adr0002(
    infra: tuple[str, dict[str, Driver]],
    active_release_and_accounts: tuple[str, dict[str, str]],
) -> None:
    owner, drivers = infra
    _, versions = active_release_and_accounts
    embedder = ControlledEmbeddings()
    wrong_attempts: dict[str, int] = {}

    def handle(task: str, payload: dict[str, Any]) -> object:
        if task == "router":
            return {
                "intents": ["entitlement_condition"],
                # Router guesses are not facts stated by the speaker.
                "slots": {"subject": "Chuyên viên", "organization": "Khoa Kinh tế"},
                "complexity": "simple",
                "out_of_scope": False,
            }
        if task == "answer":
            q = payload["question"]
            app = payload["applicability_and_conflicts"]
            ev_ids = [e["version_id"] for e in payload["evidence"]]
            count = wrong_attempts.get(q, 0)
            wrong_attempts[q] = count + 1
            # On the first attempt of Account A's self query AND colleague query,
            # the fake adapter deliberately suggests the WRONG unit/subject regulation -> H1 MUST reject!
            if count == 0 and versions["u-cntt-sup"] in app["selected_version_ids"]:
                return {
                    "claims": [
                        {
                            "claim_id": "c1",
                            "text": KT_SUP_CV,
                            "evidence_refs": [versions["u-kt-sup"]],
                        }
                    ]
                }
            if (
                count == 0
                and "đồng nghiệp" in q.casefold()
                and versions["u-kt-sup"] in app["selected_version_ids"]
            ):
                return {
                    "claims": [
                        {
                            "claim_id": "c1",
                            "text": CNTT_SUP_GV,
                            "evidence_refs": [versions["u-cntt-sup"]],
                        }
                    ]
                }
            # After H1 feedback ("applicability_mismatch"), cite verified prioritized unit + retained CTU general!
            if count >= 1 and (
                "đồng nghiệp" in q.casefold()
                or versions["u-cntt-sup"] in app["selected_version_ids"]
            ):
                assert payload.get("verification_feedback") == "applicability_mismatch"
            if versions["u-cntt-sup"] in app["selected_version_ids"]:
                assert ev_ids[0] == versions["u-cntt-sup"]  # Unit-specific prioritized first!
                assert versions["u-ctu-gv"] in ev_ids  # General CTU strictly retained!
                return {
                    "claims": [
                        {
                            "claim_id": "c1",
                            "text": CNTT_SUP_GV,
                            "evidence_refs": [versions["u-cntt-sup"]],
                        },
                        {
                            "claim_id": "c2",
                            "text": CTU_GEN_GV,
                            "evidence_refs": [versions["u-ctu-gv"]],
                        },
                    ]
                }
            if versions["u-kt-sup"] in app["selected_version_ids"]:
                assert ev_ids[0] == versions["u-kt-sup"]
                assert versions["u-ctu-cv"] in ev_ids
                return {
                    "claims": [
                        {
                            "claim_id": "c1",
                            "text": KT_SUP_CV,
                            "evidence_refs": [versions["u-kt-sup"]],
                        },
                        {
                            "claim_id": "c2",
                            "text": CTU_GEN_CV,
                            "evidence_refs": [versions["u-ctu-cv"]],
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

    with (
        make_client(
            owner,
            model=ScriptedChatModel(handle),
            embeddings=embedder,
            graphs=drivers,
            clock=lambda: date(2026, 3, 15),
        ) as client_a,
        make_client(
            owner,
            model=ScriptedChatModel(handle),
            embeddings=embedder,
            graphs=drivers,
            clock=lambda: date(2026, 3, 15),
        ) as client_b,
    ):
        login_account(client_a, "user_cntt@example.org")
        login_account(client_b, "officer_kt@example.org")

        # 0. Client MUST NOT inject user_context in request body (422).
        cid_probe = client_a.post(
            "conversations", json={}, headers={"Idempotency-Key": str(uuid4())}
        ).json()["conversation_id"]
        forged = client_a.post(
            f"conversations/{cid_probe}/messages",
            headers={"Idempotency-Key": str(uuid4())},
            json={"question": "Mức hỗ trợ bồi dưỡng?", "user_context": {"org_id": "KT"}},
        )
        assert forged.status_code == 422

        # 1. Account A (USER, Khoa CNTT, Viên chức giảng dạy) asks same question -> CNTT + CTU general + profile assumption!
        same_q = "Mức hỗ trợ bồi dưỡng hiện nay là bao nhiêu?"
        cid_a, run_a, sse_a, msgs_a, info_a = ask_and_read(client_a, same_q)
        assert sse_a[-1] == {
            "event": "run.completed",
            "status": "ANSWERED",
            "abstain_reason": None,
        }, (sse_a[-1], msgs_a[-1], info_a)
        assert (
            info_a["trace"]["regenerations"] == 1
        )  # Fake adapter's wrong suggestion blocked by H1!
        assert info_a["trace"]["used_assumption_sources"] == ["profile"]
        assert [c["version"]["version_id"] for c in msgs_a[1]["citations"]] == [
            versions["u-cntt-sup"],
            versions["u-ctu-gv"],
        ]
        # General CTU kept (despite audience=["Sinh viên"]), unit-specific prioritized, assumption stated!
        assert "giả định áp dụng" in msgs_a[1]["text"].casefold()
        assert "khoa công nghệ thông tin" in msgs_a[1]["text"].casefold()
        assert "quy định riêng của đơn vị" in msgs_a[1]["text"].casefold()
        assert "quy định chung của trường (ctu)" in msgs_a[1]["text"].casefold()
        assert "250.000" not in msgs_a[1]["text"]

        # 2. Account B (LEGAL_OFFICER, Khoa Kinh tế, Chuyên viên) asks THE EXACT SAME QUESTION -> KT + CTU CV!
        _, _, sse_b, msgs_b, info_b = ask_and_read(client_b, same_q)
        assert sse_b[-1] == {"event": "run.completed", "status": "ANSWERED", "abstain_reason": None}
        assert info_b["trace"]["used_assumption_sources"] == ["profile"]
        assert [c["version"]["version_id"] for c in msgs_b[1]["citations"]] == [
            versions["u-kt-sup"],
            versions["u-ctu-cv"],
        ]
        assert "khoa kinh tế" in msgs_b[1]["text"].casefold()
        assert "300.000" not in msgs_b[1]["text"]

        # 3. Cross-account isolation: Account B cannot read Account A's conversation or run!
        assert client_b.get(f"conversations/{cid_a}/messages").status_code == 404
        assert client_b.get(f"runs/{run_a}").status_code == 404

        # 4. Account A asks ON BEHALF OF COLLEAGUE (Chuyên viên at Khoa Kinh tế):
        #    Explicit subject & org beat Account A's profile; ZERO profile assumption; ADR-0002 allows reading KT doc!
        colleague_q = "Tôi là giảng viên ở Khoa CNTT, hỏi thay đồng nghiệp là chuyên viên tại Khoa Kinh tế về mức hỗ trợ bồi dưỡng hiện nay?"
        _, _, sse_col, msgs_col, info_col = ask_and_read(client_a, colleague_q)
        assert sse_col[-1] == {
            "event": "run.completed",
            "status": "ANSWERED",
            "abstain_reason": None,
        }
        assert info_col["trace"]["regenerations"] == 1  # Wrong CNTT suggestion blocked by H1!
        assert info_col["trace"]["used_assumption_sources"] == []
        assert [c["version"]["version_id"] for c in msgs_col[1]["citations"]] == [
            versions["u-kt-sup"],
            versions["u-ctu-cv"],
        ]
        assert "giả định áp dụng" not in msgs_col[1]["text"].casefold()
        assert "300.000" not in msgs_col[1]["text"]

        # 5. Account A asks ON BEHALF OF COLLEAGUE without naming unit -> Account A's CNTT MUST NOT leak -> CLARIFY!
        _, _, sse_noleak, msgs_noleak, info_noleak = ask_and_read(
            client_a, "Tôi hỏi thay đồng nghiệp là chuyên viên về mức hỗ trợ bồi dưỡng hiện nay?"
        )
        assert sse_noleak[-1] == {
            "event": "run.completed",
            "status": "CLARIFY",
            "abstain_reason": "missing_fact",
        }
        assert info_noleak["policy_action"] == "CLARIFY"
        assert "đơn vị công tác" in msgs_noleak[1]["text"].casefold()
        assert "khoa công nghệ thông tin" not in msgs_noleak[1]["text"].casefold()

        # 6. ADR-0002: Account A (USER at Khoa CNTT) can directly look up Khoa Kinh tế's published document verbatim!
        _, _, sse_adr, msgs_adr, _ = ask_and_read(client_a, "Xem Điều 2 của 11/2026/QĐ-KT")
        assert sse_adr[-1]["status"] == "ANSWERED"
        assert msgs_adr[1]["citations"][0]["quote"] == KT_SUP_CV

        # 7. Real Ticket 29 self-service profile update (PATCH /me/preferences):
        #    Switch Account B to Khoa Công nghệ Thông tin + Viên chức giảng dạy -> next run immediately picks CNTT+CTU GV!
        profile_b = client_b.get("me").json()
        units_b = client_b.get("me/units").json()
        cntt_unit_id = next(u["id"] for u in units_b if u["name"] == "Khoa Công nghệ Thông tin")
        kt_unit_id = next(u["id"] for u in units_b if u["name"] == "Khoa Kinh tế")
        patched = client_b.patch(
            "me/preferences",
            json={
                "version": profile_b["version"],
                "unit_id": cntt_unit_id,
                "position": "Viên chức giảng dạy",
                "form_of_address": "Anh/Chị",
            },
        )
        assert patched.status_code == 200, patched.text
        try:
            _, _, sse_upd, msgs_upd, info_upd = ask_and_read(
                client_b, "Mức hỗ trợ bồi dưỡng sau cập nhật hồ sơ hiện nay là bao nhiêu?"
            )
            assert sse_upd[-1] == {
                "event": "run.completed",
                "status": "ANSWERED",
                "abstain_reason": None,
            }, (sse_upd[-1], msgs_upd[-1])
            assert info_upd["trace"]["used_assumption_sources"] == ["profile"]
            assert [c["version"]["version_id"] for c in msgs_upd[1]["citations"]] == [
                versions["u-cntt-sup"],
                versions["u-ctu-gv"],
            ]
        finally:
            # Restore Account B's profile so subsequent tests in this module see clean state.
            cur_b = client_b.get("me").json()
            restored = client_b.patch(
                "me/preferences",
                json={
                    "version": cur_b["version"],
                    "unit_id": kt_unit_id,
                    "position": "Chuyên viên",
                    "form_of_address": "Anh/Chị",
                },
            )
            assert restored.status_code == 200, restored.text


def test_s1_conditions_clarify_materiality_freetext_and_account_only_unit(
    infra: tuple[str, dict[str, Driver]],
    active_release_and_accounts: tuple[str, dict[str, str]],
) -> None:
    owner, drivers = infra
    _, versions = active_release_and_accounts
    embedder = ControlledEmbeddings()

    def handle(task: str, payload: dict[str, Any]) -> object:
        if task == "router":
            return {
                "intents": ["entitlement_condition"],
                "complexity": "simple",
                "out_of_scope": False,
            }
        if task == "answer":
            return {
                "claims": [
                    {
                        "claim_id": "c1",
                        "text": TENURE_TEXT,
                        "evidence_refs": [versions["u-tenure"]],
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

    with make_client(
        owner,
        model=ScriptedChatModel(handle),
        embeddings=embedder,
        graphs=drivers,
        clock=lambda: date(2026, 3, 15),
        retrieval_config=RetrievalConfig(structured_conditions_enabled=True),
    ) as web:
        # 1. Account A (Viên chức giảng dạy) missing years_of_service -> CLARIFY with verified citation, never guesses!
        login_account(web, "user_cntt@example.org")
        _, _, sse_cl, msgs_cl, info_cl = ask_and_read(
            web, "Mức phụ cấp thâm niên hiện nay là bao nhiêu?"
        )
        assert sse_cl[-1] == {
            "event": "run.completed",
            "status": "CLARIFY",
            "abstain_reason": "missing_fact",
        }
        assert info_cl["policy_action"] == "CLARIFY"
        assert info_cl["trace"]["structured_conditions_enabled"] is True
        assert "thâm niên" in msgs_cl[1]["text"].casefold()
        assert [c["version"]["version_id"] for c in msgs_cl[1]["citations"]] == [
            versions["u-tenure"]
        ]

        # 2. Providing years=6 and not on probation -> SATISFIED -> ANSWERED!
        _, _, sse_ok, msgs_ok, _ = ask_and_read(
            web, "Tôi có thâm niên 6 năm và đã hết tập sự thì hưởng phụ cấp thâm niên bao nhiêu?"
        )
        assert sse_ok[-1] == {
            "event": "run.completed",
            "status": "ANSWERED",
            "abstain_reason": None,
        }
        assert "1.000.000" in msgs_ok[1]["text"]

        # The default runtime must not make a decision using an experimental expression.
        with make_client(
            owner,
            model=ScriptedChatModel(handle),
            embeddings=embedder,
            graphs=drivers,
            clock=lambda: date(2026, 3, 15),
        ) as baseline:
            login_account(baseline, "user_cntt@example.org")
            _, _, events, messages, info = ask_and_read(
                baseline,
                "Tôi có thâm niên 6 năm và đã hết tập sự thì hưởng phụ cấp thâm niên bao nhiêu?",
            )
            assert events[-1]["status"] == "ABSTAINED"
            assert "1.000.000" not in messages[1]["text"]
            assert info["trace"]["structured_conditions_enabled"] is False

        # 3. Exception triggered (on_probation=True) -> NOT_SATISFIED -> ABSTAINED (no CLARIFY)!
        _, _, sse_prob, msgs_prob, info_prob = ask_and_read(
            web, "Tôi có thâm niên 6 năm nhưng đang tập sự thì có hưởng phụ cấp thâm niên không?"
        )
        assert sse_prob[-1] == {
            "event": "run.completed",
            "status": "ABSTAINED",
            "abstain_reason": "insufficient_evidence",
            "contact_guidance": {"kind": "unknown", "units": []},
        }
        assert info_prob["policy_action"] != "CLARIFY"
        assert "1.000.000" not in msgs_prob[1]["text"]

        # 4. Unencoded free-text condition -> UNKNOWN, never guesses 1.500.000!
        _, _, sse_ft, msgs_ft, info_ft = ask_and_read(
            web, "Mức thưởng hội đồng hiện nay là bao nhiêu?"
        )
        assert sse_ft[-1] == {
            "event": "run.completed",
            "status": "ABSTAINED",
            "abstain_reason": "insufficient_evidence",
            "contact_guidance": {"kind": "unknown", "units": []},
        }
        assert info_ft["policy_action"] != "CLARIFY"
        assert "1.500.000" not in msgs_ft[1]["text"]

        # 5. Account B (Chuyên viên): occupation NOT_SATISFIED -> missing years_of_service CANNOT change conclusion -> NO CLARIFY!
        login_account(web, "officer_kt@example.org")
        _, _, sse_imm, msgs_imm, info_imm = ask_and_read(
            web, "Mức phụ cấp thâm niên hiện nay là bao nhiêu?"
        )
        assert sse_imm[-1] == {
            "event": "run.completed",
            "status": "ABSTAINED",
            "abstain_reason": "insufficient_evidence",
            "contact_guidance": {"kind": "unknown", "units": []},
        }
        assert info_imm["policy_action"] != "CLARIFY"
        assert "1.000.000" not in msgs_imm[1]["text"]

        # 6. Account C (unverified account-only local unit "Tổ dự án chưa xác minh"):
        #    NEVER treated as legal org_id -> asks to clarify verified unit for CNTT/KT rules!
        login_account(web, "user_local@example.org")
        _, _, sse_loc, msgs_loc, info_loc = ask_and_read(
            web, "Mức hỗ trợ bồi dưỡng hiện nay là bao nhiêu?"
        )
        assert sse_loc[-1] == {
            "event": "run.completed",
            "status": "CLARIFY",
            "abstain_reason": "missing_fact",
        }
        assert info_loc["policy_action"] == "CLARIFY"
        assert "đơn vị công tác" in msgs_loc[1]["text"].casefold()


def test_s1_verified_precedence_rule_vs_unresolved_conflict_and_partial_with_bad_adapter(
    infra: tuple[str, dict[str, Driver]],
    active_release_and_accounts: tuple[str, dict[str, str]],
) -> None:
    owner, drivers = infra
    release_id, versions = active_release_and_accounts
    embedder = ControlledEmbeddings()
    conf_attempts = {"n": 0}
    pub_attempts = {"n": 0}
    partial_attempts = {"n": 0}

    def handle(task: str, payload: dict[str, Any]) -> object:
        if task == "router":
            return {"intents": ["amount_limit"], "complexity": "simple", "out_of_scope": False}
        if task == "answer":
            q = payload["question"].casefold()
            # Case A: Resolved conflict (Hội thảo khoa học at 2026-03-15):
            #   Attempt 1: fake adapter tries selecting the LOSER (u-ctu-conf alone) -> H1 rejects superseded_regulation!
            #   Attempt 2: fake adapter selects winner u-cntt-conf WITHOUT citing rule/delegation -> H1 rejects missing_companion_citation!
            #   Attempt 3: cites winner + rule + delegation + retained general CTU -> PASSES!
            if "hội thảo khoa học" in q and "30/06/2026" not in q:
                conf_attempts["n"] += 1
                if conf_attempts["n"] == 1:
                    return {
                        "claims": [
                            {
                                "claim_id": "c1",
                                "text": CTU_CONF_TEXT,
                                "evidence_refs": [versions["u-ctu-conf"]],
                            }
                        ]
                    }
                if conf_attempts["n"] == 2:
                    assert payload.get("verification_feedback") == "superseded_regulation"
                    return {
                        "claims": [
                            {
                                "claim_id": "c1",
                                "text": CNTT_CONF_TEXT,
                                "evidence_refs": [versions["u-cntt-conf"]],
                            }
                        ]
                    }
                assert payload.get("verification_feedback") == "missing_companion_citation"
                return {
                    "claims": [
                        {
                            "claim_id": "c1",
                            "text": CNTT_CONF_TEXT,
                            "evidence_refs": [
                                versions["u-cntt-conf"],
                                versions["u-ctu-rule"],
                                versions["u-ctu-deleg"],
                            ],
                        },
                        {
                            "claim_id": "c2",
                            "text": CTU_CONF_TEXT,
                            "evidence_refs": [versions["u-ctu-conf"]],
                        },
                    ]
                }
            # Case B: Unresolved conflict at boundary 30/06/2026 OR Công bố quốc tế (NO verified rule):
            #   Fake adapter STUBBORNLY tries to pick the newer/unit-specific regulation on every attempt!
            if "hội thảo khoa học" in q and "30/06/2026" in q:
                return {
                    "claims": [
                        {
                            "claim_id": "c1",
                            "text": CNTT_CONF_TEXT,
                            "evidence_refs": [versions["u-cntt-conf"]],
                        }
                    ]
                }
            if "in ấn giáo trình" in q and "công bố" in q:
                partial_attempts["n"] += 1
                # Stubbornly includes both independent print claim AND conflicted CNTT publication claim!
                return {
                    "claims": [
                        {
                            "claim_id": "c-print",
                            "text": CTU_PRINT_TEXT,
                            "evidence_refs": [versions["u-ctu-print"]],
                        },
                        {
                            "claim_id": "c-pub-wrong",
                            "text": CNTT_PUB_TEXT,
                            "evidence_refs": [versions["u-cntt-pub"]],
                        },
                    ]
                }
            if "công bố" in q:
                pub_attempts["n"] += 1
                # Stubbornly tries picking newer/unit-specific 3.500.000 without verified rule!
                return {
                    "claims": [
                        {
                            "claim_id": "c1",
                            "text": CNTT_PUB_TEXT,
                            "evidence_refs": [versions["u-cntt-pub"]],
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

    with make_client(
        owner,
        model=ScriptedChatModel(handle),
        embeddings=embedder,
        graphs=drivers,
        clock=lambda: date(2026, 3, 15),
        budget_config=BudgetConfig(max_regenerations=2, max_model_calls=12),
    ) as web:
        login_account(web, "user_cntt@example.org")

        # 1. Resolved conflict with verified PrecedenceRule + Delegation -> H1 blocks 2 bad suggestions, accepts 3rd!
        _, _, sse_res, msgs_res, info_res = ask_and_read(
            web, "Mức hỗ trợ dự hội thảo khoa học hiện nay là bao nhiêu?"
        )
        assert conf_attempts["n"] == 3
        assert sse_res[-1] == {
            "event": "run.completed",
            "status": "ANSWERED",
            "abstain_reason": None,
        }
        assert info_res["trace"]["regenerations"] == 2
        assert info_res["trace"]["reasoning_rule_ids"] == ["pr-deleg-ctu"]
        assert "pr-deleg-ctu" in msgs_res[1]["text"]
        assert release_id in msgs_res[1]["text"]
        assert "800.000" in msgs_res[1]["text"]
        cited_vids = {c["version"]["version_id"] for c in msgs_res[1]["citations"]}
        assert {
            versions["u-cntt-conf"],
            versions["u-ctu-rule"],
            versions["u-ctu-deleg"],
            versions["u-ctu-conf"],
        } <= cited_vids

        # 2. Same conference question on PrecedenceRule effective_to boundary (30/06/2026 TBD) -> ABSTAINED/conflict!
        _, _, sse_bnd, msgs_bnd, info_bnd = ask_and_read(
            web, "Mức hỗ trợ dự hội thảo khoa học tại ngày 30/06/2026 là bao nhiêu?"
        )
        assert sse_bnd[-1] == {
            "event": "run.completed",
            "status": "ABSTAINED",
            "abstain_reason": "conflict",
            "contact_guidance": {"kind": "unknown", "units": []},
        }
        assert info_bnd["policy_action"] == "ABSTAIN"
        assert "effective_to" in msgs_bnd[1]["text"]
        assert {c["version"]["version_id"] for c in msgs_bnd[1]["citations"]} == {
            versions["u-ctu-conf"],
            versions["u-cntt-conf"],
        }

        # 3. Unresolved conflict (Công bố quốc tế, NO verified rule):
        #    Fake adapter stubbornly suggests newer/unit-specific 3.500.000 -> BLOCKED -> ABSTAINED/conflict!
        _, _, sse_pub, msgs_pub, info_pub = ask_and_read(
            web, "Mức hỗ trợ công bố bài báo quốc tế hiện nay là bao nhiêu?"
        )
        assert pub_attempts["n"] == 3  # Initial + 2 regenerations, all blocked by H1!
        # The amount is disputed. The same provision explicitly assigns intake.
        intake = next(c for c in msgs_pub[1]["citations"] if c["quote"] == CTU_PUB_TEXT)
        guidance = {
            "kind": "assigned",
            "units": [
                {
                    "org_id": "KT",
                    "name": "Khoa Kinh tế",
                    "claim_ids": [intake["claim_id"]],
                    "phone": None,
                    "email": None,
                    "address": None,
                }
            ],
        }
        assert msgs_pub[1]["contact_guidance"] == guidance, msgs_pub[1]["contact_guidance"]
        _, _, direct, saved, _ = ask_and_read(
            web, "Đơn vị nào phụ trách tiếp nhận hồ sơ công bố quốc tế?"
        )
        assert direct[-1]["contact_guidance"]["kind"] == "assigned", direct[-1]
        assert [u["org_id"] for u in saved[-1]["contact_guidance"]["units"]] == ["KT"]
        assert any(c["quote"] == CTU_PUB_TEXT for c in saved[-1]["citations"])
        assert sse_pub[-1] == {
            "event": "run.completed",
            "status": "ABSTAINED",
            "abstain_reason": "conflict",
            "contact_guidance": guidance,
        }
        assert info_pub["policy_action"] == "ABSTAIN"
        assert msgs_pub[1]["claims"] == []
        assert "cảnh báo xung đột" in msgs_pub[1]["text"].casefold()
        assert "không mặc định" in msgs_pub[1]["text"].casefold()
        assert "liên hệ đơn vị có thẩm quyền" in msgs_pub[1]["text"].casefold()
        assert {c["version"]["version_id"] for c in msgs_pub[1]["citations"]} == {
            versions["u-ctu-pub"],
            versions["u-cntt-pub"],
        }

        # 4. Mixed independent (In ấn giáo trình) + unresolved conflict (Công bố quốc tế):
        #    Fake adapter tries asserting both -> H1 drops conflicted claim -> PARTIAL/conflict keeping ONLY print claim!
        _, _, sse_part, msgs_part, info_part = ask_and_read(
            web,
            "Mức hỗ trợ in ấn giáo trình hiện nay về hỗ trợ công bố bài báo quốc tế là bao nhiêu?",
        )
        assert partial_attempts["n"] >= 1
        assert sse_part[-1] == {
            "event": "run.completed",
            "status": "PARTIAL",
            "abstain_reason": "conflict",
            "contact_guidance": guidance,
        }
        assert info_part["policy_action"] == "PARTIAL"
        assert [c["claim_id"] for c in msgs_part[1]["claims"]] == ["c-print"]
        assert "200.000" in msgs_part[1]["text"]
        assert "cảnh báo xung đột" in msgs_part[1]["text"].casefold()
        part_cits = {c["version"]["version_id"] for c in msgs_part[1]["citations"]}
        assert {versions["u-ctu-print"], versions["u-ctu-pub"], versions["u-cntt-pub"]} <= part_cits


def test_s1_targeted_retrieval_cannot_turn_unchecked_conditions_into_entitlement(
    infra: tuple[str, dict[str, Driver]],
    active_release_and_accounts: tuple[str, dict[str, str]],
) -> None:
    owner, drivers = infra
    _, versions = active_release_and_accounts

    def handle(task: str, payload: dict[str, Any]) -> object:
        if task == "router":
            return {"intents": ["amount_limit"], "complexity": "simple", "out_of_scope": False}
        if task == "answer":
            if versions["u-freetext"] in {e["version_id"] for e in payload["evidence"]}:
                return {
                    "claims": [
                        {
                            "claim_id": "bad",
                            "text": FREETEXT_TEXT,
                            "evidence_refs": [versions["u-freetext"]],
                        }
                    ]
                }
            return {
                "gaps": [
                    {
                        "gap_id": "g",
                        "description": "Cần xem Điều 7",
                        "retrieval_target": "Điều 7 01/2026/QĐ-ĐHCT",
                    }
                ]
            }
        if task == "verifier":
            return {"verdicts": [{"claim_id": "bad", "support_status": "SUPPORTED"}]}
        raise AssertionError(task)

    with make_client(
        owner,
        model=ScriptedChatModel(handle),
        embeddings=ControlledEmbeddings(),
        graphs=drivers,
        clock=lambda: date(2026, 3, 15),
        budget_config=BudgetConfig(max_tool_calls=30),
    ) as web:
        login_account(web, "user_cntt@example.org")
        _, _, events, messages, info = ask_and_read(web, "Mức hỗ trợ in ấn giáo trình chuẩn?")
        assert info["trace"]["retrieval_iterations"] >= 1
        assert events[-1]["status"] == "ABSTAINED"
        assert "1.500.000" not in json.dumps([events, messages])


def test_s1_partial_conflict_requires_a_working_verifier(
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
                        "text": CTU_PRINT_TEXT,
                        "evidence_refs": [versions["u-ctu-print"]],
                    },
                    {
                        "claim_id": "pub",
                        "text": CNTT_PUB_TEXT,
                        "evidence_refs": [versions["u-cntt-pub"]],
                    },
                ]
            }
        assert task == "verifier"
        raise TimeoutError

    with make_client(
        owner,
        model=ScriptedChatModel(handle),
        embeddings=ControlledEmbeddings(),
        graphs=drivers,
        clock=lambda: date(2026, 3, 15),
        budget_config=BudgetConfig(max_regenerations=0),
    ) as web:
        login_account(web, "user_cntt@example.org")
        _, _, events, messages, _ = ask_and_read(
            web,
            "Mức hỗ trợ in ấn giáo trình hiện nay về hỗ trợ công bố bài báo quốc tế là bao nhiêu?",
        )
        assert events[-1]["status"] == "UNAVAILABLE", events[-1]
        assert not messages[1]["claims"]
