"""Compare staging with the pinned GraphPlan and the active release manifest."""

import json
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path
from typing import Any

from neo4j import Driver, RoutingControl

from ctu_assistant import files
from ctu_assistant.graph.control import inspect_graph, read_rows
from ctu_assistant.graph.queries import QUERIES, read
from ctu_assistant.graph.schema import SCHEMA

from . import writer
from .plan import BuildError, GraphPlan, digest


def relations(driver: Driver, plan: GraphPlan) -> dict[str, object]:
    rows = driver.execute_query(
        """
        MATCH (a)-[r]->(b) WHERE r.fragment IS NOT NULL
        RETURN r{.*, kind:type(r), start:a.id, end:b.id} AS relation ORDER BY r.id
    """,
        database_="neo4j",
        routing_=RoutingControl.READ,
    ).records
    questions = {
        name: read(driver, name, as_of=None, count_only=True)[0]["total"] for name in QUERIES
    }
    return {
        "questions": questions,
        "sourced": [r["relation"] for r in rows],
        "pending": plan.pending,
    }


def check(driver: Driver, plan: GraphPlan, info: dict[str, Any]) -> None:
    checks = questions(driver, plan)
    info["verification"] = {"questions": checks}
    indexes, nodes, edges, info["graph_hash"] = inspect_graph(driver)
    info["indexes"] = {k: r["state"] for k, r in indexes.items()}
    for name, kind, label, field, constraint in (
        ("entity_id", "RANGE", "Entity", "id", "entity_id"),
        ("unit_vector", "VECTOR", "LegalUnitVersion", "embedding", None),
        ("unit_text", "FULLTEXT", "LegalUnitVersion", "text", None),
    ):
        index = indexes.get(name)
        if not index or index["state"] != "ONLINE":
            raise BuildError("index_not_online", field=name)
        if (
            index["type"],
            index["entityType"],
            index["labelsOrTypes"],
            index["properties"],
            index["owningConstraint"],
        ) != (kind, "NODE", [label], [field], constraint):
            raise BuildError("index_mismatch", field=name)
    config = indexes["unit_text"]["options"]["indexConfig"]
    if config.get("fulltext.analyzer") != SCHEMA["analyzer"]:
        raise BuildError("wrong_analyzer", field="unit_text")
    config = indexes["unit_vector"]["options"]["indexConfig"]
    if (
        config.get("vector.dimensions") != info["embedding"]["dimension"]
        or config.get("vector.similarity_function") != "COSINE"
    ):
        raise BuildError("index_mismatch", field="unit_vector")

    info["verification"].update(nodes=len(nodes), edges=len(edges))
    if read_rows(
        driver,
        """
        MATCH (n:Entity) WHERE NOT (n:SourceFile OR n:SourceFragment OR n:Topic)
        AND NOT EXISTS { MATCH (n)-[:SOURCED_FROM]->(:SourceFragment)-[:IN_FILE]->(:SourceFile) }
        RETURN n.id LIMIT 1
    """,
    ):
        raise BuildError("missing_source", field="staging")
    if read_rows(
        driver,
        """
        MATCH (a:LegalUnitVersion)<-[:HAS_VERSION]-(:LegalUnit)-[:HAS_VERSION]->(b:LegalUnitVersion)
        WHERE a.effective_from < b.effective_from AND
              (a.effective_to IS NULL OR b.effective_from < a.effective_to)
        RETURN a.id LIMIT 1
    """,
    ):
        raise BuildError("overlapping_versions", field="staging")
    if len(nodes) != len(plan.nodes) or len(edges) != len(plan.edges):
        raise BuildError("count_mismatch", field="staging")

    def properties(item: dict[str, Any]) -> dict[str, Any]:
        # Neo4j omits null properties.
        return {
            **{k: v for k, v in item["props"].items() if v is not None},
            "id": item["id"],
            "release_id": info["release_id"],
            "snapshot_hash": info["snapshot_hash"],
        }

    vectors = {}
    for row in nodes:
        props = row["props"]
        node = plan.nodes.get(props.get("id"))
        if not node or set(row["labels"]) != {"Entity", node["label"]}:
            raise BuildError("node_mismatch", field="staging")
        if node["label"] == "LegalUnitVersion":
            vector = props.pop("embedding", None)
            key = digest([digest(node["props"]["text"]), info["embedding"]])
            if props.pop("vector_key", None) != key or not writer.valid(
                vector, info["embedding"]["dimension"]
            ):
                raise BuildError("invalid_vector", field="embedding")
            vectors[node["id"]] = vector
        if props != properties(node):
            raise BuildError("node_mismatch", field="staging")
    if digest(vectors) != info.get("vectors_hash"):
        raise BuildError("invalid_vector", field="embedding")
    remaining = plan.edges.copy()
    for row in edges:
        edge = remaining.pop(row["props"].get("id"), None)
        if (
            not edge
            or any(row[k] != edge[k] for k in ("start", "end", "kind"))
            or row["props"] != properties(edge)
        ):
            raise BuildError("edge_mismatch", field="staging")
    if any(c["status"] == "failed" for c in checks.values()):
        raise BuildError("question_failed", field="questions")
    info["organizations"] = [
        {
            "org_id": n["props"].get("key", n["id"]),
            "name": n["props"]["name"],
            **{k: n["props"][k] for k in ("effective_from", "effective_to") if k in n["props"]},
        }
        for n in plan.nodes.values()
        if n["label"] == "Organization"
    ]


QUESTIONS = (
    "version",
    "effects",
    "bases",
    "application",
    "responsibility",
    "comparison",
    "transition",
    "functions",
)


def questions(driver: Driver, plan: GraphPlan) -> dict[str, dict[str, Any]]:
    """Choose a dated example from the plan, independently of the stored graph."""
    props = {key: n["props"] for key, n in plan.nodes.items()}
    links: dict[str, dict[str, list[str]]] = defaultdict(lambda: defaultdict(list))
    for edge in plan.edges.values():
        a, b, kind = edge["start"], edge["end"], edge["kind"]
        links[a][kind].append(b)
        links[b]["<" + kind].append(a)

    def day(*ids: str) -> str | None:
        starts = [props[i].get("effective_from") for i in ids]
        if not all(starts):
            return None
        start = max(str(s) for s in starts)
        return (
            start
            if all(not (end := props[i].get("effective_to")) or start < end for i in ids)
            else None
        )

    cases: dict[str, tuple[dict[str, Any], list[dict[str, Any]]]] = {}
    applicable = {"version"}

    def sample(name: str, when: str | None, *expected: dict[str, Any], **params: Any) -> None:
        applicable.add(name)
        if when and name not in cases:
            cases[name] = ({"as_of": when, **params}, list(expected))

    rules: list[tuple[str, str, str]] = []
    for key, node in plan.nodes.items():
        label, p, paths = node["label"], props[key], links[key]
        if label == "LegalUnitVersion":
            uid = paths["<HAS_VERSION"][0]
            doc = links[uid]["<HAS_UNIT"][0]
            origin = paths["<PRODUCES"][0]
            creator = (links[origin]["<CAUSES"] or [origin])[0]
            version = {"version": key, "text": p["text"], "fragment": paths["SOURCED_FROM"][0]}
            sample(
                "version",
                day(key),
                dict(
                    **version,
                    creator_id=creator,
                    creator=props[creator]["number"],
                    location=p["label"],
                ),
                document=doc,
                unit=props[uid]["key"],
            )
            for rule in paths["<CONTINUES"]:
                applicable.add("transition")
                before = props[rule]["before"]
                if before > "0001-01-01":
                    fragment = links[rule]["SOURCED_FROM"][0]
                    sample(
                        "transition",
                        day(rule),
                        {
                            "version": key,
                            "text": p["text"],
                            "fragment": fragment,
                            "before": before,
                            "condition": props[fragment]["text"],
                        },
                        document=doc,
                        unit=props[uid]["key"],
                        event_date=(date.fromisoformat(before) - timedelta(days=1)).isoformat(),
                    )
            for topic in paths["HAS_TOPIC"] or [""]:
                for org in paths["APPLIES_TO"]:
                    if plan.nodes[org]["label"] != "Organization":
                        continue
                    if topic:
                        rules.append((key, org, topic))
                    for subject in paths["APPLIES_TO"]:
                        if plan.nodes[subject]["label"] == "Subject":
                            scope = {
                                "organization": props[org]["key"],
                                "subject": props[subject]["name"],
                                "dimension": props[subject]["dimension"],
                            }
                            sample(
                                "application",
                                day(key) if "aliases" in props[org] else day(key, org),
                                dict(
                                    **version,
                                    **scope,
                                    condition=props[key].get("condition"),
                                ),
                                topic=props[topic]["name"] if topic else None,
                                **scope,
                            )
        elif label == "LegalEffect":
            target = paths["TARGETS"][0]
            doc = (links[target]["<HAS_UNIT"] or [target])[0]
            cause = paths["<CAUSES"]
            sample(
                "effects",
                day(key),
                {
                    "effect": key,
                    "type": p["type"],
                    "scope": p["scope"],
                    "day": p["effective_from"],
                    "fragment": paths["SOURCED_FROM"][0],
                    "cause": props[cause[0]]["number"] if cause else None,
                },
                document=doc,
            )
        elif label == "ProcedureStep":
            proc = paths["<HAS_STEP"][0]
            for org in paths["<RESPONSIBLE_FOR"]:
                sample(
                    "responsibility",
                    day(proc, org),
                    {
                        "procedure": props[proc]["key"],
                        "version": props[proc]["version"],
                        "step": p["order"],
                        "text": p["text"],
                        "organization": props[org]["key"],
                        "fragment": paths["SOURCED_FROM"][0],
                    },
                    procedure=props[proc]["key"],
                    step=p["order"],
                )
        elif label == "Function":
            org = paths["<HAS_FUNCTION"][0]
            topic = paths["HAS_TOPIC"][0]
            sample(
                "functions",
                day(key, org),
                {
                    "organization": props[org]["key"],
                    "text": p["text"],
                    "fragment": paths["SOURCED_FROM"][0],
                },
                topic=props[topic]["name"],
            )

    def basis_active(basis: str, when: str) -> bool:
        # The sample lies in the declared period. Check document-wide interruptions.
        effects = [
            props[e]
            for e in links[basis]["<TARGETS"]
            if props[e]["verification_status"] == "VERIFIED" and props[e]["effective_from"] <= when
        ]
        for effect in effects:
            if effect.get("effective_to") and effect["effective_to"] <= when:
                continue
            if effect["type"] in ("EXPIRE", "REPEAL", "REPLACE"):
                return False
            if effect["type"] == "SUSPEND" and not any(
                e["type"] == "RESUME" and e["effective_from"] > effect["effective_from"]
                for e in effects
            ):
                return False
        return True

    for edge in plan.edges.values():
        if edge["kind"] == "BASED_ON":
            basis = edge["end"]
            applicable.add("bases")
            when = day(basis)
            if not when:
                continue
            sample(
                "bases",
                when,
                {
                    "active": basis_active(basis, when),
                    "id": basis,
                    "number": props[basis]["number"],
                    "fragment": edge["props"]["fragment"],
                },
                document=edge["start"],
            )
    for v, org, topic in rules:
        if props[org]["key"] == "CTU" or "comparison" in cases:
            continue
        for other, ctu, t in rules:
            if topic == t and props[ctu]["key"] == "CTU":
                sample(
                    "comparison",
                    day(v, org, other, ctu),
                    *[
                        {
                            "version": x,
                            "text": props[x]["text"],
                            "fragment": links[x]["SOURCED_FROM"][0],
                            "organization": props[o]["key"],
                        }
                        for x, o in ((v, org), (other, ctu))
                    ],
                    organization=props[org]["key"],
                    topic=props[topic]["name"],
                )

    results: dict[str, dict[str, Any]] = {}
    for name in QUESTIONS:
        if name not in QUERIES:
            results[name] = {"status": "failed", "reason": "missing_query"}
            continue
        params, expected = cases.get(name, ({"as_of": None}, []))
        if not expected:
            results[name] = {
                "status": "failed" if name in applicable else "not_applicable",
                "reason": "missing_data",
            }
            continue
        rows = read(driver, name, **params)
        passed = all(any(want.items() <= row.items() for row in rows) for want in expected)
        results[name] = dict(
            status="passed" if passed else "failed", **params, fragment=expected[0]["fragment"]
        )
        if name == "version":
            results[name]["creator"] = expected[0]["creator"]
    return results


def diff(root: Path, plan: GraphPlan, baseline: dict[str, Any]) -> dict[str, object]:
    active = baseline["active_release"]
    previous: dict[str, Any] = {"nodes": {}, "edges": {}}
    if active:
        try:
            previous = json.loads(files.read(root, baseline["manifest_hash"] or ""))
        except (OSError, ValueError) as exc:
            raise BuildError("missing_baseline", field="diff") from exc

    def added(label: str) -> list[str]:
        return [
            k for k, n in plan.nodes.items() if n["label"] == label and k not in previous["nodes"]
        ]

    return {
        "base_release_id": str(active) if active else None,
        "new_documents": added("LegalDocument"),
        "new_versions": added("LegalUnitVersion"),
        "new_effects": added("LegalEffect"),
        "changed_nodes": sorted(
            k
            for k, node in plan.nodes.items()
            if k in previous["nodes"] and digest(node) != previous["nodes"][k]
        ),
        "removed_nodes": sorted(previous["nodes"].keys() - plan.nodes.keys()),
        "added_relationships": sorted(plan.edges.keys() - previous["edges"].keys()),
        "changed_relationships": sorted(
            k
            for k, edge in plan.edges.items()
            if k in previous["edges"] and digest(edge) != previous["edges"][k]
        ),
        "lost_relationships": sorted(previous["edges"].keys() - plan.edges.keys()),
    }
