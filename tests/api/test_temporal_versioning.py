"""Seam 1 tests for Ticket 17: temporal versioning, E-02/E-04, old-keyword notes, and transitions."""

from __future__ import annotations

import asyncio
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
from ctu_assistant.ai.public import GraphRelease
from ctu_assistant.ai.retrieval import BudgetConfig, Retriever
from ctu_assistant.api import create_app
from ctu_assistant.backend.limits import Limits
from ctu_assistant.bootstrap import install
from ctu_assistant.models import ChatMessage, EmbeddingProfile

OLD_TRAINING_V1 = "Mức hỗ trợ tập huấn cho giảng viên là 500.000 đồng mỗi ngày."
NEW_TRAINING_V2 = "Mức bồi dưỡng chuyên môn định kỳ là 800.000 đồng mỗi ngày."
SIBLING_PRINT_TEXT = "Mức hỗ trợ in ấn tài liệu cố định là 200.000 đồng mỗi đợt."
RENUM_V1_TEXT = "Thủ tục đăng ký đề tài nộp trước 10 ngày làm việc."
RENUM_V2_TEXT = "Thủ tục đăng ký đề tài nộp trước 15 ngày làm việc."
MERGE_ORIG_TEXT = "Mức trợ cấp thực địa là 300.000 đồng mỗi ngày."
MERGE_AMEND_TEXT = (
    "Bổ sung cụm từ 'tính theo ngày thực tế công tác' vào Khoản 1 Điều 6 của 01/2026/QĐ-ĐHCT."
)
CORR_ORIG_TEXT = "Thời hạn nộp minh chứng là 05 ngày làm việc."
CORR_NOTE_TEXT = "Đính chính lỗi chính tả tại Khoản 1 Điều 7 của 01/2026/QĐ-ĐHCT."

PILOT_TEXT = "Chế độ phụ cấp thí điểm áp dụng 1.200.000 đồng mỗi tháng."
SUSP_TEXT = (
    "Tạm ngưng và tiếp tục áp dụng phụ cấp thí điểm của 04/2026/QĐ-ĐHCT. "
    "Tạm ngưng Khoản 2 Điều 10 của 17/2026/QĐ-ĐHCT từ ngày 15/06/2026."
)
REPLACED_DOC_TEXT = "Chế độ công tác cũ bị thay thế toàn văn mức 400.000 đồng."
REPEALED_DOC_TEXT = "Chế độ phụ cấp cũ bị bãi bỏ toàn văn mức 350.000 đồng."
REPLACEMENT_DOC_TEXT = (
    "Quyết định thay thế 06/2026/QĐ-ĐHCT và bãi bỏ 08/2026/QĐ-ĐHCT từ 01/05/2026."
)

DEC_OWN_TEXT = "Quyết định ban hành quy chế có hiệu lực từ ngày 02/01/2026."
REG_OWN_TEXT = "Quy chế kèm theo có hiệu lực riêng từ ngày 01/03/2026 với mức hỗ trợ 750.000 đồng."
DEC_INH_TEXT = "Quyết định ban hành quy chế kế thừa hiệu lực từ ngày 02/01/2026."
REG_INH_TEXT = "Quy chế kèm theo kế thừa hiệu lực của quyết định với mức hỗ trợ 650.000 đồng."
DEC_UNK_TEXT = "Quyết định ban hành quy chế không ghi căn cứ kế thừa từ ngày 02/01/2026."
REG_UNK_TEXT = "Quy chế kèm theo chưa có điều khoản hiệu lực riêng hay căn cứ kế thừa."

BOUNDARY_TEXT = "Chính sách hỗ trợ thiết bị thử nghiệm mức 600.000 đồng áp dụng đến mốc 30/06/2026."
UNDET_TEXT = "Quy định chi hỗ trợ hội thảo khoa học mức 900.000 đồng mỗi hội thảo."
UNDET_EFF_TEXT = "Bãi bỏ một phần nội dung hỗ trợ hội thảo của 14/2026/QĐ-ĐHCT từ ngày 01/04/2026."

TRANS_V1_TEXT = "Hồ sơ xét duyệt đề cương được cấp kinh phí 2.000.000 đồng theo quy định cũ."
TRANS_V2_TEXT = "Hồ sơ xét duyệt đề cương được cấp kinh phí 3.500.000 đồng theo quy định mới."
TRANS_CLAUSE_TEXT = (
    "Hồ sơ xét duyệt đề cương đã nộp trước ngày 01/04/2026 tiếp tục áp dụng mức kinh phí cũ "
    "đến hết tháng 6 năm 2026."
)


class ControlledEmbeddings:
    def __init__(self) -> None:
        self.profile = EmbeddingProfile.model_validate(
            {"model_id": "trial-embed-17", "dimension": 6, "normalization": "l2"}
        )

    def _vector(self, text: str) -> list[float]:
        low = text.casefold()
        raw = [0.05, 0.05, 0.05, 0.05, 0.05, 0.05]
        if any(k in low for k in ("tập huấn", "bồi dưỡng chuyên môn", "500.000", "800.000")):
            raw[0] = 1.0
        elif any(k in low for k in ("trợ cấp thực địa", "thực tế công tác", "300.000")):
            raw[1] = 1.0
        elif any(k in low for k in ("đề cương", "kinh phí", "2.000.000", "3.500.000")):
            raw[2] = 1.0
        elif any(k in low for k in ("thiết bị thử nghiệm", "600.000")):
            raw[3] = 1.0
        elif any(k in low for k in ("hội thảo khoa học", "900.000", "in ấn tài liệu")):
            raw[4] = 1.0
        else:
            raw[5] = 1.0
        norm = math.sqrt(sum(v * v for v in raw))
        return [v / norm for v in raw]

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [self._vector(t) for t in texts]


type StructuredHandler = Callable[[str, dict[str, Any]], object]


class ScriptedChatModel:
    profile = "trial-chat-17"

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


def build_temporal_snapshot(root: Path) -> str:
    d1_hash = put(
        root,
        f"{OLD_TRAINING_V1}\f{SIBLING_PRINT_TEXT}\f{RENUM_V1_TEXT}\f{MERGE_ORIG_TEXT}\f{CORR_ORIG_TEXT}",
    )
    d2_hash = put(root, f"{NEW_TRAINING_V2}\f{RENUM_V2_TEXT}")
    d3_hash = put(root, f"{MERGE_AMEND_TEXT}\f{CORR_NOTE_TEXT}")
    own_pair_hash = put(root, f"{DEC_OWN_TEXT}\f{REG_OWN_TEXT}")
    inh_pair_hash = put(root, f"{DEC_INH_TEXT}\f{REG_INH_TEXT}")
    unk_pair_hash = put(root, f"{DEC_UNK_TEXT}\f{REG_UNK_TEXT}")
    tr_new_hash = put(root, f"{TRANS_V2_TEXT}\f{TRANS_CLAUSE_TEXT}")

    records: list[dict[str, Any]] = [
        {
            "key": "D1",
            "kind": "Decision",
            "number": "01/2026/QĐ-ĐHCT",
            "title": "Quy định hỗ trợ tập huấn và nghiên cứu",
            "issuer": "Trường Đại học Cần Thơ",
            "issued": "2026-01-01",
            "effective_from": "2026-01-02",
            "units": [
                {
                    "text": OLD_TRAINING_V1,
                    "page": 1,
                    "location": "Khoản 1 Điều 5",
                    "key": "d5-k1",
                    "number": "1",
                    "kind": "CLAUSE",
                },
                {
                    "text": SIBLING_PRINT_TEXT,
                    "page": 2,
                    "location": "Khoản 2 Điều 5",
                    "key": "d5-k2",
                    "number": "2",
                    "kind": "CLAUSE",
                },
                {
                    "text": RENUM_V1_TEXT,
                    "page": 3,
                    "location": "Điều 1",
                    "key": "d1-renum",
                    "number": "1",
                    "kind": "ARTICLE",
                },
                {
                    "text": MERGE_ORIG_TEXT,
                    "page": 4,
                    "location": "Khoản 1 Điều 6",
                    "key": "d6-merge",
                    "number": "1",
                    "kind": "CLAUSE",
                },
                {
                    "text": CORR_ORIG_TEXT,
                    "page": 5,
                    "location": "Khoản 1 Điều 7",
                    "key": "d7-corr",
                    "number": "1",
                    "kind": "CLAUSE",
                },
            ],
            "method": "manual",
            "source_hash": d1_hash,
            "distribution": "all",
            "publish_metadata": True,
        },
        {
            "key": "D2",
            "kind": "Decision",
            "number": "02/2026/QĐ-ĐHCT",
            "title": "Quyết định sửa đổi bồi dưỡng và đánh số lại Điều 1",
            "issuer": "Trường Đại học Cần Thơ",
            "issued": "2026-01-20",
            "effective_from": "2026-02-01",
            "units": [
                {
                    "text": NEW_TRAINING_V2,
                    "page": 1,
                    "location": "Khoản 1 Điều 5",
                    "key": "d5-k1-v2",
                    "number": "1",
                    "kind": "CLAUSE",
                    "amends": {"document": "D1", "unit": "d5-k1", "verified": True},
                },
                {
                    "text": RENUM_V2_TEXT,
                    "page": 2,
                    "location": "Điều 3",
                    "key": "d1-renum-v2",
                    "number": "3",
                    "kind": "ARTICLE",
                    "amends": {"document": "D1", "unit": "d1-renum", "verified": True},
                },
            ],
            "method": "manual",
            "source_hash": d2_hash,
            "distribution": "all",
            "publish_metadata": True,
        },
        {
            "key": "D3",
            "kind": "Decision",
            "number": "03/2026/QĐ-ĐHCT",
            "title": "Quyết định bổ sung cụm từ chưa ghép và đính chính chưa xác minh",
            "issuer": "Trường Đại học Cần Thơ",
            "issued": "2026-02-02",
            "effective_from": "2026-02-03",
            "units": [
                {
                    "text": MERGE_AMEND_TEXT,
                    "page": 1,
                    "location": "Khoản 1 Điều 1",
                    "key": "d3-amend",
                    "number": "1",
                    "kind": "CLAUSE",
                },
                {
                    "text": CORR_NOTE_TEXT,
                    "page": 2,
                    "location": "Khoản 2 Điều 1",
                    "key": "d3-corr",
                    "number": "2",
                    "kind": "CLAUSE",
                },
            ],
            "relations": [
                {
                    "source_label": "Sửa đổi",
                    "source": "d3-amend",
                    "target": "D1",
                    "unit": "d6-merge",
                    "effective_from": "2026-03-01",
                    "verified": True,
                    "content_verified": False,
                },
                {
                    "source_label": "Đính chính",
                    "source": "d3-corr",
                    "target": "D1",
                    "unit": "d7-corr",
                    "effective_from": "2026-02-03",
                    "verified": True,
                    "content_verified": False,
                },
            ],
            "method": "manual",
            "source_hash": d3_hash,
            "distribution": "all",
            "publish_metadata": True,
        },
        {
            "key": "D_LIFE",
            "kind": "Decision",
            "number": "04/2026/QĐ-ĐHCT",
            "title": "Quy định phụ cấp thí điểm có thời hạn",
            "issuer": "Trường Đại học Cần Thơ",
            "issued": "2026-01-01",
            "effective_from": "2026-01-02",
            "units": [
                {
                    "text": PILOT_TEXT,
                    "page": 1,
                    "location": "Khoản 1 Điều 1",
                    "key": "dl-k1",
                    "number": "1",
                    "kind": "CLAUSE",
                }
            ],
            "relations": [
                {
                    "source_label": "Hết hiệu lực",
                    "source": "dl-k1",
                    "target": "D_LIFE",
                    "effective_from": "2026-12-01",
                    "verified": True,
                }
            ],
            "method": "manual",
            "source_hash": put(root, PILOT_TEXT),
            "distribution": "all",
            "publish_metadata": True,
        },
        {
            "key": "D_SUSP",
            "kind": "Decision",
            "number": "05/2026/QĐ-ĐHCT",
            "title": "Quyết định tạm ngưng và tiếp tục phụ cấp thí điểm",
            "issuer": "Trường Đại học Cần Thơ",
            "issued": "2026-02-25",
            "effective_from": "2026-03-01",
            "units": [
                {
                    "text": SUSP_TEXT,
                    "page": 1,
                    "location": "Điều 1",
                    "key": "ds-k1",
                    "number": "1",
                    "kind": "ARTICLE",
                }
            ],
            "relations": [
                {
                    "source_label": "Tạm ngưng",
                    "source": "ds-k1",
                    "target": "D_LIFE",
                    "effective_from": "2026-03-01",
                    "verified": True,
                },
                {
                    "source_label": "Tiếp tục",
                    "source": "ds-k1",
                    "target": "D_LIFE",
                    "effective_from": "2026-04-01",
                    "verified": True,
                },
                {
                    "source_label": "Tạm ngưng",
                    "source": "ds-k1",
                    "target": "D_LIFE",
                    "effective_from": "2026-05-01",
                    "verified": True,
                },
                {
                    "source_label": "Tiếp tục",
                    "source": "ds-k1",
                    "target": "D_LIFE",
                    "effective_from": "2026-06-01",
                    "verified": True,
                },
                {
                    "source_label": "Tạm ngưng",
                    "source": "ds-k1",
                    "target": "D_TR_NEW",
                    "unit": "dt-trans",
                    "effective_from": "2026-06-15",
                    "verified": True,
                },
            ],
            "method": "manual",
            "source_hash": put(root, SUSP_TEXT),
            "distribution": "all",
            "publish_metadata": True,
        },
        {
            "key": "D_REP",
            "kind": "Decision",
            "number": "06/2026/QĐ-ĐHCT",
            "title": "Văn bản bị thay thế toàn văn",
            "issuer": "Trường Đại học Cần Thơ",
            "issued": "2026-01-01",
            "effective_from": "2026-01-02",
            "units": [
                {
                    "text": REPLACED_DOC_TEXT,
                    "page": 1,
                    "location": "Khoản 1 Điều 1",
                    "key": "dr-k1",
                    "number": "1",
                    "kind": "CLAUSE",
                }
            ],
            "method": "manual",
            "source_hash": put(root, REPLACED_DOC_TEXT),
            "distribution": "all",
            "publish_metadata": True,
        },
        {
            "key": "D_REPEALED",
            "kind": "Decision",
            "number": "08/2026/QĐ-ĐHCT",
            "title": "Văn bản bị bãi bỏ toàn văn",
            "issuer": "Trường Đại học Cần Thơ",
            "issued": "2026-01-01",
            "effective_from": "2026-01-02",
            "units": [
                {
                    "text": REPEALED_DOC_TEXT,
                    "page": 1,
                    "location": "Khoản 1 Điều 1",
                    "key": "drp-k1",
                    "number": "1",
                    "kind": "CLAUSE",
                }
            ],
            "method": "manual",
            "source_hash": put(root, REPEALED_DOC_TEXT),
            "distribution": "all",
            "publish_metadata": True,
        },
        {
            "key": "D_REP_NEW",
            "kind": "Decision",
            "number": "07/2026/QĐ-ĐHCT",
            "title": "Quyết định thay thế và bãi bỏ văn bản cũ",
            "issuer": "Trường Đại học Cần Thơ",
            "issued": "2026-04-20",
            "effective_from": "2026-05-01",
            "units": [
                {
                    "text": REPLACEMENT_DOC_TEXT,
                    "page": 1,
                    "location": "Điều 1",
                    "key": "drn-k1",
                    "number": "1",
                    "kind": "ARTICLE",
                }
            ],
            "relations": [
                {
                    "source_label": "Thay thế",
                    "source": "drn-k1",
                    "target": "D_REP",
                    "effective_from": "2026-05-01",
                    "verified": True,
                },
                {
                    "source_label": "Bãi bỏ",
                    "source": "drn-k1",
                    "target": "D_REPEALED",
                    "effective_from": "2026-05-01",
                    "verified": True,
                },
            ],
            "method": "manual",
            "source_hash": put(root, REPLACEMENT_DOC_TEXT),
            "distribution": "all",
            "publish_metadata": True,
        },
        # PROMULGATES pair 1: OWN effective date (2026-03-01) beats Decision (2026-01-02).
        {
            "key": "D_DEC_OWN",
            "kind": "Decision",
            "number": "10/2026/QĐ-ĐHCT",
            "title": "Quyết định ban hành quy chế hiệu lực riêng",
            "issuer": "Trường Đại học Cần Thơ",
            "issued": "2026-01-01",
            "effective_from": "2026-01-02",
            "units": [
                {
                    "text": DEC_OWN_TEXT,
                    "page": 1,
                    "location": "Điều 1",
                    "key": "d10-k1",
                    "number": "1",
                    "kind": "ARTICLE",
                }
            ],
            "method": "manual",
            "source_hash": own_pair_hash,
            "distribution": "all",
            "publish_metadata": True,
        },
        {
            "key": "REG_OWN",
            "kind": "Regulation",
            "number": None,
            "title": "Quy chế kèm 10/2026/QĐ-ĐHCT có hiệu lực riêng",
            "promulgated_by": "D_DEC_OWN",
            "effective_clause": "r1-k1",
            "inherit_clause": "d10-k1",
            "issuer": "Trường Đại học Cần Thơ",
            "issued": "2026-01-01",
            "effective_from": "2026-03-01",
            "units": [
                {
                    "text": REG_OWN_TEXT,
                    "page": 2,
                    "location": "Điều 2",
                    "key": "r1-k1",
                    "number": "2",
                    "kind": "ARTICLE",
                }
            ],
            "method": "manual",
            "source_hash": own_pair_hash,
            "distribution": "all",
            "publish_metadata": True,
        },
        # PROMULGATES pair 2: INHERITED effective date (2026-01-02) with explicit basis.
        {
            "key": "D_DEC_INH",
            "kind": "Decision",
            "number": "11/2026/QĐ-ĐHCT",
            "title": "Quyết định ban hành quy chế kế thừa hiệu lực",
            "issuer": "Trường Đại học Cần Thơ",
            "issued": "2026-01-01",
            "effective_from": "2026-01-02",
            "units": [
                {
                    "text": DEC_INH_TEXT,
                    "page": 1,
                    "location": "Điều 1",
                    "key": "d11-k1",
                    "number": "1",
                    "kind": "ARTICLE",
                }
            ],
            "method": "manual",
            "source_hash": inh_pair_hash,
            "distribution": "all",
            "publish_metadata": True,
        },
        {
            "key": "REG_INH",
            "kind": "Regulation",
            "number": None,
            "title": "Quy chế kèm 11/2026/QĐ-ĐHCT kế thừa hiệu lực",
            "promulgated_by": "D_DEC_INH",
            "inherit_clause": "d11-k1",
            "issuer": "Trường Đại học Cần Thơ",
            "issued": "2026-01-01",
            "effective_from": None,
            "units": [
                {
                    "text": REG_INH_TEXT,
                    "page": 2,
                    "location": "Điều 2",
                    "key": "r2-k1",
                    "number": "2",
                    "kind": "ARTICLE",
                }
            ],
            "method": "manual",
            "source_hash": inh_pair_hash,
            "distribution": "all",
            "publish_metadata": True,
        },
        # PROMULGATES pair 3: UNKNOWN basis (no own effective_from and no inherit_clause).
        {
            "key": "D_DEC_UNK",
            "kind": "Decision",
            "number": "12/2026/QĐ-ĐHCT",
            "title": "Quyết định ban hành quy chế thiếu căn cứ hiệu lực",
            "issuer": "Trường Đại học Cần Thơ",
            "issued": "2026-01-01",
            "effective_from": "2026-01-02",
            "units": [
                {
                    "text": DEC_UNK_TEXT,
                    "page": 1,
                    "location": "Điều 1",
                    "key": "d12-k1",
                    "number": "1",
                    "kind": "ARTICLE",
                }
            ],
            "method": "manual",
            "source_hash": unk_pair_hash,
            "distribution": "all",
            "publish_metadata": True,
        },
        {
            "key": "REG_UNK",
            "kind": "Regulation",
            "number": None,
            "title": "Quy chế kèm 12/2026/QĐ-ĐHCT không rõ hiệu lực",
            "promulgated_by": "D_DEC_UNK",
            "issuer": "Trường Đại học Cần Thơ",
            "issued": "2026-01-01",
            "effective_from": None,
            "units": [
                {
                    "text": REG_UNK_TEXT,
                    "page": 2,
                    "location": "Điều 2",
                    "key": "r3-k1",
                    "number": "2",
                    "kind": "ARTICLE",
                }
            ],
            "method": "manual",
            "source_hash": unk_pair_hash,
            "distribution": "all",
            "publish_metadata": True,
        },
        # Standalone effective_to boundary TBD (2026-06-30).
        {
            "key": "D_BOUND",
            "kind": "Decision",
            "number": "13/2026/QĐ-ĐHCT",
            "title": "Chính sách hỗ trợ thiết bị thử nghiệm",
            "issuer": "Trường Đại học Cần Thơ",
            "issued": "2026-01-01",
            "effective_from": "2026-01-02",
            "effective_to": "2026-06-30",
            "units": [
                {
                    "text": BOUNDARY_TEXT,
                    "page": 1,
                    "location": "Khoản 1 Điều 1",
                    "key": "db-k1",
                    "number": "1",
                    "kind": "CLAUSE",
                }
            ],
            "method": "manual",
            "source_hash": put(root, BOUNDARY_TEXT),
            "distribution": "all",
            "publish_metadata": True,
        },
        # UNDETERMINED effect scope on D_UND starting 2026-04-01.
        {
            "key": "D_UND",
            "kind": "Decision",
            "number": "14/2026/QĐ-ĐHCT",
            "title": "Quy định hỗ trợ hội thảo khoa học",
            "issuer": "Trường Đại học Cần Thơ",
            "issued": "2026-01-01",
            "effective_from": "2026-01-02",
            "units": [
                {
                    "text": UNDET_TEXT,
                    "page": 1,
                    "location": "Khoản 1 Điều 1",
                    "key": "du-k1",
                    "number": "1",
                    "kind": "CLAUSE",
                }
            ],
            "method": "manual",
            "source_hash": put(root, UNDET_TEXT),
            "distribution": "all",
            "publish_metadata": True,
        },
        {
            "key": "D_UND_EFF",
            "kind": "Decision",
            "number": "15/2026/QĐ-ĐHCT",
            "title": "Quyết định bãi bỏ một phần chưa xác định phạm vi",
            "issuer": "Trường Đại học Cần Thơ",
            "issued": "2026-03-25",
            "effective_from": "2026-04-01",
            "units": [
                {
                    "text": UNDET_EFF_TEXT,
                    "page": 1,
                    "location": "Điều 1",
                    "key": "due-k1",
                    "number": "1",
                    "kind": "ARTICLE",
                }
            ],
            "relations": [
                {
                    "source_label": "Bãi bỏ một phần",
                    "source": "due-k1",
                    "target": "D_UND",
                    "location": "Một phần quy định hỗ trợ hội thảo",
                    "effective_from": "2026-04-01",
                    "verified": True,
                }
            ],
            "method": "manual",
            "source_hash": put(root, UNDET_EFF_TEXT),
            "distribution": "all",
            "publish_metadata": True,
        },
        # TransitionRule pair: D_TR replaced on 2026-04-01 by D_TR_NEW with transition until 2026-07-01.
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
            "source_hash": tr_new_hash,
            "distribution": "all",
            "publish_metadata": True,
        },
    ]
    # Seven more amendments plus the original pair exceed the eight-claim draft limit.
    for n in range(1, 8):
        text = f"Bổ sung nội dung thử nghiệm thứ {n}."
        records.append(
            {
                **records[2],
                "key": f"extra-{n}",
                "number": f"{n}/2027/QĐ-ĐHCT",
                "issued": "2027-01-01",
                "effective_from": "2027-01-02",
                "source_hash": put(root, text),
                "units": [{**records[2]["units"][0], "text": text, "key": f"extra-k{n}"}],
                "relations": [
                    {
                        **records[2]["relations"][0],
                        "source": f"extra-k{n}",
                        "effective_from": "2027-01-02",
                    }
                ],
            }
        )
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
    clock: Callable[[], date] | None = None,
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
) -> tuple[str, dict[str, str], dict[str, str]]:
    owner, drivers = infra
    root = tmp_path_factory.mktemp("temporal-release")
    embedder = ControlledEmbeddings()
    manifest_hash = build_temporal_snapshot(root)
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
               RETURN u.id AS unit_id, u.key AS unit_key, v.effective_from AS valid_from, v.id AS version_id""",
            parameters_={"release_id": release_id},
        )
        .records
    )
    versions = {f"{r['unit_key']}@{r['valid_from']}": str(r["version_id"]) for r in rows}
    units = {str(r["unit_key"]): str(r["unit_id"]) for r in rows}
    return release_id, versions, units


def test_ac1_as_of_priority_and_non_legal_date_invariance(
    infra: tuple[str, dict[str, Driver]],
    active_release: tuple[str, dict[str, str], dict[str, str]],
) -> None:
    owner, drivers = infra
    _, versions, _ = active_release
    embedder = ControlledEmbeddings()
    today = date(2026, 2, 15)

    with make_client(
        owner, model=None, embeddings=embedder, graphs=drivers, clock=lambda: today
    ) as web:
        login(web, "USER")
        # 1. Explicit as_of beats event_date and question_date.
        _, _, m_explicit, r_explicit = ask_and_read(
            web,
            "Xem Khoản 1 Điều 5 của 01/2026/QĐ-ĐHCT cho sự việc xảy ra ngày 10/02/2026 tại ngày 15/01/2026",
        )
        assert m_explicit[1]["status"] == "ANSWERED"
        assert m_explicit[1]["as_of"] == "2026-01-15"
        assert (
            m_explicit[1]["citations"][0]["version"]["version_id"] == versions["d5-k1@2026-01-02"]
        )
        assert r_explicit["trace"]["as_of_source"] == "explicit_as_of"

        # 2. event_date beats question_date when no explicit as_of is given.
        _, _, m_event, r_event = ask_and_read(
            web,
            "Xem Khoản 1 Điều 5 của 01/2026/QĐ-ĐHCT cho sự việc xảy ra ngày 15/01/2026",
        )
        assert m_event[1]["status"] == "ANSWERED"
        assert m_event[1]["as_of"] == "2026-01-15"
        assert m_event[1]["citations"][0]["quote"] == OLD_TRAINING_V1
        assert r_event["trace"]["as_of_source"] == "event_date"

        # 3. Default to controlled question_date; issued/recorded/release activation dates do not shift as_of.
        _, _, m_default, r_default = ask_and_read(
            web,
            "Xem Khoản 1 Điều 5 của 01/2026/QĐ-ĐHCT ban hành ngày 01/01/2026, ghi nhận ngày 05/01/2026, kích hoạt release ngày 10/01/2026",
        )
        assert m_default[1]["status"] == "ANSWERED"
        assert m_default[1]["as_of"] == "2026-02-15"
        assert m_default[1]["citations"][0]["version"]["version_id"] == versions["d5-k1@2026-02-01"]
        assert m_default[1]["citations"][0]["quote"] == NEW_TRAINING_V2
        assert r_default["trace"]["as_of_source"] == "question_date"

        for suffix in (
            "có ngày ban hành là ngày 15/01/2026",
            "được ghi nhận lúc 15/01/2026",
            "ngày kích hoạt release: 15/01/2026",
        ):
            _, _, saved, run = ask_and_read(web, f"Khoản 1 Điều 5 của 01/2026/QĐ-ĐHCT {suffix}")
            assert run["trace"]["as_of_source"] == "question_date"
            assert saved[1]["citations"][0]["quote"] == NEW_TRAINING_V2

        _, _, invalid, _ = ask_and_read(
            web, "Xem ngày 31/02/2026 Khoản 1 Điều 5 của 01/2026/QĐ-ĐHCT"
        )
        assert invalid[1]["status"] == "ABSTAINED"


def test_ac2_amendment_renumbering_replace_repeal_expire_suspend_and_unverified_correct(
    infra: tuple[str, dict[str, Driver]],
    active_release: tuple[str, dict[str, str], dict[str, str]],
) -> None:
    owner, drivers = infra
    _, versions, _ = active_release
    embedder = ControlledEmbeddings()

    with make_client(
        owner, model=None, embeddings=embedder, graphs=drivers, clock=lambda: date(2026, 2, 15)
    ) as web:
        login(web, "USER")
        # 1. Partial amendment: k1 changes between 15/01 and 15/02; sibling k2 stays unchanged.
        _, _, k1_before, _ = ask_and_read(
            web, "Khoản 1 Điều 5 của 01/2026/QĐ-ĐHCT tại ngày 15/01/2026"
        )
        _, _, k1_after, _ = ask_and_read(
            web, "Khoản 1 Điều 5 của 01/2026/QĐ-ĐHCT tại ngày 15/02/2026"
        )
        _, _, k2_before, _ = ask_and_read(
            web, "Khoản 2 Điều 5 của 01/2026/QĐ-ĐHCT tại ngày 15/01/2026"
        )
        _, _, k2_after, _ = ask_and_read(
            web, "Khoản 2 Điều 5 của 01/2026/QĐ-ĐHCT tại ngày 15/02/2026"
        )
        assert k1_before[1]["citations"][0]["quote"] == OLD_TRAINING_V1
        assert k1_after[1]["citations"][0]["quote"] == NEW_TRAINING_V2
        assert k2_before[1]["citations"][0]["version"]["version_id"] == versions["d5-k2@2026-01-02"]
        assert k2_after[1]["citations"][0]["version"]["version_id"] == versions["d5-k2@2026-01-02"]

        # 2. Renumbering: Điều 1 before 01/02 -> V1; Điều 3 after 01/02 -> V2; old label Điều 1 after 01/02 -> V2 + note!
        _, _, r_before, _ = ask_and_read(web, "Điều 1 của 01/2026/QĐ-ĐHCT tại ngày 15/01/2026")
        _, _, r_after_new, _ = ask_and_read(web, "Điều 3 của 01/2026/QĐ-ĐHCT tại ngày 15/02/2026")
        _, _, r_after_old, _ = ask_and_read(web, "Điều 1 của 01/2026/QĐ-ĐHCT tại ngày 15/02/2026")
        assert r_before[1]["citations"][0]["quote"] == RENUM_V1_TEXT
        assert r_after_new[1]["citations"][0]["quote"] == RENUM_V2_TEXT
        assert r_after_old[1]["status"] == "ANSWERED"
        assert r_after_old[1]["citations"][0]["quote"] == RENUM_V2_TEXT
        assert r_after_old[1]["citations"][0]["unit_path"] == "Điều 3"
        assert (
            r_after_old[1]["citations"][0]["note"]
            and "Điều 1" in r_after_old[1]["citations"][0]["note"]
        )
        assert "Điều 1" in r_after_old[1]["text"]

        # 3. Document-wide REPLACE and REPEAL.
        _, _, rep_before, _ = ask_and_read(
            web, "Khoản 1 Điều 1 của 06/2026/QĐ-ĐHCT tại ngày 15/04/2026"
        )
        _, stream, rep_after, _ = ask_and_read(
            web, "Khoản 1 Điều 1 của 06/2026/QĐ-ĐHCT tại ngày 15/05/2026"
        )
        _, _, rpl_before, _ = ask_and_read(
            web, "Khoản 1 Điều 1 của 08/2026/QĐ-ĐHCT tại ngày 15/04/2026"
        )
        _, _, rpl_after, _ = ask_and_read(
            web, "Khoản 1 Điều 1 của 08/2026/QĐ-ĐHCT tại ngày 15/05/2026"
        )
        assert rep_before[1]["status"] == "ANSWERED"
        assert rep_after[1]["status"] == "ABSTAINED"
        assert "không có hiệu lực" not in rep_after[1]["text"]
        assert "không có hiệu lực" not in json.dumps(stream, ensure_ascii=False)
        assert rpl_before[1]["status"] == "ANSWERED"
        assert rpl_after[1]["status"] == "ABSTAINED"

        # 4. Multiple SUSPEND/RESUME cycles + self EXPIRE on D_LIFE (04/2026/QĐ-ĐHCT).
        for day, expected in (
            ("15/02/2026", "ANSWERED"),
            ("15/03/2026", "ABSTAINED"),
            ("15/04/2026", "ANSWERED"),
            ("15/05/2026", "ABSTAINED"),
            ("15/06/2026", "ANSWERED"),
            ("01/12/2026", "ABSTAINED"),
        ):
            _, _, msg, _ = ask_and_read(web, f"Khoản 1 Điều 1 của 04/2026/QĐ-ĐHCT tại ngày {day}")
            assert msg[1]["status"] == expected, (day, msg[1])

        # 5. Unverified CORRECT does NOT change validity or content.
        _, _, corr_after, _ = ask_and_read(
            web, "Khoản 1 Điều 7 của 01/2026/QĐ-ĐHCT tại ngày 15/02/2026"
        )
        assert corr_after[1]["status"] == "ANSWERED"
        assert corr_after[1]["citations"][0]["quote"] == CORR_ORIG_TEXT


def test_exact_lookup_abstains_if_required_quotes_exceed_limit(
    infra: tuple[str, dict[str, Driver]],
    active_release: tuple[str, dict[str, str], dict[str, str]],
) -> None:
    owner, drivers = infra
    with make_client(owner, model=None, embeddings=ControlledEmbeddings(), graphs=drivers) as web:
        login(web, "USER")
        _, _, saved, _ = ask_and_read(web, "Khoản 1 Điều 6 của 01/2026/QĐ-ĐHCT tại ngày 01/02/2027")
        assert saved[1]["status"] == "ABSTAINED"
        assert not saved[1]["citations"]


def test_ac3_old_keyword_match_note_and_unverified_merge_cites_both_clauses(
    infra: tuple[str, dict[str, Driver]],
    active_release: tuple[str, dict[str, str], dict[str, str]],
) -> None:
    owner, drivers = infra
    _, versions, _ = active_release
    embedder = ControlledEmbeddings()
    reject_first_incomplete = {"triggered": False}

    def handle(task: str, payload: dict[str, Any]) -> object:
        if task == "router":
            return {"intents": ["amount_limit"], "complexity": "simple", "out_of_scope": False}
        if task == "answer":
            q = payload["question"].casefold()
            if "hỗ trợ tập huấn" in q:
                v2 = next(
                    e
                    for e in payload["evidence"]
                    if e["version_id"] == versions["d5-k1@2026-02-01"]
                )
                assert v2.get("temporal_note")
                return {
                    "claims": [
                        {
                            "claim_id": "c1",
                            "text": "Mức bồi dưỡng chuyên môn định kỳ là 800.000 đồng mỗi ngày.",
                            "evidence_refs": [v2["version_id"]],
                        }
                    ]
                }
            if "trợ cấp thực địa" in q:
                orig = next(
                    e
                    for e in payload["evidence"]
                    if e["version_id"] == versions["d6-merge@2026-01-02"]
                )
                amend = next(
                    e
                    for e in payload["evidence"]
                    if e["version_id"] == versions["d3-amend@2026-02-03"]
                )
                if "chỉ trích khoản sửa" in q:
                    return {
                        "claims": [
                            {
                                "claim_id": "c1",
                                "text": MERGE_AMEND_TEXT,
                                "evidence_refs": [amend["version_id"]],
                            }
                        ]
                    }
                # First attempt tries citing ONLY original clause -> H1 MUST reject with missing_companion_citation!
                if not reject_first_incomplete["triggered"]:
                    reject_first_incomplete["triggered"] = True
                    return {
                        "claims": [
                            {
                                "claim_id": "c1",
                                "text": "Mức trợ cấp thực địa là 300.000 đồng mỗi ngày.",
                                "evidence_refs": [orig["version_id"]],
                            }
                        ]
                    }
                assert payload.get("verification_feedback") == "missing_companion_citation"
                return {
                    "claims": [
                        {
                            "claim_id": "c1",
                            "text": "Mức trợ cấp thực địa là 300.000 đồng mỗi ngày.",
                            "evidence_refs": [orig["version_id"]],
                        },
                        {
                            "claim_id": "c2",
                            "text": "Bổ sung cụm từ 'tính theo ngày thực tế công tác' vào Khoản 1 Điều 6 của 01/2026/QĐ-ĐHCT.",
                            "evidence_refs": [amend["version_id"]],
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

    with make_client(
        owner,
        model=ScriptedChatModel(handle),
        embeddings=embedder,
        graphs=drivers,
        clock=lambda: date(2026, 3, 15),
    ) as web:
        login(web, "USER")
        # 1. Keyword only in old V1 ('hỗ trợ tập huấn') resolves to active V2 + difference note!
        _, sse_old, saved_old, _ = ask_and_read(
            web, "Mức hỗ trợ tập huấn cho giảng viên tại ngày 01/03/2026 là bao nhiêu?"
        )
        assert sse_old[-1] == {
            "event": "run.completed",
            "status": "ANSWERED",
            "abstain_reason": None,
        }
        assert saved_old[1]["citations"][0]["version"]["version_id"] == versions["d5-k1@2026-02-01"]
        assert saved_old[1]["citations"][0]["quote"] == NEW_TRAINING_V2
        assert saved_old[1]["citations"][0]["note"]
        assert "khác biệt phiên bản" in saved_old[1]["text"].casefold()
        assert sse_old[-2]["citations"] == saved_old[1]["citations"]

        # 2. Unverified merge via exact lookup -> cites BOTH original and amending clauses verbatim!
        _, _, exact_merge, _ = ask_and_read(
            web, "Khoản 1 Điều 6 của 01/2026/QĐ-ĐHCT tại ngày 15/03/2026"
        )
        assert exact_merge[1]["status"] == "ANSWERED"
        assert {c["version"]["version_id"] for c in exact_merge[1]["citations"]} == {
            versions["d6-merge@2026-01-02"],
            versions["d3-amend@2026-02-03"],
        }
        assert "chưa được xác minh" in exact_merge[1]["text"].casefold()

        # 3. Unverified merge via hybrid search -> H1 blocks single-clause draft, regenerates with BOTH!
        _, _, hybrid_merge, run_merge = ask_and_read(
            web, "Mức trợ cấp thực địa hiện nay là bao nhiêu?"
        )
        assert reject_first_incomplete["triggered"]
        assert run_merge["trace"]["regenerations"] == 1
        assert hybrid_merge[1]["status"] == "ANSWERED"
        assert {c["version"]["version_id"] for c in hybrid_merge[1]["citations"]} == {
            versions["d6-merge@2026-01-02"],
            versions["d3-amend@2026-02-03"],
        }
        _, events, incomplete, _ = ask_and_read(
            web, "Mức trợ cấp thực địa hiện nay là bao nhiêu nếu chỉ trích khoản sửa?"
        )
        assert incomplete[1]["status"] == "ABSTAINED"
        assert MERGE_AMEND_TEXT not in json.dumps([events, incomplete], ensure_ascii=False)


def test_h1_drops_orphaned_provision_but_keeps_independent_support(
    infra: tuple[str, dict[str, Driver]],
    active_release: tuple[str, dict[str, str], dict[str, str]],
) -> None:
    owner, drivers = infra
    _, versions, _ = active_release

    def handle(task: str, payload: dict[str, Any]) -> object:
        if task == "router":
            return {"intents": ["amount_limit"], "complexity": "simple", "out_of_scope": False}
        if task == "answer":
            return {
                "claims": [
                    {"claim_id": cid, "text": text, "evidence_refs": [versions[key]]}
                    for cid, text, key in (
                        ("training", NEW_TRAINING_V2, "d5-k1@2026-02-01"),
                        ("field", MERGE_ORIG_TEXT, "d6-merge@2026-01-02"),
                        ("change", MERGE_AMEND_TEXT, "d3-amend@2026-02-03"),
                    )
                ]
            }
        assert task == "verifier"
        return {
            "verdicts": [
                {
                    "claim_id": c["claim_id"],
                    "support_status": "UNSUPPORTED" if c["claim_id"] == "change" else "SUPPORTED",
                }
                for c in payload["claims"]
            ]
        }

    with make_client(
        owner,
        model=ScriptedChatModel(handle),
        embeddings=ControlledEmbeddings(),
        graphs=drivers,
        clock=lambda: date(2026, 3, 15),
    ) as web:
        login(web, "USER")
        _, events, saved, _ = ask_and_read(
            web, "Mức bồi dưỡng chuyên môn và trợ cấp thực địa hiện nay?"
        )
    assert saved[1]["status"] == events[-1]["status"] == "PARTIAL", events[-1]
    assert [c["claim_id"] for c in saved[1]["claims"]] == ["training"]
    assert [c["quote"] for c in saved[1]["citations"]] == [NEW_TRAINING_V2]
    assert MERGE_ORIG_TEXT not in str(saved) + str(events)


def test_ac4_promulgates_undetermined_scope_and_effective_to_boundary_tbd(
    infra: tuple[str, dict[str, Driver]],
    active_release: tuple[str, dict[str, str], dict[str, str]],
) -> None:
    owner, drivers = infra
    _, versions, _ = active_release
    embedder = ControlledEmbeddings()

    with make_client(
        owner, model=None, embeddings=embedder, graphs=drivers, clock=lambda: date(2026, 2, 15)
    ) as web:
        login(web, "USER")
        # 1. PROMULGATES: OWN effective date (01/03) takes priority over decision (02/01).
        _, _, own_early, _ = ask_and_read(web, "Điều 2 của 10/2026/QĐ-ĐHCT tại ngày 15/02/2026")
        _, _, own_active, _ = ask_and_read(web, "Điều 2 của 10/2026/QĐ-ĐHCT tại ngày 15/03/2026")
        assert own_early[1]["status"] == "ABSTAINED"
        assert own_active[1]["status"] == "ANSWERED"
        assert own_active[1]["citations"][0]["quote"] == REG_OWN_TEXT
        assert own_active[1]["citations"][0]["document"]["number"] is None

        # 2. PROMULGATES: INHERITED with explicit basis is active from 02/01; UNKNOWN basis returns UNKNOWN.
        _, _, inh_active, _ = ask_and_read(web, "Điều 2 của 11/2026/QĐ-ĐHCT tại ngày 15/02/2026")
        _, _, unk_basis, _ = ask_and_read(web, "Điều 2 của 12/2026/QĐ-ĐHCT tại ngày 15/02/2026")
        assert inh_active[1]["status"] == "ANSWERED"
        assert inh_active[1]["citations"][0]["quote"] == REG_INH_TEXT
        assert unk_basis[1]["status"] == "ABSTAINED"
        assert "căn cứ hiệu lực" in unk_basis[1]["text"].casefold()

        # 3. Standalone effective_to boundary (30/06/2026): before ACTIVE, ON boundary UNKNOWN (TBD), after INACTIVE.
        _, _, b_before, _ = ask_and_read(
            web, "Khoản 1 Điều 1 của 13/2026/QĐ-ĐHCT tại ngày 29/06/2026"
        )
        _, _, b_on, _ = ask_and_read(web, "Khoản 1 Điều 1 của 13/2026/QĐ-ĐHCT tại ngày 30/06/2026")
        _, _, b_after, _ = ask_and_read(
            web, "Khoản 1 Điều 1 của 13/2026/QĐ-ĐHCT tại ngày 01/07/2026"
        )
        assert b_before[1]["status"] == "ANSWERED"
        assert b_on[1]["status"] == "ABSTAINED"
        assert "effective_to" in b_on[1]["text"]
        assert b_after[1]["status"] == "ABSTAINED"
        assert "effective_to" not in b_after[1]["text"]

        # 4. UNDETERMINED effect scope returns UNKNOWN for affected doc only; unaffected doc stays ANSWERED.
        _, _, u_before, _ = ask_and_read(
            web, "Khoản 1 Điều 1 của 14/2026/QĐ-ĐHCT tại ngày 15/03/2026"
        )
        _, _, u_after, _ = ask_and_read(
            web, "Khoản 1 Điều 1 của 14/2026/QĐ-ĐHCT tại ngày 15/04/2026"
        )
        _, _, safe_doc, _ = ask_and_read(
            web, "Khoản 2 Điều 5 của 01/2026/QĐ-ĐHCT tại ngày 15/04/2026"
        )
        assert u_before[1]["status"] == "ANSWERED"
        assert u_after[1]["status"] == "ABSTAINED"
        assert "UNDETERMINED" in u_after[1]["text"]
        assert safe_doc[1]["status"] == "ANSWERED"
        assert safe_doc[1]["citations"][0]["version"]["version_id"] == versions["d5-k2@2026-01-02"]

    # 5. Hybrid question touching both unaffected d5-k2 and UNDETERMINED d14 -> PARTIAL (safe part kept, affected UNKNOWN).
    def handle_partial(task: str, payload: dict[str, Any]) -> object:
        if task == "router":
            return {"intents": ["amount_limit"], "complexity": "simple", "out_of_scope": False}
        if task == "answer":
            safe = next(
                e for e in payload["evidence"] if e["version_id"] == versions["d5-k2@2026-01-02"]
            )
            return {
                "claims": [
                    {
                        "claim_id": "c1",
                        "text": "Mức hỗ trợ in ấn tài liệu cố định là 200.000 đồng mỗi đợt.",
                        "evidence_refs": [safe["version_id"]],
                    }
                ],
                "gaps": [
                    {
                        "gap_id": "g1",
                        "description": "Hiệu lực quy định hội thảo khoa học 14/2026/QĐ-ĐHCT chưa rõ",
                        "source_gap": "insufficient_evidence",
                    }
                ],
            }
        if task == "verifier":
            return {"verdicts": [{"claim_id": "c1", "support_status": "SUPPORTED"}]}
        raise AssertionError((task, payload))

    with make_client(
        owner,
        model=ScriptedChatModel(handle_partial),
        embeddings=embedder,
        graphs=drivers,
        clock=lambda: date(2026, 4, 15),
    ) as web:
        login(web, "USER")
        _, sse_part, m_part, r_part = ask_and_read(
            web,
            "Mức hỗ trợ in ấn tài liệu và hỗ trợ hội thảo khoa học theo 14/2026/QĐ-ĐHCT hiện nay là bao nhiêu?",
        )
        assert sse_part[-1] == {
            "event": "run.completed",
            "status": "PARTIAL",
            "abstain_reason": "insufficient_evidence",
            "contact_guidance": {"kind": "unknown", "units": []},
        }
        assert r_part["policy_action"] == "PARTIAL"
        assert [c["version"]["version_id"] for c in m_part[1]["citations"]] == [
            versions["d5-k2@2026-01-02"]
        ]
        assert "UNDETERMINED" in m_part[1]["text"]


def test_submission_cutoff_uses_filing_date_not_case_opening_date(
    infra: tuple[str, dict[str, Driver]],
    active_release: tuple[str, dict[str, str], dict[str, str]],
) -> None:
    owner, drivers = infra
    with make_client(
        owner,
        model=None,
        embeddings=ControlledEmbeddings(),
        graphs=drivers,
        clock=lambda: date(2026, 5, 1),
    ) as web:
        login(web, "USER")
        question = "Khoản 1 Điều 1 của 16/2026/QĐ-ĐHCT cho hồ sơ phát sinh ngày 15/03/2026"
        _, _, saved, _ = ask_and_read(
            web, question + ", nộp ngày 10/04/2026, xét tại ngày 01/05/2026"
        )
        assert saved[1]["citations"][0]["quote"] == TRANS_V2_TEXT
        for detail in (
            "hồ sơ phát sinh ngày 15/03/2026",
            "đề cương phát sinh ngày 10/04/2026",
            "hồ sơ chưa nộp ngày 15/03/2026",
            "hồ sơ phải nộp ngày 15/03/2026",
            "hồ sơ dự kiến nộp ngày 15/03/2026",
        ):
            _, _, missing, run = ask_and_read(
                web, f"Khoản 1 Điều 1 của 16/2026/QĐ-ĐHCT cho {detail}, xét tại ngày 01/05/2026"
            )
            assert run["policy_action"] == "CLARIFY", detail
            assert "ngày nộp hồ sơ" in missing[1]["text"]
            assert "hoặc thời điểm phát sinh" not in missing[1]["text"]
            assert [c["quote"] for c in missing[1]["citations"]] == [TRANS_CLAUSE_TEXT]
        _, _, deadline, _ = ask_and_read(
            web, "Khoản 1 Điều 1 của 16/2026/QĐ-ĐHCT, hạn nộp hồ sơ ngày 15/03/2026"
        )
        assert deadline[1]["as_of"] == "2026-05-01"
        assert deadline[1]["abstain_reason"] == "missing_fact"


def test_suspended_transition_cannot_support_lookup_or_clarification(
    infra: tuple[str, dict[str, Driver]],
    active_release: tuple[str, dict[str, str], dict[str, str]],
) -> None:
    owner, drivers = infra
    release_id, _, units = active_release
    embedder = ControlledEmbeddings()
    today = date(2026, 6, 20)
    with make_client(
        owner, model=None, embeddings=embedder, graphs=drivers, clock=lambda: today
    ) as web:
        login(web, "USER")
        _, stream, saved, run = ask_and_read(web, "Khoản 1 Điều 1 của 16/2026/QĐ-ĐHCT")
        assert saved[1]["status"] == "ABSTAINED"
        assert run["policy_action"] != "CLARIFY"
        assert "01/04/2026" not in json.dumps([stream, saved], ensure_ascii=False)
    resolved = asyncio.run(
        Retriever(drivers, embedder).resolve_units(
            GraphRelease(UUID(release_id), "neo4j-blue", embedder.profile),
            unit_ids=[units["dt-k1"]],
            as_of=today,
            event_date=date(2026, 3, 15),
            budget=BudgetConfig().create(),
        )
    )
    assert resolved[0].resolution.status == "UNKNOWN" and resolved[0].evidence is None


def test_ac5_transition_rule_citation_clarification_and_shared_independent_lookup(
    infra: tuple[str, dict[str, Driver]],
    active_release: tuple[str, dict[str, str], dict[str, str]],
) -> None:
    owner, drivers = infra
    release_id, versions, units = active_release
    embedder = ControlledEmbeddings()
    reject_missing_tr = {"triggered": False}

    def handle(task: str, payload: dict[str, Any]) -> object:
        if task == "router":
            return {"intents": ["amount_limit"], "complexity": "simple", "out_of_scope": False}
        if task == "answer":
            ev_by_id = {e["version_id"]: e for e in payload["evidence"]}
            if versions["dt-k1@2026-01-02"] in ev_by_id:
                assert versions["dt-trans@2026-04-01"] in ev_by_id
                # First attempt omits the TransitionRule citation -> H1 MUST reject with missing_companion_citation!
                if not reject_missing_tr["triggered"]:
                    reject_missing_tr["triggered"] = True
                    return {
                        "claims": [
                            {
                                "claim_id": "c1",
                                "text": "Hồ sơ xét duyệt đề cương được cấp kinh phí 2.000.000 đồng theo quy định cũ.",
                                "evidence_refs": [versions["dt-k1@2026-01-02"]],
                            }
                        ]
                    }
                assert payload.get("verification_feedback") == "missing_companion_citation"
                return {
                    "claims": [
                        {
                            "claim_id": "c1",
                            "text": "Hồ sơ xét duyệt đề cương được cấp kinh phí 2.000.000 đồng theo quy định cũ.",
                            "evidence_refs": [versions["dt-k1@2026-01-02"]],
                        },
                        {
                            "claim_id": "c2",
                            "text": "Hồ sơ xét duyệt đề cương đã nộp trước ngày 01/04/2026 tiếp tục áp dụng mức kinh phí cũ đến hết tháng 6 năm 2026.",
                            "evidence_refs": [versions["dt-trans@2026-04-01"]],
                        },
                    ]
                }
            if versions["dt-k1@2026-04-01"] in ev_by_id:
                return {
                    "claims": [
                        {
                            "claim_id": "c1",
                            "text": "Hồ sơ xét duyệt đề cương được cấp kinh phí 3.500.000 đồng theo quy định mới.",
                            "evidence_refs": [versions["dt-k1@2026-04-01"]],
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
        clock=lambda: date(2026, 5, 1),
    ) as web:
        login(web, "USER")
        # 1. Submission before 01/04/2026 at as_of 01/05/2026 -> H1 rejects draft omitting TransitionRule, then cites BOTH!
        _, sse_tr, m_tr, r_tr = ask_and_read(
            web,
            "Hồ sơ xét duyệt đề cương đã nộp ngày 15/03/2026, xét tại ngày 01/05/2026 được cấp kinh phí bao nhiêu?",
        )
        assert reject_missing_tr["triggered"]
        assert r_tr["trace"]["regenerations"] == 1
        assert sse_tr[-1] == {
            "event": "run.completed",
            "status": "ANSWERED",
            "abstain_reason": None,
        }
        assert sse_tr[-2]["as_of"] == "2026-05-01"
        assert sse_tr[-2]["citations"] == m_tr[1]["citations"]
        assert m_tr[1]["as_of"] == "2026-05-01"
        assert {c["version"]["version_id"] for c in m_tr[1]["citations"]} == {
            versions["dt-k1@2026-01-02"],
            versions["dt-trans@2026-04-01"],
        }
        assert all(c["note"] for c in m_tr[1]["citations"])
        assert "2.000.000" in m_tr[1]["text"]
        assert "chuyển tiếp" in m_tr[1]["text"].casefold()

        # 2. Missing submission date on question_date=2026-05-01 -> CLARIFY missing_fact, NEVER auto-pick V2!
        _, sse_cl, m_cl, r_cl = ask_and_read(
            web, "Mức kinh phí xét duyệt đề cương hiện nay là bao nhiêu?"
        )
        assert sse_cl[-1] == {
            "event": "run.completed",
            "status": "CLARIFY",
            "abstain_reason": "missing_fact",
        }
        assert r_cl["policy_action"] == "CLARIFY"
        assert r_cl["abstain_reason"] == "missing_fact"
        assert "3.500.000" not in m_cl[1]["text"]
        assert "ngày nộp hồ sơ" in m_cl[1]["text"].casefold()
        assert [c["version"]["version_id"] for c in m_cl[1]["citations"]] == [
            versions["dt-trans@2026-04-01"]
        ]

        # 3. Submission on/after 01/04/2026 -> applies new V2 cleanly.
        _, _, m_new, _ = ask_and_read(
            web,
            "Hồ sơ xét duyệt đề cương đã nộp ngày 10/04/2026, xét tại ngày 01/05/2026 được cấp kinh phí bao nhiêu?",
        )
        assert m_new[1]["status"] == "ANSWERED"
        assert [c["version"]["version_id"] for c in m_new[1]["citations"]] == [
            versions["dt-k1@2026-04-01"]
        ]

        # 4. Transition window boundary effective_to (01/07/2026) -> UNKNOWN; after (02/07/2026) -> V2.
        _, _, m_tr_bound, _ = ask_and_read(
            web,
            "Khoản 1 Điều 1 của 16/2026/QĐ-ĐHCT cho hồ sơ đã nộp ngày 15/03/2026 tại ngày 01/07/2026",
        )
        _, _, m_tr_exp, _ = ask_and_read(
            web,
            "Khoản 1 Điều 1 của 16/2026/QĐ-ĐHCT cho hồ sơ đã nộp ngày 15/03/2026 tại ngày 02/07/2026",
        )
        assert m_tr_bound[1]["status"] == "ABSTAINED" and "effective_to" in m_tr_bound[1]["text"]
        assert m_tr_exp[1]["status"] == "ANSWERED"
        assert m_tr_exp[1]["citations"][0]["version"]["version_id"] == versions["dt-k1@2026-04-01"]

    # 5. Independent lookup (Retriever.resolve_units) shares the exact same temporal Legal Rules.
    retriever = Retriever(drivers, embedder)
    pinned = GraphRelease(UUID(release_id), "neo4j-blue", embedder.profile)

    async def check_independent() -> None:
        budget = BudgetConfig().create()
        res_tr = await retriever.resolve_units(
            pinned,
            unit_ids=[units["dt-k1"]],
            as_of=date(2026, 5, 1),
            event_date=date(2026, 3, 15),
            as_of_source="explicit_as_of",
            budget=budget,
        )
        assert res_tr[0].resolution.status == "TRANSITION_APPLIED"
        assert res_tr[0].resolution.selected_version_id == versions["dt-k1@2026-01-02"]

        res_missing = await retriever.resolve_units(
            pinned,
            unit_ids=[units["dt-k1"]],
            as_of=date(2026, 5, 1),
            event_date=None,
            as_of_source="question_date",
            budget=budget,
        )
        assert res_missing[0].resolution.status == "NEEDS_CLARIFICATION"
        assert res_missing[0].resolution.selected_version_id is None

        res_bound = await retriever.resolve_units(
            pinned,
            unit_ids=[units["db-k1"]],
            as_of=date(2026, 6, 30),
            as_of_source="explicit_as_of",
            budget=budget,
        )
        assert res_bound[0].resolution.status == "UNKNOWN"
        assert res_bound[0].resolution.reason == "effective_to_boundary_tbd"

    asyncio.run(check_independent())
