"""Deterministic Decision Policy, Temporal, Applicability & Conflict Legal Rules."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from graphlib import CycleError, TopologicalSorter
from typing import Literal, TypeGuard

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
APPLICABILITY_RULES_VERSION = "1"
CONFLICT_RULES_VERSION = "1"

type FactSource = Literal["question", "state", "short_term_memory", "long_term_memory", "profile"]
type ApplicabilityStatus = Literal["SATISFIED", "NOT_SATISFIED", "UNKNOWN"]
type IssuerScope = Literal["EXTERNAL", "CTU", "UNIT"]
type IssuerLevel = Literal["CENTRAL", "MINISTRY", "UNIVERSITY", "UNIT"]
type DocumentClass = Literal["NORMATIVE", "ADMINISTRATIVE"]
type ConditionOp = Literal["eq", "neq", "in", "not_in", "gte", "gt", "lte", "lt"]
type PrecedenceStrategy = Literal[
    "HIGHER_LEGAL_HIERARCHY",
    "DELEGATED_UNIT_SPECIFIC",
    "SPECIALIZED_SCOPE",
    "NEWER_SAME_AUTHORITY",
]
type RuleRelationKind = Literal[
    "SINGLE",
    "COMPLEMENTARY",
    "RESOLVED_CONFLICT",
    "UNRESOLVED_CONFLICT",
    "NEEDS_CLARIFICATION",
    "NONE_APPLICABLE",
    "UNKNOWN",
]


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


def _norm_key(value: str) -> str:
    return " ".join(unicodedata.normalize("NFC", value).casefold().split())


_SUBJECT_DIMENSION_PATTERNS: tuple[tuple[str, str, re.Pattern[str]], ...] = (
    ("title", "Giảng viên cao cấp", re.compile(r"\bgiảng\s+viên\s+cao\s+cấp\b", re.IGNORECASE)),
    ("title", "Giảng viên chính", re.compile(r"\bgiảng\s+viên\s+chính\b", re.IGNORECASE)),
    ("title", "Trợ giảng", re.compile(r"\btrợ\s+giảng\b", re.IGNORECASE)),
    (
        "occupation",
        "Giảng viên",
        re.compile(
            r"\b(?:giảng\s+viên|viên\s+chức\s+giảng\s+dạy|cán\s+bộ\s+giảng\s+dạy|trợ\s+giảng)\b",
            re.IGNORECASE,
        ),
    ),
    ("occupation", "Chuyên viên", re.compile(r"\bchuyên\s+viên\b", re.IGNORECASE)),
    ("occupation", "Nghiên cứu viên", re.compile(r"\bnghiên\s+cứu\s+viên\b", re.IGNORECASE)),
    ("occupation", "Kỹ thuật viên", re.compile(r"\bkỹ\s+thuật\s+viên\b", re.IGNORECASE)),
    ("occupation", "Nghiên cứu sinh", re.compile(r"\bnghiên\s+cứu\s+sinh\b", re.IGNORECASE)),
    ("occupation", "Sinh viên", re.compile(r"\bsinh\s+viên\b", re.IGNORECASE)),
    ("employment", "Viên chức", re.compile(r"\bviên\s+chức\b", re.IGNORECASE)),
    (
        "employment",
        "Hợp đồng lao động",
        re.compile(
            r"\b(?:hợp\s+đồng\s+lao\s+động|người\s+lao\s+động\s+hợp\s+đồng|"
            r"(?:giảng\s+viên|chuyên\s+viên|nhân\s+viên|cán\s+bộ)\s+hợp\s+đồng)\b",
            re.IGNORECASE,
        ),
    ),
    ("position", "Phó trưởng khoa", re.compile(r"\bphó\s+trưởng\s+khoa\b", re.IGNORECASE)),
    ("position", "Trưởng khoa", re.compile(r"\btrưởng\s+khoa\b", re.IGNORECASE)),
    ("position", "Phó trưởng phòng", re.compile(r"\bphó\s+trưởng\s+phòng\b", re.IGNORECASE)),
    ("position", "Trưởng phòng", re.compile(r"\btrưởng\s+phòng\b", re.IGNORECASE)),
    ("position", "Trưởng đơn vị", re.compile(r"\btrưởng\s+đơn\s+vị\b", re.IGNORECASE)),
    ("position", "Trưởng bộ môn", re.compile(r"\btrưởng\s+bộ\s+môn\b", re.IGNORECASE)),
)


_NEGATED_SUBJECT_PREFIX = re.compile(
    r"(?:\b(?:không\s+phải|chẳng\s+phải|không\s+là|không\s+còn\s+là|chưa\s+phải)"
    r"\s*(?:là\s+)?(?:nhóm\s+|đối\s+tượng\s+)?)$",
    re.IGNORECASE,
)
_NEGATED_ORG_PREFIX = re.compile(
    r"(?:\b(?:không\s+(?:thuộc|ở|tại|công\s+tác\s+tại|làm\s+việc\s+tại)"
    r"|(?:không|chẳng|chưa)\s+phải\s+(?:ở|thuộc|tại|của)?)\s*)$",
    re.IGNORECASE,
)
_SPEAKER_SELF_CUE = re.compile(
    r"\b(?:(?:còn|cho|của|với) (?:tôi|mình)|bản thân|"
    r"(?:tôi|mình) (?:là|ở|thuộc|đang|có|làm|công tác|được|hưởng|không phải|thì|sinh|(?:đã )?nộp))\b",
    re.IGNORECASE,
)


def same_colleague(text: str) -> bool:
    return bool(re.search(r"\bđồng nghiệp (?:đó|ấy|này|vừa nêu)\b", _norm_key(text)))


def refers_to_speaker(text: str) -> bool:
    normalized = " ".join(unicodedata.normalize("NFC", text).split())
    return _SPEAKER_SELF_CUE.search(normalized) is not None


def _extract_subject_matches(text: str) -> tuple[dict[str, str], list[tuple[str, str]]]:
    normalized = " ".join(unicodedata.normalize("NFC", text).split())
    found: dict[str, str] = {}
    excluded: list[tuple[str, str]] = []
    negated_spans: list[tuple[int, int]] = []
    for dimension, canonical, pattern in _SUBJECT_DIMENSION_PATTERNS:
        for match in pattern.finditer(normalized):
            if any(start <= match.start() and match.end() <= end for start, end in negated_spans):
                continue
            if _NEGATED_SUBJECT_PREFIX.search(normalized[: match.start()]):
                negated_spans.append((match.start(), match.end()))
                if (dimension, canonical) not in excluded:
                    excluded.append((dimension, canonical))
                continue
            if dimension not in found:
                found[dimension] = canonical
                break
    return found, excluded


_GENERAL_SUBJECT = re.compile(
    r"\b(?:cán bộ|giáo viên|công chức|học viên|người lao động|nhân viên|người học)\b"
)


def preserves_case_condition(claim: str, source: str) -> bool:
    """Keep a qualified provision intact unless the qualification concerns a separate act."""
    text, quote = _norm_key(claim), _norm_key(source)
    if text == quote:
        return True
    if "được" in quote.split() and "phải" in text.split() and "phải" not in quote.split():
        return False
    if re.search(r"\b(?:từ đủ|trở lên|không trong thời gian)\b", quote):
        return False
    if "trường hợp" not in quote:
        return True
    # Only accept a verbatim first clause followed by a distinct, explicitly named activity.
    # The Verifier still checks the meaning against the entire quote.
    parts = re.split(r"[;.]\s+", quote, maxsplit=1)
    if len(parts) != 2 or parts[0] != text.rstrip(".") or "trường hợp" in parts[0]:
        return False
    activity = re.match(r"việc (.+?) trong trường hợp\b", parts[1])
    if not activity or re.search(
        r"\b(?:này|đó|trên|nêu trên|chi trả|thanh toán|giải ngân|thực hiện)\b", activity[1]
    ):
        return False
    return set(activity[1].split()).isdisjoint(parts[0].split())


def subjects_match_source(claim: str, source: str) -> bool:
    """A Claim can mention multiple groups in one dimension, unlike a profile."""

    def groups(text: str) -> set[str] | None:
        normalized = _norm_key(text)
        spans = set()
        for _, _, pattern in (*_SUBJECT_DIMENSION_PATTERNS, ("", "", _GENERAL_SUBJECT)):
            for match in pattern.finditer(normalized):
                if _NEGATED_SUBJECT_PREFIX.search(normalized[: match.start()]):
                    return None  # Preserve exclusions verbatim.
                spans.add(match.span())
        # A title such as “Phó trưởng khoa” is not also a mention of “Trưởng khoa”.
        names = set()
        end = 0
        for start, stop in sorted(spans, key=lambda span: (span[0], -span[1])):
            if start >= end:
                names.add(normalized[start:stop])
                end = stop
        return names

    if _norm_key(claim) == _norm_key(source):
        return True
    claimed, stated = groups(claim), groups(source)
    return claimed is not None and stated is not None and claimed <= stated


def extract_subject_dimensions(text: str) -> dict[str, str]:
    """Deterministically extract verified subject dimensions from a position label or question."""
    return _extract_subject_matches(text)[0]


_ASKING_FOR_OTHER_CUE = re.compile(
    r"\b(?:hỏi\s+(?:hộ|thay|giúp)|tra\s+giúp|tra\s+thay|hỏi\s+cho\s+đồng\s+nghiệp|"
    r"cho\s+đồng\s+nghiệp|của\s+đồng\s+nghiệp|đồng\s+nghiệp(?:\s+của\s+tôi|\s+là|\s+ở|\s+thuộc)?|"
    r"bạn\s+đồng\s+nghiệp)\b",
    re.IGNORECASE,
)
_OTHER_FILING = re.compile(
    r"\b(?:không phải (?:là )?hồ sơ của (?:tôi|mình)(?: năm \d{4})?,? )?"
    r"mà là hồ sơ (?:(?:vừa nêu|đó|ấy|cũ|trước) )?của người khác\b",
    re.IGNORECASE,
)
_TENURE_DURATION = r"(?:(dưới|chưa đủ|ít hơn|từ đủ|đủ|từ|trên|hơn) )?(\d{1,2})\s*năm\b( trở lên)?"
_TENURE_YEARS_CUE = re.compile(
    r"\b(?:thâm niên|(?:công tác|làm việc)(?: tại trường)?(?: được)?) (?:là )?" + _TENURE_DURATION
)
_BARE_TENURE_CUE = re.compile(
    r"(?:^|[,;] )"
    + _TENURE_DURATION
    + r"(?=$|[,.!?;]| (?:và|nhưng|đã|chưa|không|đang|công tác|làm việc)\b)"
)
_TENURE_BOUND = re.compile(r"(<|>|>=)(\d{1,2})")
_BOUND_OPS: dict[str, ConditionOp] = {"<": "lt", ">": "gt", ">=": "gte"}
_PROBATION_CUE = re.compile(
    r"\b(?:(?P<active>đang|chưa hết|chưa qua|trong thời gian|còn|giảng viên)|"
    r"không(?: còn| đang| trong thời gian)?|đã hết|hết|qua) tập sự\b"
)
_HAS_PHD_CUE = re.compile(
    r"\b(?:có\s+(?:bằng\s+)?tiến\s+sĩ|học\s+vị\s+tiến\s+sĩ|là\s+tiến\s+sĩ)\b", re.IGNORECASE
)
_NO_PHD_CUE = re.compile(r"\b(?:chưa|không)\s+có\s+(?:bằng\s+)?tiến\s+sĩ\b", re.IGNORECASE)
DATE_TOKEN = r"(?:\d{4}-\d{2}-\d{2}|\d{1,2}[/.-]\d{1,2}[/.-]\d{4})"
NON_LEGAL_DATE_PHRASE = re.compile(
    r"(?:\b(?:ngày\s+)?(?:ban hành|ký(?:\s+ban\s+hành)?|ghi nhận|cập nhật|"
    r"kích hoạt(?:\s+release)?|phát hành)\s*:?\s*(?:(?:vào|lúc|là)\s+)?(?:ngày\s+)?"
    + DATE_TOKEN
    + r"|(?:\bsố\s+\d+|[0-9A-Za-zÀ-ỹĐđ]+[/-][0-9A-Za-zÀ-ỹĐđ/.-]+)\)?\s+ngày\s+"
    + DATE_TOKEN
    + r")",
    re.IGNORECASE,
)
NON_SUBMISSION_DATE = re.compile(
    r"\b(?:chưa|không|phải|cần|sẽ|dự kiến|dự định|hạn(?: cuối)?(?: để)?)\s+"
    r"(?:được\s+)?nộp(?:\s+hồ\s+sơ)?\s*(?:(?:là|vào|trước|đến|tới|chậm nhất)\s+)?"
    r"(?:ngày\s+)?" + DATE_TOKEN,
    re.IGNORECASE,
)
_CLARIFY_DATE_VN = re.compile(
    r"\b(?:ngày\s+)?(\d{1,2})\s+tháng\s+(\d{1,2})\s+năm\s+(\d{4})\b", re.IGNORECASE
)
_CLARIFY_DATE_ISO = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")
_CLARIFY_DATE_DMY = re.compile(r"\b(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})\b")


@dataclass(frozen=True)
class QuestionApplicability:
    asking_for_other: bool
    facts: tuple[SourcedFact, ...]
    excluded_facts: tuple[tuple[str, str], ...] = ()


def _extract_facts_from_clause(
    clause: str,
    org_aliases: tuple[tuple[str, str], ...],
    *,
    asked_tenure: bool = False,
) -> tuple[dict[str, SourcedFact], list[tuple[str, str]]]:
    lowered = clause.casefold()
    facts: dict[str, SourcedFact] = {}
    dims, excluded = _extract_subject_matches(clause)
    for dim, val in dims.items():
        facts[dim] = SourcedFact(dim, val, "question", label=val)

    sorted_aliases = sorted(org_aliases, key=lambda pair: len(pair[0]), reverse=True)
    negated_org_spans: list[tuple[int, int]] = []
    for alias, org_key in sorted_aliases:
        alias_norm = _norm_key(alias)
        if len(alias_norm) < 2:
            continue
        for match in re.finditer(rf"(?<!\w){re.escape(alias_norm)}(?!\w)", lowered):
            if any(
                start <= match.start() and match.end() <= end for start, end in negated_org_spans
            ):
                continue
            if _NEGATED_ORG_PREFIX.search(lowered[: match.start()]):
                negated_org_spans.append((match.start(), match.end()))
                if ("organization", org_key) not in excluded:
                    excluded.append(("organization", org_key))
                continue
            if "organization" not in facts:
                facts["organization"] = SourcedFact(
                    "organization", org_key, "question", label=alias
                )
                break
        if "organization" in facts:
            break

    tenure = _TENURE_YEARS_CUE.search(lowered)
    if tenure is None and asked_tenure:
        tenure = _BARE_TENURE_CUE.search(lowered)
    if tenure:
        prefix, years, suffix = tenure.groups()
        negated = re.search(r"\b(?:chưa|không)(?: có)? $", lowered[: tenure.start()])
        if negated or prefix in ("dưới", "chưa đủ", "ít hơn"):
            bound = "<"
        elif prefix in ("trên", "hơn"):
            bound = ">"
        else:
            bound = ">=" if prefix or suffix else ""
        if not negated or prefix == "đủ":
            facts["years_of_service"] = SourcedFact(
                "years_of_service", bound + years if bound else int(years), "question"
            )
    if m := _PROBATION_CUE.search(lowered):
        facts["on_probation"] = SourcedFact("on_probation", bool(m["active"]), "question")
    if _NO_PHD_CUE.search(clause):
        facts["has_phd"] = SourcedFact("has_phd", False, "question")
    elif _HAS_PHD_CUE.search(clause):
        facts["has_phd"] = SourcedFact("has_phd", True, "question")
    return facts, excluded


def without_unrelated_dates(text: str) -> str:
    return NON_SUBMISSION_DATE.sub(" ", NON_LEGAL_DATE_PHRASE.sub(" ", text))


def _parse_clarify_date(text: str) -> date | None:
    normalized = _CLARIFY_DATE_VN.sub(r"\1/\2/\3", text)
    # A cutoff or discarded filing is not an answer to “when was it filed?”.
    relevant = re.sub(
        r"\b(?:bỏ qua hồ sơ (?:cũ )?(?:đã )?nộp |xét (?:tại |vào )?)(?:ngày )?" + DATE_TOKEN,
        " ",
        normalized,
        flags=re.IGNORECASE,
    )
    cleaned = without_unrelated_dates(
        re.sub(r"\btính (?:đến|tới) (?:ngày )?" + DATE_TOKEN, " ", relevant, flags=re.IGNORECASE)
    )
    # Alternatives belong to the same proposed or discarded filing.
    label = r"ngày nộp(?: hồ sơ)?(?: là|:)?"
    submission = rf"(?:{label}|nộp(?: hồ sơ)?(?: vào)?)"
    cleaned = re.sub(
        rf"\bbỏ qua hồ sơ(?: cũ)?\s*\({label}[^()]*\)"
        rf"|\b(?:dự kiến|dự định|bỏ qua hồ sơ(?: cũ)?)\s*\(?{label}\s*(?:ngày )?{DATE_TOKEN}"
        r"(?:,? (?:hoặc|hay)\b.*?(?=[.!?;](?: |$)|,? (?:nhưng |thực tế |cuối cùng |"
        r"(?:tôi |mình )?đã nộp)(?!(?:(?:tôi|mình) )?(?:đang )?định nộp\b)|$))?",
        " ",
        cleaned,
        flags=re.IGNORECASE,
    )
    # An intention is not proof of filing. Keep all dates in the ambiguity
    # check so removing a planned date cannot promote a different candidate.
    without_plans = re.sub(
        r"\b(?:đang|tôi|mình) định nộp(?: hồ sơ)?(?: vào)? (?:ngày )?" + DATE_TOKEN,
        " ",
        cleaned,
        flags=re.IGNORECASE,
    )
    if without_plans != relevant and not re.search(
        rf"\b{submission} (?:ngày )?{DATE_TOKEN}",
        without_plans,
        re.IGNORECASE,
    ):
        return None
    found: set[date | None] = set()
    for match in _CLARIFY_DATE_ISO.finditer(cleaned):
        try:
            found.add(date(int(match[1]), int(match[2]), int(match[3])))
        except ValueError:
            found.add(None)
    for match in _CLARIFY_DATE_DMY.finditer(cleaned):
        try:
            found.add(date(int(match[3]), int(match[2]), int(match[1])))
        except ValueError:
            found.add(None)
    if None in found or len(found) != 1:
        return None
    return next(iter(found))


def _other_subject(text: str) -> re.Match[str] | None:
    proxy = _ASKING_FOR_OTHER_CUE.search(text)
    filing = _OTHER_FILING.search(text)
    if not filing or (proxy and proxy.start() < filing.start()):
        return proxy
    # Keep the corrected filing unless the speaker describes their own case
    # again before asking for someone else.
    if proxy and refers_to_speaker(text[filing.end() : proxy.start()]):
        return proxy
    return filing


def target_clause(text: str) -> str:
    normalized = " ".join(unicodedata.normalize("NFC", text).split())
    other = _other_subject(normalized)
    if other and refers_to_speaker(normalized[: other.start()]):
        return normalized[other.end() :].strip()
    return normalized


def clarification_mentions_date(reply: str) -> bool:
    text = target_clause(reply)
    return any(
        pattern.search(text) for pattern in (_CLARIFY_DATE_VN, _CLARIFY_DATE_ISO, _CLARIFY_DATE_DMY)
    )


def refers_to_same_filing(reply: str, filing: str) -> bool:
    text = target_clause(reply).casefold()
    other_year = rf"(?: của (?:tôi|mình))?(?: (?:đã )?nộp)? năm (?!{filing[:4]}\b)\d{{4}}\b"
    skip = r"(?:^|(?<=[.!?] ))bỏ qua "
    # Only discard a separate, complete exclusion. In “không phải A hay B”
    # the negation still applies to B.
    text = re.sub(
        rf"(?:\bkhông phải (?:là )?|{skip})"
        rf"hồ sơ(?: cũ)?(?: của người khác|{other_year})"
        r"(?=[.!?]|$|,? mà là\b|, vẫn là\b)",
        "",
        text,
    )
    reference = r"(?:cùng hồ sơ|hồ sơ (?:vừa nêu|đó|ấy|cũ|trước))"
    if not re.search(rf"\b{reference}\b", text) or re.search(
        rf"\b{reference}(?:{other_year}| của người khác\b)", text
    ):
        return False
    return not re.search(
        rf"(?:{skip}|\b(?:không|chẳng) (?:phải |còn )(?:là )?)"
        rf"(?:{reference}|hồ sơ của (?:tôi|mình))\b"
        r"|\b(?:hồ sơ (?:khác|mới)|(?:chưa|không) (?:biết|nhớ) ngày nộp)\b",
        text,
    )


def extract_clarification_facts(
    reply: str,
    *,
    asked_facts: Sequence[str],
    org_aliases: Sequence[tuple[str, str]] = (),
) -> tuple[tuple[SourcedFact, ...], tuple[tuple[str, str], ...], date | None]:
    """Deterministically extract user_facts and optional filing date from a clarification reply."""
    normalized = target_clause(reply)
    masked_dates = _CLARIFY_DATE_VN.sub(" ", normalized)
    asked = set(asked_facts)
    raw_facts, excluded = _extract_facts_from_clause(
        masked_dates, tuple(org_aliases), asked_tenure="years_of_service" in asked
    )
    if "on_probation" in asked:
        short = normalized.casefold().rstrip(".!")
        if short in ("tập sự", "chính thức"):
            raw_facts["on_probation"] = SourcedFact("on_probation", short == "tập sự", "state")

    event_date = _parse_clarify_date(normalized) if "event_date" in asked else None
    state_facts = tuple(
        SourcedFact(f.key, f.value, "state", label=f.label) for f in raw_facts.values()
    )
    return state_facts, tuple(excluded), event_date


def _collect_predicates(expr: ConditionExpr) -> list[FactPredicate]:
    if isinstance(expr, FactPredicate):
        return [expr]
    if isinstance(expr, (AllOf, AnyOf)):
        out: list[FactPredicate] = []
        for item in expr.items:
            out.extend(_collect_predicates(item))
        return out
    return [*_collect_predicates(expr.base), *_collect_predicates(expr.exception)]


def build_clarification_options(
    missing_keys: Sequence[str],
    *,
    units: Sequence[ApplicabilityUnitInput] = (),
) -> tuple[str, ...]:
    """Derive suggested clarification options strictly from verified graph metadata/conditions."""
    keys = list(dict.fromkeys(missing_keys))
    if not keys:
        return ()
    options: list[str] = []

    def add(value: str) -> None:
        if value and value not in options:
            options.append(value)

    key_set = set(keys)
    if "years_of_service" in key_set:
        thresholds: set[int] = set()
        for unit in units:
            for cond in unit.conditions:
                if not cond.verified or not cond.source_fragment_id or cond.expression is None:
                    continue
                for pred in _collect_predicates(cond.expression):
                    if pred.fact_key != "years_of_service":
                        continue
                    value = pred.value
                    if pred.op not in ("gte", "lt") or not _is_number(value):
                        return ()
                    if not 0 < value < 100 or int(value) != value:
                        return ()
                    thresholds.add(int(value))
        if len(thresholds) != 1:
            return ()
        n = thresholds.pop()
        under = f"Thâm niên dưới {n} năm"
        if "on_probation" in key_set:
            return (f"Thâm niên từ đủ {n} năm, đã hết tập sự", under, "Đang tập sự")
        return (f"Thâm niên từ đủ {n} năm trở lên", under)

    primary = keys[0]
    if primary == "on_probation":
        return ("Đã hết tập sự", "Đang tập sự")
    if primary == "has_phd":
        return ("Có bằng tiến sĩ", "Chưa có bằng tiến sĩ")
    if primary == "organization":
        for unit in units:
            for org in unit.organizations:
                if org.verified and org.source_fragment_id and not org.is_general:
                    add(org.org_name)
        return tuple(options)
    if primary in ("occupation", "employment", "title", "position"):
        for unit in units:
            for subj in unit.subjects:
                if subj.verified and subj.source_fragment_id and subj.dimension == primary:
                    add(subj.name)
        return tuple(options)
    return ()


def extract_question_applicability(
    question: str,
    *,
    org_aliases: tuple[tuple[str, str], ...] = (),
) -> QuestionApplicability:
    """Deterministically extract explicit subject/org/condition facts and colleague-ask cue."""
    normalized = " ".join(unicodedata.normalize("NFC", question).split())
    other = _other_subject(normalized)
    asking_for_other = other is not None
    if other:
        facts, excluded = _extract_facts_from_clause(normalized[other.end() :], org_aliases)
        before = normalized[: other.start()]
        if not facts and not excluded and not refers_to_speaker(before):
            facts, excluded = _extract_facts_from_clause(before, org_aliases)
    else:
        facts, excluded = _extract_facts_from_clause(normalized, org_aliases)
        # “Thế còn giảng viên tập sự?” changes the case, not the speaker's job.
        if (
            re.match(r"(?:(?:thế|vậy) )?còn ", normalized, re.IGNORECASE)
            and not refers_to_speaker(normalized)
            and _IDENTITY_DIMS.intersection(facts)
        ):
            asking_for_other = True

    return QuestionApplicability(
        asking_for_other=asking_for_other,
        facts=tuple(facts.values()),
        excluded_facts=tuple(excluded),
    )


@dataclass(frozen=True)
class SourcedFact:
    key: str
    value: str | int | float | bool
    source: FactSource
    label: str | None = None


@dataclass(frozen=True)
class ProfileHint:
    """Typed profile hint from authenticated session or Seam 3 fixture.

    software_role is explicitly ignored for legal Subject matching (AC1 / E-05).
    """

    org_id: str | None = None
    organization_name: str | None = None
    position: str | None = None
    dimensions: tuple[tuple[str, str], ...] = ()
    software_role: Literal["USER", "LEGAL_OFFICER", "ADMIN"] | None = None
    account_only_unit: bool = True


@dataclass(frozen=True)
class ApplicabilityContext:
    question_facts: tuple[SourcedFact, ...] = ()
    excluded_facts: tuple[tuple[str, str], ...] = ()
    state_facts: tuple[SourcedFact, ...] = ()
    short_term_facts: tuple[SourcedFact, ...] = ()
    long_term_facts: tuple[SourcedFact, ...] = ()
    profile: ProfileHint | None = None
    asking_for_other: bool = False
    organization_parents: tuple[tuple[str, str], ...] = ()
    verified_org_keys: frozenset[str] = frozenset()
    org_aliases: tuple[tuple[str, str], ...] = ()


@dataclass(frozen=True)
class SubjectRequirement:
    dimension: str
    name: str
    source_fragment_id: str | None = None
    verified: bool = True


@dataclass(frozen=True)
class OrgRequirement:
    org_key: str
    org_name: str
    effective_from: date | None = None
    effective_to: date | None = None
    source_fragment_id: str | None = None
    verified: bool = True
    is_general: bool = False


@dataclass(frozen=True)
class FactPredicate:
    fact_key: str
    op: ConditionOp
    value: str | int | float | bool | tuple[str, ...]


@dataclass(frozen=True)
class AllOf:
    items: tuple[ConditionExpr, ...]


@dataclass(frozen=True)
class AnyOf:
    items: tuple[ConditionExpr, ...]


@dataclass(frozen=True)
class Exclude:
    base: ConditionExpr
    exception: ConditionExpr


type ConditionExpr = FactPredicate | AllOf | AnyOf | Exclude


@dataclass(frozen=True)
class ConditionInput:
    condition_id: str
    text: str
    source_fragment_id: str | None
    verified: bool = True
    expression: ConditionExpr | None = None


@dataclass(frozen=True)
class ApplicabilityUnitInput:
    unit_id: str
    version_id: str
    doc_id: str
    doc_label: str
    unit_label: str
    subjects: tuple[SubjectRequirement, ...] = ()
    organizations: tuple[OrgRequirement, ...] = ()
    conditions: tuple[ConditionInput, ...] = ()
    audience_hints: tuple[str, ...] = ()
    issuer_scope: IssuerScope = "CTU"
    issuer_level: IssuerLevel = "UNIVERSITY"
    document_class: DocumentClass = "ADMINISTRATIVE"
    legal_rank: int = 0
    topic: str | None = None
    norm_aspect: str | None = None
    norm_value: str | None = None
    complementary_to: tuple[str, ...] = ()
    authority_verified: bool = False
    delegation_verified: bool = False
    delegation_source_version_id: str | None = None
    delegation_source_fragment_id: str | None = None
    temporal_status: TemporalStatus = "ACTIVE"
    issuer: str | None = None


@dataclass(frozen=True)
class UsedAssumption:
    key: str
    value: str
    source: Literal["profile", "long_term_memory", "short_term_memory"]
    label: str | None = None


@dataclass(frozen=True)
class ApplicabilityEvaluation:
    unit_id: str
    version_id: str
    status: ApplicabilityStatus
    subject_status: ApplicabilityStatus
    organization_status: ApplicabilityStatus
    condition_status: ApplicabilityStatus
    used_assumptions: tuple[UsedAssumption, ...] = ()
    missing_facts: tuple[FactRequirement, ...] = ()
    verbatim_conditions: tuple[tuple[str, str], ...] = ()
    audience_hint_matched: bool = False
    reason: str | None = None
    rules_version: str = APPLICABILITY_RULES_VERSION


def _resolve_org_key(raw: str, ctx: ApplicabilityContext) -> str | None:
    if not raw.strip():
        return None
    alias_map = {_norm_key(alias): key for alias, key in ctx.org_aliases}
    norm = _norm_key(raw)
    if norm in alias_map:
        mapped = alias_map[norm]
        if not ctx.verified_org_keys or mapped in ctx.verified_org_keys:
            return mapped
    if not ctx.verified_org_keys or raw in ctx.verified_org_keys:
        return raw
    for verified_key in ctx.verified_org_keys:
        if _norm_key(verified_key) == norm:
            return verified_key
    return None


def _profile_facts(ctx: ApplicabilityContext) -> dict[str, SourcedFact]:
    if ctx.asking_for_other or ctx.profile is None:
        return {}
    profile = ctx.profile
    facts: dict[str, SourcedFact] = {}
    # Never derive any legal Subject from profile.software_role (USER/LEGAL_OFFICER/ADMIN).
    if profile.position:
        extracted = extract_subject_dimensions(profile.position)
        for dim, val in extracted.items():
            facts[dim] = SourcedFact(dim, val, "profile", label=profile.position)
    for dim, val in profile.dimensions:
        if dim and val:
            facts[dim] = SourcedFact(dim, val, "profile", label=val)
    org_key: str | None = None
    org_label = profile.organization_name or profile.org_id
    if profile.org_id and not profile.account_only_unit:
        org_key = _resolve_org_key(profile.org_id, ctx)
    if org_key is None and profile.organization_name:
        alias_map = {_norm_key(alias): key for alias, key in ctx.org_aliases}
        mapped = alias_map.get(_norm_key(profile.organization_name))
        if mapped and (not ctx.verified_org_keys or mapped in ctx.verified_org_keys):
            org_key = mapped
    if org_key is not None:
        facts["organization"] = SourcedFact("organization", org_key, "profile", label=org_label)
    return facts


_IDENTITY_DIMS = frozenset({"occupation", "employment", "title", "position", "organization"})


def resolve_effective_facts(ctx: ApplicabilityContext) -> dict[str, SourcedFact]:
    """Merge target facts with strict precedence: question > state > STM > LTM > profile."""
    effective: dict[str, SourcedFact] = {}
    if not ctx.asking_for_other:
        effective.update(_profile_facts(ctx))
        for fact in ctx.long_term_facts:
            effective[fact.key] = _normalize_org_fact(fact, ctx)
    for layer in (ctx.short_term_facts, ctx.state_facts, ctx.question_facts):
        if layer is ctx.question_facts:
            normalized_q = [_normalize_org_fact(f, ctx) for f in layer]
            contradicts_profile = any(
                f.key in _IDENTITY_DIMS
                and (prev := effective.get(f.key)) is not None
                and prev.source in ("profile", "long_term_memory")
                and _norm_key(str(prev.value)) != _norm_key(str(f.value))
                for f in normalized_q
            )
            if contradicts_profile:
                for dim in _IDENTITY_DIMS:
                    if (stale := effective.get(dim)) is not None and stale.source in (
                        "profile",
                        "long_term_memory",
                    ):
                        effective.pop(dim, None)
            for normalized in normalized_q:
                # A more precise reply may refine, but never contradict, the original bound.
                if (
                    normalized.key == "years_of_service"
                    and isinstance(normalized.value, str)
                    and (bound := _TENURE_BOUND.fullmatch(normalized.value))
                    and (reply := effective.get(normalized.key))
                    and reply.source == "state"
                ):
                    original = FactPredicate(normalized.key, _BOUND_OPS[bound[1]], int(bound[2]))
                    status, _, missing = _eval_predicate(original, effective)
                    if status == "SATISFIED" or missing:
                        continue
                effective[normalized.key] = normalized
            for ex_key, ex_val in ctx.excluded_facts:
                resolved_val = (
                    _resolve_org_key(ex_val, ctx) or ex_val if ex_key == "organization" else ex_val
                )
                prev = effective.get(ex_key)
                if (
                    prev is not None
                    and prev.source in ("profile", "long_term_memory")
                    and _norm_key(str(prev.value)) == _norm_key(resolved_val)
                ):
                    effective.pop(ex_key, None)
            continue
        for fact in layer:
            effective[fact.key] = _normalize_org_fact(fact, ctx)
    return effective


def _normalize_org_fact(fact: SourcedFact, ctx: ApplicabilityContext) -> SourcedFact:
    if fact.key != "organization" or not isinstance(fact.value, str):
        return fact
    resolved = _resolve_org_key(fact.value, ctx)
    if resolved is not None and resolved != fact.value:
        return SourcedFact(fact.key, resolved, fact.source, label=fact.label or fact.value)
    return fact


def _org_matches(target_key: str, required_key: str, parents: tuple[tuple[str, str], ...]) -> bool:
    if _norm_key(target_key) == _norm_key(required_key):
        return True
    parent_map: dict[str, list[str]] = {}
    for child, parent in parents:
        parent_map.setdefault(_norm_key(child), []).append(_norm_key(parent))
    goal = _norm_key(required_key)
    stack = [_norm_key(target_key)]
    seen: set[str] = set()
    while stack:
        cur = stack.pop()
        if cur in seen:
            continue
        seen.add(cur)
        for parent in parent_map.get(cur, ()):
            if parent == goal:
                return True
            stack.append(parent)
    return False


def _is_number(val: object) -> TypeGuard[int | float]:
    return isinstance(val, (int, float)) and not isinstance(val, bool)


def _eval_predicate(
    pred: FactPredicate, effective: dict[str, SourcedFact]
) -> tuple[ApplicabilityStatus, tuple[SourcedFact, ...], tuple[str, ...]]:
    fact = effective.get(pred.fact_key)
    if fact is None:
        return "UNKNOWN", (), (pred.fact_key,)
    actual = fact.value
    target = pred.value
    matched: bool | None = None
    if pred.fact_key == "years_of_service" and isinstance(actual, str):
        # A stated bound determines a result only if all possible tenures agree.
        bound = _TENURE_BOUND.fullmatch(actual)
        if not bound or not _is_number(target):
            return "UNKNOWN", (), ()
        limit = int(bound[2])
        if bound[1] == "<" and limit <= target:
            matched = pred.op in ("lt", "lte", "neq")
        elif bound[1] != "<" and (limit > target or (limit == target and bound[1] == ">")):
            matched = pred.op in ("gt", "gte", "neq")
        elif bound[1] == ">=" and limit == target and pred.op in ("gte", "lt"):
            matched = pred.op == "gte"
        else:
            return "UNKNOWN", (), (pred.fact_key,)
    elif pred.op == "eq":
        if isinstance(actual, str) and isinstance(target, str):
            matched = _norm_key(actual) == _norm_key(target)
        elif isinstance(actual, bool) or isinstance(target, bool):
            matched = type(actual) is type(target) and actual == target
        elif _is_number(actual) and _is_number(target):
            matched = float(actual) == float(target)
        else:
            matched = False
    elif pred.op == "neq":
        eq_status, used, missing = _eval_predicate(
            FactPredicate(pred.fact_key, "eq", target), effective
        )
        if eq_status == "UNKNOWN":
            return "UNKNOWN", used, missing
        return ("NOT_SATISFIED" if eq_status == "SATISFIED" else "SATISFIED"), used, ()
    elif pred.op in ("in", "not_in") and isinstance(target, tuple):
        norm_targets = {_norm_key(t) for t in target}
        in_set = _norm_key(str(actual)) in norm_targets
        matched = in_set if pred.op == "in" else not in_set
    elif pred.op in ("gte", "gt", "lte", "lt") and _is_number(actual) and _is_number(target):
        a_num, t_num = float(actual), float(target)
        if pred.op == "gte":
            matched = a_num >= t_num
        elif pred.op == "gt":
            matched = a_num > t_num
        elif pred.op == "lte":
            matched = a_num <= t_num
        else:
            matched = a_num < t_num
    if matched is None:
        return "UNKNOWN", (), ()
    return ("SATISFIED" if matched else "NOT_SATISFIED"), (fact,), ()


def _eval_condition_expr(
    expr: ConditionExpr, effective: dict[str, SourcedFact]
) -> tuple[ApplicabilityStatus, tuple[SourcedFact, ...], tuple[str, ...]]:
    if isinstance(expr, FactPredicate):
        return _eval_predicate(expr, effective)
    if isinstance(expr, AllOf):
        if not expr.items:
            return "UNKNOWN", (), ()
        used: list[SourcedFact] = []
        missing: list[str] = []
        any_unknown = False
        for item in expr.items:
            st, u, m = _eval_condition_expr(item, effective)
            if st == "NOT_SATISFIED":
                return "NOT_SATISFIED", u, ()
            used.extend(u)
            if st == "UNKNOWN":
                any_unknown = True
                for k in m:
                    if k not in missing:
                        missing.append(k)
        return ("UNKNOWN" if any_unknown else "SATISFIED"), tuple(used), tuple(missing)
    if isinstance(expr, AnyOf):
        if not expr.items:
            return "UNKNOWN", (), ()
        used = []
        missing = []
        any_unknown = False
        for item in expr.items:
            st, u, m = _eval_condition_expr(item, effective)
            if st == "SATISFIED":
                return "SATISFIED", u, ()
            used.extend(u)
            if st == "UNKNOWN":
                any_unknown = True
                for k in m:
                    if k not in missing:
                        missing.append(k)
        return ("UNKNOWN" if any_unknown else "NOT_SATISFIED"), tuple(used), tuple(missing)
    # Exclude(base, exception) == base AND NOT exception
    base_st, base_u, base_m = _eval_condition_expr(expr.base, effective)
    if base_st == "NOT_SATISFIED":
        return "NOT_SATISFIED", base_u, ()
    exc_st, exc_u, exc_m = _eval_condition_expr(expr.exception, effective)
    if exc_st == "SATISFIED":
        return "NOT_SATISFIED", exc_u, ()
    if base_st == "SATISFIED" and exc_st == "NOT_SATISFIED":
        return "SATISFIED", (*base_u, *exc_u), ()
    missing = list(dict.fromkeys((*base_m, *exc_m)))
    return "UNKNOWN", (*base_u, *exc_u), tuple(missing)


def _record_assumption(fact: SourcedFact, bucket: list[UsedAssumption]) -> None:
    if fact.source not in ("profile", "long_term_memory", "short_term_memory"):
        return
    item = UsedAssumption(fact.key, str(fact.value), fact.source, label=fact.label)
    if item not in bucket:
        bucket.append(item)


def evaluate_applicability(
    unit: ApplicabilityUnitInput,
    ctx: ApplicabilityContext,
    *,
    as_of: date,
) -> ApplicabilityEvaluation:
    effective = resolve_effective_facts(ctx)
    assumptions: list[UsedAssumption] = []

    # 1. Subjects (AND across dimensions, OR within same dimension).
    subj_missing: list[FactRequirement] = []
    if not unit.subjects:
        subject_status: ApplicabilityStatus = "SATISFIED"
    elif any(not s.verified or not s.source_fragment_id for s in unit.subjects):
        subject_status = "UNKNOWN"
    else:
        by_dim: dict[str, list[SubjectRequirement]] = {}
        for req in unit.subjects:
            by_dim.setdefault(req.dimension, []).append(req)
        dim_results: list[ApplicabilityStatus] = []
        for dim, group in by_dim.items():
            fact = effective.get(dim)
            if fact is None:
                dim_results.append("UNKNOWN")
                subj_missing.append(
                    FactRequirement(
                        key=dim,
                        source_ref=group[0].source_fragment_id,
                        changes_conclusion=True,
                    )
                )
            else:
                allowed = {_norm_key(s.name) for s in group}
                matched = _norm_key(str(fact.value)) in allowed
                dim_results.append("SATISFIED" if matched else "NOT_SATISFIED")
                _record_assumption(fact, assumptions)
        if "NOT_SATISFIED" in dim_results:
            subject_status = "NOT_SATISFIED"
            subj_missing.clear()
        elif all(r == "SATISFIED" for r in dim_results):
            subject_status = "SATISFIED"
        else:
            subject_status = "UNKNOWN"

    # 2. Organizations (OR across listed orgs on same version).
    org_missing: list[FactRequirement] = []
    if not unit.organizations:
        org_status: ApplicabilityStatus = "SATISFIED"
    elif any(not o.verified or not o.source_fragment_id for o in unit.organizations):
        org_status = "UNKNOWN"
    else:
        org_results: list[ApplicabilityStatus] = []
        org_fact = effective.get("organization")
        for org in unit.organizations:
            if org.effective_to is not None and org.effective_to == as_of:
                org_results.append("UNKNOWN")
                continue
            if (org.effective_from is not None and as_of < org.effective_from) or (
                org.effective_to is not None and as_of > org.effective_to
            ):
                org_results.append("NOT_SATISFIED")
                continue
            if org.is_general:
                if org_fact is None or _org_matches(
                    str(org_fact.value), org.org_key, ctx.organization_parents
                ):
                    org_results.append("SATISFIED")
                else:
                    org_results.append("NOT_SATISFIED")
                    _record_assumption(org_fact, assumptions)
            else:
                if org_fact is None:
                    org_results.append("UNKNOWN")
                    org_missing.append(
                        FactRequirement(
                            key="organization",
                            source_ref=org.source_fragment_id,
                            changes_conclusion=True,
                        )
                    )
                elif _org_matches(str(org_fact.value), org.org_key, ctx.organization_parents):
                    org_results.append("SATISFIED")
                    _record_assumption(org_fact, assumptions)
                else:
                    org_results.append("NOT_SATISFIED")
                    _record_assumption(org_fact, assumptions)
        if "SATISFIED" in org_results:
            org_status = "SATISFIED"
            org_missing.clear()
        elif all(r == "NOT_SATISFIED" for r in org_results):
            org_status = "NOT_SATISFIED"
            org_missing.clear()
        else:
            org_status = "UNKNOWN"

    # 3. Conditions attached to this LegalUnitVersion (always preserve verbatim text + source).
    verbatim_conditions = tuple(
        (c.text, c.source_fragment_id)
        for c in unit.conditions
        if c.verified and c.source_fragment_id
    )
    cond_missing: list[FactRequirement] = []
    if not unit.conditions:
        condition_status: ApplicabilityStatus = "SATISFIED"
    else:
        cond_results: list[ApplicabilityStatus] = []
        missing_source = False
        for cond in unit.conditions:
            if not cond.verified or not cond.source_fragment_id or cond.expression is None:
                cond_results.append("UNKNOWN")
                missing_source = True
                continue
            c_st, c_used, c_missing = _eval_condition_expr(cond.expression, effective)
            cond_results.append(c_st)
            for used_fact in c_used:
                _record_assumption(used_fact, assumptions)
            if c_st == "UNKNOWN":
                if not c_missing:
                    missing_source = True
                for key in c_missing:
                    cond_missing.append(
                        FactRequirement(key, cond.source_fragment_id, changes_conclusion=True)
                    )
        if "NOT_SATISFIED" in cond_results:
            condition_status = "NOT_SATISFIED"
            cond_missing.clear()
        elif all(r == "SATISFIED" for r in cond_results):
            condition_status = "SATISFIED"
        else:
            condition_status = "UNKNOWN"
            if missing_source:
                cond_missing.clear()

    # 4. Combine with 3-valued AND.
    if "NOT_SATISFIED" in (subject_status, org_status, condition_status):
        overall: ApplicabilityStatus = "NOT_SATISFIED"
        missing: tuple[FactRequirement, ...] = ()
    elif subject_status == org_status == condition_status == "SATISFIED":
        overall = "SATISFIED"
        missing = ()
    else:
        overall = "UNKNOWN"
        seen_keys: set[str] = set()
        deduped: list[FactRequirement] = []
        for missing_req in (*subj_missing, *org_missing, *cond_missing):
            if missing_req.key not in seen_keys:
                seen_keys.add(missing_req.key)
                deduped.append(missing_req)
        # A user cannot resolve an unverified source or an unencoded condition.
        missing = (
            ()
            if any(
                status == "UNKNOWN" and not requirements
                for status, requirements in (
                    (subject_status, subj_missing),
                    (org_status, org_missing),
                    (condition_status, cond_missing),
                )
            )
            else tuple(deduped)
        )

    # 5. Document-level audience is strictly a non-filtering hint.
    eff_values = {_norm_key(str(f.value)) for f in effective.values()}
    audience_hint_matched = any(_norm_key(h) in eff_values for h in unit.audience_hints)

    return ApplicabilityEvaluation(
        unit_id=unit.unit_id,
        version_id=unit.version_id,
        status=overall,
        subject_status=subject_status,
        organization_status=org_status,
        condition_status=condition_status,
        used_assumptions=tuple(assumptions),
        missing_facts=missing,
        verbatim_conditions=verbatim_conditions,
        audience_hint_matched=audience_hint_matched,
    )


@dataclass(frozen=True)
class PrecedenceRule:
    """Versioned, sourced, release-bound legal reasoning rule (E-03, FR-QA-18)."""

    rule_id: str
    version: str
    release_id: str
    strategy: PrecedenceStrategy
    source_version_id: str | None
    source_fragment_id: str | None
    description: str
    verified: bool = True
    effective_from: date | None = None
    effective_to: date | None = None
    topic: str | None = None
    requires_delegation: bool = False


@dataclass(frozen=True)
class EvaluatedRegulation:
    unit: ApplicabilityUnitInput
    applicability: ApplicabilityEvaluation
    effective_from: date | None = None


@dataclass(frozen=True)
class AppliedPrecedence:
    rule_id: str
    rule_version: str
    release_id: str
    strategy: PrecedenceStrategy
    source_version_id: str
    source_fragment_id: str
    winner_version_id: str
    superseded_version_id: str
    delegation_source_version_id: str | None = None
    reason: str = ""


@dataclass(frozen=True)
class ConflictDetail:
    version_ids: tuple[str, ...]
    doc_labels: tuple[str, ...]
    topic: str | None
    norm_aspect: str | None
    reason: str


@dataclass(frozen=True)
class RegulationResolution:
    kind: RuleRelationKind
    selected_version_ids: tuple[str, ...]
    general_version_ids: tuple[str, ...]
    unit_specific_version_ids: tuple[str, ...]
    complementary_version_ids: tuple[str, ...]
    conflicting_version_ids: tuple[str, ...]
    superseded_version_ids: tuple[str, ...] = ()
    applied_precedence: tuple[AppliedPrecedence, ...] = ()
    conflicts: tuple[ConflictDetail, ...] = ()
    used_assumptions: tuple[UsedAssumption, ...] = ()
    missing_facts: tuple[FactRequirement, ...] = ()
    required_companions: tuple[tuple[str, tuple[str, ...]], ...] = ()
    rules_version: str = CONFLICT_RULES_VERSION


def _are_complementary(a: EvaluatedRegulation, b: EvaluatedRegulation) -> bool:
    if a.unit.unit_id == b.unit.unit_id or a.unit.version_id == b.unit.version_id:
        return True
    if (
        b.unit.unit_id in a.unit.complementary_to
        or b.unit.version_id in a.unit.complementary_to
        or a.unit.unit_id in b.unit.complementary_to
        or a.unit.version_id in b.unit.complementary_to
    ):
        return True
    if not a.unit.topic or not b.unit.topic or _norm_key(a.unit.topic) != _norm_key(b.unit.topic):
        return True
    aspect_a = _norm_key(a.unit.norm_aspect or "")
    aspect_b = _norm_key(b.unit.norm_aspect or "")
    if not aspect_a or not aspect_b:
        return False
    if aspect_a != aspect_b:
        return True
    value_a = _norm_key(a.unit.norm_value or "")
    return bool(value_a) and value_a == _norm_key(b.unit.norm_value or "")


def _has_verified_delegation(unit: ApplicabilityUnitInput) -> bool:
    return bool(
        unit.delegation_verified
        and (unit.delegation_source_version_id or "").strip()
        and (unit.delegation_source_fragment_id or "").strip()
    )


def _apply_precedence_strategy(
    rule: PrecedenceRule,
    a: EvaluatedRegulation,
    b: EvaluatedRegulation,
) -> EvaluatedRegulation | None:
    """Nominate a candidate. Delegation is checked uniformly before applying the rule."""
    if rule.strategy == "HIGHER_LEGAL_HIERARCHY":
        # Legal hierarchy ONLY (NORMATIVE > ADMINISTRATIVE, or verified legal_rank within NORMATIVE).
        # Organizational issuer_level alone is NEVER treated as higher legal hierarchy.
        norm_a = a.unit.document_class == "NORMATIVE"
        norm_b = b.unit.document_class == "NORMATIVE"
        if not norm_a and not norm_b:
            return None
        if norm_a != norm_b:
            return a if norm_a else b
        if (
            a.unit.legal_rank <= 0
            or b.unit.legal_rank <= 0
            or a.unit.legal_rank == b.unit.legal_rank
        ):
            return None
        return a if a.unit.legal_rank > b.unit.legal_rank else b

    if rule.strategy == "DELEGATED_UNIT_SPECIFIC":
        if a.unit.issuer_scope == "UNIT" and b.unit.issuer_scope == "CTU":
            return a
        if b.unit.issuer_scope == "UNIT" and a.unit.issuer_scope == "CTU":
            return b
        return None

    if rule.strategy == "SPECIALIZED_SCOPE":
        if a.unit.conditions != b.unit.conditions:
            return None

        def subjects(unit: ApplicabilityUnitInput) -> dict[str, set[str]]:
            groups: dict[str, set[str]] = {}
            for subject in unit.subjects:
                groups.setdefault(subject.dimension, set()).add(_norm_key(subject.name))
            return groups

        # AND across dimensions, OR within each. Every broader constraint must still hold.
        left, right = subjects(a.unit), subjects(b.unit)
        org_a, org_b = a.unit.organizations, b.unit.organizations
        if left == right and org_a == org_b:
            return None
        if org_a != org_b and ((org_a and org_b) or any(org.is_general for org in org_a + org_b)):
            # Different lists require hierarchy evidence unavailable to the resolver.
            return None
        if (org_a or not org_b) and all(
            key in left and left[key] <= names for key, names in right.items()
        ):
            return a
        if (org_b or not org_a) and all(
            key in right and right[key] <= names for key, names in left.items()
        ):
            return b
        return None

    if (
        rule.strategy != "NEWER_SAME_AUTHORITY"
        or a.unit.document_class != b.unit.document_class
        or a.unit.issuer_level != b.unit.issuer_level
        or a.unit.issuer_scope != b.unit.issuer_scope
        or a.unit.legal_rank != b.unit.legal_rank
        or (a.unit.document_class == "NORMATIVE" and a.unit.legal_rank <= 0)
        or not a.unit.issuer
        or not a.unit.issuer.strip()
        or _norm_key(a.unit.issuer) != _norm_key(b.unit.issuer or "")
    ):
        return None
    if a.effective_from is None or b.effective_from is None or a.effective_from == b.effective_from:
        return None
    return a if a.effective_from > b.effective_from else b


def _resolve_conflict_pair(
    a: EvaluatedRegulation,
    b: EvaluatedRegulation,
    precedence_rules: Sequence[PrecedenceRule],
    *,
    as_of: date,
    release_id: str,
) -> tuple[AppliedPrecedence | None, ConflictDetail | None]:
    def conflict(reason: str) -> ConflictDetail:
        return ConflictDetail(
            version_ids=(a.unit.version_id, b.unit.version_id),
            doc_labels=(a.unit.doc_label, b.unit.doc_label),
            topic=a.unit.topic,
            norm_aspect=a.unit.norm_aspect,
            reason=reason,
        )

    for unit in (a.unit, b.unit):
        if not (unit.norm_aspect or "").strip() or not (unit.norm_value or "").strip():
            return None, conflict("incomplete_norm")
    if not a.unit.authority_verified or not b.unit.authority_verified:
        return None, conflict("unverified_authority")
    if a.unit.temporal_status not in (
        "ACTIVE",
        "TRANSITION_APPLIED",
    ) or b.unit.temporal_status not in (
        "ACTIVE",
        "TRANSITION_APPLIED",
    ):
        return None, conflict("unverified_temporal_or_merge_status")

    topic = a.unit.topic
    boundary_winners: set[str] = set()
    saw_missing_delegation = False
    matches: list[AppliedPrecedence] = []
    for rule in precedence_rules:
        if (
            not rule.verified
            or not rule.rule_id.strip()
            or not rule.description.strip()
            or not rule.version.strip()
            or not rule.release_id.strip()
            or rule.release_id != release_id
            or not rule.source_version_id
            or not rule.source_version_id.strip()
            or not rule.source_fragment_id
            or not rule.source_fragment_id.strip()
            or rule.effective_from is None
        ):
            continue
        if rule.effective_to is not None and rule.effective_from > rule.effective_to:
            continue
        if rule.topic is not None and (topic is None or _norm_key(rule.topic) != _norm_key(topic)):
            continue
        if as_of < rule.effective_from:
            continue
        if rule.effective_to is not None and as_of > rule.effective_to:
            continue
        winner = _apply_precedence_strategy(rule, a, b)
        if winner is None:
            continue
        deleg_vid = None
        if rule.requires_delegation or rule.strategy == "DELEGATED_UNIT_SPECIFIC":
            if not _has_verified_delegation(winner.unit):
                saw_missing_delegation = True
                continue
            deleg_vid = winner.unit.delegation_source_version_id
        if rule.effective_to == as_of:
            boundary_winners.add(winner.unit.version_id)
            continue
        loser = b if winner is a else a
        matches.append(
            AppliedPrecedence(
                rule_id=rule.rule_id,
                rule_version=rule.version,
                release_id=rule.release_id,
                strategy=rule.strategy,
                source_version_id=rule.source_version_id,
                source_fragment_id=rule.source_fragment_id,
                winner_version_id=winner.unit.version_id,
                superseded_version_id=loser.unit.version_id,
                delegation_source_version_id=deleg_vid,
                reason=rule.description,
            )
        )

    winners = {m.winner_version_id for m in matches}
    if boundary_winners - winners:
        return None, conflict("precedence_rule_boundary_tbd")
    if not matches:
        reason = (
            "missing_delegation_basis"
            if saw_missing_delegation
            else "missing_verified_precedence_rule"
        )
        return None, conflict(reason)

    if len(winners) > 1:
        return None, conflict("multiple_conflicting_precedence_rules")
    return matches[0], None


def resolve_applicable_rules(
    candidates: Sequence[EvaluatedRegulation],
    precedence_rules: Sequence[PrecedenceRule],
    *,
    as_of: date,
    release_id: str,
) -> RegulationResolution:
    applicable = [
        c
        for c in candidates
        if c.applicability.status == "SATISFIED"
        and c.unit.temporal_status in ("ACTIVE", "TRANSITION_APPLIED", "UNVERIFIED_MERGE")
    ]
    unknown = [
        c
        for c in candidates
        if c.unit.temporal_status != "INACTIVE"
        and (
            c.applicability.status == "UNKNOWN"
            or c.unit.temporal_status in ("UNKNOWN", "NEEDS_CLARIFICATION")
        )
    ]

    # Collect assumptions from all non-inactive evaluated regulations whose profile/LTM facts
    # affected applicability, clarification, or exclusion.
    all_assumptions: list[UsedAssumption] = []
    for cand in candidates:
        if cand.unit.temporal_status != "INACTIVE":
            for assumption in cand.applicability.used_assumptions:
                if assumption not in all_assumptions:
                    all_assumptions.append(assumption)

    # Check if any UNKNOWN candidate has actionable missing facts that can change the conclusion.
    missing_facts: list[FactRequirement] = []
    seen_missing: set[str] = set()
    for cand in unknown:
        for req in cand.applicability.missing_facts:
            if req.changes_conclusion and req.source_ref and req.key not in seen_missing:
                seen_missing.add(req.key)
                missing_facts.append(req)

    if missing_facts:
        return RegulationResolution(
            kind="NEEDS_CLARIFICATION",
            selected_version_ids=(),
            general_version_ids=(),
            unit_specific_version_ids=(),
            complementary_version_ids=(),
            conflicting_version_ids=(),
            used_assumptions=tuple(all_assumptions),
            missing_facts=tuple(missing_facts),
        )

    if not applicable:
        kind: RuleRelationKind = "UNKNOWN" if unknown else "NONE_APPLICABLE"
        return RegulationResolution(
            kind=kind,
            selected_version_ids=(),
            general_version_ids=(),
            unit_specific_version_ids=(),
            complementary_version_ids=(),
            conflicting_version_ids=(),
            used_assumptions=tuple(all_assumptions),
        )

    # An UNKNOWN candidate that would conflict on the same (topic, norm_aspect) blocks silent selection.
    blocked_by_unknown: set[str] = set()
    for unk in unknown:
        for app_cand in applicable:
            if not _are_complementary(unk, app_cand):
                blocked_by_unknown.add(app_cand.unit.version_id)
    applicable = [c for c in applicable if c.unit.version_id not in blocked_by_unknown]
    if not applicable:
        return RegulationResolution(
            kind="UNKNOWN",
            selected_version_ids=(),
            general_version_ids=(),
            unit_specific_version_ids=(),
            complementary_version_ids=(),
            conflicting_version_ids=(),
            used_assumptions=tuple(all_assumptions),
        )

    # Evaluate pairwise complementarity vs conflict among applicable regulations.
    superseded: set[str] = set()
    conflicting: set[str] = set()
    applied_list: list[AppliedPrecedence] = []
    by_norm: dict[tuple[str, str], list[AppliedPrecedence]] = {}
    conflicts: list[ConflictDetail] = []
    companions_map: dict[str, list[str]] = {}
    has_complementary_pair = False

    for i in range(len(applicable)):
        for j in range(i + 1, len(applicable)):
            a, b = applicable[i], applicable[j]
            if _are_complementary(a, b):
                has_complementary_pair = True
                continue
            applied, conflict = _resolve_conflict_pair(
                a, b, precedence_rules, as_of=as_of, release_id=release_id
            )
            if applied is not None:
                key = (_norm_key(a.unit.topic or ""), _norm_key(a.unit.norm_aspect or ""))
                by_norm.setdefault(key, []).append(applied)
            elif conflict is not None:
                conflicts.append(conflict)
                conflicting.add(a.unit.version_id)
                conflicting.add(b.unit.version_id)

    # A pairwise result cannot settle the norm while another pair remains unresolved.
    for group in by_norm.values():
        members = {m.winner_version_id for m in group} | {m.superseded_version_id for m in group}
        if members & conflicting:
            conflicting.update(members)
            continue
        order: TopologicalSorter[str] = TopologicalSorter()
        for match in group:
            order.add(match.superseded_version_id, match.winner_version_id)
        try:
            order.prepare()
        except CycleError:
            conflicting.update(members)
            involved = [c.unit for c in applicable if c.unit.version_id in members]
            conflicts.append(
                ConflictDetail(
                    version_ids=tuple(unit.version_id for unit in involved),
                    doc_labels=tuple(unit.doc_label for unit in involved),
                    topic=involved[0].topic,
                    norm_aspect=involved[0].norm_aspect,
                    reason="cyclic_precedence",
                )
            )
            continue
        applied_list.extend(group)
        for match in group:
            superseded.add(match.superseded_version_id)
            bucket = companions_map.setdefault(match.winner_version_id, [])
            for source in (match.source_version_id, match.delegation_source_version_id):
                if source and source not in bucket:
                    bucket.append(source)

    def _order_key(item: EvaluatedRegulation) -> tuple[int, int, str]:
        scope_rank = (
            0 if item.unit.issuer_scope == "UNIT" else 1 if item.unit.issuer_scope == "CTU" else 2
        )
        aud_rank = 0 if item.applicability.audience_hint_matched else 1
        return (scope_rank, aud_rank, item.unit.unit_id)

    ordered = sorted(applicable, key=_order_key)
    selected = tuple(
        c.unit.version_id
        for c in ordered
        if c.unit.version_id not in superseded and c.unit.version_id not in conflicting
    )
    general_ids = tuple(c.unit.version_id for c in ordered if c.unit.issuer_scope == "CTU")
    unit_ids = tuple(c.unit.version_id for c in ordered if c.unit.issuer_scope == "UNIT")
    conflicting_ids = tuple(c.unit.version_id for c in ordered if c.unit.version_id in conflicting)
    superseded_ids = tuple(c.unit.version_id for c in ordered if c.unit.version_id in superseded)
    complementary_ids = (
        selected if has_complementary_pair and len(selected) >= 2 and not applied_list else ()
    )

    if conflicts:
        res_kind: RuleRelationKind = "UNRESOLVED_CONFLICT"
    elif applied_list:
        res_kind = "RESOLVED_CONFLICT"
    elif len(selected) >= 2 and has_complementary_pair:
        res_kind = "COMPLEMENTARY"
    else:
        res_kind = "SINGLE"

    return RegulationResolution(
        kind=res_kind,
        selected_version_ids=selected,
        general_version_ids=general_ids,
        unit_specific_version_ids=unit_ids,
        complementary_version_ids=complementary_ids,
        conflicting_version_ids=conflicting_ids,
        superseded_version_ids=superseded_ids,
        applied_precedence=tuple(applied_list),
        conflicts=tuple(conflicts),
        used_assumptions=tuple(all_assumptions),
        required_companions=tuple((k, tuple(v)) for k, v in companions_map.items()),
    )
