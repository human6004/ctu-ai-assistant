"""Read back sourced and derived relations separately. No release approval."""

from neo4j import Driver, RoutingControl

from ctu_assistant.graph.queries import QUERIES, read

from .plan import GraphPlan


def relations(driver: Driver, plan: GraphPlan) -> dict[str, object]:
    rows = driver.execute_query(
        """
        MATCH (a)-[r]->(b) WHERE (r.fragment IS NOT NULL AND type(r)<>"UNCLASSIFIED") OR r.derived=true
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
        "sourced": [r["relation"] for r in rows if not r["relation"].get("derived")],
        "derived": [r["relation"] for r in rows if r["relation"].get("derived")],
        "pending": plan.pending,
    }
