import json
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
from secrets import token_urlsafe
from threading import Event
from typing import Any
from uuid import UUID

import psycopg
import pytest
from fakes.embedding import Embeddings
from fixtures.builder import prepare, record, worker_dsn
from fixtures.intake import decode
from neo4j import Driver
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from testcontainers.community.neo4j import Neo4jContainer

from ctu_assistant import registry, worker
from ctu_assistant.builder import writer
from ctu_assistant.builder.plan import BuildError, GraphPlan


@pytest.fixture(scope="module")
def graph() -> Iterator[Driver]:
    container = Neo4jContainer("neo4j:5.26-community", password="ctu" + token_urlsafe(24))
    container.with_env("NEO4J_server_memory_heap_max__size", "512m")
    container.with_env("NEO4J_server_memory_pagecache_size", "128m")
    with container, container.get_driver() as driver:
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
