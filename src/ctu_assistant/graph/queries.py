"""Registered read-only competency and retrieval queries."""

from typing import Any

from neo4j import READ_ACCESS, Driver, ManagedTransaction, RoutingControl, unit_of_work


def active(alias: str) -> str:
    return f"""($as_of IS NULL OR ({alias}.effective_from <= $as_of AND
             ({alias}.effective_to IS NULL OR $as_of < {alias}.effective_to)))"""


DOCUMENT = "($document IS NULL OR d.number=$document OR d.id=$document)"
TOPIC = "($topic IS NULL OR t.name=$topic)"
ORG = "($organization IS NULL OR o.key=$organization)"
UNIT = "($unit IS NULL OR u.key=$unit OR v.label=$unit)"
RULE = """
    MATCH (d:LegalDocument)-[:HAS_UNIT]->(u)-[:HAS_VERSION]->(v:LegalUnitVersion),
          (v)-[:HAS_TOPIC]->(t:Topic), (v)-[:APPLIES_TO]->(o:Organization),
          (v)-[:SOURCED_FROM]->(f:SourceFragment)
"""
QUERIES = {
    "version": f"""
        MATCH (d:LegalDocument)-[:HAS_UNIT]->(u)-[:HAS_VERSION]->(v:LegalUnitVersion),
              (v)-[:SOURCED_FROM]->(f:SourceFragment), (origin)-[:PRODUCES]->(v)
        WHERE {DOCUMENT} AND {UNIT} AND {active("v")}
        OPTIONAL MATCH (cause:LegalDocument)-[:CAUSES]->(origin)
        RETURN v.id AS version,v.text AS text,v.label AS location,f.id AS fragment,
               coalesce(cause.number,origin.number) AS creator,coalesce(cause.id,origin.id) AS creator_id
    """,
    "effects": f"""
        MATCH (e:LegalEffect)-[:TARGETS]->(target), (e)-[:SOURCED_FROM]->(f:SourceFragment)
        MATCH (d:LegalDocument)-[:HAS_UNIT*0..1]->(target)
        WHERE {DOCUMENT} AND {active("e")}
        OPTIONAL MATCH (cause:LegalDocument)-[:CAUSES]->(e)
        OPTIONAL MATCH (target)-[:HAS_VERSION]->(v)
        WHERE v.effective_from <= e.effective_from AND
              (v.effective_to IS NULL OR e.effective_from < v.effective_to)
        OPTIONAL MATCH (e)-[:TERMINATES]->(old)
        RETURN e.id AS effect,e.type AS type,e.scope AS scope,e.effective_from AS day,
               cause.number AS cause,d.number AS document,coalesce(old.label,v.label) AS location,
               f.id AS fragment, f.text AS source,coalesce(old.text,v.text) AS original
        ORDER BY day,effect
    """,
    "bases": f"""
        MATCH (d:LegalDocument)-[r:BASED_ON]->(basis:LegalDocument)
        WHERE {DOCUMENT}
        RETURN basis.number AS number,basis.id AS id,r.fragment AS fragment,
               CASE WHEN basis.effective_from IS NULL OR $as_of IS NULL THEN null
                    ELSE {active("basis")} AND NOT EXISTS {{
                        MATCH (e:LegalEffect)-[:TARGETS]->(basis)
                        WHERE {active("e")} AND
                         (e.type IN ['EXPIRE','REPEAL','REPLACE'] OR
                           (e.type='SUSPEND' AND NOT EXISTS {{
                               MATCH (resume:LegalEffect)-[:TARGETS]->(basis)
                               WHERE resume.type='RESUME' AND e.effective_from < resume.effective_from
                                     AND resume.effective_from <= $as_of
                           }}))
                    }} END AS active
    """,
    "application": RULE
    + f"""
        MATCH (v)-[:APPLIES_TO]->(s:Subject)
        WHERE {TOPIC} AND {ORG} AND {active("v")} AND {active("o")}
              AND ($subject IS NULL OR s.name=$subject)
              AND ($dimension IS NULL OR s.dimension=$dimension)
        OPTIONAL MATCH (v)-[:HAS_CONDITION]->(c:ApplicabilityCondition)
        RETURN DISTINCT v.id AS version,v.text AS text,c.text AS condition,f.id AS fragment,
               o.key AS organization,s.name AS subject,s.dimension AS dimension
    """,
    "responsibility": f"""
        MATCH (p:Procedure)-[:HAS_STEP]->(s:ProcedureStep)<-[:RESPONSIBLE_FOR]-(o:Organization),
              (s)-[:SOURCED_FROM]->(f:SourceFragment)
        WHERE ($procedure IS NULL OR p.key=$procedure) AND ($step IS NULL OR s.order=$step)
              AND {active("p")} AND {active("o")}
        RETURN p.key AS procedure,p.version AS version,s.order AS step,s.text AS text,
               o.key AS organization,o.name AS name,f.id AS fragment ORDER BY step
    """,
    "comparison": RULE
    + f"""
        WHERE {TOPIC} AND ({ORG} OR o.key=$general) AND {active("v")} AND {active("o")}
        RETURN o.key AS organization,d.number AS document,v.id AS version,v.text AS text,f.id AS fragment
    """,
    "transition": f"""
        MATCH (d:LegalDocument)-[:HAS_UNIT]->(u)-[:HAS_VERSION]->(v)<-[:CONTINUES]-(r:TransitionRule),
              (r)-[:SOURCED_FROM]->(f:SourceFragment)
        WHERE {DOCUMENT} AND {UNIT} AND {active("r")} AND ($event_date IS NULL OR $event_date<r.before)
        RETURN r.before AS before,v.id AS version,v.text AS text,f.text AS condition,f.id AS fragment
    """,
    "functions": f"""
        MATCH (o:Organization)-[:HAS_FUNCTION]->(fn:Function)-[:HAS_TOPIC]->(t:Topic),
              (fn)-[:SOURCED_FROM]->(f:SourceFragment)
        WHERE {TOPIC} AND {active("o")} AND {active("fn")}
        RETURN o.key AS organization,o.name AS name,fn.text AS text,f.id AS fragment
        ORDER BY organization
    """,
}

NOT_TERMINATED = """
    NOT EXISTS {
        MATCH (e:LegalEffect)-[:TARGETS]->(target)
        WHERE target IN [d, u]
          AND e.release_id = $release_id
          AND e.verification_status = 'VERIFIED'
          AND e.effective_from <= $as_of
          AND (e.effective_to IS NULL OR $as_of < e.effective_to)
          AND (
              e.type IN ['EXPIRE', 'REPEAL']
              OR (e.type = 'REPLACE' AND NOT EXISTS {
                  MATCH (e)-[:PRODUCES]->(replacement:LegalUnitVersion)<-[:HAS_VERSION]-(u)
                  WHERE replacement.release_id = $release_id
                    AND replacement.effective_from <= v.effective_from
              })
              OR (
                  e.type = 'SUSPEND'
                  AND NOT EXISTS {
                      MATCH (res:LegalEffect)-[:TARGETS]->(target)
                      WHERE res.release_id = $release_id
                        AND res.verification_status = 'VERIFIED'
                        AND res.type = 'RESUME'
                        AND e.effective_from < res.effective_from
                        AND res.effective_from <= $as_of
                  }
              )
          )
    }
"""

VERSION_ACTIVE = f"""
    ({active("d")}
     AND v.effective_from IS NOT NULL
     AND v.effective_from <= $as_of
     AND (v.effective_to IS NULL OR $as_of < v.effective_to)
     AND {NOT_TERMINATED})
"""

EVIDENCE_RETURN = """
    OPTIONAL MATCH (v)-[:SOURCED_FROM]->(f:SourceFragment)-[:IN_FILE]->(sf:SourceFile)
    WHERE f.release_id = $release_id AND sf.release_id = $release_id
    RETURN d.id AS doc_id,
           d.number AS doc_number,
           d.title AS doc_title,
           d.issuer AS doc_issuer,
           u.id AS unit_id,
           v.label AS unit_path,
           v.id AS version_id,
           v.effective_from AS valid_from,
           v.effective_to AS valid_to,
           v.text AS text,
           v.release_id AS release_id,
           f.id AS fragment_id,
           f.text AS fragment_text,
           f.page AS page,
           f.offset AS offset,
           f.length AS length,
           sf.sha256 AS source_sha256
"""


class ReleaseUnavailableError(Exception):
    """The selected instance does not serve the pinned release."""


RETRIEVAL_QUERIES = {
    "release": "MATCH (d:LegalDocument {release_id: $release_id}) RETURN 1 LIMIT 1",
    "exact_lookup": f"""
        MATCH (d:LegalDocument)-[:HAS_UNIT]->(u:LegalUnit)-[:HAS_VERSION]->(v:LegalUnitVersion)
        WHERE d.release_id = $release_id
          AND u.release_id = $release_id
          AND v.release_id = $release_id
          AND toLower(trim(coalesce(v.label, ''))) IN $unit_labels
          AND {VERSION_ACTIVE}
        OPTIONAL MATCH (prom:LegalDocument)-[:PROMULGATES]->(d)
        WHERE prom.release_id = $release_id
        WITH d, u, v, prom
        WHERE toLower(coalesce(d.number, '')) = $document_number
           OR (
               d.number IS NULL
               AND prom IS NOT NULL
               AND toLower(coalesce(prom.number, '')) = $document_number
           )
        {EVIDENCE_RETURN}
        ORDER BY v.effective_from DESC, v.id ASC
        LIMIT $limit
    """,
    "vector_search": """
        CALL db.index.vector.queryNodes('unit_vector', $top_k, $vector)
        YIELD node AS matched, score
        MATCH (d:LegalDocument)-[:HAS_UNIT]->(u:LegalUnit)-[:HAS_VERSION]->(matched)
        WHERE d.release_id = $release_id
          AND u.release_id = $release_id
          AND matched.release_id = $release_id
        RETURN u.id AS unit_id, matched.id AS matched_version_id, score
        ORDER BY score DESC, u.id ASC
    """,
    "read_unit_evidence": f"""
        MATCH (d:LegalDocument)-[:HAS_UNIT]->(u:LegalUnit)-[:HAS_VERSION]->(v:LegalUnitVersion)
        WHERE u.id IN $unit_ids
          AND d.release_id = $release_id
          AND u.release_id = $release_id
          AND v.release_id = $release_id
          AND {VERSION_ACTIVE}
        {EVIDENCE_RETURN}
        ORDER BY u.id ASC, v.effective_from DESC, v.id ASC
    """,
    "read_version_evidence": f"""
        MATCH (d:LegalDocument)-[:HAS_UNIT]->(u:LegalUnit)-[:HAS_VERSION]->(v:LegalUnitVersion)
        WHERE v.id IN $version_ids
          AND d.release_id = $release_id
          AND u.release_id = $release_id
          AND v.release_id = $release_id
        {EVIDENCE_RETURN},
           {VERSION_ACTIVE} AS active_at_as_of
        ORDER BY v.id ASC
    """,
}


def _run_read(
    driver: Driver,
    name: str,
    params: dict[str, Any],
    *,
    timeout: float = 10.0,
) -> list[dict[str, Any]]:
    cypher = RETRIEVAL_QUERIES[name]

    @unit_of_work(timeout=timeout)
    def _work(tx: ManagedTransaction) -> list[dict[str, Any]]:
        if not tx.run(RETRIEVAL_QUERIES["release"], release_id=params["release_id"]).single():
            raise ReleaseUnavailableError
        return [row.data() for row in tx.run(cypher, params)]

    with driver.session(database="neo4j", default_access_mode=READ_ACCESS) as session:
        return session.execute_read(_work)


def exact_lookup(
    driver: Driver,
    *,
    release_id: str,
    document_number: str,
    unit_labels: list[str],
    as_of: str,
    limit: int = 5,
    timeout: float = 10.0,
) -> list[dict[str, Any]]:
    return _run_read(
        driver,
        "exact_lookup",
        {
            "release_id": release_id,
            "document_number": document_number.strip().casefold(),
            "unit_labels": [label.strip().casefold() for label in unit_labels],
            "as_of": as_of,
            "limit": limit,
        },
        timeout=timeout,
    )


def vector_search(
    driver: Driver,
    *,
    release_id: str,
    vector: list[float],
    top_k: int = 5,
    timeout: float = 10.0,
) -> list[dict[str, Any]]:
    return _run_read(
        driver,
        "vector_search",
        {"release_id": release_id, "vector": vector, "top_k": top_k},
        timeout=timeout,
    )


def read_unit_evidence(
    driver: Driver,
    *,
    release_id: str,
    unit_ids: list[str],
    as_of: str,
    timeout: float = 10.0,
) -> list[dict[str, Any]]:
    if not unit_ids:
        return []
    return _run_read(
        driver,
        "read_unit_evidence",
        {"release_id": release_id, "unit_ids": unit_ids, "as_of": as_of},
        timeout=timeout,
    )


def read_version_evidence(
    driver: Driver,
    *,
    release_id: str,
    version_ids: list[str],
    as_of: str,
    timeout: float = 10.0,
) -> list[dict[str, Any]]:
    if not version_ids:
        return []
    return _run_read(
        driver,
        "read_version_evidence",
        {"release_id": release_id, "version_ids": version_ids, "as_of": as_of},
        timeout=timeout,
    )


def read(
    driver: Driver,
    name: str,
    *,
    as_of: str | None,
    document: str | None = None,
    unit: str | None = None,
    organization: str | None = None,
    topic: str | None = None,
    subject: str | None = None,
    dimension: str | None = None,
    procedure: str | None = None,
    step: int | None = None,
    general: str = "CTU",
    event_date: str | None = None,
    count_only: bool = False,
) -> list[dict[str, Any]]:
    query = QUERIES[name]
    if count_only:
        query = "CALL () { " + query + " } RETURN count(*) AS total"
    result = driver.execute_query(
        query,
        parameters_={
            "as_of": as_of,
            "document": document,
            "unit": unit,
            "organization": organization,
            "topic": topic,
            "subject": subject,
            "dimension": dimension,
            "procedure": procedure,
            "step": step,
            "general": general,
            "event_date": event_date,
        },
        database_="neo4j",
        routing_=RoutingControl.READ,
    )
    return [row.data() for row in result.records]
