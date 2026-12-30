import json
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path
from secrets import token_urlsafe
from threading import Event
from time import sleep
from typing import Any
from uuid import UUID, uuid4

import psycopg
import pytest
from fakes.models import Embeddings
from fastapi.testclient import TestClient
from fixtures.builder import login, prepare, record, worker_dsn
from fixtures.intake import decode
from neo4j import Driver
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from testcontainers.community.neo4j import Neo4jContainer

from ctu_assistant import registry, worker
from ctu_assistant.builder import writer
from ctu_assistant.builder.plan import BuildError, GraphPlan


@contextmanager
def staging_database() -> Iterator[Driver]:
    container = Neo4jContainer("neo4j:5.26-community", password="ctu" + token_urlsafe(24))
    container.with_env("NEO4J_server_memory_heap_max__size", "512m")
    container.with_env("NEO4J_server_memory_pagecache_size", "128m")
    with container, container.get_driver() as driver:
        yield driver


@pytest.fixture(scope="module")
def graph() -> Iterator[Driver]:
    with staging_database() as driver:
        yield driver


@pytest.fixture(autouse=True)
def empty_graph(graph: Driver, owner: str) -> None:
    register(owner, graph)
    graph.execute_query("MATCH (n) DETACH DELETE n")


def put(root: Path, text: str) -> str:
    data = text.encode()
    digest = sha256(data).hexdigest()
    (root / digest).write_bytes(data)
    return digest


def document(root: Path, number: int, text: str) -> dict[str, Any]:
    return {
        **record(number),
        "source_hash": put(root, text),
        "units": [{"text": text, "page": 1, "location": "Điều 1", "key": "a", "number": "1"}],
    }


def submit(
    owner: str, root: Path, docs: list[dict[str, Any]], fake: Embeddings | None = None
) -> UUID:
    digest = put(root, json.dumps({"version": "v1", "records": docs}))
    snapshot, _ = prepare(owner, digest)
    with psycopg.connect(owner, row_factory=dict_row) as db:
        db.execute(
            "UPDATE app.build_settings SET embedding=%s",
            (Jsonb((fake or Embeddings()).profile.model_dump()),),
        )
        job = registry.enqueue(db, snapshot)
        assert job
    assert worker.run_once(worker_dsn(owner), root, decode)
    return job.job_id


def test_version_history_points_to_exact_source(owner: str, graph: Driver, tmp_path: Path) -> None:
    original = document(tmp_path, 1, "Nộp trong 5 ngày.")
    original["units"] *= 2
    amendment = document(tmp_path, 2, "Nộp trong 7 ngày.")
    amendment["effective_from"] = "2026-02-01"
    amendment["units"][0].update(
        amends={"document": "D1", "unit": "a", "verified": True}, number="3", location="Điều 3"
    )
    job = submit(owner, tmp_path, [amendment, original])
    with psycopg.connect(owner, row_factory=dict_row) as db:
        validated = registry.get_job(db, job)
        assert validated and validated.state == "Validated", validated
    assert worker.stage(
        worker_dsn(owner), tmp_path, decode, job, {"neo4j-green": graph}, Embeddings()
    )
    rows = graph.execute_query("""
        MATCH (d:LegalDocument)-[:HAS_UNIT]->(u:LegalUnit)-[:HAS_VERSION]->(v:LegalUnitVersion)
              -[:SOURCED_FROM]->(s:SourceFragment)-[:IN_FILE]->(f:SourceFile)
        MATCH (origin)-[:PRODUCES]->(v)
        RETURN u.id, u.number, v.number, v.label, v.text, s.page, s.offset, f.sha256,
               origin:LegalEffect, v.effective_to ORDER BY v.effective_from
    """).records
    assert len(rows) == 2 and rows[0][0] == rows[1][0]
    assert [row.values()[1:] for row in rows] == [
        [
            None,
            "1",
            "Điều 1",
            "Nộp trong 5 ngày.",
            1,
            0,
            original["source_hash"],
            False,
            "2026-02-01",
        ],
        [None, "3", "Điều 3", "Nộp trong 7 ngày.", 1, 0, amendment["source_hash"], True, None],
    ]


@pytest.mark.parametrize(
    ("own", "inherit", "expected", "basis"),
    [
        ("2026-03-01", True, "2026-03-01", "OWN"),
        (None, True, "2026-01-02", "INHERITED"),
        (None, False, None, "UNKNOWN"),
        ("unresolved", True, None, "UNKNOWN"),
    ],
)
def test_attached_regulation(
    owner: str,
    graph: Driver,
    tmp_path: Path,
    own: str | None,
    inherit: bool,
    expected: str | None,
    basis: str,
) -> None:
    decision = document(tmp_path, 1, "Áp dụng từ 02/01/2026.")
    rules = document(
        tmp_path,
        2,
        "Quy chế có hiệu lực từ 01/03/2026." if own and own != "unresolved" else "Quy chế thử.",
    )
    decision["source_hash"] = rules["source_hash"] = put(
        tmp_path, decision["units"][0]["text"] + "\f" + rules["units"][0]["text"]
    )
    rules["units"][0]["page"] = 2
    rules.update(
        kind="Regulation",
        number=None,
        promulgated_by="D1",
        effective_from=None if own == "unresolved" else own,
        effective_clause="a" if own else None,
        inherit_clause="a" if inherit else None,
        effective_to="2026-12-01",
    )
    job = submit(owner, tmp_path, [decision, rules])
    assert worker.stage(
        worker_dsn(owner), tmp_path, decode, job, {"neo4j-green": graph}, Embeddings()
    )
    row = graph.execute_query("""
        MATCH (d:LegalDocument)-[:PROMULGATES]->(r:LegalDocument)
        MATCH (d)-[:SOURCED_FROM]->(s)-[:IN_FILE]->(f)<-[:IN_FILE]-(t)<-[:SOURCED_FROM]-(r)
        MATCH (r)-[:HAS_UNIT]->()-[:HAS_VERSION]->(v)
        OPTIONAL MATCH (r)-[:EFFECTIVE_BY]->(b)
        RETURN d.id <> r.id, d.dossier = r.dossier, r.number, s.page, t.page, r.effective_from,
               v.effective_from, r.basis, b.page, r.effective_to
    """).records
    assert [r.values() for r in row] == [
        [
            True,
            True,
            None,
            1,
            2,
            expected,
            expected,
            basis,
            2 if own else 1 if inherit else None,
            "2026-12-01",
        ]
    ]


def result(owner: str, job: UUID) -> dict[str, Any]:
    with psycopg.connect(owner, row_factory=dict_row) as db:
        row = db.execute("SELECT * FROM app.build_jobs WHERE job_id=%s", (job,)).fetchone()
        assert row
        return row


def test_rebuild_preserves_logical_plan_and_records_release(
    owner: str,
    graph: Driver,
    tmp_path: Path,
) -> None:
    job = submit(owner, tmp_path, [document(tmp_path, 1, "Xét hồ sơ.")])
    releases = []
    for _ in range(2):
        assert worker.stage(
            worker_dsn(owner), tmp_path, decode, job, {"neo4j-green": graph}, Embeddings()
        )
        row = result(owner, job)
        assert row["state"] == "Readback", row["report"]
        info = row["staging"]
        releases.append(info)
        assert info["snapshot_hash"] == row["snapshot_hash"]
        assert info["schema_version"] and len(info["schema_fingerprint"]) == 64
        assert info["constraints"] == ["entity_id"]
        assert info["indexes"]["unit_text"] == "ONLINE"
        assert info["analyzer"] == "standard-no-stop-words"
        assert (
            graph.execute_query("SHOW CONSTRAINTS YIELD name RETURN name").records[0][0]
            == "entity_id"
        )
        entities = graph.execute_query("""
            MATCH (n) OPTIONAL MATCH (n)-[r]->()
            RETURN collect(DISTINCT n.id), collect(r.id),
                   collect(DISTINCT n.release_id), collect(DISTINCT r.snapshot_hash)
        """).records[0]
        assert tuple(entities.values()[2:]) == ([info["release_id"]], [info["snapshot_hash"]])
        assert len(entities[0]) == info["nodes"] and len(entities[1]) == info["edges"]
        assert (
            graph.execute_query("""
            MATCH (:LegalDocument)-[:ISSUED_BY]->(o:Organization)
            RETURN o.id, o.name
        """).records[0][1]
            == "Đơn vị thử"
        )
        manifest = json.loads((tmp_path / info["manifest_hash"]).read_bytes())
        assert sorted(entities[0]) == sorted(manifest["nodes"])
        assert sorted(entities[1]) == sorted(manifest["edges"])
        if len(releases) == 1:
            with psycopg.connect(owner, row_factory=dict_row) as db:
                new = registry.enqueue(db, row["snapshot_id"])
                assert new and new.job_id != job
                job = new.job_id
            assert worker.run_once(worker_dsn(owner), tmp_path, decode)
    first, second = releases
    assert first["release_id"] != second["release_id"]
    assert len(first["plan_hash"]) == 64 and first["plan_hash"] == second["plan_hash"]
    assert first["manifest_hash"] == second["manifest_hash"]


def register(owner: str, graph: Driver) -> None:
    dbid = graph.execute_query("CALL db.info() YIELD id RETURN id").records[0][0]
    with psycopg.connect(owner) as db:
        db.execute(
            """INSERT INTO app.graph_targets(target, database_id)
            VALUES ('neo4j-green', %s)
            ON CONFLICT (target) DO UPDATE SET database_id=EXCLUDED.database_id""",
            (dbid,),
        )


@pytest.mark.parametrize("reason", ["active", "wrong_database", "reassigned", "reader", "resume"])
def test_interrupted_job_rechecks_scope(
    owner: str,
    graph: Driver,
    tmp_path: Path,
    reason: str,
) -> None:
    job = submit(owner, tmp_path, [document(tmp_path, 1, "Mới")])
    graph.execute_query("CREATE (:Old {text: 'Cũ'})")
    with psycopg.connect(owner) as db:
        db.execute("UPDATE app.build_jobs SET state='Writing' WHERE job_id=%s", (job,))
        if reason == "active":
            db.execute("UPDATE app.build_settings SET active_target='neo4j-green'")
        if reason == "wrong_database":
            db.execute("UPDATE app.graph_targets SET database_id='wrong'")
        if reason == "reassigned":
            db.execute("UPDATE app.graph_targets SET job_id=NULL")
        if reason == "reader":
            db.execute("""
                WITH c AS (
                    INSERT INTO app.conversations (user_id)
                    SELECT id FROM app.users LIMIT 1 RETURNING conversation_id
                )
                INSERT INTO app.runs(run_id,conversation_id,request_id,key_hash,as_of,release_id)
                SELECT gen_random_uuid(), c.conversation_id,gen_random_uuid(),'key',current_date,
                       j.release_id FROM c CROSS JOIN app.build_jobs j
            """)
    worker.stage(worker_dsn(owner), tmp_path, decode, job, {"neo4j-green": graph}, Embeddings())
    row = result(owner, job)
    if reason == "resume":
        assert row["state"] == "Readback", row
        assert not graph.execute_query("MATCH (n:Old) RETURN n").records
    else:
        assert row["state"] == "Failed", row
        assert graph.execute_query("MATCH (n) RETURN n.text").records[0][0] == "Cũ"


def test_vectors_follow_content_and_pinned_profile(
    owner: str, graph: Driver, tmp_path: Path
) -> None:
    first = document(tmp_path, 1, "Quy định A.")
    second = document(tmp_path, 2, "Quy định B.")
    hidden = {**document(tmp_path, 3, "KHÔNG NHÚNG"), "distribution": "restricted"}
    unknown = {**document(tmp_path, 4, "CHƯA RÕ"), "distribution": "unknown"}
    releases = set()
    plans = set()
    for model, dim, norm, expected in [
        ("local", 3, "none", 2),
        ("local", 3, "none", 0),
        ("local", 3, "none", 1),
        ("other", 3, "none", 2),
        ("other", 4, "none", 2),
        ("other", 4, "l2", 2),
    ]:
        if expected == 1:
            second = document(tmp_path, 2, "Quy định C.")
        fake = Embeddings(model, dim, norm)
        job = submit(owner, tmp_path, [first, second, hidden, unknown], fake)
        assert worker.stage(worker_dsn(owner), tmp_path, decode, job, {"neo4j-green": graph}, fake)
        row = result(owner, job)
        assert row["state"] == "Readback", row["report"]
        info = row["staging"]
        releases.add(info["release_id"])
        plans.add(info["plan_hash"])
        assert info["embedded"] == len(fake.texts) == expected
        assert info["reused"] == 2 - expected
        assert all(text.startswith("Quy định") for text in fake.texts)
        assert info["indexes"]["unit_vector"] == "ONLINE"
        versions = graph.execute_query("""
            MATCH (v:LegalUnitVersion) RETURN v.text, v.embedding ORDER BY v.text
        """).records
        assert len(versions) == 2 and all(len(v[1]) == dim for v in versions)
        assert [v[0] for v in versions] == ["Quy định A.", second["units"][0]["text"]]
        indexed = graph.execute_query(
            """
            CALL db.index.vector.queryNodes('unit_vector', 8, $vector)
            YIELD node RETURN node.text
        """,
            vector=versions[0][1],
        ).records
        assert sorted(r[0] for r in indexed) == [v[0] for v in versions]
        assert not graph.execute_query("""
            MATCH (n) WHERE n.text IN ['KHÔNG NHÚNG', 'CHƯA RÕ'] OR n.number IN ['TEST/3','TEST/4']
            RETURN n
        """).records
    assert len(releases) == 6 and len(plans) == 5


def test_shared_text_is_embedded_once_and_not_counted_as_reused(
    owner: str, graph: Driver, tmp_path: Path
) -> None:
    text = "Chung " + token_urlsafe(8)
    fake = Embeddings()
    job = submit(owner, tmp_path, [document(tmp_path, i, text) for i in (1, 2)], fake)
    assert worker.stage(worker_dsn(owner), tmp_path, decode, job, {"neo4j-green": graph}, fake)
    info = result(owner, job)["staging"]
    assert (info["embedded"], info["reused"], len(fake.texts)) == (1, 0, 1)


def test_relationships_wait_for_complete_node_readback(graph: Driver) -> None:
    staged = GraphPlan()
    doc = staged.node("LegalDocument", "d", 1)
    staged.link(doc, "HAS_UNIT", staged.node("LegalUnit", "u", 1))

    def tamper() -> None:
        graph.execute_query("MATCH (d:LegalDocument) DETACH DELETE d")

    with pytest.raises(BuildError) as error:
        writer.write(graph, staged, {"release_id": "r"}, 3, tamper)
    assert error.value.code == "node_readback"
    assert graph.execute_query("MATCH ()-[r]->() RETURN count(r)").records[0][0] == 0


@pytest.mark.parametrize("mode", ["wrong_dimension", "unavailable", "missing", "wrong_profile"])
def test_embedding_failure_before_graph_writes(
    owner: str,
    graph: Driver,
    tmp_path: Path,
    mode: str,
) -> None:
    class Fault(Embeddings):
        def embed(self, texts: list[str]) -> list[list[float]]:
            if mode == "unavailable":
                raise RuntimeError("sensitive provider message")
            return [] if mode == "missing" else [[1.0]]

    graph.execute_query("CREATE (:Old {text:'untouched'})")
    job = submit(owner, tmp_path, [document(tmp_path, 1, "Lỗi nhúng.")])
    adapter = Fault("changed" if mode == "wrong_profile" else "local")
    worker.stage(worker_dsn(owner), tmp_path, decode, job, {"neo4j-green": graph}, adapter)
    row = result(owner, job)
    assert row["state"] == "Failed"
    assert row["report"]["errors"][0]["field"] == "embedding"
    assert "sensitive" not in json.dumps(row["report"])
    assert graph.execute_query("MATCH (n) RETURN n.text").records[0][0] == "untouched"


def test_database_rejects_entire_batch_before_edges(
    owner: str, graph: Driver, tmp_path: Path
) -> None:
    graph.execute_query(
        "CREATE CONSTRAINT reject_duplicate FOR (v:LegalUnitVersion) REQUIRE v.text IS UNIQUE"
    )
    try:
        docs = [document(tmp_path, i, "Chung") for i in (1, 2)]
        job = submit(owner, tmp_path, docs)
        worker.stage(worker_dsn(owner), tmp_path, decode, job, {"neo4j-green": graph}, Embeddings())
        row = result(owner, job)
        assert row["state"] == "Failed" and row["report"]["errors"][0]["field"] == "staging"
        assert graph.execute_query("MATCH (v:LegalUnitVersion) RETURN count(v)").records[0][0] == 0
        assert graph.execute_query("MATCH ()-[r]->() RETURN count(r)").records[0][0] == 0
    finally:
        graph.execute_query("DROP CONSTRAINT reject_duplicate")


@pytest.mark.parametrize("issue", ["no_key", "bad_offset", "backdated", "unverified", "gap"])
def test_contradictory_or_incomplete_provenance(
    owner: str,
    graph: Driver,
    tmp_path: Path,
    issue: str,
) -> None:
    original = document(tmp_path, 1, "Nội dung cũ")
    amendment = document(tmp_path, 2, "Nội dung mới")
    original["effective_to"] = "2026-02-01"
    amendment["effective_from"] = "2026-01-01" if issue == "backdated" else "2026-03-01"
    amendment["units"][0]["amends"] = {
        "document": "D1",
        "unit": "a",
        "verified": issue != "unverified",
    }
    docs = [original, amendment]
    if issue == "no_key":
        original["units"][0].pop("key")
        docs = [original]
    if issue == "bad_offset":
        original["units"][0]["offset"] = 1
    job = submit(owner, tmp_path, docs)
    worker.stage(worker_dsn(owner), tmp_path, decode, job, {"neo4j-green": graph}, Embeddings())
    row = result(owner, job)
    if issue == "gap":
        assert row["state"] == "Readback"
        assert (
            graph.execute_query("""
            MATCH (v:LegalUnitVersion {text:'Nội dung cũ'}) RETURN v.effective_to
        """).records[0][0]
            == "2026-02-01"
        )
    else:
        assert row["state"] == "Failed" and row["report"]["errors"][0]["record"] in (1, 2)
        assert not graph.execute_query("MATCH (n) RETURN n").records


def test_graph_lock_and_progress_during_embedding(
    owner: str, graph: Driver, tmp_path: Path
) -> None:
    job = submit(owner, tmp_path, [document(tmp_path, 1, "Tranh quyền ghi")])
    started = Event()
    proceed = Event()

    class Paused(Embeddings):
        def embed(self, texts: list[str]) -> list[list[float]]:
            started.set()
            if not proceed.wait(20):
                raise TimeoutError
            return super().embed(texts)

    args = (worker_dsn(owner), tmp_path, decode, job, {"neo4j-green": graph})
    with ThreadPoolExecutor() as pool:
        future = pool.submit(worker.stage, *args, Paused())
        try:
            assert started.wait(10)
            assert not worker.stage(*args, Embeddings())
            with psycopg.connect(owner, row_factory=dict_row, autocommit=True) as db:
                db.execute("SELECT job_id FROM app.build_jobs FOR UPDATE NOWAIT")
                with pytest.raises(psycopg.errors.UniqueViolation):
                    db.execute("UPDATE app.build_settings SET active_target='neo4j-green'")
                status = registry.get_job(db, job)
                assert status and status.state == "Planned" and status.progress == "embedding"
        finally:
            proceed.set()
        assert future.result()
    assert result(owner, job)["state"] == "Readback"


def test_old_index_cannot_change_fulltext_contract(
    owner: str, graph: Driver, tmp_path: Path
) -> None:
    graph.execute_query("DROP INDEX unit_text IF EXISTS")
    graph.execute_query(
        "CREATE FULLTEXT INDEX unit_text FOR (n:LegalUnitVersion) ON EACH [n.label]"
    )
    job = submit(owner, tmp_path, [document(tmp_path, 1, "Học phí")])
    worker.stage(worker_dsn(owner), tmp_path, decode, job, {"neo4j-green": graph}, Embeddings())
    assert result(owner, job)["state"] == "Readback"
    rows = graph.execute_query("""
        CALL db.index.fulltext.queryNodes('unit_text', 'học') YIELD node RETURN node.text
    """).records
    assert [r[0] for r in rows] == ["Học phí"]


def test_identical_document_under_two_keys_resolves_once(
    owner: str, graph: Driver, tmp_path: Path
) -> None:
    first = document(tmp_path, 1, "Tên gọi khác nhau.")
    alias = {**first, "key": "alias"}
    job = submit(owner, tmp_path, [alias, first])
    worker.stage(worker_dsn(owner), tmp_path, decode, job, {"neo4j-green": graph}, Embeddings())
    assert result(owner, job)["state"] == "Readback"
    assert graph.execute_query("MATCH (d:LegalDocument) RETURN count(d)").records[0][0] == 1


def stage_relations(owner: str, graph: Driver, root: Path, *docs: dict[str, Any]) -> dict[str, Any]:
    job = submit(owner, root, list(docs))
    with psycopg.connect(owner, row_factory=dict_row) as db:
        validated = registry.get_job(db, job)
        assert validated and validated.state == "Validated", validated
        assert worker.stage(
            worker_dsn(owner), root, decode, job, {"neo4j-green": graph}, Embeddings()
        )
        result = registry.get_job(db, job)
        assert result and result.state == "Readback" and result.staging, result
        report = result.staging["relations"]
        assert isinstance(report, dict)
        return report


def relation(label: str, **props: object) -> dict[str, object]:
    return {"source_label": label, "source": "a", "target": "D1", "verified": True} | props


def test_rel_catalog(owner: str, graph: Driver, tmp_path: Path) -> None:
    old = document(tmp_path, 1, "Quy định cũ.")
    new = document(tmp_path, 2, "Căn cứ, dẫn chiếu, hướng dẫn và hợp nhất. Hồ sơ cũ theo Điều 1.")
    new["relations"] = [
        relation("Căn cứ"),
        relation("Dẫn chiếu"),
        relation("Dẫn chiếu điều khoản", location="Điều 1"),
        relation("Hướng dẫn thi hành"),
        relation("Hợp nhất"),
        relation("Chuyển tiếp", unit="a", before="2026-02-01"),
        relation("Sửa đổi bổ sung"),
        relation("Chưa rõ"),
        relation("Thay thế một phần", location="Khoản 2 Điều 140"),
        relation("Căn cứ", source="missing"),
    ]
    report = stage_relations(owner, graph, tmp_path, old, new)
    assert sorted(r["kind"] for r in report["sourced"]) == [
        "BASED_ON",
        "CITES",
        "CITES",
        "CONSOLIDATES",
        "GUIDES",
        "HAS_TRANSITION",
    ]
    assert all(r["fragment"] for r in report["sourced"])
    assert report["derived"] == []
    assert [(r["source_label"], r["reason"]) for r in report["pending"]] == [
        ("Sửa đổi bổ sung", "unclassified"),
        ("Chưa rõ", "unclassified"),
        ("Thay thế một phần", "unmatched_target"),
        ("Căn cứ", "missing_source"),
    ]
    assert report["pending"][2]["scope"] == "UNDETERMINED"
    assert graph.execute_query("MATCH (e:LegalEffect) RETURN count(e)").records[0][0] == 0
    assert graph.execute_query("""
        MATCH (:LegalUnitVersion)-[:CITES]->(:LegalUnit)-[:HAS_VERSION]->(v)
              <-[:CONTINUES]-(r:TransitionRule)-[:SOURCED_FROM]->(:SourceFragment)
        RETURN r.before, v.text""").records[0].values() == ["2026-02-01", "Quy định cũ."]


def test_rel_effects(owner: str, graph: Driver, tmp_path: Path) -> None:
    old = document(tmp_path, 1, "Hết hạn ngày 01/12.")
    old["relations"] = [relation("Hết hiệu lực", effective_from="2026-12-01")]
    new = document(
        tmp_path, 2, "Sửa, bổ sung, thay thế, bãi bỏ. Tạm ngưng và tiếp tục. Đính chính lỗi in."
    )
    new["relations"] = [
        relation("Sửa đổi bổ sung", effect="AMEND", unit="a", effective_from="2026-02-01"),
        relation("Sửa đổi bổ sung", effect="SUPPLEMENT", unit="a", effective_from="2026-02-02"),
        relation("Thay thế", effective_from="2026-11-01"),
        relation("Thay thế một phần", unit="a", effective_from="2026-09-01"),
        relation("Bãi bỏ", effective_from="2026-11-02"),
        relation("Bãi bỏ một phần", unit="a", effective_from="2026-10-01"),
        relation("Đính chính", unit="a", effective_from="2026-02-03"),
        *[
            relation(label, effective_from=day)
            for label, day in [
                ("Tạm ngưng", "2026-03-01"),
                ("Tiếp tục", "2026-04-01"),
                ("Tạm ngưng", "2026-05-01"),
                ("Tiếp tục", "2026-06-01"),
            ]
        ],
        relation("Bãi bỏ một phần", effective_from="2026-07-01"),
        relation("Thay thế", verified=False, effective_from="2026-07-01"),
    ]
    report = stage_relations(owner, graph, tmp_path, old, new)
    assert [(p["position"], p["reason"]) for p in report["pending"]] == [
        (1, "unverified_content"),
        (2, "unverified_content"),
        (4, "unverified_content"),
        (6, "unverified_content"),
        (7, "unverified_content"),
        (12, "unmatched_target"),
        (13, "unverified"),
    ]
    rows = graph.execute_query("""
        MATCH (e:LegalEffect)-[:TARGETS]->(t), (e)-[:SOURCED_FROM]->(:SourceFragment)
        WHERE e.verification_status = 'VERIFIED'
        OPTIONAL MATCH (d:LegalDocument)-[:CAUSES]->(e)
        RETURN e.type,e.scope,t:LegalUnit,d.number,e.effective_from
        ORDER BY e.effective_from""").records
    assert [r[0] for r in rows] == [
        "AMEND",
        "SUPPLEMENT",
        "CORRECT",
        "SUSPEND",
        "RESUME",
        "SUSPEND",
        "RESUME",
        "REPLACE",
        "REPEAL",
        "REPLACE",
        "REPEAL",
        "EXPIRE",
    ]
    assert [r[4] for r in rows if r[0] == "SUSPEND"] == ["2026-03-01", "2026-05-01"]
    assert rows[-1][3] is None and all(r[3] == "TEST/2" for r in rows[:-1])
    assert all(
        (r[1], r[2]) == ("UNIT", True) for r in rows if r[0] in ("AMEND", "SUPPLEMENT", "CORRECT")
    )
    assert [r[1] for r in rows[-5:]] == ["UNIT", "UNIT", "DOCUMENT", "DOCUMENT", "DOCUMENT"]
    assert graph.execute_query("""
        MATCH (e:LegalEffect {verification_status: 'PENDING'})-[:TARGETS]->(:LegalDocument)
        RETURN e.type, e.scope, e.effective_from
    """).records[0].values() == ["REPEAL", "UNDETERMINED", "2026-07-01"]
    assert not graph.execute_query(
        "MATCH (:LegalEffect)-[:PRODUCES|TERMINATES]->(v) RETURN v"
    ).records


def test_rel_versions(owner: str, graph: Driver, tmp_path: Path) -> None:
    old = document(tmp_path, 1, "Hạn 5 ngày.")
    edit = document(tmp_path, 2, "Hạn 7 ngày.")
    edit["effective_from"] = "2026-02-01"
    edit["units"][0]["amends"] = {"document": "D1", "unit": "a", "verified": True}
    partial = document(tmp_path, 3, "Thêm cụm từ ngày làm việc.")
    partial["relations"] = [
        relation("Sửa đổi", unit="a", effective_from="2026-03-01"),
        relation("Bãi bỏ một phần", unit="a", effective_from="2026-04-01", content_verified=True),
    ]
    report = stage_relations(owner, graph, tmp_path, partial, edit, old)
    assert sorted(r["kind"] for r in report["derived"]) == ["AMENDS", "AMENDS", "REPEALS"]
    assert all(
        r["derived"] and r["rule"] and r["effect_id"] and not r["direct_basis"]
        for r in report["derived"]
    )
    assert [p["reason"] for p in report["pending"]] == ["unverified_content"]
    rows = graph.execute_query("""
        MATCH (e:LegalEffect)-[:TARGETS]->(u:LegalUnit)
        MATCH (e)-[:SOURCED_FROM]->(s:SourceFragment)
        OPTIONAL MATCH (e)-[:TERMINATES]->(v)
        OPTIONAL MATCH (e)-[:PRODUCES]->(w)
        RETURN s.text,v.text,v.effective_to,w.text ORDER BY e.effective_from""").records
    assert [r.values() for r in rows] == [
        ["Hạn 7 ngày.", "Hạn 5 ngày.", "2026-02-01", "Hạn 7 ngày."],
        ["Thêm cụm từ ngày làm việc.", None, None, None],
        ["Thêm cụm từ ngày làm việc.", "Hạn 7 ngày.", "2026-04-01", None],
    ]


def organization_data(root: Path) -> dict[str, Any]:
    doc = document(
        root, 1, "Giảng viên là viên chức tại Khoa A được nộp hồ sơ. Khoa A tiếp nhận hồ sơ."
    )
    doc["audience"] = ["Sinh viên"]
    doc["units"][0]["application"] = {
        "verified": True,
        "topic": "Hồ sơ",
        "organization": "A",
        "subjects": {"occupation": "Giảng viên", "employment": "Viên chức"},
        "condition": "Giảng viên là viên chức tại Khoa A được nộp hồ sơ.",
    }
    history: list[tuple[str, str, dict[str, Any]]] = [
        ("X", "Khoa cũ", {"effective_to": "2026-02-01"}),
        ("A", "Khoa A", {"renamed_from": "X", "effective_to": "2026-09-01"}),
        ("B", "Khoa B", {"split_from": "A"}),
        ("C", "Khoa C", {"merged_from": ["A", "B"]}),
    ]
    doc["organizations"] = [
        dict(key=k, name=name, source="a", verified=True, effective_from="2026-01-02", **props)
        for k, name, props in history
    ]
    doc["organizations"][1]["effective_from"] = "2026-02-01"
    doc["organizations"][2]["effective_from"] = "2026-05-01"
    doc["organizations"][3]["effective_from"] = "2026-09-01"
    doc["functions"] = [
        {
            "organization": "A",
            "topic": "Hồ sơ",
            "text": "Khoa A tiếp nhận hồ sơ.",
            "source": "a",
            "verified": True,
            "effective_from": "2026-02-01",
            "effective_to": "2026-08-01",
        }
    ]
    return doc


def test_rel_application(owner: str, graph: Driver, tmp_path: Path) -> None:
    doc = organization_data(tmp_path)
    suggestion = document(tmp_path, 2, "Đề xuất chưa duyệt.")
    suggestion["units"][0]["application"] = {
        "verified": False,
        "subjects": {"occupation": "Đề xuất"},
        "topic": "Hồ sơ",
    }
    report = stage_relations(owner, graph, tmp_path, doc, suggestion)
    assert [r["reason"] for r in report["pending"]] == ["unverified_application"]
    rows = graph.execute_query("""
        MATCH (v:LegalUnitVersion)-[:APPLIES_TO]->(s:Subject),
            (v)-[:HAS_CONDITION]->(c)-[:SOURCED_FROM]->(f:SourceFragment),
            (v)-[:APPLIES_TO]->(o:Organization)-[:HAS_FUNCTION]->(fn)-[:SOURCED_FROM]->(f)
        RETURN s.dimension,s.name,c.text,o.key,fn.effective_to ORDER BY s.dimension""").records
    assert [r.values() for r in rows] == [
        [dim, name, "Giảng viên là viên chức tại Khoa A được nộp hồ sơ.", "A", "2026-08-01"]
        for dim, name in [("employment", "Viên chức"), ("occupation", "Giảng viên")]
    ]
    assert sorted(
        r["kind"]
        for r in report["sourced"]
        if r["kind"] in {"RENAMED_TO", "SPLIT_FROM", "MERGED_INTO"}
    ) == ["MERGED_INTO", "MERGED_INTO", "RENAMED_TO", "SPLIT_FROM"]
    history = graph.execute_query("""
        MATCH (a:Organization)-[r:RENAMED_TO|SPLIT_FROM|MERGED_INTO]->(b:Organization),
              (f:SourceFragment {id: r.fragment})
        RETURN a.key,type(r),b.key,r.effective_from ORDER BY a.key,b.key""").records
    assert [r.values() for r in history] == [
        ["A", "MERGED_INTO", "C", "2026-09-01"],
        ["B", "SPLIT_FROM", "A", "2026-05-01"],
        ["B", "MERGED_INTO", "C", "2026-09-01"],
        ["X", "RENAMED_TO", "A", "2026-02-01"],
    ]
    assert graph.execute_query("MATCH (s:Subject) RETURN count(s)").records[0][0] == 2


def test_rel_precedence_delegation_and_org_hierarchy(
    owner: str, graph: Driver, tmp_path: Path
) -> None:
    general = document(
        tmp_path,
        1,
        "Trường phân cấp cho đơn vị quy định mức hỗ trợ riêng. "
        "Khi có phân cấp hợp lệ, quy định riêng của đơn vị được áp dụng ưu tiên.",
    )
    general["document_class"] = "ADMINISTRATIVE"
    general["issuer_level"] = "UNIVERSITY"
    general["issuer_scope"] = "CTU"
    general["legal_rank"] = 10
    general["authority_verified"] = True
    general["organizations"] = [
        {
            "key": "CTU",
            "name": "Trường Đại học Cần Thơ",
            "source": "a",
            "verified": True,
            "is_general": True,
            "effective_from": "2026-01-01",
        },
        {
            "key": "CNTT",
            "name": "Khoa Công nghệ Thông tin",
            "source": "a",
            "verified": True,
            "parent": "CTU",
            "effective_from": "2026-01-01",
        },
    ]
    general["precedence_rules"] = [
        {
            "rule_id": "pr-verified",
            "version": "1",
            "strategy": "DELEGATED_UNIT_SPECIFIC",
            "description": "Quy định riêng có phân cấp ưu tiên quy định chung.",
            "topic": "Hội thảo",
            "requires_delegation": True,
            "source": "a",
            "verified": True,
            "effective_from": "2026-01-01",
            "effective_to": "2026-06-30",
        },
        {
            "rule_id": "pr-unverified",
            "version": "1",
            "strategy": "DELEGATED_UNIT_SPECIFIC",
            "description": "Quy tắc chưa xác minh không được ghi đồ thị.",
            "source": "a",
            "verified": False,
            "effective_from": "2026-01-01",
        },
    ]
    unit_doc = document(tmp_path, 2, "Khoa CNTT hỗ trợ hội thảo 800.000 đồng cho giảng viên.")
    unit_doc["document_class"] = "ADMINISTRATIVE"
    unit_doc["issuer_level"] = "UNIT"
    unit_doc["issuer_scope"] = "UNIT"
    unit_doc["legal_rank"] = 20
    unit_doc["authority_verified"] = True
    unit_doc["units"][0]["application"] = {
        "verified": True,
        "topic": "Hội thảo",
        "organization": "CNTT",
        "subjects": {"occupation": ["Giảng viên", "Nghiên cứu viên"]},
        "norm_aspect": "support_amount",
        "norm_value": "800000",
        "delegation_doc": "D1",
        "delegation_unit": "a",
        "complementary_to": ["D1:a"],
    }
    bad_deleg = document(tmp_path, 3, "Văn bản tham chiếu phân cấp chưa tồn tại.")
    bad_deleg["units"][0]["application"] = {
        "verified": True,
        "topic": "Hội thảo",
        "organization": "CNTT",
        "delegation_doc": "MISSING",
        "delegation_unit": "z",
    }
    half_deleg = document(tmp_path, 4, "Văn bản chỉ ghi nửa thông tin phân cấp.")
    half_deleg["units"][0]["application"] = {
        "verified": True,
        "topic": "Hội thảo",
        "organization": "CNTT",
        "delegation_doc": "D1",
    }
    unsourced_expr = document(tmp_path, 5, "Văn bản có biểu thức điều kiện nhưng thiếu nguyên văn.")
    unsourced_expr["units"][0]["application"] = {
        "verified": True,
        "topic": "Hội thảo",
        "organization": "CNTT",
        "condition_expr": {"fact_key": "years_of_service", "op": "gte", "value": 5},
    }

    report = stage_relations(
        owner, graph, tmp_path, general, unit_doc, bad_deleg, half_deleg, unsourced_expr
    )
    assert sorted(r["reason"] for r in report["pending"]) == [
        "unverified_application",
        "unverified_delegation",
        "unverified_delegation",
        "unverified_precedence_rule",
    ]
    pending_versions = graph.execute_query(
        """
        MATCH (d:LegalDocument {number: $number})-[:HAS_UNIT]->(:LegalUnit)-[:HAS_VERSION]->(v:LegalUnitVersion)
        RETURN v.application_pending
    """,
        parameters_={"number": unsourced_expr["number"]},
    ).records
    assert [r.values() for r in pending_versions] == [[True]]
    rows = graph.execute_query("""
        MATCH (child:Organization {key: 'CNTT'})-[:BELONGS_TO]->(parent:Organization {key: 'CTU'})
        MATCH (pr:PrecedenceRule)-[:SOURCED_FROM]->(:SourceFragment)
        MATCH (src:LegalUnitVersion)-[:HAS_PRECEDENCE_RULE]->(pr)
        MATCH (uv:LegalUnitVersion)-[:DELEGATED_BY]->(src)
        MATCH (uv)-[:COMPLEMENTS]->(src)
        RETURN child.key, parent.is_general, pr.rule_id, pr.version, uv.norm_aspect, uv.norm_value
    """).records
    assert [r.values() for r in rows] == [
        ["CNTT", True, "pr-verified", "1", "support_amount", "800000"]
    ]
    assert graph.execute_query("MATCH (p:PrecedenceRule) RETURN count(p)").records[0][0] == 1
    assert graph.execute_query("MATCH (s:Subject) RETURN count(s)").records[0][0] == 2


def procedure_data(root: Path) -> dict[str, Any]:
    doc = document(root, 2, "Bước 1. Khoa A nhận hồ sơ. Bắt buộc dùng M2. Phụ lục định mức.")
    doc["units"][0]["kind"] = "APPENDIX"
    doc["effective_to"] = "2026-10-01"
    doc["forms"] = [
        {
            "key": "M",
            "version": "1",
            "source": "a",
            "verified": True,
            "file_hash": put(root, "Mẫu 1"),
            "effective_from": "2026-01-02",
            "effective_to": "2026-03-01",
            "attached": True,
        },
        {
            "key": "M",
            "version": "2",
            "source": "a",
            "verified": True,
            "file_hash": put(root, "Mẫu 2"),
            "effective_from": "2026-03-01",
            "replaces": "1",
            "issued": True,
            "appendix": "a",
        },
        {"key": "Z", "version": "1", "file_hash": put(root, "Chưa xác minh")},
    ]
    doc["procedures"] = [
        {
            "key": "P",
            "version": "1",
            "source": "a",
            "verified": True,
            "forms": [{"key": "M", "version": "1"}],
            "steps": [
                {
                    "order": 1,
                    "source": "a",
                    "verified": True,
                    "text": "Bước 1. Khoa A nhận hồ sơ.",
                    "organization": "A",
                    "forms": [{"key": "M", "version": "2", "mandatory": "Bắt buộc dùng M2."}],
                }
            ],
        },
        {
            "key": "Q",
            "version": "1",
            "source": "a",
            "verified": True,
            "steps": [
                {
                    "order": 1,
                    "source": "a",
                    "verified": True,
                    "text": "Tự suy diễn",
                    "organization": "A",
                }
            ],
            "forms": [{"key": "M", "version": "2", "mandatory": "Phải dùng mẫu này."}],
        },
    ]
    return doc


def test_rel_forms(owner: str, graph: Driver, tmp_path: Path) -> None:
    report = stage_relations(
        owner, graph, tmp_path, procedure_data(tmp_path), organization_data(tmp_path)
    )
    assert sorted(p["reason"] for p in report["pending"]) == [
        "unclear_form",
        "unsupported_requirement",
        "unsupported_step",
    ]
    assert {
        "ATTACHED_TO",
        "APPEARS_IN",
        "ISSUES_FORM",
        "USES_FORM",
        "REQUIRES_FORM",
        "REPLACES",
    } <= {r["kind"] for r in report["sourced"]}
    rows = graph.execute_query("""
        MATCH (p:Procedure)-[:HAS_STEP]->(s:ProcedureStep)-[:REQUIRES_FORM]->(m:Form),
        (p)-[:SOURCED_FROM]->(:LegalDocument)-[:ISSUES_FORM]->(m)-[:APPEARS_IN]->(u:LegalUnit),
        (m)-[:REPLACES]->(old:Form)<-[:USES_FORM]-(p),
        (m)-[:SOURCED_FROM]->(f:SourceFile)
        RETURN p.key,p.version,p.effective_to,m.effective_to,old.version,m.version,u.kind,
               f.sha256,m.text""").records
    assert [r.values() for r in rows] == [
        [
            "P",
            "1",
            "2026-10-01",
            None,
            "1",
            "2",
            "APPENDIX",
            sha256("Mẫu 2".encode()).hexdigest(),
            None,
        ]
    ]
    assert graph.execute_query("MATCH (s:ProcedureStep) RETURN count(s)").records[0][0] == 1
    assert graph.execute_query("MATCH ()-[r:REQUIRES_FORM]->() RETURN count(r)").records[0][0] == 1


def question_documents(tmp_path: Path) -> list[dict[str, Any]]:
    local = organization_data(tmp_path)
    proc = procedure_data(tmp_path)
    general = document(tmp_path, 3, "Quy định chung toàn trường.")
    general["organizations"] = [
        {
            "key": "CTU",
            "name": "Trường",
            "verified": True,
            "source": "a",
            "effective_from": "2026-01-02",
        }
    ]
    general["units"][0]["application"] = {"verified": True, "topic": "Hồ sơ", "organization": "CTU"}
    edit = document(tmp_path, 4, "Quy định chung mới.")
    edit["effective_from"] = "2026-04-01"
    edit["units"][0]["amends"] = {"document": "D3", "unit": "a", "verified": True}
    edit["units"][0]["application"] = {"verified": True, "topic": "Hồ sơ", "organization": "CTU"}
    transition = document(tmp_path, 5, "Đã nộp trước 01/04 thì dùng quy định cũ đến hết tháng 6.")
    transition["effective_from"] = "2026-04-01"
    transition["relations"] = [
        relation(
            "Chuyển tiếp", target="D3", unit="a", before="2026-04-01", effective_to="2026-07-01"
        )
    ]
    local["relations"] = [relation("Căn cứ", target="D2")]
    return [local, proc, general, edit, transition]


def test_rel_questions(owner: str, graph: Driver, tmp_path: Path) -> None:
    docs = question_documents(tmp_path)
    local = docs[0]
    report = stage_relations(owner, graph, tmp_path, *docs)
    assert set(report["questions"]) == {
        "version",
        "effects",
        "bases",
        "application",
        "responsibility",
        "comparison",
        "transition",
        "functions",
    }
    assert all(n > 0 for n in report["questions"].values())
    from ctu_assistant.graph.queries import read

    def ask(name: str, day: str = "2026-05-01", **params: Any) -> list[dict[str, Any]]:
        return read(graph, name, as_of=day, **params)

    version = ask("version", document="TEST/3", unit="a")[0]
    assert (version["creator"], version["text"]) == ("TEST/4", "Quy định chung mới.")
    assert ask("version", "2026-03-31", document="TEST/3", unit="a")[0]["creator"] == "TEST/3"
    change = ask("effects", document="TEST/3")[0]
    assert (change["cause"], change["type"], change["location"], change["day"]) == (
        "TEST/4",
        "AMEND",
        "Điều 1",
        "2026-04-01",
    )
    assert ask("effects", "2026-03-31", document="TEST/3") == []
    basis = ask("bases", document="TEST/1")[0]
    assert (basis["number"], basis["active"]) == ("TEST/2", True)
    assert ask("bases", "2026-10-01", document="TEST/1")[0]["active"] is False
    scope = {"organization": "A", "topic": "Hồ sơ"}
    applicable = ask("application", subject="Giảng viên", **scope)
    assert (
        len(applicable) == 1
        and applicable[0]["condition"] == "Giảng viên là viên chức tại Khoa A được nộp hồ sơ."
    )
    assert ask("application", subject="Sinh viên", **scope) == []
    step = ask("responsibility", procedure="P", step=1)[0]
    assert step["organization"] == "A" and step["fragment"]
    assert {r["organization"]: r["text"] for r in ask("comparison", **scope)} == {
        "CTU": "Quy định chung mới.",
        "A": local["units"][0]["text"],
    }
    assert (
        ask("transition", document="TEST/3", event_date="2026-03-31")[0]["text"]
        == "Quy định chung toàn trường."
    )
    assert ask("transition", document="TEST/3", event_date="2026-04-01") == []
    assert ask("transition", "2026-07-01", document="TEST/3", event_date="2026-03-31") == []
    fn = ask("functions", topic="Hồ sơ")[0]
    assert fn["organization"] == "A" and fn["fragment"]
    assert ask("functions", "2026-08-01", topic="Hồ sơ") == []
    assert ask("functions", "2026-01-30", topic="Hồ sơ") == []


def test_rel_unresolved(owner: str, graph: Driver, tmp_path: Path) -> None:
    old = document(tmp_path, 1, "Mục A. Mục B.")
    old["units"] = [
        {"key": key, "text": text, "location": "Mục", "page": 1}
        for key, text in [("a", "Mục A."), ("b", "Mục B.")]
    ]
    other = document(tmp_path, 2, "Không có vị trí duy nhất.")
    other["relations"] = [
        relation("Sửa đổi bổ sung", unit="a"),
        relation("Bãi bỏ một phần", location="Mục", effective_from="2026-05-01"),
        relation("Tạm ngưng", scope="UNIT", effective_from="2026-06-01"),
        relation("Dẫn chiếu điều khoản"),
        relation("Thay thế", effective_from="2026-05-01", effect="REPEAL"),
    ]
    report = stage_relations(owner, graph, tmp_path, other, old)
    assert [(r["reason"], r["scope"]) for r in report["pending"]] == [
        ("unclassified", "UNIT"),
        ("unmatched_target", "UNDETERMINED"),
        ("undetermined_scope", "UNDETERMINED"),
        ("unmatched_target", "UNDETERMINED"),
        ("conflicting_effect", "DOCUMENT"),
    ]
    assert not report["derived"] and not report["sourced"]
    assert [
        r.values()
        for r in graph.execute_query("""
        MATCH (e:LegalEffect)-[:TARGETS]->(:LegalDocument)
        RETURN e.type, e.scope, e.verification_status ORDER BY e.type
    """).records
    ] == [
        ["REPEAL", "UNDETERMINED", "PENDING"],
        ["SUSPEND", "UNDETERMINED", "PENDING"],
    ]
    assert graph.execute_query("""
        MATCH (:LegalDocument)-[r:UNCLASSIFIED]->(:LegalUnit)
        RETURN r.source_label,r.verification_status,r.direct_basis
    """).records[0].values() == ["Sửa đổi bổ sung", "PENDING", False]


def test_rel_verified_changes(owner: str, graph: Driver, tmp_path: Path) -> None:
    docs = [document(tmp_path, 1, "Nội dung ban đầu.")]
    for i, (effect, text) in enumerate(
        [
            ("SUPPLEMENT", "Bổ sung nội dung."),
            ("CORRECT", "Đã đính chính."),
            ("REPLACE", "Thay toàn bộ điều."),
        ],
        2,
    ):
        edit = document(tmp_path, i, text)
        edit["units"][0]["amends"] = {
            "document": "D1",
            "unit": "a",
            "verified": True,
            "effect": effect,
        }
        edit["effective_from"] = f"2026-0{i}-01"
        docs.append(edit)
    report = stage_relations(owner, graph, tmp_path, *reversed(docs))
    assert sorted(r["kind"] for r in report["derived"]) == ["REPLACES", "SUPPLEMENTS"]
    rows = graph.execute_query("""
        MATCH (old)<-[:TERMINATES]-(e:LegalEffect)-[:PRODUCES]->(new)
        RETURN old.text,e.type,new.text ORDER BY e.effective_from""").records
    assert [r.values() for r in rows] == [
        ["Nội dung ban đầu.", "SUPPLEMENT", "Bổ sung nội dung."],
        ["Bổ sung nội dung.", "CORRECT", "Đã đính chính."],
        ["Đã đính chính.", "REPLACE", "Thay toàn bộ điều."],
    ]


def test_rel_basis_history(owner: str, graph: Driver, tmp_path: Path) -> None:
    from ctu_assistant.graph.queries import read

    old = document(tmp_path, 1, "Có thời hạn đến 01/12.")
    old["relations"] = [relation("Hết hiệu lực", effective_from="2026-12-01")]
    other = document(tmp_path, 2, "Căn cứ và tạm ngưng, tiếp tục.")
    other["relations"] = [
        relation("Căn cứ"),
        relation("Tạm ngưng", effective_from="2026-03-01"),
        relation("Tiếp tục", effective_from="2026-04-01"),
        relation("Tạm ngưng", effective_from="2026-05-01", effective_to="2026-06-01"),
        relation("Bãi bỏ", effective_from="2026-07-01", verified=False),
    ]
    stage_relations(owner, graph, tmp_path, old, other)
    assert [
        read(graph, "bases", as_of=day, document="TEST/2")[0]["active"]
        for day in [
            "2026-02-28",
            "2026-03-01",
            "2026-04-01",
            "2026-05-01",
            "2026-07-01",
            "2026-12-01",
        ]
    ] == [True, False, True, False, True, False]


def test_rel_dates(owner: str, graph: Driver, tmp_path: Path) -> None:
    doc = document(tmp_path, 1, "Không tự đổi số thành ngày.")
    doc["relations"] = [relation("Hết hiệu lực", effective_from=0)]
    job = submit(owner, tmp_path, [doc])
    with psycopg.connect(owner, row_factory=dict_row) as db:
        result = registry.get_job(db, job)
        assert result and result.state == "Failed" and result.report
        assert [(e.field, e.code) for e in result.report.errors] == [("relations", "invalid")]


def readback(owner: str, graph: Driver, root: Path, *docs: dict[str, Any]) -> UUID:
    job = submit(owner, root, list(docs))
    with psycopg.connect(owner) as db:
        db.execute("UPDATE app.build_settings SET active_release=NULL, active_target=NULL")
    assert worker.stage(worker_dsn(owner), root, decode, job, {"neo4j-green": graph}, Embeddings())
    assert result(owner, job)["state"] == "Readback"
    return job


def test_verify_first_release(owner: str, graph: Driver, tmp_path: Path) -> None:
    job = readback(owner, graph, tmp_path, document(tmp_path, 1, "Nộp hồ sơ và the."))
    assert worker.verify_release(worker_dsn(owner), tmp_path, decode, job, {"neo4j-green": graph})
    row = result(owner, job)
    assert row["state"] == "Verified", row["report"]
    info = row["staging"]
    assert info["diff"]["base_release_id"] is None
    assert len(info["diff"]["new_documents"]) == len(info["diff"]["new_versions"]) == 1
    assert info["diff"]["new_effects"] == info["diff"]["lost_relationships"] == []
    assert info["verification"]["nodes"] == info["nodes"] == 6
    assert info["verification"]["edges"] == info["edges"] == 9
    org = graph.execute_query("MATCH (o:Organization) RETURN o.id").records[0][0]
    assert info["organizations"] == [{"org_id": org, "name": "Đơn vị thử"}]
    for phrase, hits in [("hồ", 1), ("ho", 0), ('"hồ sơ"', 1), ("và", 1), ("the", 1)]:
        assert (
            graph.execute_query(
                "CALL db.index.fulltext.queryNodes('unit_text', $term) YIELD node RETURN count(node)",
                term=phrase,
            ).records[0][0]
            == hits
        ), phrase
    assert not worker.verify_release(
        worker_dsn(owner), tmp_path, decode, job, {"neo4j-green": graph}
    )


@pytest.mark.parametrize(
    ("tamper", "error"),
    [
        ("MATCH (v:LegalUnitVersion)-[r:SOURCED_FROM]->() DELETE r", "missing_source"),
        ("MATCH (v:LegalUnitVersion) SET v.text='Khác nguồn'", "node_mismatch"),
        ("MATCH ()-[r:HAS_UNIT]->() SET r.snapshot_hash='wrong'", "edge_mismatch"),
        ("MATCH (v:LegalUnitVersion) SET v.embedding=[0.1,0.2,0.3]", "invalid_vector"),
        ("MATCH (v:LegalUnitVersion) REMOVE v.effective_to", "overlapping_versions"),
        ("CREATE (:Extra)", "count_mismatch"),
        ("MATCH (s:SourceFile) SET s.id=[s.id]", "verification_failed"),
    ],
)
def test_verify_corruption(
    owner: str, graph: Driver, tmp_path: Path, tamper: str, error: str
) -> None:
    original = document(tmp_path, 1, "Nộp hồ sơ và the.")
    edit = document(tmp_path, 2, "Nộp sau 10 ngày.")
    edit["effective_from"] = "2026-02-01"
    edit["units"][0]["amends"] = {"document": "D1", "unit": "a", "verified": True}
    job = readback(owner, graph, tmp_path, original, edit)
    graph.execute_query(tamper)
    assert worker.verify_release(worker_dsn(owner), tmp_path, decode, job, {"neo4j-green": graph})
    row = result(owner, job)
    assert row["state"] == "Failed", row["state"]
    if error in ("missing_source", "node_mismatch"):
        assert row["staging"]["verification"]["questions"]["version"]["status"] == "failed"
    assert error in {item["code"] for item in row["report"]["errors"]}, row["report"]


@pytest.mark.parametrize(
    ("statements", "error"),
    [
        (["DROP INDEX unit_text"], "index_not_online"),
        (
            [
                "DROP INDEX unit_text",
                """CREATE FULLTEXT INDEX unit_text FOR (n:LegalUnitVersion) ON EACH [n.text]
                   OPTIONS {indexConfig: {`fulltext.analyzer`: 'english'}}""",
            ],
            "wrong_analyzer",
        ),
        (
            ["DROP CONSTRAINT entity_id", "CREATE INDEX entity_id FOR (n:Entity) ON (n.id)"],
            "index_mismatch",
        ),
    ],
)
def test_verify_indexes(
    owner: str, graph: Driver, tmp_path: Path, statements: list[str], error: str
) -> None:
    job = readback(owner, graph, tmp_path, document(tmp_path, 1, "Hồ sơ và the."))
    for statement in statements:
        graph.execute_query(statement)
    graph.execute_query("CALL db.awaitIndexes(30)")
    assert worker.verify_release(worker_dsn(owner), tmp_path, decode, job, {"neo4j-green": graph})
    row = result(owner, job)
    if error == "index_mismatch":
        # The writer recreates the constraint, not a plain index with its name.
        graph.execute_query("DROP INDEX entity_id")
    assert row["state"] == "Failed"
    assert row["report"]["errors"][0]["code"] == error


@pytest.mark.parametrize("complete", [False, True])
def test_verify_questions(owner: str, graph: Driver, tmp_path: Path, complete: bool) -> None:
    docs = question_documents(tmp_path) if complete else [document(tmp_path, 1, "Bản gốc.")]
    job = readback(owner, graph, tmp_path, *docs)
    assert worker.verify_release(worker_dsn(owner), tmp_path, decode, job, {"neo4j-green": graph})
    row = result(owner, job)
    assert row["state"] == "Verified", row["report"]
    checks = row["staging"]["verification"]["questions"]
    assert set(checks) == {
        "version",
        "effects",
        "bases",
        "application",
        "responsibility",
        "comparison",
        "transition",
        "functions",
    }
    assert checks["version"]["status"] == "passed"
    for name, check in checks.items():
        if complete or name == "version":
            assert check["status"] == "passed" and check["fragment"] and check["as_of"], name
        else:
            assert check == {"status": "not_applicable", "reason": "missing_data"}, name
    if not complete:
        assert checks["version"]["creator"] == "TEST/1"


def test_verify_diff(owner: str, graph: Driver, tmp_path: Path) -> None:
    first = document(tmp_path, 1, "Nộp sau 5 ngày.")
    second = document(tmp_path, 2, "Căn cứ thử.")
    first["relations"] = [relation("Dẫn chiếu", target="D2")]
    job = readback(owner, graph, tmp_path, first, second)
    dsn = worker_dsn(owner)
    assert worker.verify_release(dsn, tmp_path, decode, job, {"neo4j-green": graph})
    old = result(owner, job)
    assert old["state"] == "Verified"
    lost = graph.execute_query("MATCH ()-[r:CITES]->() RETURN r.id").records[0][0]
    del first["relations"]
    amendment = document(tmp_path, 3, "Nộp sau 9 ngày.")
    amendment["effective_from"] = "2026-04-01"
    amendment["units"][0]["amends"] = {"document": "D1", "unit": "a", "verified": True}
    digest = put(tmp_path, json.dumps({"version": "v1", "records": [first, second, amendment]}))
    with staging_database() as blue:
        database = blue.execute_query("CALL db.info() YIELD id RETURN id").records[0][0]
        with psycopg.connect(owner, row_factory=dict_row) as db:
            db.execute(
                "INSERT INTO app.graph_targets(target,database_id) VALUES ('neo4j-blue',%s) ON CONFLICT(target) DO UPDATE SET database_id=EXCLUDED.database_id",
                (database,),
            )
            db.execute(
                "UPDATE app.build_settings SET active_target='neo4j-green',active_release=%s",
                (old["release_id"],),
            )
            snapshot = uuid4()
            db.execute("INSERT INTO app.data_snapshots VALUES (%s,%s)", (snapshot, digest))
            new = registry.enqueue(db, snapshot)
            assert new
        targets = {"neo4j-blue": blue}
        assert worker.run_once(dsn, tmp_path, decode)
        assert worker.stage(dsn, tmp_path, decode, new.job_id, targets, Embeddings())
        assert worker.verify_release(dsn, tmp_path, decode, new.job_id, targets)
        current = result(owner, new.job_id)
        assert current["state"] == "Verified", current["report"]
        added = blue.execute_query("""
            MATCH (d:LegalDocument)-[:CAUSES]->(e)-[:PRODUCES]->(v)
            RETURN d.id,e.id,v.id
        """).records[0]
        assert current["staging"]["diff"] == {
            "base_release_id": str(old["release_id"]),
            "new_documents": [added[0]],
            "new_effects": [added[1]],
            "new_versions": [added[2]],
            "lost_relationships": [lost],
        }
        assert result(owner, job) == old
        assert graph.execute_query("MATCH ()-[r:CITES]->() RETURN r.id").records[0][0] == lost
        with psycopg.connect(owner) as conn:
            assert conn.execute("SELECT active_release FROM app.build_settings").fetchone() == (
                old["release_id"],
            )


@pytest.mark.parametrize("role", ["ADMIN", "LEGAL_OFFICER"])
def test_release_approval(
    owner: str, graph: Driver, tmp_path: Path, web: TestClient, role: str
) -> None:
    job = readback(owner, graph, tmp_path, document(tmp_path, 1, "Văn bản thử."))
    actor = login(web, role)
    path = f"releases/jobs/{job}"
    release = web.get(path).json()["staging"]["release_id"]
    approval = f"releases/{release}/approve"
    assert web.post(approval).status_code == 409
    assert worker.verify_release(worker_dsn(owner), tmp_path, decode, job, {"neo4j-green": graph})
    verified = web.get(path).json()
    assert verified["state"] == "Verified"
    assert verified["staging"]["verification"]["questions"]["version"]["status"] == "passed"
    assert verified["staging"]["diff"]["base_release_id"] is None
    response = web.post(approval)
    assert response.status_code == 200, response.text
    approved = web.get(path).json()
    assert approved == response.json() and approved["state"] == "Approved"
    assert approved["staging"]["approved_by"] == actor and approved["staging"]["approved_at"]
    assert approved["staging"] == {
        **verified["staging"],
        "approved_by": actor,
        "approved_at": approved["staging"]["approved_at"],
    }
    assert web.post(approval).status_code == 409
    login(web, "USER")
    assert web.get(path).status_code == 403
    denied = web.post(approval)
    assert denied.status_code == 403
    login(web)
    for attempt, status in [(response, "success"), (denied, "failure")]:
        event = web.get("admin/audit/" + attempt.headers["x-request-id"]).json()
        assert event["action"] == "approve_release" and event["target"] == release
        assert event["result"] == status and event["occurred_at"]
        if status == "success":
            assert event["actor"] == actor
    assert web.get(path).json() == approved


def test_verify_descriptor_must_match_job(owner: str, graph: Driver, tmp_path: Path) -> None:
    job = readback(owner, graph, tmp_path, document(tmp_path, 1, "Mẫu đối chiếu."))
    with psycopg.connect(owner) as db:
        db.execute(
            """UPDATE app.build_jobs SET staging=staging || '{"plan_hash":"wrong"}'
                   WHERE job_id=%s""",
            (job,),
        )
    assert worker.verify_release(worker_dsn(owner), tmp_path, decode, job, {"neo4j-green": graph})
    row = result(owner, job)
    assert row["state"] == "Failed" and row["report"]["errors"][0]["code"] == "plan_changed"


def test_unchecked_release_is_not_approvable(
    owner: str, graph: Driver, tmp_path: Path, web: TestClient
) -> None:
    job = readback(owner, graph, tmp_path, document(tmp_path, 1, "Văn bản thử."))
    assert worker.verify_release(worker_dsn(owner), tmp_path, decode, job, {"neo4j-green": graph})
    actor = login(web)
    with psycopg.connect(owner) as db:
        db.execute(
            """UPDATE app.build_jobs SET staging=jsonb_set(staging,
            '{verification,questions,version,status}', '"unchecked"') WHERE job_id=%s""",
            (job,),
        )
    release = result(owner, job)["release_id"]
    assert web.post(f"releases/{release}/approve").status_code == 409
    with psycopg.connect(owner) as db:
        assert db.execute("SELECT app.approve_release(%s,%s)", (release, actor)).fetchone() == (
            None,
        )


def test_approval_is_atomic(owner: str, graph: Driver, tmp_path: Path, web: TestClient) -> None:
    job = readback(owner, graph, tmp_path, document(tmp_path, 1, "Hồ sơ."))
    dsn = worker_dsn(owner)
    assert worker.verify_release(dsn, tmp_path, decode, job, {"neo4j-green": graph})
    login(web, "USER")
    path = f"releases/jobs/{job}"
    release = result(owner, job)["release_id"]
    approval = f"releases/{release}/approve"
    assert web.post(approval).status_code == 403
    actor = login(web)
    assert web.post(f"releases/{uuid4()}/approve").status_code == 404
    before = web.get(path).json()
    assert before["state"] == "Verified"
    with psycopg.connect(dsn, autocommit=True) as builder:
        for sql, params in [
            ("UPDATE app.build_jobs SET state='Approved' WHERE job_id=%s", (job,)),
            ("UPDATE app.build_jobs SET staging=NULL WHERE job_id=%s", (job,)),
            ("SELECT app.approve_release(%s,%s)", (release, actor)),
        ]:
            with pytest.raises(psycopg.errors.InsufficientPrivilege):
                builder.execute(sql, params)
    with psycopg.connect(owner, autocommit=True) as db:
        db.execute("""ALTER TABLE app.audit_log ADD CONSTRAINT reject_approval
                       CHECK (action!='approve_release' OR result!='success') NOT VALID""")
        try:
            failed = web.post(approval)
            assert failed.status_code == 500
            assert web.get(path).json() == before
            assert (
                web.get("admin/audit/" + failed.headers["x-request-id"]).json()["result"]
                == "failure"
            )
        finally:
            db.execute("ALTER TABLE app.audit_log DROP CONSTRAINT reject_approval")
    with ThreadPoolExecutor(2) as pool:
        responses = list(pool.map(web.post, [approval, approval]))
    assert sorted(r.status_code for r in responses) == [200, 409]
    assert web.get(path).json() == next(r.json() for r in responses if r.status_code == 200)


def test_approval_waits_for_target_reassignment(
    owner: str, graph: Driver, tmp_path: Path, web: TestClient
) -> None:
    job = readback(owner, graph, tmp_path, document(tmp_path, 1, "Hồ sơ."))
    assert worker.verify_release(worker_dsn(owner), tmp_path, decode, job, {"neo4j-green": graph})
    login(web, "LEGAL_OFFICER")
    approval = f"releases/{result(owner, job)['release_id']}/approve"
    # A new build reassigns the target in a transaction that has not committed yet.
    with psycopg.connect(owner) as build, ThreadPoolExecutor(1) as pool:
        build.execute("UPDATE app.graph_targets SET job_id=NULL WHERE job_id=%s", (job,))
        pending = pool.submit(web.post, approval)
        with psycopg.connect(owner, autocommit=True) as probe:
            for _ in range(100):
                if (
                    pending.done()
                    or probe.execute("SELECT 1 FROM pg_locks WHERE NOT granted").fetchone()
                ):
                    break
                sleep(0.1)
        build.commit()
        assert pending.result().status_code == 409
    assert result(owner, job)["state"] == "Verified"


def test_verify_missing_baseline_preserves_active(
    owner: str, graph: Driver, tmp_path: Path, web: TestClient
) -> None:
    job = submit(owner, tmp_path, [document(tmp_path, 1, "Chưa có manifest mốc.")])
    old = result(owner, job)
    with psycopg.connect(owner) as db:
        active = db.execute(
            "SELECT active_target,active_release FROM app.build_settings"
        ).fetchone()
    assert active and active[0] == "neo4j-blue"
    targets = {"neo4j-green": graph}
    dsn = worker_dsn(owner)
    assert worker.stage(dsn, tmp_path, decode, job, targets, Embeddings())
    assert worker.verify_release(dsn, tmp_path, decode, job, targets)
    login(web, "LEGAL_OFFICER")
    failed = web.get(f"releases/jobs/{job}").json()
    assert (
        failed["state"] == "Failed" and failed["report"]["errors"][0]["code"] == "missing_baseline"
    )
    assert web.post(f"releases/{old['release_id']}/approve").status_code == 409
    with psycopg.connect(owner) as db:
        assert (
            db.execute("SELECT active_target,active_release FROM app.build_settings").fetchone()
            == active
        )


def test_verify_basis_requires_correct_validity(owner: str, graph: Driver, tmp_path: Path) -> None:
    doc = document(tmp_path, 1, "Căn cứ thử.")
    doc["relations"] = [relation("Căn cứ", target="D2")]
    job = readback(owner, graph, tmp_path, doc, document(tmp_path, 2, "Văn bản gốc."))
    graph.execute_query(
        "MATCH (b:LegalDocument {number:'TEST/2'}) SET b.effective_from='2027-01-01'"
    )
    assert worker.verify_release(worker_dsn(owner), tmp_path, decode, job, {"neo4j-green": graph})
    row = result(owner, job)
    assert row["state"] == "Failed"
    assert row["staging"]["verification"]["questions"]["bases"]["status"] == "failed"


def test_required_check_cannot_be_skipped(monkeypatch: pytest.MonkeyPatch) -> None:
    from typing import cast

    from ctu_assistant.builder import verify
    from ctu_assistant.graph.queries import QUERIES

    monkeypatch.setattr(verify, "read", lambda *a, **kw: [])
    checks = verify.questions(cast(Driver, object()), GraphPlan())
    assert checks["version"]["status"] == "failed"
    assert checks["comparison"]["status"] == "not_applicable"
    monkeypatch.delitem(QUERIES, "version")
    assert verify.questions(cast(Driver, object()), GraphPlan())["version"]["status"] == "failed"
