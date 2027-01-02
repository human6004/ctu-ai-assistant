"""Logical staging plan for the synthetic, UTF-8 snapshot adapter."""

from itertools import pairwise
from pathlib import Path

from ctu_assistant import files

from .graph_plan import BuildError, GraphPlan, digest
from .intake import Document, Unit
from .relations import effect_links, map_relations

__all__ = ["BuildError", "GraphPlan", "build", "digest"]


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
    if doc.classification and doc.classification != "legal":
        return digest([doc.classification, doc.key])
    if doc.number:
        return digest([doc.kind, doc.issuer, doc.number, doc.issued.year])
    return digest([doc.kind, doc.key])


def build(root: Path, documents: dict[int, Document]) -> GraphPlan:
    plan = GraphPlan()
    by_key = {doc.key: doc for doc in documents.values()}
    history: dict[str, dict[str, str]] = {}
    originals: dict[str, str | None] = {}
    producers: dict[tuple[str, str], str] = {}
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

    doc_ids: dict[str, str] = {}
    doc_units: dict[tuple[str, str], str] = {}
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
        doc_extra: dict[str, object] = {}
        if doc.document_class:
            doc_extra["document_class"] = doc.document_class
        if doc.issuer_level:
            doc_extra["issuer_level"] = doc.issuer_level
        if doc.issuer_scope:
            doc_extra["issuer_scope"] = doc.issuer_scope
        if doc.legal_rank != 0:
            doc_extra["legal_rank"] = doc.legal_rank
        if doc.authority_verified and doc.document_class and doc.issuer_level and doc.issuer_scope:
            doc_extra["authority_verified"] = True
        source_doc = plan.node(
            "LegalDocument",
            document_key(doc),
            record,
            kind=doc.kind,
            title=doc.title,
            audience=doc.audience,
            number=doc.number,
            issued=doc.issued.isoformat(),
            issuer=doc.issuer,
            dossier=document_key(parent or doc),
            basis=basis,
            effective_from=start,
            effective_to=end_date.isoformat() if end_date else None,
            **doc_extra,
        )
        doc_ids[doc.key] = source_doc
        if doc.issuer_code:
            org = digest(["Organization", ["legal", doc.issuer_code]])
            if not any(
                o.key == doc.issuer_code and o.directory and o.verified for o in doc.organizations
            ):
                raise BuildError("unverified_organization", record)
        else:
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
            kind = unit.kind
            key = unit.key
            if change := unit.amends:
                if not change.verified or change.document not in by_key:
                    raise BuildError("unverified_amendment", record)
                owner = by_key[change.document]
                key = change.unit
                original_unit = next(
                    (u for u in owner.units if u.key == key and not u.amends), None
                )
                if not original_unit:
                    raise BuildError("unknown_unit", record)
                kind = original_unit.kind
            uid = plan.node(
                "LegalUnit",
                [document_key(owner), key],
                record,
                key=key,
                kind=kind,
            )
            plan.link(uid, "SOURCED_FROM", part)
            origin = source_doc
            if unit.amends:
                if (
                    not start
                    or changes.setdefault((uid, start), (record, source_doc))[1] != source_doc
                ):
                    raise BuildError("ambiguous_amendment", record)
                effect = unit.amends.effect
                label = {
                    "AMEND": "Sửa đổi",
                    "SUPPLEMENT": "Bổ sung",
                    "REPLACE": "Thay thế một phần",
                    "CORRECT": "Đính chính",
                }[effect]
                origin = plan.node(
                    "LegalEffect",
                    [source_doc, uid, start],
                    record,
                    type=effect,
                    scope="UNIT",
                    verification_status="VERIFIED",
                    source_label=label,
                    effective_from=start,
                )
                producers[uid, start] = origin
                effect_links(
                    plan,
                    origin,
                    source_doc,
                    uid,
                    digest(["LegalDocument", document_key(owner)]),
                    part,
                    label,
                    effect,
                )
            else:
                originals[uid] = start
                plan.link(source_doc, "HAS_UNIT", uid)
                doc_units[doc.key, key] = uid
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
            plan.versions[doc.key, unit.key] = version
            plan.link(uid, "HAS_VERSION", version)
            plan.link(version, "SOURCED_FROM", part)
            plan.link(origin, "PRODUCES", version)
            if start:
                history.setdefault(uid, {})[start] = version
        parents: dict[str, str] = {}
        for unit in doc.units:
            if not unit.parent:
                continue
            if unit.amends or not unit.key:
                raise BuildError("invalid_parent", record)
            parent_uid = doc_units.get((doc.key, unit.parent))
            child_uid = doc_units.get((doc.key, unit.key))
            if not parent_uid or not child_uid or parent_uid == child_uid:
                raise BuildError("unknown_parent", record)
            parents[child_uid] = parent_uid
        for child_uid, parent_uid in parents.items():
            cur: str | None = parent_uid
            seen = {child_uid}
            while cur is not None:
                if cur in seen:
                    raise BuildError("parent_cycle", record)
                seen.add(cur)
                cur = parents.get(cur)
            plan.link(parent_uid, "HAS_CHILD", child_uid)
    for (uid, when), (record, _) in changes.items():
        original = originals[uid]
        if not original or when <= original:
            raise BuildError("invalid_amendment_date", record, "effective_from")
    for uid, versions in history.items():
        dates = sorted(versions)
        for prior, end in pairwise(dates):
            props = plan.nodes[versions[prior]]["props"]
            if not props["effective_to"] or props["effective_to"] > end:
                props["effective_to"] = end
                plan.link(producers[uid, end], "TERMINATES", versions[prior])
    map_relations(root, plan, documents, parts, doc_ids)
    plan.nodes = dict(sorted(plan.nodes.items()))
    plan.edges = dict(sorted(plan.edges.items()))
    return plan
