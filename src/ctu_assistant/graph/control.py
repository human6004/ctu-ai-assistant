"""Read-only graph inspection shared by verification and the operator's script."""

import json
import os
import subprocess
import sys
from hashlib import sha256
from pathlib import Path
from time import sleep
from typing import Any

from neo4j import Driver, GraphDatabase, RoutingControl
from neo4j.exceptions import ServiceUnavailable


def read_rows(driver: Driver, query: str) -> list[dict[str, Any]]:
    return [
        r.data()
        for r in driver.execute_query(
            query, database_="neo4j", routing_=RoutingControl.READ
        ).records
    ]


def inspect_graph(
    driver: Driver,
) -> tuple[dict[str, Any], list[dict[str, Any]], list[dict[str, Any]], str]:
    indexes = {
        r["name"]: r
        for r in read_rows(
            driver,
            "SHOW INDEXES YIELD name, state, type, entityType, labelsOrTypes, properties, options, owningConstraint",
        )
    }
    nodes = read_rows(
        driver, "MATCH (n) RETURN labels(n) AS labels, properties(n) AS props ORDER BY n.id"
    )
    edges = read_rows(
        driver,
        """MATCH (a)-[r]->(b)
        RETURN a.id AS start, b.id AS end, type(r) AS kind, properties(r) AS props ORDER BY r.id""",
    )
    for node in nodes:
        node["labels"].sort()
    digest = sha256(
        json.dumps([indexes, nodes, edges], sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    return indexes, nodes, edges, digest


def credentials(color: str) -> str:
    secret = Path("/run/secrets") / (color + "_auth")
    if secret.is_file():
        user, password = secret.read_text().strip().split("/", 1)
        if user != "neo4j" or not password:
            raise ValueError("Invalid Neo4j credentials")
        return password
    return os.environ.get(f"CTU_{color.upper()}_PASSWORD", "")


def graph_driver(color: str) -> Driver:
    return GraphDatabase.driver(
        os.environ[f"CTU_{color.upper()}_URI"],
        auth=("neo4j", credentials(color)),
        max_transaction_retry_time=0,
    )


def main(target: str, command: str, expected: str) -> None:
    prefix = {"neo4j-blue": "CTU_BLUE", "neo4j-green": "CTU_GREEN"}[target]
    if os.getenv("CTU_GRAPH_ALWAYS_ON") == "1":
        if command == "stop":
            return
        with graph_driver(target.removeprefix("neo4j-")) as driver:
            database = driver.execute_query(
                "CALL db.info() YIELD id RETURN id", database_="neo4j"
            ).records[0][0]
            if command == "start":
                print(database)
            elif command in ("inspect", "rollback"):
                print(database, inspect_graph(driver)[3])
            else:
                raise ValueError("Unknown action")
        return
    container = os.environ[prefix + "_CONTAINER"]
    container = subprocess.check_output(
        ["docker", "inspect", "--type", "container", "--format", "{{.Id}}", container], text=True
    ).strip()
    if (
        command == "stop"
        and subprocess.check_output(
            ["docker", "inspect", "--format", "{{.State.Running}}", container], text=True
        ).strip()
        == "false"
    ):
        return
    if command in ("start", "rollback"):
        subprocess.run(["docker", "start", container], check=True, stdout=subprocess.DEVNULL)
    port = (
        subprocess.check_output(["docker", "port", container, "7687/tcp"], text=True)
        .splitlines()[0]
        .rsplit(":", 1)[1]
    )
    with GraphDatabase.driver(
        f"bolt://127.0.0.1:{int(port)}",
        auth=("neo4j", os.environ[prefix + "_PASSWORD"]),
        max_transaction_retry_time=0,
    ) as driver:
        while True:
            try:
                database = driver.execute_query(
                    "CALL db.info() YIELD id RETURN id",
                    database_="neo4j",
                    routing_=RoutingControl.READ,
                ).records[0][0]
                break
            except ServiceUnavailable:
                if command == "inspect":
                    raise
                sleep(0.3)
        if command == "stop":
            if database != expected:
                raise ValueError("Wrong database")
            subprocess.run(["docker", "stop", container], check=True, stdout=subprocess.DEVNULL)
        elif command == "start":
            print(database)
        else:
            driver.execute_query(
                "CALL db.awaitIndexes(15)", database_="neo4j", routing_=RoutingControl.READ
            )
            print(database, inspect_graph(driver)[3])


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3])
