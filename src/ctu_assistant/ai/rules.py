"""Deterministic Decision Policy & Temporal Legal Rules (AI_PIPELINE §6-§7, KNOWLEDGE_GRAPH §4)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Literal

type SupportStatus = Literal[
    "SUPPORTED", "PARTIALLY_SUPPORTED", "UNSUPPORTED", "CONFLICTED", "UNKNOWN"
]

type SourceGap = Literal["missing_data", "unresolved_reference", "insufficient_evidence"]

type DecisionReason = (
    Literal["source_unavailable", "out_of_scope", "missing_fact", "conflict"] | SourceGap
)

type AsOfSource = Literal["explicit_as_of", "event_date", "question_date"]
type EffectType = Literal[
    "AMEND", "SUPPLEMENT", "REPLACE", "REPEAL", "EXPIRE", "SUSPEND", "RESUME", "CORRECT"
]
type EffectScope = Literal["DOCUMENT", "UNIT", "UNDETERMINED"]
type DocumentBasis = Literal["OWN", "INHERITED", "UNKNOWN"]
type TemporalStatus = Literal[
    "ACTIVE",
    "TRANSITION_APPLIED",
    "UNVERIFIED_MERGE",
    "NEEDS_CLARIFICATION",
    "INACTIVE",
    "UNKNOWN",
]

POLICY_VERSION = "1"
TEMPORAL_RULES_VERSION = "1"


@dataclass(frozen=True)
class FactRequirement:
    key: str
    source_ref: str | None
    changes_conclusion: bool


@dataclass(frozen=True)
class ClaimSignal:
    """One unique Claim. Flag conflict on every Claim affected, including dependents.

    A source gap describes missing evidence. Supply a target only for a remaining
    search path. Neither retrieval scores nor judge suggestions establish support.
    """

    claim_id: str
    support_status: SupportStatus
    rules_passed: bool
    citations_passed: bool
    requirements: tuple[FactRequirement, ...] = ()
    required: bool = True
    conflict: bool = False
    source_gap: SourceGap | None = None
    retrieval_target: str | None = None


@dataclass(frozen=True)
class PolicySignals:
    """Snapshot after checking all four fact sources, with usable fact keys only.

    Remaining counts include shared Budget constraints. The caller updates them
    between decisions, and sets source_unavailable only for required tools.
    """

    claims: tuple[ClaimSignal, ...]
    source_unavailable: bool = False
    out_of_scope: bool = False
    clarifications_left: int = 0
    retrievals_left: int = 0
    question_facts: frozenset[str] = frozenset()
    state_facts: frozenset[str] = frozenset()
    short_term_facts: frozenset[str] = frozenset()
    long_term_facts: frozenset[str] = frozenset()


@dataclass(frozen=True)
class Decision:
    action: Literal["UNAVAILABLE", "ABSTAIN", "CLARIFY", "RETRIEVE_MORE", "PARTIAL", "ANSWER"]
    reason: DecisionReason | None
    version: str = POLICY_VERSION
    missing_fact: str | None = None
    retrieval_target: str | None = None
    supported_claims: tuple[str, ...] = ()


def decide(signals: PolicySignals) -> Decision:
    if signals.source_unavailable:
        return Decision("UNAVAILABLE", "source_unavailable")
    if signals.out_of_scope:
        return Decision("ABSTAIN", "out_of_scope")

    known = (
        signals.question_facts
        | signals.state_facts
        | signals.short_term_facts
        | signals.long_term_facts
    )
    required = [claim for claim in signals.claims if claim.required]
    blocked: set[str] = set()
    for claim in required:
        for fact in claim.requirements:
            if not fact.changes_conclusion or fact.key in known:
                continue
            if fact.source_ref and signals.clarifications_left > 0:
                return Decision("CLARIFY", "missing_fact", missing_fact=fact.key)
            blocked.add(claim.claim_id)

    if signals.retrievals_left > 0:
        for claim in required:
            if claim.retrieval_target:
                return Decision(
                    "RETRIEVE_MORE",
                    claim.source_gap or "insufficient_evidence",
                    retrieval_target=claim.retrieval_target,
                )

    supported = tuple(
        c.claim_id
        for c in required
        if c.support_status == "SUPPORTED"
        and not c.conflict
        and c.rules_passed
        and c.citations_passed
        and not c.source_gap
        and c.claim_id not in blocked
    )
    reason: DecisionReason
    if any(c.conflict or c.support_status == "CONFLICTED" for c in required):
        reason = "conflict"
    elif required and len(supported) == len(required):
        return Decision("ANSWER", None, supported_claims=supported)
    else:
        reason = next((c.source_gap for c in required if c.source_gap), "insufficient_evidence")
    return Decision("PARTIAL" if supported else "ABSTAIN", reason, supported_claims=supported)


@dataclass(frozen=True)
class TemporalDocument:
    doc_id: str
    effective_from: date | None
    effective_to: date | None = None
    basis: DocumentBasis = "OWN"
    has_effective_basis_source: bool = True
    promulgated_by: TemporalDocument | None = None
    # Non-legal metadata dates; never alter as_of or legal validity.
    issued_date: date | None = None
    recorded_at: date | None = None
    release_activated_at: date | None = None


@dataclass(frozen=True)
class TemporalVersion:
    version_id: str
    label: str
    effective_from: date | None
    effective_to: date | None = None
    has_source: bool = True
    merged_unverified: bool = False


@dataclass(frozen=True)
class TemporalEffect:
    effect_id: str
    effect_type: EffectType
    scope: EffectScope
    effective_from: date | None
    effective_to: date | None = None
    verification_status: Literal["VERIFIED", "PENDING"] = "VERIFIED"
    has_source: bool = True
    target_kind: Literal["DOCUMENT", "UNIT", "PROMULGATING_DOCUMENT"] = "UNIT"
    terminates_version_ids: tuple[str, ...] = ()
    produces_version_ids: tuple[str, ...] = ()
    causing_version_id: str | None = None


@dataclass(frozen=True)
class TemporalTransition:
    rule_id: str
    continues_version_id: str
    source_version_id: str
    before: date | None
    effective_from: date | None
    effective_to: date | None = None
    source_fragment_id: str | None = None
    has_source: bool = True


@dataclass(frozen=True)
class TemporalUnitInput:
    unit_id: str
    document: TemporalDocument
    versions: tuple[TemporalVersion, ...]
    effects: tuple[TemporalEffect, ...] = ()
    transitions: tuple[TemporalTransition, ...] = ()
    matched_version_ids: tuple[str, ...] = ()


@dataclass(frozen=True)
class TemporalResolution:
    unit_id: str
    status: TemporalStatus
    as_of: date
    as_of_source: AsOfSource
    event_date: date | None = None
    selected_version_id: str | None = None
    companion_version_ids: tuple[str, ...] = ()
    matched_old_version_id: str | None = None
    matched_old_label: str | None = None
    missing_fact: FactRequirement | None = None
    transition_before: date | None = None
    reason: str | None = None
    rules_version: str = TEMPORAL_RULES_VERSION


def resolve_as_of(
    *,
    question_date: date,
    explicit_as_of: date | None = None,
    event_date: date | None = None,
) -> tuple[date, AsOfSource]:
    if explicit_as_of is not None:
        return explicit_as_of, "explicit_as_of"
    if event_date is not None:
        return event_date, "event_date"
    return question_date, "question_date"


def _effect_applies_to_unit(effect: TemporalEffect, doc: TemporalDocument) -> bool:
    if effect.target_kind in ("UNIT", "DOCUMENT"):
        return True
    return doc.promulgated_by is not None and doc.basis == "INHERITED"


def _resolve_document_period(doc: TemporalDocument) -> tuple[date | None, date | None, str | None]:
    if doc.basis == "UNKNOWN" or not doc.has_effective_basis_source:
        return None, None, "missing_effective_basis"
    start, end = doc.effective_from, doc.effective_to
    if doc.basis == "INHERITED":
        parent = doc.promulgated_by
        if (
            not parent
            or parent.basis != "OWN"
            or not parent.has_effective_basis_source
            or parent.effective_from is None
        ):
            return None, None, "missing_effective_basis"
        if (start is not None and start != parent.effective_from) or (
            parent.effective_to is not None and parent.effective_from > parent.effective_to
        ):
            return None, None, "conflicting_temporal_data"
        start, end = parent.effective_from, end or parent.effective_to
    if start is None:
        return None, None, "missing_effective_basis"
    if end is not None and start > end:
        return None, None, "conflicting_temporal_data"
    return start, end, None


def _check_suspend_state(
    effects: tuple[TemporalEffect, ...], as_of: date
) -> Literal["ACTIVE", "SUSPENDED", "UNKNOWN_BOUNDARY", "UNKNOWN_CONFLICT"]:
    by_target: dict[str, list[TemporalEffect]] = {}
    for eff in effects:
        if eff.verification_status != "VERIFIED" or eff.effect_type not in ("SUSPEND", "RESUME"):
            continue
        if eff.effective_from is None or eff.effective_from > as_of:
            continue
        by_target.setdefault(eff.target_kind, []).append(eff)

    saw_boundary = False
    is_suspended = False
    for target_events in by_target.values():
        resumes = [e for e in target_events if e.effect_type == "RESUME"]
        for eff in target_events:
            if (
                eff.effect_type == "SUSPEND"
                and eff.effective_to == as_of
                and not any(
                    r.effective_from is not None
                    and eff.effective_from is not None
                    and r.effective_from > eff.effective_from
                    for r in resumes
                )
            ):
                saw_boundary = True
        active_events = [
            e
            for e in target_events
            if not (
                e.effect_type == "SUSPEND"
                and e.effective_to is not None
                and as_of >= e.effective_to
            )
        ]
        if not active_events:
            continue
        latest_day = max(e.effective_from for e in active_events if e.effective_from is not None)
        latest_types = {e.effect_type for e in active_events if e.effective_from == latest_day}
        if {"SUSPEND", "RESUME"} <= latest_types:
            return "UNKNOWN_CONFLICT"
        if "SUSPEND" in latest_types:
            is_suspended = True
    if is_suspended:
        return "SUSPENDED"
    return "UNKNOWN_BOUNDARY" if saw_boundary else "ACTIVE"


def resolve_unit_version(
    unit: TemporalUnitInput,
    *,
    question_date: date,
    explicit_as_of: date | None = None,
    event_date: date | None = None,
) -> TemporalResolution:
    as_of, as_of_source = resolve_as_of(
        question_date=question_date,
        explicit_as_of=explicit_as_of,
        event_date=event_date,
    )

    def _unknown(reason: str) -> TemporalResolution:
        return TemporalResolution(
            unit_id=unit.unit_id,
            status="UNKNOWN",
            as_of=as_of,
            as_of_source=as_of_source,
            event_date=event_date,
            reason=reason,
        )

    doc_from, doc_to, doc_err = _resolve_document_period(unit.document)
    if doc_err is not None or doc_from is None:
        return _unknown(doc_err or "missing_effective_basis")

    applicable_effects = tuple(
        eff
        for eff in unit.effects
        if _effect_applies_to_unit(eff, unit.document)
        and not (
            eff.effect_type == "CORRECT"
            and (
                eff.verification_status != "VERIFIED"
                or (not eff.produces_version_ids and not eff.terminates_version_ids)
            )
        )
    )

    for eff in applicable_effects:
        if (
            not eff.has_source
            or eff.effective_from is None
            or (eff.effective_to is not None and eff.effective_from > eff.effective_to)
        ):
            return _unknown("missing_or_invalid_effect_source")
        if eff.effective_from > as_of:
            continue
        if eff.effective_to is not None and as_of > eff.effective_to:
            continue
        if eff.scope == "UNDETERMINED":
            return _unknown("undetermined_effect_scope")
        if eff.verification_status != "VERIFIED":
            return _unknown("unverified_effect")
        if eff.effect_type != "SUSPEND" and eff.effective_to == as_of:
            return _unknown("effective_to_boundary_tbd")
        if eff.scope == "UNIT" and eff.effect_type == "REPEAL" and not eff.terminates_version_ids:
            return _unknown("unverified_effect_content")

    suspend_state = _check_suspend_state(applicable_effects, as_of)
    if suspend_state == "UNKNOWN_CONFLICT":
        return _unknown("conflicting_suspend_resume")
    if suspend_state == "UNKNOWN_BOUNDARY":
        return _unknown("effective_to_boundary_tbd")

    versions_by_id = {v.version_id: v for v in unit.versions}
    verified_versions = tuple(v for v in unit.versions if not v.merged_unverified)
    unverified_merged_ids = {v.version_id for v in unit.versions if v.merged_unverified}
    for v in verified_versions:
        if (
            not v.has_source
            or v.effective_from is None
            or (v.effective_to is not None and v.effective_from > v.effective_to)
        ):
            return _unknown("missing_or_invalid_version_source")

    terminated = any(
        eff.verification_status == "VERIFIED"
        and (
            eff.effect_type == "EXPIRE"
            or (eff.scope == "DOCUMENT" and eff.effect_type in ("REPEAL", "REPLACE"))
        )
        and eff.effective_from is not None
        and eff.effective_from <= as_of
        and (eff.effective_to is None or as_of < eff.effective_to)
        for eff in applicable_effects
    )
    if doc_to is not None and as_of == doc_to and not terminated:
        return _unknown("effective_to_boundary_tbd")

    def _old_match(selected_id: str) -> tuple[str | None, str | None]:
        if not unit.matched_version_ids or selected_id in unit.matched_version_ids:
            return None, None
        start = versions_by_id[selected_id].effective_from
        for vid in unit.matched_version_ids:
            old = versions_by_id.get(vid)
            if (
                old
                and not old.merged_unverified
                and old.effective_from
                and start
                and old.effective_from < start
            ):
                return vid, old.label
        return None, None

    doc_active = doc_from <= as_of and (doc_to is None or as_of < doc_to)
    normal: TemporalResolution
    if not doc_active or terminated or suspend_state == "SUSPENDED":
        normal = TemporalResolution(
            unit_id=unit.unit_id,
            status="INACTIVE",
            as_of=as_of,
            as_of_source=as_of_source,
            event_date=event_date,
            reason="terminated_or_suspended"
            if (terminated or suspend_state == "SUSPENDED")
            else "outside_effective_period",
        )
    else:
        terminated_versions = {
            vid
            for eff in applicable_effects
            if eff.verification_status == "VERIFIED"
            and eff.effective_from is not None
            and eff.effective_from <= as_of
            for vid in eff.terminates_version_ids
        }
        active: list[TemporalVersion] = []
        version_boundary_tbd = False
        for v in verified_versions:
            if v.version_id in terminated_versions:
                continue
            assert v.effective_from is not None
            if v.effective_from > as_of:
                continue
            if v.effective_to is None or as_of < v.effective_to:
                active.append(v)
            elif as_of == v.effective_to:
                version_boundary_tbd = True

        if len(active) > 1:
            return _unknown("conflicting_versions")
        if version_boundary_tbd:
            return _unknown("effective_to_boundary_tbd")

        unverified_merge_effects = [
            eff
            for eff in applicable_effects
            if eff.verification_status == "VERIFIED"
            and eff.scope == "UNIT"
            and eff.effect_type in ("AMEND", "SUPPLEMENT", "REPLACE")
            and eff.effective_from is not None
            and eff.effective_from <= as_of
            and (eff.effective_to is None or as_of < eff.effective_to)
            and (
                not eff.produces_version_ids
                or any(pid in unverified_merged_ids for pid in eff.produces_version_ids)
            )
        ]

        if len(active) == 1:
            selected = active[0]
            matched_old_id, matched_old_label = _old_match(selected.version_id)
            if unverified_merge_effects:
                unverified_merge_effects.sort(
                    key=lambda e: (e.effective_from or date.min, e.effect_id)
                )
                if any(not eff.causing_version_id for eff in unverified_merge_effects):
                    return _unknown("unverified_merged_content_missing_source")
                causing_ids = tuple(
                    dict.fromkeys(
                        eff.causing_version_id
                        for eff in unverified_merge_effects
                        if eff.causing_version_id
                    )
                )
                normal = TemporalResolution(
                    unit_id=unit.unit_id,
                    status="UNVERIFIED_MERGE",
                    as_of=as_of,
                    as_of_source=as_of_source,
                    event_date=event_date,
                    selected_version_id=selected.version_id,
                    companion_version_ids=causing_ids,
                    matched_old_version_id=matched_old_id,
                    matched_old_label=matched_old_label,
                    reason="unverified_merged_content",
                )
            else:
                normal = TemporalResolution(
                    unit_id=unit.unit_id,
                    status="ACTIVE",
                    as_of=as_of,
                    as_of_source=as_of_source,
                    event_date=event_date,
                    selected_version_id=selected.version_id,
                    matched_old_version_id=matched_old_id,
                    matched_old_label=matched_old_label,
                )
        else:
            normal = TemporalResolution(
                unit_id=unit.unit_id,
                status="INACTIVE",
                as_of=as_of,
                as_of_source=as_of_source,
                event_date=event_date,
                reason="outside_effective_period",
            )

    if not unit.transitions:
        return normal

    verified_ids = {v.version_id for v in verified_versions}
    relevant_transitions: list[TemporalTransition] = []
    for tr in sorted(unit.transitions, key=lambda item: item.rule_id):
        if (
            not tr.has_source
            or tr.effective_from is None
            or tr.before is None
            or (tr.effective_to is not None and tr.effective_from > tr.effective_to)
            or tr.continues_version_id not in verified_ids
        ):
            return _unknown("missing_or_invalid_transition_source")
        if tr.effective_from > as_of:
            continue
        if tr.effective_to is not None and as_of > tr.effective_to:
            continue
        if tr.continues_version_id == normal.selected_version_id:
            continue
        if tr.effective_to == as_of:
            if event_date is None or event_date < tr.before:
                return _unknown("effective_to_boundary_tbd")
            continue
        relevant_transitions.append(tr)

    if not relevant_transitions:
        return normal
    if suspend_state == "SUSPENDED" and any(
        event_date is None or (tr.before is not None and event_date < tr.before)
        for tr in relevant_transitions
    ):
        return _unknown("conflicting_temporal_data")

    if event_date is None:
        first_tr = relevant_transitions[0]
        return TemporalResolution(
            unit_id=unit.unit_id,
            status="NEEDS_CLARIFICATION",
            as_of=as_of,
            as_of_source=as_of_source,
            event_date=None,
            selected_version_id=None,
            companion_version_ids=(first_tr.source_version_id,),
            missing_fact=FactRequirement(
                key="event_date",
                source_ref=first_tr.source_fragment_id or first_tr.source_version_id,
                changes_conclusion=True,
            ),
            transition_before=first_tr.before,
            reason="missing_event_date_for_transition",
        )

    matched_trs = [
        tr for tr in relevant_transitions if tr.before is not None and event_date < tr.before
    ]
    if not matched_trs:
        return normal

    distinct_targets = {tr.continues_version_id for tr in matched_trs}
    if len(distinct_targets) > 1:
        return _unknown("conflicting_transition_rules")

    chosen_tr = matched_trs[0]
    matched_old_id, matched_old_label = _old_match(chosen_tr.continues_version_id)
    return TemporalResolution(
        unit_id=unit.unit_id,
        status="TRANSITION_APPLIED",
        as_of=as_of,
        as_of_source=as_of_source,
        event_date=event_date,
        selected_version_id=chosen_tr.continues_version_id,
        companion_version_ids=tuple(dict.fromkeys(tr.source_version_id for tr in matched_trs)),
        matched_old_version_id=matched_old_id,
        matched_old_label=matched_old_label,
        transition_before=chosen_tr.before,
        reason="transition_rule_applied",
    )
