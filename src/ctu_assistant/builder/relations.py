"""Resolve trial catalog entries only against admitted, source-checked units."""

import json
from pathlib import Path

from ctu_assistant import files

from .graph_plan import GraphPlan
from .intake import Document, FormUse, Sourced

EFFECTS = {
    "Thay thế": "REPLACE",
    "Thay thế một phần": "REPLACE",
    "Bãi bỏ": "REPEAL",
    "Bãi bỏ một phần": "REPEAL",
    "Hết hiệu lực": "EXPIRE",
    "Tạm ngưng": "SUSPEND",
    "Tiếp tục": "RESUME",
    "Đính chính": "CORRECT",
    "Sửa đổi": "AMEND",
    "Bổ sung": "SUPPLEMENT",
}

LINKS = {
    "Căn cứ": "BASED_ON",
    "Dẫn chiếu": "CITES",
    "Dẫn chiếu điều khoản": "CITES",
    "Hướng dẫn thi hành": "GUIDES",
    "Hợp nhất": "CONSOLIDATES",
    "Chuyển tiếp": "HAS_TRANSITION",
}


DERIVED = {
    "AMEND": "AMENDS",
    "SUPPLEMENT": "SUPPLEMENTS",
    "REPLACE": "REPLACES",
    "REPEAL": "REPEALS",
}


def effect_links(
    plan: GraphPlan,
    event: str,
    start: str,
    target: str,
    owner: str,
    fragment: str,
    label: str,
    effect: str,
    *,
    verified: bool = True,
) -> None:
    plan.link(event, "SOURCED_FROM", fragment)
    if effect != "EXPIRE" or start != owner:
        plan.link(start, "CAUSES", event)
    if not verified:
        plan.link(event, "TARGETS", target)
        return
    plan.link(event, "TARGETS", target, fragment=fragment, source_label=label, effect=effect)
    if effect in DERIVED and start != owner:
        plan.link(
            start,
            DERIVED[effect],
            owner,
            derived=True,
            direct_basis=False,
            rule=f"LegalEffect.{effect} -> target document",
            effect_id=event,
        )


def map_relations(
    root: Path,
    plan: GraphPlan,
    documents: dict[int, Document],
    parts: dict[str, dict[str, str]],
    ids: dict[str, str],
) -> None:
    orgs = map_organizations(plan, documents, parts)
    units = {
        edge["end"]: edge["start"] for edge in plan.edges.values() if edge["kind"] == "HAS_VERSION"
    }
    map_procedures(root, plan, documents, parts, ids, units, orgs)
    for record, doc in documents.items():
        for pos, rel in enumerate(doc.relations, 1):
            source = rel.source or ""
            fragment = parts[doc.key].get(source)
            label = rel.source_label
            target = ids.get(rel.target)
            version = None
            if rel.unit or rel.location:
                matches = [
                    v
                    for (d, k), v in plan.versions.items()
                    if d == rel.target
                    and (not rel.unit or rel.unit == k)
                    and (not rel.location or plan.nodes[v]["props"]["label"] == rel.location)
                ]
                version = matches[0] if len(matches) == 1 else None
                target = units[version] if version else None
            kind = LINKS.get(label)
            effect = EFFECTS.get(label)
            if (
                fragment
                and kind == "CITES"
                and rel.verified
                and not target
                and (rel.external_number or rel.external_title or rel.unresolved)
            ):
                if (
                    rel.reference_text
                    and rel.reference_text not in plan.nodes[fragment]["props"]["text"]
                ):
                    plan.pending.append(
                        {
                            "record": record,
                            "position": pos,
                            "source_label": label,
                            "fragment": fragment,
                            "scope": "UNDETERMINED",
                            "reason": "unverified_reference",
                            "target": None,
                            "verification_status": "PENDING",
                        }
                    )
                    continue
                status = "UNRESOLVED" if rel.unresolved else "MISSING_DOCUMENT"
                ref_node = plan.node(
                    "ExternalReference",
                    [
                        ids[doc.key],
                        source,
                        status,
                        rel.external_number,
                        rel.external_title,
                        rel.location,
                        rel.reference_text,
                    ],
                    record,
                    status=status,
                    document_number=rel.external_number,
                    document_title=rel.external_title,
                    unit_location=rel.location,
                    reference_text=rel.reference_text,
                )
                plan.link(ref_node, "SOURCED_FROM", fragment)
                start_node = plan.versions.get((doc.key, source), ids[doc.key])
                plan.link(start_node, "CITES", ref_node, source_label=label, fragment=fragment)
                continue
            if label == "Sửa đổi bổ sung" and rel.effect in ("AMEND", "SUPPLEMENT"):
                effect = rel.effect
            scope_mismatch = rel.scope is not None and rel.scope != (
                "UNIT" if version else "DOCUMENT"
            )
            if (
                (scope_mismatch or not target or (label.endswith(" một phần") and not version))
                and effect
                and fragment
                and ids.get(rel.target)
                and dated(rel)
            ):
                assert rel.effective_from
                doc_target = ids[rel.target]
                start = ids[doc.key]
                day = rel.effective_from.isoformat()
                event = plan.node(
                    "LegalEffect",
                    [start, doc_target, day, effect, "UNDETERMINED", fragment],
                    record,
                    type=effect,
                    source_label=label,
                    scope="UNDETERMINED",
                    effective_from=day,
                    effective_to=rel.effective_to.isoformat() if rel.effective_to else None,
                    verification_status="PENDING",
                )
                effect_links(
                    plan,
                    event,
                    start,
                    doc_target,
                    doc_target,
                    fragment,
                    label,
                    effect,
                    verified=False,
                )
                plan.pending.append(
                    {
                        "record": record,
                        "position": pos,
                        "source_label": label,
                        "fragment": fragment,
                        "scope": "UNDETERMINED",
                        "reason": "undetermined_scope" if scope_mismatch else "unmatched_target",
                        "target": doc_target,
                        "effect_id": event,
                        "verification_status": "PENDING",
                    }
                )
                continue
            if (label.endswith(" một phần") and not version) or (
                label in ("Thay thế", "Bãi bỏ") and version
            ):
                target = None
            reason = None
            if not fragment:
                reason = "missing_source"
            elif not target or (label == "Dẫn chiếu điều khoản" and not version):
                reason = "unmatched_target"
            elif rel.effect and rel.effect != effect:
                reason = "conflicting_effect"
            elif not rel.verified:
                reason = "unverified"
            elif effect and not dated(rel):
                reason = "invalid_period"
            elif not kind and not effect:
                reason = "unclassified"
            elif kind == "HAS_TRANSITION" and not (version and rel.before):
                reason = "incomplete_transition"
            if reason:
                if fragment and target and reason == "unclassified":
                    plan.link(
                        ids[doc.key],
                        "UNCLASSIFIED",
                        target,
                        source_label=label,
                        fragment=fragment,
                        verification_status="PENDING",
                        direct_basis=False,
                    )
                plan.pending.append(
                    {
                        "record": record,
                        "position": pos,
                        "source_label": label,
                        "fragment": fragment,
                        "scope": "UNDETERMINED"
                        if not target or reason == "unmatched_target"
                        else "UNIT"
                        if version
                        else "DOCUMENT",
                        "reason": reason,
                        "target": target,
                        "verification_status": "PENDING",
                    }
                )
                continue
            assert target and fragment
            start = ids[doc.key]
            if effect:
                assert rel.effective_from
                day = rel.effective_from.isoformat()
                event = plan.node(
                    "LegalEffect",
                    [start, target, day, effect, fragment],
                    record,
                    type=effect,
                    source_label=label,
                    scope="UNIT" if version else "DOCUMENT",
                    effective_from=day,
                    effective_to=rel.effective_to.isoformat() if rel.effective_to else None,
                    verification_status="VERIFIED",
                )
                effect_links(plan, event, start, target, ids[rel.target], fragment, label, effect)
                if version and effect == "REPEAL" and rel.content_verified:
                    for vid, uid in units.items():
                        if uid != target:
                            continue
                        props = plan.nodes[vid]["props"]
                        if (
                            props["effective_from"]
                            and props["effective_from"] < day
                            and (not props["effective_to"] or day < props["effective_to"])
                        ):
                            props["effective_to"] = day
                            plan.link(event, "TERMINATES", vid)
                elif version and effect in ("AMEND", "SUPPLEMENT", "REPLACE", "REPEAL", "CORRECT"):
                    plan.pending.append(
                        {
                            "record": record,
                            "position": pos,
                            "source_label": label,
                            "reason": "unverified_content",
                            "fragment": fragment,
                            "target": target,
                            "effect_id": event,
                        }
                    )
                continue
            assert kind
            if (version and kind == "CITES") or kind == "HAS_TRANSITION":
                start = plan.versions[doc.key, source]
            if kind == "HAS_TRANSITION":
                assert version and rel.before
                target = plan.node(
                    "TransitionRule",
                    [start, version, rel.before.isoformat()],
                    record,
                    before=rel.before.isoformat(),
                    effective_from=(
                        rel.effective_from.isoformat()
                        if rel.effective_from
                        else plan.nodes[start]["props"]["effective_from"]
                    ),
                    effective_to=rel.effective_to.isoformat() if rel.effective_to else None,
                )
                plan.link(target, "SOURCED_FROM", fragment)
                plan.link(target, "CONTINUES", version)
            plan.link(start, kind, target, source_label=label, fragment=fragment)


def period(item: Sourced) -> dict[str, str | None]:
    return {
        k: v.isoformat() if v else None
        for k, v in (("effective_from", item.effective_from), ("effective_to", item.effective_to))
    }


def dated(item: Sourced) -> bool:
    return bool(
        item.effective_from and (not item.effective_to or item.effective_from < item.effective_to)
    )


def map_organizations(
    plan: GraphPlan, documents: dict[int, Document], parts: dict[str, dict[str, str]]
) -> dict[str, str]:
    orgs: dict[str, str] = {}
    for record, doc in documents.items():
        for org in doc.organizations:
            part = parts[doc.key].get(org.source or "")
            if not (part and org.verified and dated(org)):
                plan.pending.append(
                    {"record": record, "key": org.key, "reason": "unverified_organization"}
                )
                continue
            org_props: dict[str, object] = {"key": org.key, "name": org.name, **period(org)}
            if org.is_general:
                org_props["is_general"] = True
            node = plan.node("Organization", ["legal", org.key], record, **org_props)
            orgs[org.key] = node
            plan.link(node, "SOURCED_FROM", part)
    for record, doc in documents.items():
        for org in doc.organizations:
            part = parts[doc.key].get(org.source or "")
            if not (part and org.verified and dated(org)):
                continue
            node = orgs[org.key]
            if org.parent:
                if org.parent in orgs:
                    plan.link(
                        node,
                        "BELONGS_TO",
                        orgs[org.parent],
                        fragment=part,
                        effective_from=period(org)["effective_from"],
                    )
                else:
                    plan.pending.append(
                        {"record": record, "key": org.parent, "reason": "unknown_organization"}
                    )
            changes = [("RENAMED_TO", org.renamed_from), ("SPLIT_FROM", org.split_from)]
            changes.extend(("MERGED_INTO", k) for k in org.merged_from)
            for kind, key in changes:
                if not key:
                    continue
                if key not in orgs:
                    plan.pending.append(
                        {"record": record, "key": key, "reason": "unknown_organization"}
                    )
                    continue
                start, end = (node, orgs[key]) if kind == "SPLIT_FROM" else (orgs[key], node)
                plan.link(
                    start, kind, end, fragment=part, effective_from=period(org)["effective_from"]
                )
        for fn in doc.functions:
            part = parts[doc.key].get(fn.source or "")
            if not (
                part
                and fn.verified
                and dated(fn)
                and fn.organization in orgs
                and fn.text in plan.nodes[part]["props"]["text"]
            ):
                plan.pending.append(
                    {"record": record, "fragment": part, "reason": "unverified_function"}
                )
                continue
            ident = plan.node(
                "Function",
                [part, fn.organization, fn.topic, fn.text, period(fn)],
                record,
                text=fn.text,
                **period(fn),
            )
            plan.link(ident, "SOURCED_FROM", part)
            plan.link(ident, "HAS_TOPIC", plan.node("Topic", fn.topic, record, name=fn.topic))
            plan.link(orgs[fn.organization], "HAS_FUNCTION", ident, fragment=part)
        for unit in doc.units:
            app = unit.application
            if not app or not unit.key:
                continue
            part = parts[doc.key][unit.key]
            version = plan.versions[doc.key, unit.key]
            if (
                not app.verified
                or (app.condition_expr is not None and not app.condition)
                or (app.condition and app.condition not in unit.text)
                or (app.organization and app.organization not in orgs)
            ):
                plan.nodes[version]["props"]["application_pending"] = True
                plan.pending.append(
                    {"record": record, "fragment": part, "reason": "unverified_application"}
                )
                continue
            plan.link(version, "HAS_TOPIC", plan.node("Topic", app.topic, record, name=app.topic))
            if app.organization:
                plan.link(version, "APPLIES_TO", orgs[app.organization], fragment=part)
            for dimension, raw_names in app.subjects.items():
                names = [raw_names] if isinstance(raw_names, str) else raw_names
                for name in names:
                    subject = plan.node(
                        "Subject", [dimension, name], record, dimension=dimension, name=name
                    )
                    plan.link(subject, "SOURCED_FROM", part)
                    plan.link(version, "APPLIES_TO", subject, fragment=part)
            if app.norm_aspect:
                plan.nodes[version]["props"]["norm_aspect"] = app.norm_aspect
            if app.norm_value is not None:
                plan.nodes[version]["props"]["norm_value"] = app.norm_value
            if app.delegation_doc or app.delegation_unit:
                deleg_ver = (
                    plan.versions.get((app.delegation_doc, app.delegation_unit))
                    if app.delegation_doc and app.delegation_unit
                    else None
                )
                deleg_part = (
                    parts.get(app.delegation_doc, {}).get(app.delegation_unit)
                    if app.delegation_doc and app.delegation_unit
                    else None
                )
                if deleg_ver and deleg_part:
                    plan.link(
                        version, "DELEGATED_BY", deleg_ver, fragment=deleg_part, verified=True
                    )
                else:
                    plan.pending.append(
                        {"record": record, "fragment": part, "reason": "unverified_delegation"}
                    )
            for comp_ref in app.complementary_to:
                comp_doc, sep, comp_unit = comp_ref.partition(":")
                comp_ver = (
                    plan.versions.get((comp_doc, comp_unit))
                    if sep
                    else plan.versions.get((doc.key, comp_ref))
                )
                if comp_ver:
                    plan.link(version, "COMPLEMENTS", comp_ver, fragment=part)
            if app.condition:
                cond_props: dict[str, object] = {"text": app.condition}
                if app.condition_expr is not None:
                    cond_props["expression_json"] = json.dumps(
                        app.condition_expr, sort_keys=True, ensure_ascii=False
                    )
                condition = plan.node(
                    "ApplicabilityCondition", [version, app.condition], record, **cond_props
                )
                plan.link(condition, "SOURCED_FROM", part)
                plan.link(version, "HAS_CONDITION", condition, fragment=part)
        for pr in doc.precedence_rules:
            part = parts[doc.key].get(pr.source or "")
            src_ver = plan.versions.get((doc.key, pr.source or ""))
            if not (part and src_ver and pr.verified and dated(pr)):
                plan.pending.append(
                    {
                        "record": record,
                        "rule_id": pr.rule_id,
                        "reason": "unverified_precedence_rule",
                    }
                )
                continue
            pr_node = plan.node(
                "PrecedenceRule",
                [pr.rule_id, pr.version],
                record,
                rule_id=pr.rule_id,
                version=pr.version,
                strategy=pr.strategy,
                description=pr.description,
                topic=pr.topic,
                requires_delegation=pr.requires_delegation,
                verification_status="VERIFIED",
                **period(pr),
            )
            plan.link(pr_node, "SOURCED_FROM", part)
            plan.link(src_ver, "HAS_PRECEDENCE_RULE", pr_node, fragment=part)
    return orgs


def map_procedures(
    root: Path,
    plan: GraphPlan,
    documents: dict[int, Document],
    parts: dict[str, dict[str, str]],
    ids: dict[str, str],
    units: dict[str, str],
    orgs: dict[str, str],
) -> None:
    forms: dict[tuple[str, str], str] = {}
    for record, doc in documents.items():
        for form in doc.forms:
            part = parts[doc.key].get(form.source or "")
            try:
                if form.file_hash:
                    files.read(root, form.file_hash)
            except (OSError, ValueError):
                part = None
            if not (form.verified and form.file_hash and part and dated(form)):
                plan.pending.append(
                    {
                        "record": record,
                        "key": form.key,
                        "version": form.version,
                        "reason": "unclear_form",
                    }
                )
                continue
            fid = plan.node(
                "Form",
                [form.key, form.version],
                record,
                key=form.key,
                version=form.version,
                file_hash=form.file_hash,
                **period(form),
            )
            forms[form.key, form.version] = fid
            plan.link(
                fid,
                "SOURCED_FROM",
                plan.node("SourceFile", form.file_hash, record, sha256=form.file_hash),
            )
            plan.link(fid, "SOURCED_FROM", part)
            if form.attached:
                plan.link(
                    fid,
                    "ATTACHED_TO",
                    ids[doc.key],
                    fragment=part,
                    source_label="Văn bản gốc của biểu mẫu",
                )
            if form.issued:
                plan.link(
                    ids[doc.key],
                    "ISSUES_FORM",
                    fid,
                    fragment=part,
                    source_label="Văn bản gốc của biểu mẫu",
                )
            if form.appendix:
                version = plan.versions.get((doc.key, form.appendix))
                if version and plan.nodes[units[version]]["props"]["kind"] == "APPENDIX":
                    plan.link(fid, "APPEARS_IN", units[version], fragment=part)
                else:
                    plan.pending.append(
                        {"record": record, "key": form.key, "reason": "unknown_appendix"}
                    )

    def uses(record: int, node: str, part: str, refs: list[FormUse]) -> None:
        for ref in refs:
            target = forms.get((ref.key, ref.version))
            if not target:
                plan.pending.append({"record": record, "key": ref.key, "reason": "unknown_form"})
                continue
            if ref.mandatory and ref.mandatory not in plan.nodes[part]["props"]["text"]:
                plan.pending.append(
                    {"record": record, "key": ref.key, "reason": "unsupported_requirement"}
                )
                continue
            plan.link(
                node,
                "REQUIRES_FORM" if ref.mandatory else "USES_FORM",
                target,
                fragment=part,
                source_label="Biểu mẫu sử dụng",
            )

    for record, doc in documents.items():
        for form in doc.forms:
            if not form.replaces:
                continue
            current = forms.get((form.key, form.version))
            old = forms.get((form.key, form.replaces))
            part = parts[doc.key].get(form.source or "")
            if current and old and old != current and part and form.verified and dated(form):
                plan.link(current, "REPLACES", old, fragment=part)
            else:
                plan.pending.append(
                    {"record": record, "key": form.key, "reason": "unknown_replacement"}
                )
        for proc in doc.procedures:
            part = parts[doc.key].get(proc.source or "")
            if not part or not proc.verified:
                plan.pending.append(
                    {"record": record, "key": proc.key, "reason": "unverified_procedure"}
                )
                continue
            issuer = ids[doc.promulgated_by or doc.key]
            props = plan.nodes[issuer]["props"]
            pid = plan.node(
                "Procedure",
                [proc.key, proc.version],
                record,
                key=proc.key,
                version=proc.version,
                effective_from=props["effective_from"],
                effective_to=props["effective_to"],
            )
            plan.link(pid, "SOURCED_FROM", issuer, fragment=part, source_label="Ban hành quy trình")
            plan.link(pid, "SOURCED_FROM", part)
            uses(record, pid, part, proc.forms)
            for step in proc.steps:
                source = parts[doc.key].get(step.source or "")
                if not (
                    source
                    and step.verified
                    and step.text in plan.nodes[source]["props"]["text"]
                    and (not step.organization or step.organization in orgs)
                ):
                    plan.pending.append(
                        {
                            "record": record,
                            "key": proc.key,
                            "order": step.order,
                            "reason": "unsupported_step",
                        }
                    )
                    continue
                sid = plan.node(
                    "ProcedureStep", [pid, step.order], record, text=step.text, order=step.order
                )
                plan.link(sid, "SOURCED_FROM", source)
                plan.link(pid, "HAS_STEP", sid, fragment=source)
                if step.organization:
                    plan.link(orgs[step.organization], "RESPONSIBLE_FOR", sid, fragment=source)
                uses(record, sid, source, step.forms)
