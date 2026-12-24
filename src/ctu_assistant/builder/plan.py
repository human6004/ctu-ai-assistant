"""Logical staging plan for the synthetic, UTF-8 snapshot adapter."""

import json
from dataclasses import dataclass, field
from hashlib import sha256
from itertools import pairwise
from pathlib import Path
from typing import Any

from ctu_assistant import files

from .intake import Document, Unit


def digest(value: object) -> str:
    return sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


class BuildError(Exception):
    def __init__(self, code: str, record: int | None = None, field: str = "units"):
        self.code, self.record, self.field = code, record, field


@dataclass
class GraphPlan:
    nodes: dict[str, dict[str, Any]] = field(default_factory=dict)
    edges: dict[str, dict[str, str]] = field(default_factory=dict)

    def manifest(self, root: Path) -> str:
        hashes = {
            "nodes": {key: digest(value) for key, value in self.nodes.items()},
            "edges": {key: digest(edge) for key, edge in self.edges.items()},
        }
        return files.store(root, json.dumps(hashes, sort_keys=True).encode())

    def node(self, node_type: str, key: object, record: int, **props: object) -> str:
        identity = digest([node_type, key])
        data = {"id": identity, "label": node_type, "props": props}
        if self.nodes.setdefault(identity, data) != data:
            raise BuildError("conflicting_identity", record)
        return identity

    def link(self, start: str, kind: str, end: str) -> None:
        identity = digest([start, kind, end])
        self.edges[identity] = {"id": identity, "start": start, "kind": kind, "end": end}


def fragment(plan: GraphPlan, doc: Document, unit: Unit, data: bytes, record: int) -> str:
    pages = data.split(b"\f")
    raw = unit.text.encode()
    if unit.page > len(pages):
        raise BuildError("source_mismatch", record)
    page = pages[unit.page - 1]
    offset = unit.offset
    if offset is None:
        offset = page.find(raw)
        if offset < 0 or page.find(raw, offset + 1) >= 0:
            raise BuildError("ambiguous_or_missing_text", record)
    if page[offset : offset + len(raw)] != raw:
        raise BuildError("source_mismatch", record)
    source = plan.node("SourceFile", doc.source_hash, record, sha256=doc.source_hash)
    part = plan.node(
        "SourceFragment",
        [source, unit.page, offset, len(raw)],
        record,
        page=unit.page,
        offset=offset,
        length=len(raw),
        location=unit.location,
        text=unit.text,
        method=doc.method,
    )
    plan.link(part, "IN_FILE", source)
    return part


def document_key(doc: Document) -> str:
    # Trial resolution rule. No fuzzy matches and no inferred official number.
    if doc.number:
        return digest([doc.kind, doc.issuer, doc.number, doc.issued.year])
    return digest([doc.kind, doc.key])


def build(root: Path, documents: dict[int, Document]) -> GraphPlan:
    plan = GraphPlan()
    by_key = {doc.key: doc for doc in documents.values()}
    history: dict[str, dict[str, str]] = {}
    originals: dict[str, str | None] = {}
    changes: dict[tuple[str, str], tuple[int, str]] = {}
    parts: dict[str, dict[str, str]] = {}
    for record, doc in documents.items():
        try:
            data = files.read(root, doc.source_hash)
        except (OSError, ValueError) as exc:
            raise BuildError("invalid_source", record, "source_hash") from exc
        parts[doc.key] = {}
        for unit in doc.units:
            part = fragment(plan, doc, unit, data, record)
            if not unit.key:
                raise BuildError("missing_unit_key", record)
            key = unit.key
            if parts[doc.key].setdefault(key, part) != part:
                raise BuildError("conflicting_unit", record)

    for record, doc in documents.items():
        parent = by_key.get(doc.promulgated_by or "")
        start_date, end_date = doc.effective_from, doc.effective_to
        basis = "OWN" if start_date else "UNKNOWN"
        clause = doc.effective_clause
        clause_doc = doc
        if doc.promulgated_by:
            if (
                not parent
                or parent.kind != "Decision"
                or doc.kind != "Regulation"
                or parent.source_hash != doc.source_hash
                or set(parts[parent.key].values()) & set(parts[doc.key].values())
            ):
                raise BuildError("invalid_attachment", record, "promulgated_by")
            if start_date and not clause:
                raise BuildError("missing_basis", record, "effective_clause")
            if not start_date and not clause and doc.inherit_clause:
                clause_doc, clause = parent, doc.inherit_clause
                start_date, end_date = parent.effective_from, end_date or parent.effective_to
                basis = "INHERITED"
        if start_date and end_date and start_date > end_date:
            raise BuildError("reversed_period", record, "effective_to")
        start = start_date.isoformat() if start_date else None
        source_doc = plan.node(
            "LegalDocument",
            document_key(doc),
            record,
            kind=doc.kind,
            title=doc.title,
            number=doc.number,
            issued=doc.issued.isoformat(),
            issuer=doc.issuer,
            dossier=document_key(parent or doc),
            basis=basis,
            effective_from=start,
            effective_to=end_date.isoformat() if end_date else None,
        )
        org = plan.node("Organization", doc.issuer, record, name=doc.issuer)
        plan.link(source_doc, "ISSUED_BY", org)
        if parent:
            plan.link(digest(["LegalDocument", document_key(parent)]), "PROMULGATES", source_doc)
        if clause:
            if clause not in parts[clause_doc.key]:
                raise BuildError("invalid_basis", record, "effective_clause")
            plan.link(source_doc, "EFFECTIVE_BY", parts[clause_doc.key][clause])
        for unit in doc.units:
            assert unit.key
            part = parts[doc.key][unit.key]
            plan.link(source_doc, "SOURCED_FROM", part)
            plan.link(org, "SOURCED_FROM", part)
            owner = doc
            key = unit.key
            if change := unit.amends:
                if not change.verified or change.document not in by_key:
                    raise BuildError("unverified_amendment", record)
                owner = by_key[change.document]
                key = change.unit
                if not any(u.key == key and not u.amends for u in owner.units):
                    raise BuildError("unknown_unit", record)
            uid = plan.node("LegalUnit", [document_key(owner), key], record)
            plan.link(uid, "SOURCED_FROM", part)
            origin = source_doc
            if unit.amends:
                if (
                    not start
                    or changes.setdefault((uid, start), (record, source_doc))[1] != source_doc
                ):
                    raise BuildError("ambiguous_amendment", record)
                origin = plan.node(
                    "LegalEffect",
                    [source_doc, uid, start],
                    record,
                    type="AMEND",
                    effective_from=start,
                )
                plan.link(source_doc, "CAUSES", origin)
                plan.link(origin, "TARGETS", uid)
                plan.link(origin, "SOURCED_FROM", part)
            else:
                originals[uid] = start
                plan.link(source_doc, "HAS_UNIT", uid)
            version = plan.node(
                "LegalUnitVersion",
                [uid, start],
                record,
                text=unit.text,
                number=unit.number,
                label=unit.location,
                effective_from=start,
                effective_to=end_date.isoformat() if end_date else None,
            )
            plan.link(uid, "HAS_VERSION", version)
            plan.link(version, "SOURCED_FROM", part)
            plan.link(origin, "PRODUCES", version)
            if start:
                history.setdefault(uid, {})[start] = version
    for (uid, when), (record, _) in changes.items():
        original = originals[uid]
        if not original or when <= original:
            raise BuildError("invalid_amendment_date", record, "effective_from")
    for versions in history.values():
        dates = sorted(versions)
        for prior, end in pairwise(dates):
            props = plan.nodes[versions[prior]]["props"]
            if not props["effective_to"] or props["effective_to"] > end:
                props["effective_to"] = end
    plan.nodes = dict(sorted(plan.nodes.items()))
    plan.edges = dict(sorted(plan.edges.items()))
    return plan
