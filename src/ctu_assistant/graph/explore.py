"""Bounded, read-only neighborhoods on the driver chosen by the release registry."""

from collections.abc import Mapping
from typing import Any

from neo4j import READ_ACCESS, Driver
from neo4j.exceptions import DriverError, Neo4jError

from .schema import LINKS, NODES

FIELDS = sorted({key for keys in NODES.values() for key in keys.split()})
VISIBLE = "NOT ({0}:LegalUnitVersion OR {0}:SourceFragment OR {0}:SourceFile)"

# A locked, verified database holds exactly one release. Use Neo4j's count store.
SUMMARY = """
MATCH (sample:Entity)
WITH sample LIMIT 1
WHERE sample.release_id=$release
RETURN COUNT { (:Entity) } AS nodes, COUNT { ()-[]->() } AS edges,
       COUNT { (:LegalDocument) } AS documents, COUNT { (:LegalUnit) } AS units,
       COUNT { (:LegalUnitVersion) } AS versions
"""
# Only allow display fields, never vectors or internal provenance.
CARD = """{id:n.id, label:head([l IN labels(n) WHERE l <> 'Entity']),
    title:coalesce(n.label,n.location,n.number,n.name,n.source_label,n.document_number,
          CASE WHEN n:LegalUnit THEN head([(n)-[:HAS_VERSION]->(original)<-[:PRODUCES]-(:LegalDocument) | original.label]) END,
          n.rule_id,n.key,left(n.text,80),n.before,left(n.sha256,12)),
    subtitle:coalesce(n.title,left(n.text,100),n.kind,n.type),
    since:n.effective_from, page:n.page,
    owner:CASE WHEN n:LegalUnit THEN head([(n)<-[:HAS_UNIT]-(d) | d.number])
               WHEN n:SourceFragment THEN head([(n)<-[:SOURCED_FROM]-(d:LegalDocument) | d.number]) END}"""


def search(label: str, kind: str, file: str, q: str, simple: bool) -> str:
    # Only identifiers from the Builder vocabulary can enter the query.
    if (label and label not in NODES) or (kind and kind not in LINKS):
        raise ValueError
    if not (label or kind or q):
        label = "LegalDocument"
    if file:
        match = """MATCH (f:SourceFile {sha256:$file})<-[:IN_FILE*0..1]-()
                     <-[:SOURCED_FROM*0..1]-(n) WITH DISTINCT n"""
    else:
        match = "MATCH (n:" + (label or "Entity") + ")"
    where = ["n.release_id=$release"]
    if file and label:
        where.append("n:" + label)
    if simple:
        where.append(VISIBLE.format("n"))
    if kind:
        other = " WHERE " + VISIBLE.format("m") if simple else ""
        where.append(f"EXISTS {{ MATCH (n)-[:{kind}]-(m){other} }}")
    if q:
        where.append("""(any(v IN [n.title,n.number,n.label,n.location,n.name,n.text,n.source_label]
            WHERE toLower(toString(v)) CONTAINS toLower($q)) OR (n:LegalUnit AND EXISTS {
              MATCH (n)-[:HAS_VERSION]->(v)
              WHERE (toLower(v.label) CONTAINS toLower($q) OR toLower(v.text) CONTAINS toLower($q))
                AND ($file='' OR EXISTS { MATCH (v)-[:SOURCED_FROM]->()-[:IN_FILE]->({sha256:$file}) })
            }))""")
    return (
        match
        + " WHERE "
        + " AND ".join(where)
        + """
    WITH n ORDER BY CASE WHEN n:LegalDocument THEN 0 WHEN n:LegalUnit THEN 1 ELSE 2 END,
      n.number,n.label,n.id SKIP $skip LIMIT 13 RETURN """
        + CARD
        + " AS item"
    )


CENTER = (
    """
MATCH (n:Entity {id:$focus,release_id:$release})
WHERE NOT $simple OR """
    + VISIBLE.format("n")
    + """
OPTIONAL MATCH (n)-[:SOURCED_FROM*0..1]->(s:SourceFragment)-[:IN_FILE]->(f:SourceFile)
OPTIONAL MATCH (n:LegalUnit)-[:HAS_VERSION]->(v)-[:SOURCED_FROM]->(s)
WITH n,s,f,v ORDER BY f.sha256=$file DESC,
 CASE WHEN n:LegalUnit AND $q<>'' AND (toLower(s.text) CONTAINS toLower($q)
     OR toLower(s.location) CONTAINS toLower($q)) THEN 0 ELSE 1 END,
 v.effective_from DESC,s.page,s.offset,f.sha256 LIMIT 1
RETURN """
    + CARD
    + """ AS item, [k IN $fields | n[k]] AS values,
 v{.text,.effective_from,.effective_to,.label} AS version,
 coalesce(f.sha256,n.sha256) AS file,s.page AS page,s.offset AS offset
"""
)
NEAR = (
    """
MATCH (c:Entity {id:$focus,release_id:$release})-[r]-(n:Entity)
WHERE r.release_id=$release AND n.release_id=$release AND ($kind='' OR type(r)=$kind)
 AND (NOT $simple OR """
    + VISIBLE.format("n")
    + """)
WITH n,r ORDER BY CASE type(r) WHEN 'HAS_UNIT' THEN 1 WHEN 'HAS_VERSION' THEN 1 WHEN 'ISSUED_BY' THEN 0 WHEN 'CAUSES' THEN 0
 WHEN 'SOURCED_FROM' THEN 3 ELSE 2 END, type(r),size(n.key),n.key,r.id SKIP $offset LIMIT 9
RETURN """
    + CARD
    + """ AS item, type(r) AS kind, startNode(r).id=$focus AS outgoing,
 r.source_label AS description"""
)


def prepare(driver: Driver, release: str) -> None:
    """Compile the initial view outside the first interactive read transaction."""
    with driver.session(database="neo4j", default_access_mode=READ_ACCESS) as session:
        for query in (SUMMARY, search("", "", "", "", True), CENTER, NEAR):
            session.run(
                "EXPLAIN " + query,
                release=release,
                focus="0" * 64,
                file="",
                q="",
                kind="",
                simple=True,
                skip=0,
                offset=0,
                fields=FIELDS,
            ).consume()


def browse(
    drivers: Mapping[str, Driver], target: str, database: str, **params: Any
) -> dict[str, Any]:
    driver = drivers.get(target)
    if not driver:
        raise ValueError
    try:
        with (
            driver.session(
                database="neo4j",
                default_access_mode=READ_ACCESS,
                # Optional fields may not exist until a release first uses their node type.
                notifications_disabled_classifications=["UNRECOGNIZED"],
            ) as session,
            session.begin_transaction(timeout=30) as tx,
        ):
            if tx.run("CALL db.info() YIELD id RETURN id").single(strict=True)[0] != database:
                raise ValueError
            totals = tx.run(SUMMARY, params).single()
            if not totals:
                raise ValueError
            hits = []
            if not params["focus"]:
                query = search(
                    params["label"], params["kind"], params["file"], params["q"], params["simple"]
                )
                hits = tx.run(query, params).value("item")
            result = {
                "totals": totals.data(),
                "hits": hits[:12],
                "more": len(hits) > 12,
                "edges": [],
                "center": None,
            }
            if hits:
                params["focus"] = hits[0]["id"]
            if not params["focus"]:
                return result
            row = tx.run(CENTER, params, fields=FIELDS).single()
            if not row:
                return result
            node = row["item"]
            node["props"] = {
                k: v
                for k, v in zip(FIELDS, row["values"], strict=True)
                if v is not None and k in NODES[node["label"]].split()
            }
            if row["version"]:
                node["props"].update({k: v for k, v in row["version"].items() if v is not None})
            edges = tx.run(NEAR, params).data()
            result.update(
                center=node,
                edges=edges[:8],
                more_edges=len(edges) > 8,
                origin=(row["file"], row["page"], row["offset"]),
            )
            return result
    except (DriverError, Neo4jError, OSError, KeyError) as exc:
        raise ValueError from exc
