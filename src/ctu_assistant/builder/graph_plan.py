"""Logical graph shared by the unit and relation mappers."""

import json
from dataclasses import dataclass, field
from hashlib import sha256
from pathlib import Path
from typing import Any

from ctu_assistant import files


def digest(value: object) -> str:
    return sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


class BuildError(Exception):
    def __init__(self, code: str, record: int | None = None, field: str = "units"):
        self.code, self.record, self.field = code, record, field


@dataclass
class GraphPlan:
    nodes: dict[str, dict[str, Any]] = field(default_factory=dict)
    versions: dict[tuple[str, str], str] = field(default_factory=dict)
    pending: list[dict[str, Any]] = field(default_factory=list)
    edges: dict[str, dict[str, Any]] = field(default_factory=dict)

    def manifest(self, root: Path) -> str:
        hashes = {
            "nodes": {key: digest(value) for key, value in self.nodes.items()},
            "edges": {key: digest(edge) for key, edge in self.edges.items()},
        }
        return files.store(root, json.dumps(hashes, sort_keys=True).encode())

    def node(self, node_type: str, identity_key: object, record: int, **props: object) -> str:
        identity = digest([node_type, identity_key])
        data = {"id": identity, "label": node_type, "props": props}
        if self.nodes.setdefault(identity, data) != data:
            raise BuildError("conflicting_identity", record)
        return identity

    def link(self, start: str, kind: str, end: str, **props: object) -> None:
        identity = digest([start, kind, end, props] if props else [start, kind, end])
        self.edges[identity] = {
            "id": identity,
            "start": start,
            "kind": kind,
            "end": end,
            "props": props,
        }
