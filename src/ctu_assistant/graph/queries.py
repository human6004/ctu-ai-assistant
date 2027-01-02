"""Registered read-only competency and retrieval queries."""

from collections.abc import Sequence
from typing import Any

from neo4j import READ_ACCESS, Driver, ManagedTransaction, RoutingControl, unit_of_work

TRAVERSAL_ALLOWLIST_VERSION = "1"
TRAVERSAL_ALLOWLIST: frozenset[str] = frozenset(
    {
        "CITES",
        "BASED_ON",
        "GUIDES",
        "PROMULGATES",
        "EFFECT_TARGET",
    }
)
DEFAULT_TRAVERSAL_RELATIONS: tuple[str, ...] = (
    "CITES",
    "BASED_ON",
    "GUIDES",
    "PROMULGATES",
    "EFFECT_TARGET",
)


def active(alias: str) -> str:
    return f"""($as_of IS NULL OR ({alias}.effective_from <= $as_of AND
             ({alias}.effective_to IS NULL OR $as_of < {alias}.effective_to)))"""


DOCUMENT = "($document IS NULL OR d.number=$document OR d.id=$document)"
TOPIC = "($topic IS NULL OR t.name=$topic)"
ORG = "($organization IS NULL OR o.key=$organization)"
UNIT = "($unit IS NULL OR u.key=$unit OR v.label=$unit)"
RULE = """
    MATCH (d:LegalDocument)-[:HAS_UNIT]->(u)-[:HAS_VERSION]->(v:LegalUnitVersion),
          (v)-[:APPLIES_TO]->(o:Organization),
          (v)-[:SOURCED_FROM]->(f:SourceFragment)
    OPTIONAL MATCH (v)-[:HAS_TOPIC]->(t:Topic)
    WITH d,u,v,o,f,t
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
                        WHERE e.verification_status = 'VERIFIED' AND {active("e")} AND
                         (e.type IN ['EXPIRE','REPEAL','REPLACE'] OR
                           (e.type='SUSPEND' AND NOT EXISTS {{
                               MATCH (resume:LegalEffect)-[:TARGETS]->(basis)
                               WHERE resume.verification_status = 'VERIFIED'
                                     AND resume.type='RESUME' AND e.effective_from < resume.effective_from
                                     AND resume.effective_from <= $as_of
                           }}))
                    }} END AS active
    """,
    "application": RULE
    + f"""
        MATCH (v)-[:APPLIES_TO]->(s:Subject)
        WHERE {TOPIC} AND {ORG} AND {active("v")} AND (o.aliases IS NOT NULL OR {active("o")})
              AND ($subject IS NULL OR s.name=$subject)
              AND ($dimension IS NULL OR s.dimension=$dimension)
        OPTIONAL MATCH (v)-[:HAS_CONDITION]->(c:ApplicabilityCondition)
        RETURN DISTINCT v.id AS version,v.text AS text,coalesce(v.condition,c.text) AS condition,f.id AS fragment,
               o.key AS organization,s.name AS subject,s.dimension AS dimension
    """,
    "responsibility": f"""
        MATCH (p:Procedure)-[:HAS_STEP]->(s:ProcedureStep)<-[:RESPONSIBLE_FOR]-(o:Organization),
              (s)-[:SOURCED_FROM]->(f:SourceFragment)
        WHERE ($procedure IS NULL OR p.key=$procedure) AND ($step IS NULL OR s.order=$step)
              AND {active("p")} AND (o.aliases IS NOT NULL OR {active("o")})
        RETURN p.key AS procedure,p.version AS version,s.order AS step,s.text AS text,
               o.key AS organization,o.name AS name,f.id AS fragment ORDER BY step
    """,
    "comparison": RULE
    + f"""
        WHERE {TOPIC} AND ({ORG} OR o.key=$general) AND {active("v")} AND (o.aliases IS NOT NULL OR {active("o")})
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
        WHERE {TOPIC} AND (o.aliases IS NOT NULL OR {active("o")}) AND {active("fn")}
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

PARENT_VERSIONS = """
    OPTIONAL MATCH (p1:LegalUnit)-[:HAS_CHILD]->(u)
    WHERE p1.release_id = $release_id
    OPTIONAL MATCH (p1)-[:HAS_VERSION]->(p1v:LegalUnitVersion)
    WHERE p1v.release_id = $release_id
      AND p1v.effective_from <= $as_of
      AND (p1v.effective_to IS NULL OR $as_of < p1v.effective_to)
    OPTIONAL MATCH (p2:LegalUnit)-[:HAS_CHILD]->(p1)
    WHERE p2.release_id = $release_id
    OPTIONAL MATCH (p2)-[:HAS_VERSION]->(p2v:LegalUnitVersion)
    WHERE p2v.release_id = $release_id
      AND p2v.effective_from <= $as_of
      AND (p2v.effective_to IS NULL OR $as_of < p2v.effective_to)
    OPTIONAL MATCH (p3:LegalUnit)-[:HAS_CHILD]->(p2)
    WHERE p3.release_id = $release_id
    OPTIONAL MATCH (p3)-[:HAS_VERSION]->(p3v:LegalUnitVersion)
    WHERE p3v.release_id = $release_id
      AND p3v.effective_from <= $as_of
      AND (p3v.effective_to IS NULL OR $as_of < p3v.effective_to)
"""

EVIDENCE_RETURN = (
    """
    OPTIONAL MATCH (v)-[:SOURCED_FROM]->(f:SourceFragment)-[:IN_FILE]->(sf:SourceFile)
    WHERE f.release_id = $release_id AND sf.release_id = $release_id
"""
    + PARENT_VERSIONS
    + """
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
           sf.sha256 AS source_sha256,
           [(b:LegalDocument)-[:CAUSES]->(:LegalEffect)-[:PRODUCES]->(v)
            WHERE b.release_id=$release_id | b.number][0] AS changed_by,
           p1.kind AS parent_kind,
           p1v.label AS parent_label,
           p1v.text AS parent_text,
           p2.kind AS grandparent_kind,
           p2v.label AS grandparent_label,
           p2v.text AS grandparent_text,
           p3.kind AS great_grandparent_kind,
           p3v.label AS great_grandparent_label,
           p3v.text AS great_grandparent_text
"""
)


class ReleaseUnavailableError(Exception):
    """The selected instance does not serve the pinned release."""


RETRIEVAL_QUERIES = {
    "assignments": f"""
        CALL () {{
        MATCH (o:Organization)-[r:HAS_FUNCTION]->(a:Function)-[:HAS_TOPIC]->(t:Topic),
              (a)-[:SOURCED_FROM]->(f:SourceFragment)<-[:SOURCED_FROM]-(v:LegalUnitVersion)<-[:HAS_VERSION]-(u:LegalUnit)
        WHERE $step IS NULL AND all(n IN [u,o,a,t,f,v] WHERE n.release_id = $release_id)
          AND r.fragment = f.id AND (o.aliases IS NOT NULL OR {active("o")}) AND {active("a")}
          AND (v.id IN $cited OR $question CONTAINS toLower(t.name))
        RETURN DISTINCT o.key AS org_id, o.name AS name, t.name AS topic, a.text AS assignment,
               u.id AS unit_id, v.id AS version_id, f.id AS fragment_id
        UNION
        MATCH (o:Organization)-[r:RESPONSIBLE_FOR]->(s:ProcedureStep)<-[:HAS_STEP]-(p:Procedure),
              (s)-[:SOURCED_FROM]->(f:SourceFragment)<-[:SOURCED_FROM]-(v:LegalUnitVersion)<-[:HAS_VERSION]-(u:LegalUnit)
        WHERE all(n IN [u,o,s,p,f,v] WHERE n.release_id = $release_id)
          AND r.fragment = f.id AND (o.aliases IS NOT NULL OR {active("o")}) AND {active("p")}
          AND (v.id IN $cited OR $question CONTAINS toLower(p.key))
          AND ($step IS NULL OR s.order = $step)
        RETURN DISTINCT o.key AS org_id, o.name AS name, p.key AS topic, s.text AS assignment,
               u.id AS unit_id, v.id AS version_id, f.id AS fragment_id
        }}
        RETURN * ORDER BY org_id, unit_id, version_id, fragment_id, topic, assignment, name
        LIMIT $limit
    """,
    "release": "MATCH (d:LegalDocument {release_id: $release_id}) RETURN 1 LIMIT 1",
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
    "exact_candidates": """
        MATCH (d:LegalDocument)-[:HAS_UNIT]->(u:LegalUnit)-[:HAS_VERSION]->(v:LegalUnitVersion)
        WHERE d.release_id = $release_id
          AND u.release_id = $release_id
          AND v.release_id = $release_id
        OPTIONAL MATCH (prom:LegalDocument)-[:PROMULGATES]->(d)
        WHERE prom.release_id = $release_id
        WITH d, u, v, prom,
             (size($document_numbers) > 0 AND (
                 toLower(coalesce(d.number, '')) IN $document_numbers
                 OR (
                     d.number IS NULL
                     AND prom IS NOT NULL
                     AND toLower(coalesce(prom.number, '')) IN $document_numbers
                 )
             )) AS doc_match,
             (size($unit_labels) > 0
              AND toLower(trim(coalesce(v.label, ''))) IN $unit_labels) AS label_match
        WHERE (size($document_numbers) > 0 AND size($unit_labels) > 0 AND doc_match AND label_match)
           OR (size($document_numbers) > 0 AND size($unit_labels) = 0 AND doc_match)
           OR (size($document_numbers) = 0 AND size($unit_labels) > 0 AND label_match)
        RETURN u.id AS unit_id,
               v.id AS matched_version_id,
               (CASE WHEN doc_match AND label_match THEN 2.0 ELSE 1.0 END) AS score
        ORDER BY score DESC, v.effective_from DESC, u.id ASC
        LIMIT $top_k
    """,
    "fulltext_search": """
        CALL db.index.fulltext.queryNodes('unit_text', $query)
        YIELD node AS matched, score
        MATCH (d:LegalDocument)-[:HAS_UNIT]->(u:LegalUnit)-[:HAS_VERSION]->(matched)
        WHERE d.release_id = $release_id
          AND u.release_id = $release_id
          AND matched.release_id = $release_id
        RETURN u.id AS unit_id, matched.id AS matched_version_id, score
        ORDER BY score DESC, u.id ASC
        LIMIT $top_k
    """,
    "traverse_one_hop": """
        MATCH (seed_d:LegalDocument)-[:HAS_UNIT]->(seed_u:LegalUnit)
        WHERE seed_u.id IN $seed_unit_ids
          AND seed_d.release_id = $release_id
          AND seed_u.release_id = $release_id
        CALL (seed_d, seed_u) {
            MATCH (seed_u)-[:HAS_VERSION]->(sv:LegalUnitVersion)-[r:CITES]->(tu:LegalUnit)
            WHERE 'CITES' IN $relations
              AND sv.release_id = $release_id
              AND r.release_id = $release_id
              AND tu.release_id = $release_id
            RETURN tu AS target_u, 'CITES' AS rel_type, 3.0 AS priority
            UNION
            MATCH (seed_d)-[r:CITES]->(td:LegalDocument)-[:HAS_UNIT]->(tu:LegalUnit)
            WHERE 'CITES' IN $relations
              AND r.release_id = $release_id
              AND td.release_id = $release_id
              AND tu.release_id = $release_id
            RETURN tu AS target_u, 'CITES' AS rel_type, 2.0 AS priority
            UNION
            MATCH (seed_d)-[r:BASED_ON]->(td:LegalDocument)-[:HAS_UNIT]->(tu:LegalUnit)
            WHERE 'BASED_ON' IN $relations
              AND r.release_id = $release_id
              AND td.release_id = $release_id
              AND tu.release_id = $release_id
            RETURN tu AS target_u, 'BASED_ON' AS rel_type, 1.5 AS priority
            UNION
            MATCH (seed_d)-[r:GUIDES]-(td:LegalDocument)-[:HAS_UNIT]->(tu:LegalUnit)
            WHERE 'GUIDES' IN $relations
              AND r.release_id = $release_id
              AND td.release_id = $release_id
              AND tu.release_id = $release_id
            RETURN tu AS target_u, 'GUIDES' AS rel_type, 1.5 AS priority
            UNION
            MATCH (seed_d)-[r:GUIDES]->(tu:LegalUnit)
            WHERE 'GUIDES' IN $relations
              AND r.release_id = $release_id
              AND tu.release_id = $release_id
            RETURN tu AS target_u, 'GUIDES' AS rel_type, 2.0 AS priority
            UNION
            MATCH (td:LegalDocument)-[r:GUIDES]->(seed_u)
            WHERE 'GUIDES' IN $relations
              AND r.release_id = $release_id
              AND td.release_id = $release_id
            MATCH (td)-[:HAS_UNIT]->(tu:LegalUnit)
            WHERE tu.release_id = $release_id
            RETURN tu AS target_u, 'GUIDES' AS rel_type, 1.5 AS priority
            UNION
            MATCH (seed_d)-[r:PROMULGATES]-(td:LegalDocument)-[:HAS_UNIT]->(tu:LegalUnit)
            WHERE 'PROMULGATES' IN $relations
              AND r.release_id = $release_id
              AND td.release_id = $release_id
              AND tu.release_id = $release_id
            RETURN tu AS target_u, 'PROMULGATES' AS rel_type, 1.5 AS priority
            UNION
            MATCH (e:LegalEffect {verification_status: 'VERIFIED'})-[:TARGETS]->(seed_u)
            WHERE 'EFFECT_TARGET' IN $relations
              AND e.release_id = $release_id
            MATCH (cd:LegalDocument)-[:CAUSES]->(e)
            WHERE cd.release_id = $release_id
            MATCH (cd)-[:HAS_UNIT]->(tu:LegalUnit)
            WHERE tu.release_id = $release_id
            RETURN tu AS target_u, 'EFFECT_TARGET' AS rel_type, 2.0 AS priority
            UNION
            MATCH (seed_d)-[:CAUSES]->(e:LegalEffect {verification_status: 'VERIFIED'})
                  -[:TARGETS]->(tu:LegalUnit)
            WHERE 'EFFECT_TARGET' IN $relations
              AND e.release_id = $release_id
              AND tu.release_id = $release_id
            RETURN tu AS target_u, 'EFFECT_TARGET' AS rel_type, 2.0 AS priority
            UNION
            MATCH (e:LegalEffect {verification_status: 'VERIFIED'})-[:TARGETS]->(seed_d)
            WHERE 'EFFECT_TARGET' IN $relations
              AND e.release_id = $release_id
            MATCH (cd:LegalDocument)-[:CAUSES]->(e)
            WHERE cd.release_id = $release_id
            MATCH (cd)-[:HAS_UNIT]->(tu:LegalUnit)
            WHERE tu.release_id = $release_id
            RETURN tu AS target_u, 'EFFECT_TARGET' AS rel_type, 1.5 AS priority
            UNION
            MATCH (seed_d)-[:CAUSES]->(e:LegalEffect {verification_status: 'VERIFIED'})
                  -[:TARGETS]->(td:LegalDocument)-[:HAS_UNIT]->(tu:LegalUnit)
            WHERE 'EFFECT_TARGET' IN $relations
              AND e.release_id = $release_id
              AND td.release_id = $release_id
              AND tu.release_id = $release_id
            RETURN tu AS target_u, 'EFFECT_TARGET' AS rel_type, 1.5 AS priority
        }
        WITH seed_u, target_u, rel_type, max(priority) AS score
        WHERE target_u.id <> seed_u.id
        WITH target_u, rel_type, score
        ORDER BY score DESC, rel_type ASC
        WITH target_u, collect(rel_type)[0] AS rel_type, max(score) AS score
        MATCH (target_u)-[:HAS_VERSION]->(tv:LegalUnitVersion)
        WHERE tv.release_id = $release_id
        WITH target_u, rel_type, score, tv
        ORDER BY score DESC, tv.effective_from DESC, target_u.id ASC
        WITH target_u, rel_type, score, collect(tv.id)[0] AS matched_version_id
        RETURN target_u.id AS unit_id,
               matched_version_id,
               rel_type,
               score
        ORDER BY score DESC, unit_id ASC
        LIMIT $limit
    """,
    "read_external_references": f"""
        MATCH (d:LegalDocument)-[:HAS_UNIT]->(u:LegalUnit)-[:HAS_VERSION]->(v:LegalUnitVersion)
              -[r:CITES]->(ref:ExternalReference)
        WHERE u.id IN $unit_ids
          AND d.release_id = $release_id
          AND u.release_id = $release_id
          AND v.release_id = $release_id
          AND r.release_id = $release_id
          AND ref.release_id = $release_id
          AND {VERSION_ACTIVE}
        OPTIONAL MATCH (prom:LegalDocument)-[:PROMULGATES]->(d)
        WHERE prom.release_id = $release_id
        RETURN d.id AS source_doc_id,
               coalesce(d.number, prom.number) AS source_doc_number,
               d.title AS source_doc_title,
               u.id AS source_unit_id,
               v.label AS source_unit_path,
               v.id AS source_version_id,
               ref.id AS ref_id,
               ref.status AS ref_status,
               ref.document_number AS target_doc_number,
               ref.document_title AS target_doc_title,
               ref.unit_location AS target_unit_location,
               ref.reference_text AS reference_text
        ORDER BY v.id ASC, ref.id ASC
    """,
    "exact_unit_candidates": """
        MATCH (d:LegalDocument)-[:HAS_UNIT]->(u:LegalUnit)-[:HAS_VERSION]->(v:LegalUnitVersion)
        WHERE d.release_id = $release_id
          AND u.release_id = $release_id
          AND v.release_id = $release_id
          AND toLower(trim(coalesce(v.label, ''))) IN $unit_labels
        OPTIONAL MATCH (prom:LegalDocument)-[:PROMULGATES]->(d)
        WHERE prom.release_id = $release_id
        WITH d, u, v, prom
        WHERE toLower(coalesce(d.number, '')) = $document_number
           OR (
               d.number IS NULL
               AND prom IS NOT NULL
               AND toLower(coalesce(prom.number, '')) = $document_number
           )
        WITH u,
             collect(DISTINCT v.id) AS matched_version_ids,
             max(CASE WHEN v.effective_from IS NOT NULL
                       AND v.effective_from <= $as_of
                       AND (v.effective_to IS NULL OR $as_of < v.effective_to)
                      THEN 1 ELSE 0 END) AS active_label_match
        RETURN u.id AS unit_id, matched_version_ids, active_label_match
        ORDER BY active_label_match DESC, u.id ASC
        LIMIT $limit
    """,
    "read_unit_temporal": """
        MATCH (d:LegalDocument)-[:HAS_UNIT]->(u:LegalUnit)
        WHERE (u.id IN $lookup.units OR (size($lookup.versions)>0 AND EXISTS {
            MATCH (u)-[:HAS_VERSION]->(requested:LegalUnitVersion)
            WHERE requested.id IN $lookup.versions AND requested.release_id = $release_id
        }))
          AND d.release_id = $release_id
          AND u.release_id = $release_id
        OPTIONAL MATCH (prom:LegalDocument)-[:PROMULGATES]->(d)
        WHERE prom.release_id = $release_id
    """
    + PARENT_VERSIONS
    + """
        WITH d, u, prom,
             p1.kind AS parent_kind, p1v.label AS parent_label, p1v.text AS parent_text,
             p2.kind AS grandparent_kind, p2v.label AS grandparent_label, p2v.text AS grandparent_text,
             p3.kind AS great_grandparent_kind, p3v.label AS great_grandparent_label, p3v.text AS great_grandparent_text
        CALL (u) {
            MATCH (u)-[:HAS_VERSION]->(v:LegalUnitVersion)
            WHERE v.release_id = $release_id
            OPTIONAL MATCH (v)-[:SOURCED_FROM]->(f:SourceFragment)-[:IN_FILE]->(sf:SourceFile)
            WHERE f.release_id = $release_id AND sf.release_id = $release_id
            RETURN collect({
                version_id: v.id,
                label: v.label,
                valid_from: v.effective_from,
                valid_to: v.effective_to,
                text: v.text,
                release_id: v.release_id,
                merged_unverified: coalesce(v.merged_unverified, false),
                fragment_id: f.id,
                fragment_text: f.text,
                page: f.page,
                offset: f.offset,
                length: f.length,
                source_sha256: sf.sha256,
                changed_by: [(b:LegalDocument)-[:CAUSES]->(:LegalEffect)-[:PRODUCES]->(v)
                    WHERE b.release_id=$release_id | b.number][0],
                application_pending: coalesce(v.application_pending, false),
                norm_aspect: v.norm_aspect,
                norm_value: v.norm_value,
                topic: [(v)-[:HAS_TOPIC]->(t:Topic) WHERE t.release_id = $release_id | t.name][0],
                subjects: [
                    (v)-[sr:APPLIES_TO]->(s:Subject)
                    WHERE s.release_id = $release_id AND sr.release_id = $release_id | {
                        dimension: s.dimension,
                        name: s.name,
                        fragment_id: sr.fragment,
                        verified: coalesce(s.verified, true)
                    }
                ],
                organizations: [
                    (v)-[orr:APPLIES_TO]->(o:Organization)
                    WHERE o.release_id = $release_id AND orr.release_id = $release_id | {
                        org_key: coalesce(o.key, o.id),
                        org_name: o.name,
                        effective_from: o.effective_from,
                        effective_to: o.effective_to,
                        fragment_id: orr.fragment,
                        verified: coalesce(o.verified, true),
                        is_general: coalesce(o.is_general, o.aliases IS NULL AND coalesce(o.key, '') = 'CTU')
                    }
                ],
                conditions: CASE WHEN v.condition IS NOT NULL THEN [{
                    condition_id:v.id, text:v.condition, fragment_id:f.id, verified:true,
                    expression_json:v.expression_json
                }] ELSE [
                    (v)-[cr:HAS_CONDITION]->(c:ApplicabilityCondition)
                    WHERE c.release_id = $release_id AND cr.release_id = $release_id | {
                        condition_id: c.id,
                        text: c.text,
                        fragment_id: cr.fragment,
                        verified: coalesce(c.verified, true),
                        expression_json: c.expression_json
                    }
                ] END,
                delegation: [
                    (v)-[dr:DELEGATED_BY]->(dv:LegalUnitVersion)
                    WHERE dr.release_id = $release_id AND dv.release_id = $release_id | {
                        version_id: dv.id,
                        fragment_id: dr.fragment,
                        verified: coalesce(dr.verified, false)
                    }
                ][0],
                complementary_version_ids: [
                    (v)-[cmr:COMPLEMENTS]-(cv:LegalUnitVersion)
                    WHERE cmr.release_id = $release_id AND cv.release_id = $release_id | cv.id
                ]
            }) AS versions
        }
        CALL (u, d, prom) {
            OPTIONAL MATCH (e:LegalEffect)-[:TARGETS]->(target)
            WHERE e.release_id = $release_id
              AND (target = u OR target = d OR (prom IS NOT NULL AND target = prom))
            OPTIONAL MATCH (e)-[:SOURCED_FROM]->(ef:SourceFragment)
            WHERE ef.release_id = $release_id
            OPTIONAL MATCH (cv:LegalUnitVersion)-[:SOURCED_FROM]->(ef)
            WHERE cv.release_id = $release_id
            WITH e, target, ef, collect(DISTINCT cv.id)[0] AS causing_version_id
            RETURN [item IN collect(
                CASE WHEN e IS NULL THEN NULL ELSE {
                    effect_id: e.id,
                    effect_type: e.type,
                    scope: e.scope,
                    effective_from: e.effective_from,
                    effective_to: e.effective_to,
                    verification_status: coalesce(e.verification_status, 'PENDING'),
                    target_kind: CASE WHEN target = u THEN 'UNIT'
                                      WHEN target = d THEN 'DOCUMENT'
                                      ELSE 'PROMULGATING_DOCUMENT' END,
                    has_source: ef IS NOT NULL,
                    terminates_version_ids: [
                        (e)-[:TERMINATES]->(tv:LegalUnitVersion)
                        WHERE tv.release_id = $release_id | tv.id
                    ],
                    produces_version_ids: [
                        (e)-[:PRODUCES]->(pv:LegalUnitVersion)
                        WHERE pv.release_id = $release_id | pv.id
                    ],
                    causing_version_id: causing_version_id
                } END
            ) WHERE item IS NOT NULL] AS effects
        }
        CALL (u) {
            OPTIONAL MATCH (u)-[:HAS_VERSION]->(ov:LegalUnitVersion)
                          <-[:CONTINUES]-(tr:TransitionRule)
                          <-[:HAS_TRANSITION]-(sv:LegalUnitVersion)
            WHERE ov.release_id = $release_id
              AND tr.release_id = $release_id
              AND sv.release_id = $release_id
            OPTIONAL MATCH (tr)-[:SOURCED_FROM]->(tf:SourceFragment)
            WHERE tf.release_id = $release_id
            RETURN [item IN collect(
                CASE WHEN tr IS NULL THEN NULL ELSE {
                    rule_id: tr.id,
                    continues_version_id: ov.id,
                    source_version_id: sv.id,
                    before: tr.before,
                    effective_from: tr.effective_from,
                    effective_to: tr.effective_to,
                    source_fragment_id: tf.id,
                    has_source: tf IS NOT NULL
                } END
            ) WHERE item IS NOT NULL] AS transitions
        }
        RETURN d.id AS doc_id,
               d.number AS doc_number,
               d.title AS doc_title,
               d.issuer AS doc_issuer,
               d.issued AS doc_issued,
               d.effective_from AS doc_effective_from,
               d.effective_to AS doc_effective_to,
               coalesce(d.audience, []) AS doc_audience,
               coalesce(d.document_class, 'ADMINISTRATIVE') AS doc_class,
               coalesce(d.issuer_level, 'UNIVERSITY') AS doc_issuer_level,
               coalesce(d.issuer_scope, 'CTU') AS doc_issuer_scope,
               coalesce(d.legal_rank, 0) AS doc_legal_rank,
               (coalesce(d.authority_verified, false) AND d.document_class IS NOT NULL
                AND d.issuer_level IS NOT NULL AND d.issuer_scope IS NOT NULL) AS doc_authority_verified,
               coalesce(d.basis, 'OWN') AS doc_basis,
               (prom IS NULL OR EXISTS {
                   MATCH (d)-[:EFFECTIVE_BY]->(:SourceFragment {release_id: $release_id})
               }) AS doc_has_effective_basis,
               prom.id AS prom_id,
               prom.number AS prom_number,
               prom.effective_from AS prom_effective_from,
               prom.effective_to AS prom_effective_to,
               u.id AS unit_id,
               parent_kind, parent_label, parent_text,
               grandparent_kind, grandparent_label, grandparent_text,
               great_grandparent_kind, great_grandparent_label, great_grandparent_text,
               versions,
               effects,
               transitions
        ORDER BY u.id ASC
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
    "read_release_organizations": """
        MATCH (o:Organization)
        WHERE o.release_id = $release_id AND o.key IS NOT NULL
        RETURN o.key AS org_key,
               o.name AS org_name, o.aliases AS aliases,
               o.effective_from AS effective_from,
               o.effective_to AS effective_to,
               coalesce(o.is_general, o.aliases IS NULL AND o.key = 'CTU') AS is_general,
               [
                   (o)-[b:BELONGS_TO]->(p:Organization)
                   WHERE b.release_id = $release_id AND NOT coalesce(b.administrative,false)
                     AND p.release_id = $release_id
                     AND p.key IS NOT NULL | p.key
               ] AS parents
        ORDER BY o.key ASC
    """,
    "read_precedence_rules": """
        MATCH (sv:LegalUnitVersion)-[r:HAS_PRECEDENCE_RULE]->(pr:PrecedenceRule)
        WHERE sv.release_id = $release_id
          AND r.release_id = $release_id
          AND pr.release_id = $release_id
        MATCH (pr)-[ps:SOURCED_FROM]->(f:SourceFragment)<-[vs:SOURCED_FROM]-(sv)
        WHERE f.release_id = $release_id AND f.id = r.fragment
          AND ps.release_id = $release_id AND vs.release_id = $release_id
        RETURN pr.rule_id AS rule_id,
               pr.version AS version,
               pr.release_id AS release_id,
               pr.strategy AS strategy,
               pr.topic AS topic,
               coalesce(pr.requires_delegation, false) AS requires_delegation,
               pr.description AS description,
               pr.effective_from AS effective_from,
               pr.effective_to AS effective_to,
               coalesce(pr.verification_status, 'PENDING') AS verification_status,
               sv.id AS source_version_id,
               f.id AS source_fragment_id
        ORDER BY pr.rule_id ASC, pr.version ASC
    """,
    "read_topic_siblings": """
        MATCH (d:LegalDocument)-[:HAS_UNIT]->(u:LegalUnit)-[:HAS_VERSION]->(v:LegalUnitVersion)
              -[:HAS_TOPIC]->(t:Topic)
        WHERE d.release_id = $release_id
          AND u.release_id = $release_id
          AND v.release_id = $release_id
          AND t.release_id = $release_id
          AND t.name IN $topics
          AND NOT u.id IN $exclude_unit_ids
        RETURN DISTINCT u.id AS unit_id
        ORDER BY u.id ASC
        LIMIT $limit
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


def assignments(
    driver: Driver,
    *,
    release_id: str,
    question: str,
    as_of: str,
    timeout: float,
    cited: Sequence[str],
    step: int | None,
    limit: int,
) -> list[dict[str, Any]]:
    return _run_read(
        driver,
        "assignments",
        {
            "release_id": release_id,
            "question": question,
            "as_of": as_of,
            "cited": list(cited),
            "step": step,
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


def exact_candidates(
    driver: Driver,
    *,
    release_id: str,
    document_numbers: Sequence[str],
    unit_labels: Sequence[str],
    top_k: int = 5,
    timeout: float = 10.0,
) -> list[dict[str, Any]]:
    docs = [d.strip().casefold() for d in document_numbers if d.strip()]
    labels = [label.strip().casefold() for label in unit_labels if label.strip()]
    if not docs and not labels:
        return []
    return _run_read(
        driver,
        "exact_candidates",
        {
            "release_id": release_id,
            "document_numbers": docs,
            "unit_labels": labels,
            "top_k": top_k,
        },
        timeout=timeout,
    )


def fulltext_search(
    driver: Driver,
    *,
    release_id: str,
    query: str,
    top_k: int = 5,
    timeout: float = 10.0,
) -> list[dict[str, Any]]:
    cleaned = query.strip()
    if not cleaned:
        return []
    return _run_read(
        driver,
        "fulltext_search",
        {"release_id": release_id, "query": cleaned, "top_k": top_k},
        timeout=timeout,
    )


def traverse_one_hop(
    driver: Driver,
    *,
    release_id: str,
    seed_unit_ids: Sequence[str],
    relations: Sequence[str] = DEFAULT_TRAVERSAL_RELATIONS,
    depth: int = 1,
    max_depth: int = 1,
    limit: int = 5,
    timeout: float = 10.0,
) -> list[dict[str, Any]]:
    if depth < 1 or depth > max_depth:
        raise ValueError("Traversal depth exceeds allowed max_graph_depth.")
    disallowed = [rel for rel in relations if rel not in TRAVERSAL_ALLOWLIST]
    if disallowed:
        raise ValueError(f"Relations outside traversal allowlist: {disallowed}")
    seeds = list(dict.fromkeys(seed_unit_ids))
    if not seeds or not relations:
        return []
    return _run_read(
        driver,
        "traverse_one_hop",
        {
            "release_id": release_id,
            "seed_unit_ids": seeds,
            "relations": list(dict.fromkeys(relations)),
            "limit": limit,
        },
        timeout=timeout,
    )


def read_external_references(
    driver: Driver,
    *,
    release_id: str,
    unit_ids: Sequence[str],
    as_of: str,
    timeout: float = 10.0,
) -> list[dict[str, Any]]:
    ids = list(dict.fromkeys(unit_ids))
    if not ids:
        return []
    return _run_read(
        driver,
        "read_external_references",
        {"release_id": release_id, "unit_ids": ids, "as_of": as_of},
        timeout=timeout,
    )


def _collect_companion_version_ids(dossiers: Sequence[dict[str, Any]]) -> list[str]:
    ids: list[str] = []
    seen: set[str] = set()
    for row in dossiers:
        for eff in row.get("effects") or ():
            cid = eff.get("causing_version_id")
            if isinstance(cid, str) and cid and cid not in seen:
                seen.add(cid)
                ids.append(cid)
        for tr in row.get("transitions") or ():
            sid = tr.get("source_version_id")
            if isinstance(sid, str) and sid and sid not in seen:
                seen.add(sid)
                ids.append(sid)
        for ver in row.get("versions") or ():
            deleg = ver.get("delegation")
            if isinstance(deleg, dict):
                dvid = deleg.get("version_id")
                if isinstance(dvid, str) and dvid and dvid not in seen:
                    seen.add(dvid)
                    ids.append(dvid)
    return ids


def _read_dossiers(
    tx: ManagedTransaction, release_id: str, unit_ids: list[str], as_of: str
) -> tuple[list[dict[str, Any]], dict[str, dict[str, Any]]]:
    dossiers = [
        row.data()
        for row in tx.run(
            RETRIEVAL_QUERIES["read_unit_temporal"],
            {
                "release_id": release_id,
                "lookup": {"units": unit_ids, "versions": []},
                "as_of": as_of,
            },
        )
    ]
    companion_ids = set(_collect_companion_version_ids(dossiers))
    companions: dict[str, dict[str, Any]] = {}
    if companion_ids:
        for row in tx.run(
            RETRIEVAL_QUERIES["read_unit_temporal"],
            release_id=release_id,
            lookup={"units": [], "versions": list(companion_ids)},
            as_of=as_of,
        ):
            data = row.data()
            for version in data["versions"]:
                if version["version_id"] in companion_ids:
                    companions[version["version_id"]] = data
    return dossiers, companions


def exact_temporal_lookup(
    driver: Driver,
    *,
    release_id: str,
    document_number: str,
    unit_labels: list[str],
    as_of: str,
    limit: int = 5,
    timeout: float = 10.0,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, dict[str, Any]]]:
    """Single READ tx: match units by doc+label across versions, then fetch full temporal dossiers."""

    @unit_of_work(timeout=timeout)
    def _work(
        tx: ManagedTransaction,
    ) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, dict[str, Any]]]:
        if not tx.run(RETRIEVAL_QUERIES["release"], release_id=release_id).single():
            raise ReleaseUnavailableError
        candidates = [
            row.data()
            for row in tx.run(
                RETRIEVAL_QUERIES["exact_unit_candidates"],
                {
                    "release_id": release_id,
                    "document_number": document_number.strip().casefold(),
                    "unit_labels": [label.strip().casefold() for label in unit_labels],
                    "as_of": as_of,
                    "limit": limit,
                },
            )
        ]
        if not candidates:
            return [], [], {}
        unit_ids = list(dict.fromkeys(str(c["unit_id"]) for c in candidates))
        dossiers, companions = _read_dossiers(tx, release_id, unit_ids, as_of)
        return candidates, dossiers, companions

    with driver.session(database="neo4j", default_access_mode=READ_ACCESS) as session:
        return session.execute_read(_work)


def read_unit_dossiers_with_context(
    driver: Driver,
    *,
    release_id: str,
    unit_ids: Sequence[str],
    as_of: str,
    timeout: float = 10.0,
) -> tuple[
    list[dict[str, Any]],
    dict[str, dict[str, Any]],
    list[dict[str, Any]],
    list[dict[str, Any]],
]:
    """Single READ tx: fetch dossiers + companions + release Organization hierarchy & PrecedenceRules."""
    ids = list(dict.fromkeys(unit_ids))
    if not ids:
        return [], {}, [], []

    @unit_of_work(timeout=timeout)
    def _work(
        tx: ManagedTransaction,
    ) -> tuple[
        list[dict[str, Any]],
        dict[str, dict[str, Any]],
        list[dict[str, Any]],
        list[dict[str, Any]],
    ]:
        if not tx.run(RETRIEVAL_QUERIES["release"], release_id=release_id).single():
            raise ReleaseUnavailableError
        dossiers, companions = _read_dossiers(tx, release_id, ids, as_of)
        orgs = [
            row.data()
            for row in tx.run(
                RETRIEVAL_QUERIES["read_release_organizations"], {"release_id": release_id}
            )
        ]
        rules = [
            row.data()
            for row in tx.run(
                RETRIEVAL_QUERIES["read_precedence_rules"], {"release_id": release_id}
            )
        ]
        missing_rule_vids = [
            vid
            for vid in dict.fromkeys(
                str(r["source_version_id"])
                for r in rules
                if isinstance(r.get("source_version_id"), str) and r["source_version_id"]
            )
            if vid not in companions
        ]
        if missing_rule_vids:
            for row in tx.run(
                RETRIEVAL_QUERIES["read_unit_temporal"],
                release_id=release_id,
                lookup={"units": [], "versions": missing_rule_vids},
                as_of=as_of,
            ):
                data = row.data()
                for version in data["versions"]:
                    if version["version_id"] in missing_rule_vids:
                        companions[version["version_id"]] = data
        return dossiers, companions, orgs, rules

    with driver.session(database="neo4j", default_access_mode=READ_ACCESS) as session:
        return session.execute_read(_work)


def read_unit_temporal(
    driver: Driver,
    *,
    release_id: str,
    unit_ids: Sequence[str],
    as_of: str,
    timeout: float = 10.0,
) -> tuple[list[dict[str, Any]], dict[str, dict[str, Any]]]:
    """Single READ tx: fetch full temporal dossiers for units plus companion amending/transition clauses."""
    ids = list(dict.fromkeys(unit_ids))
    if not ids:
        return [], {}

    @unit_of_work(timeout=timeout)
    def _work(tx: ManagedTransaction) -> tuple[list[dict[str, Any]], dict[str, dict[str, Any]]]:
        if not tx.run(RETRIEVAL_QUERIES["release"], release_id=release_id).single():
            raise ReleaseUnavailableError
        return _read_dossiers(tx, release_id, ids, as_of)

    with driver.session(database="neo4j", default_access_mode=READ_ACCESS) as session:
        return session.execute_read(_work)


def read_topic_siblings(
    driver: Driver,
    *,
    release_id: str,
    topics: Sequence[str],
    exclude_unit_ids: Sequence[str],
    limit: int = 10,
    timeout: float = 10.0,
) -> list[str]:
    topic_list = list(dict.fromkeys(t for t in topics if t))
    if not topic_list:
        return []
    rows = _run_read(
        driver,
        "read_topic_siblings",
        {
            "release_id": release_id,
            "topics": topic_list,
            "exclude_unit_ids": list(dict.fromkeys(exclude_unit_ids)),
            "limit": limit,
        },
        timeout=timeout,
    )
    return [str(r["unit_id"]) for r in rows if r.get("unit_id")]


def prepare_reads(driver: Driver, release_id: str, as_of: str) -> None:
    """Prepare read plans without running queries or caching evidence."""
    with driver.session(database="neo4j", default_access_mode=READ_ACCESS) as session:
        # One map keeps the same parameter shape for both unit and companion lookups.
        for key, params in (
            ("release", {}),
            (
                "traverse_one_hop",
                {
                    "seed_unit_ids": ["x"],
                    "relations": list(DEFAULT_TRAVERSAL_RELATIONS),
                    "limit": 5,
                },
            ),
            (
                "exact_unit_candidates",
                {"document_number": "x", "unit_labels": ["x"], "as_of": as_of, "limit": 5},
            ),
            ("read_unit_temporal", {"lookup": {"units": ["x"], "versions": []}, "as_of": as_of}),
            ("read_version_evidence", {"version_ids": ["x"], "as_of": as_of}),
        ):
            session.run(
                "EXPLAIN " + RETRIEVAL_QUERIES[key], release_id=release_id, **params
            ).consume()


def read_versions_temporal(
    driver: Driver,
    *,
    release_id: str,
    version_ids: Sequence[str],
    as_of: str,
    timeout: float = 10.0,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Single READ tx: read back cited versions AND their parent units' temporal dossiers for H1."""
    vids = list(dict.fromkeys(version_ids))
    if not vids:
        return [], []

    @unit_of_work(timeout=timeout)
    def _work(tx: ManagedTransaction) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        if not tx.run(RETRIEVAL_QUERIES["release"], release_id=release_id).single():
            raise ReleaseUnavailableError
        version_rows = [
            row.data()
            for row in tx.run(
                RETRIEVAL_QUERIES["read_version_evidence"],
                {"release_id": release_id, "version_ids": vids, "as_of": as_of},
            )
        ]
        unit_ids = list(dict.fromkeys(str(r["unit_id"]) for r in version_rows if r.get("unit_id")))
        dossiers = (
            [
                row.data()
                for row in tx.run(
                    RETRIEVAL_QUERIES["read_unit_temporal"],
                    {
                        "release_id": release_id,
                        "lookup": {"units": unit_ids, "versions": []},
                        "as_of": as_of,
                    },
                )
            ]
            if unit_ids
            else []
        )
        return version_rows, dossiers

    with driver.session(database="neo4j", default_access_mode=READ_ACCESS) as session:
        return session.execute_read(_work)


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
