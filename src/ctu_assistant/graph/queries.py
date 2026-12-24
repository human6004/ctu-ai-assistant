"""Registered read-only competency queries. Null filters scan staging for Builder counts."""

from typing import Any

from neo4j import Driver, RoutingControl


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
