"""Only Builder writes to a staging driver supplied by the worker."""

import json
import math
from collections.abc import Callable
from itertools import batched
from pathlib import Path

from neo4j import Driver, Session

from ctu_assistant import files, registry
from ctu_assistant.models import EmbeddingPort, EmbeddingProfile

from .plan import BuildError, GraphPlan, digest

SCHEMA = {
    "schema_version": "trial-2",
    "labels": [
        "Organization",
        "Subject",
        "ApplicabilityCondition",
        "Function",
        "Topic",
        "LegalDocument",
        "LegalUnit",
        "LegalUnitVersion",
        "LegalEffect",
        "TransitionRule",
        "SourceFragment",
        "SourceFile",
        "Procedure",
        "ProcedureStep",
        "Form",
        "ExternalReference",
        "PrecedenceRule",
    ],
    "relationships": [
        "ISSUED_BY",
        "APPLIES_TO",
        "BELONGS_TO",
        "HAS_CONDITION",
        "HAS_FUNCTION",
        "HAS_TOPIC",
        "HAS_PRECEDENCE_RULE",
        "DELEGATED_BY",
        "COMPLEMENTS",
        "RENAMED_TO",
        "SPLIT_FROM",
        "MERGED_INTO",
        "HAS_UNIT",
        "HAS_CHILD",
        "HAS_VERSION",
        "PRODUCES",
        "TERMINATES",
        "AMENDS",
        "SUPPLEMENTS",
        "REPLACES",
        "REPEALS",
        "SOURCED_FROM",
        "IN_FILE",
        "ATTACHED_TO",
        "ISSUES_FORM",
        "APPEARS_IN",
        "USES_FORM",
        "REQUIRES_FORM",
        "HAS_STEP",
        "RESPONSIBLE_FOR",
        "BASED_ON",
        "CITES",
        "UNCLASSIFIED",
        "GUIDES",
        "CONSOLIDATES",
        "HAS_TRANSITION",
        "CONTINUES",
        "CAUSES",
        "TARGETS",
        "PROMULGATES",
        "EFFECTIVE_BY",
    ],
    "constraints": ["entity_id"],
    "analyzer": "standard-no-stop-words",
    "vector": "unit_vector:LegalUnitVersion.embedding:cosine",
    "fulltext": "unit_text:LegalUnitVersion.text",
}


def describe(
    graph: GraphPlan, manifest: str, version: str, profile: EmbeddingProfile
) -> dict[str, object]:
    fingerprint = digest(SCHEMA)
    return {
        **SCHEMA,
        "schema_fingerprint": fingerprint,
        "manifest_hash": manifest,
        "builder_version": "trial-3",
        "nodes": len(graph.nodes),
        "edges": len(graph.edges),
        "embedding": profile.model_dump(),
        "plan_hash": digest([version, fingerprint, manifest, profile.model_dump()]),
    }


def valid(vector: object, dimension: int) -> bool:
    return (
        isinstance(vector, list)
        and len(vector) == dimension
        and all(type(v) in (float, int) and math.isfinite(v) for v in vector)
        and any(vector)
    )


def embed(db: registry.DB, root: Path, graph: GraphPlan, port: EmbeddingPort) -> tuple[int, int]:
    """Return distinct vectors newly embedded and reused from the cache."""
    pending: dict[str, str] = {}
    vectors: dict[str, list[float]] = {}
    for node in graph.nodes.values():
        if node["label"] != "LegalUnitVersion":
            continue
        props = node["props"]
        key = digest([digest(props["text"]), port.profile.model_dump()])
        props["vector_key"] = key
        if key in vectors or key in pending:
            continue
        row = db.execute(
            "SELECT file_hash FROM app.vector_cache WHERE cache_key=%s", (key,)
        ).fetchone()
        if row:
            try:
                cached = json.loads(files.read(root, row["file_hash"]))
                if valid(cached, port.profile.dimension):
                    vectors[key] = cached
                    continue
            except (OSError, ValueError):
                pass
        pending[key] = props["text"]
    for keys in batched(pending, 64):
        try:
            batch = port.embed([pending[key] for key in keys])
        except Exception as exc:
            raise BuildError("embedding_unavailable", field="embedding") from exc
        if (
            not isinstance(batch, list)
            or len(batch) != len(keys)
            or not all(valid(v, port.profile.dimension) for v in batch)
        ):
            raise BuildError("invalid_vector", field="embedding")
        for key, vector in zip(keys, batch, strict=True):
            vectors[key] = vector
            file_hash = files.store(root, json.dumps(vector).encode())
            db.execute(
                """INSERT INTO app.vector_cache VALUES (%s,%s)
                   ON CONFLICT (cache_key) DO UPDATE SET file_hash=EXCLUDED.file_hash""",
                (key, file_hash),
            )
    for node in graph.nodes.values():
        if node["label"] == "LegalUnitVersion":
            props = node["props"]
            props["embedding"] = vectors[props["vector_key"]]
    return len(pending), len(vectors) - len(pending)


def write_batches(
    session: Session, query: str, rows: list[dict[str, object]], guard: Callable[[], None]
) -> None:
    for batch in batched(rows, 128):
        with session.begin_transaction(timeout=30) as tx:
            result = tx.run(query, rows=list(batch)).single(strict=True)
            if result["total"] != len(batch):
                raise BuildError("incomplete_batch", field="staging")
            guard()
            tx.commit()


def preflight(driver: Driver, expected: str) -> None:
    with driver.session(database="neo4j") as session:
        actual = session.run("CALL db.info() YIELD id RETURN id").single(strict=True)["id"]
        if actual != expected:
            raise BuildError("wrong_database", field="target")


def write(
    driver: Driver,
    plan: GraphPlan,
    provenance: dict[str, str],
    dimension: int,
    guard: Callable[[], None],
) -> dict[str, str]:
    with driver.session(database="neo4j") as session:
        guard()
        while session.run(
            "MATCH (n) WITH n LIMIT $size DETACH DELETE n RETURN count(*)", size=128
        ).single(strict=True)[0]:
            guard()
        guard()
        session.run("DROP CONSTRAINT entity_id IF EXISTS").consume()
        session.run("DROP INDEX unit_text IF EXISTS").consume()
        session.run("CREATE CONSTRAINT entity_id FOR (n:Entity) REQUIRE n.id IS UNIQUE").consume()
        session.run(
            """
            CREATE FULLTEXT INDEX unit_text FOR (n:LegalUnitVersion) ON EACH [n.text]
            OPTIONS {indexConfig: {`fulltext.analyzer`: $analyzer}}
        """,
            analyzer=SCHEMA["analyzer"],
        ).consume()
        session.run("DROP INDEX unit_vector IF EXISTS").consume()
        session.run(
            """
            CREATE VECTOR INDEX unit_vector FOR (n:LegalUnitVersion) ON n.embedding
            OPTIONS {indexConfig: {`vector.dimensions`: $dim, `vector.similarity_function`: 'cosine'}}
        """,
            dim=dimension,
        ).consume()
        guard()
        nodes = list(plan.nodes.values())
        for label in sorted({n["label"] for n in nodes}):
            if label not in SCHEMA["labels"]:
                raise BuildError("unknown_label")
            write_batches(
                session,
                f"""
                UNWIND $rows AS row
                MERGE (n:Entity:{label} {{id: row.id}})
                SET n += row.props, n += row.provenance RETURN count(n) AS total
            """,
                [{**n, "provenance": provenance} for n in nodes if n["label"] == label],
                guard,
            )
        ids = session.run("MATCH (n) RETURN n.id").value()
        if len(ids) != len(plan.nodes) or set(ids) != plan.nodes.keys():
            raise BuildError("node_readback", field="staging")
        edges = list(plan.edges.values())
        for kind in sorted({e["kind"] for e in edges}):
            if kind not in SCHEMA["relationships"]:
                raise BuildError("unknown_relationship")
            write_batches(
                session,
                f"""
                UNWIND $rows AS row
                MATCH (a:Entity {{id: row.start}}), (b:Entity {{id: row.end}})
                MERGE (a)-[r:{kind} {{id: row.id}}]->(b)
                SET r += row.props, r += row.provenance RETURN count(r) AS total
            """,
                [{**e, "provenance": provenance} for e in edges if e["kind"] == kind],
                guard,
            )
        session.run("CALL db.awaitIndexes(30)").consume()
        return {r["name"]: r["state"] for r in session.run("SHOW INDEXES YIELD name,state")}
