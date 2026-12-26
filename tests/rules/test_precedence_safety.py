"""Seam 3: conflicting norms need affirmative proof of precedence."""

from dataclasses import replace
from datetime import date

import pytest

from ctu_assistant.ai.rules import (
    ApplicabilityContext,
    ApplicabilityUnitInput,
    EvaluatedRegulation,
    OrgRequirement,
    PrecedenceRule,
    RegulationResolution,
    SourcedFact,
    SubjectRequirement,
    evaluate_applicability,
    resolve_applicable_rules,
)

DAY = date(2026, 6, 1)
EMPTY_CONTEXT = ApplicabilityContext()
OLD = ApplicabilityUnitInput(
    "u1",
    "v1",
    "d1",
    "QĐ 01",
    "Điều 1",
    topic="Nghỉ phép",
    norm_aspect="days",
    norm_value="12",
    authority_verified=True,
)
NEW = replace(OLD, unit_id="u2", version_id="v2", doc_id="d2", doc_label="QĐ 02", norm_value="15")
NEWER = PrecedenceRule(
    "later",
    "1",
    "r",
    "NEWER_SAME_AUTHORITY",
    "law",
    "frag",
    "Ưu tiên bản sau",
    effective_from=date(2024, 1, 1),
)


def resolve(
    units: tuple[ApplicabilityUnitInput, ...],
    *rules: PrecedenceRule,
    ctx: ApplicabilityContext = EMPTY_CONTEXT,
) -> RegulationResolution:
    candidates = [
        EvaluatedRegulation(unit, evaluate_applicability(unit, ctx, as_of=DAY), date(2025, i, 1))
        for i, unit in enumerate(units, 1)
    ]
    return resolve_applicable_rules(candidates, rules, as_of=DAY, release_id="r")


def test_matching_issuer_levels_without_issuer_identity_cannot_establish_same_authority() -> None:
    result = resolve((OLD, NEW), NEWER)
    assert result.kind == "UNRESOLVED_CONFLICT"
    assert result.selected_version_ids == ()


def test_authority_needs_explicit_verification() -> None:
    unverified = ApplicabilityUnitInput(
        "u1",
        "v1",
        "d1",
        "QĐ 01",
        "Điều 1",
        topic="Nghỉ phép",
        norm_aspect="days",
        norm_value="12",
        issuer="CTU",
    )
    result = resolve((unverified, replace(NEW, issuer="CTU")), NEWER)
    assert result.kind == "UNRESOLVED_CONFLICT"
    assert result.conflicts[0].reason == "unverified_authority"


HIGHER = replace(NEWER, rule_id="higher", strategy="HIGHER_LEGAL_HIERARCHY")


@pytest.mark.parametrize("rule", [NEWER, HIGHER])
def test_required_delegation_must_be_verified_and_cited(rule: PrecedenceRule) -> None:
    old = replace(OLD, issuer="CTU")
    new = replace(
        NEW, issuer="CTU", document_class="NORMATIVE" if rule == HIGHER else "ADMINISTRATIVE"
    )
    rule = replace(rule, requires_delegation=True)
    unresolved = resolve((old, new), rule)
    assert unresolved.kind == "UNRESOLVED_CONFLICT"
    assert unresolved.conflicts[0].reason == "missing_delegation_basis"

    delegated = replace(
        new,
        delegation_verified=True,
        delegation_source_version_id="mandate",
        delegation_source_fragment_id="clause",
    )
    resolved = resolve((old, delegated), rule)
    assert resolved.selected_version_ids == ("v2",)
    assert resolved.required_companions == (("v2", ("law", "mandate")),)


@pytest.mark.parametrize(
    "rule",
    [
        replace(NEWER, strategy="UNRECOGNIZED"),  # type: ignore[arg-type]
        replace(NEWER, source_fragment_id=" "),
        replace(NEWER, source_version_id=" "),
        replace(NEWER, rule_id=" "),
        replace(NEWER, description=" "),
    ],
)
def test_incomplete_or_unknown_rule_cannot_pick_newer(rule: PrecedenceRule) -> None:
    result = resolve((replace(OLD, issuer="CTU"), replace(NEW, issuer="CTU")), rule)
    assert result.kind == "UNRESOLVED_CONFLICT"
    assert result.applied_precedence == ()


@pytest.mark.parametrize(
    "new",
    [
        replace(NEW, norm_aspect=None),
        replace(NEW, norm_aspect=" "),
        replace(NEW, norm_value=None),
        replace(NEW, norm_value=" "),
    ],
)
def test_missing_norm_metadata_on_same_topic_blocks_selection(new: ApplicabilityUnitInput) -> None:
    result = resolve((OLD, replace(new, document_class="NORMATIVE")), HIGHER)
    assert result.kind == "UNRESOLVED_CONFLICT"
    assert result.selected_version_ids == ()
    assert result.conflicts[0].reason == "incomplete_norm"


SPECIAL = replace(NEWER, rule_id="special", strategy="SPECIALIZED_SCOPE")
LECTURER = SubjectRequirement("occupation", "Giảng viên", "frag1")
SPECIALIST = SubjectRequirement("occupation", "Chuyên viên", "frag2")
LECTURER_CONTEXT = ApplicabilityContext(
    question_facts=(SourcedFact("occupation", "Giảng viên", "question"),)
)


def test_extra_alternative_subject_broadens_scope() -> None:
    lecturer_only = replace(OLD, subjects=(LECTURER,))
    either = replace(NEW, subjects=(LECTURER, SPECIALIST))
    result = resolve((lecturer_only, either), SPECIAL, ctx=LECTURER_CONTEXT)
    assert result.selected_version_ids == ("v1",)


def test_specialized_scope_requires_evidence_of_scope_not_issuer_level() -> None:
    unit = replace(NEW, issuer_scope="UNIT", issuer_level="UNIT")
    assert resolve((OLD, unit), SPECIAL).kind == "UNRESOLVED_CONFLICT"

    scoped = replace(
        unit, organizations=(OrgRequirement("IT", "Khoa CNTT", source_fragment_id="f"),)
    )
    ctx = ApplicabilityContext(question_facts=(SourcedFact("organization", "IT", "question"),))
    assert resolve((OLD, scoped), SPECIAL, ctx=ctx).selected_version_ids == ("v2",)


THIRD = replace(NEW, unit_id="u3", version_id="v3", doc_id="d3", doc_label="QĐ 03", norm_value="10")
INDEPENDENT = replace(OLD, unit_id="u4", version_id="v4", norm_aspect="pay")


def test_unresolved_pair_prevents_claiming_a_winner_over_the_group() -> None:
    stronger = replace(THIRD, document_class="NORMATIVE")
    result = resolve((OLD, NEW, stronger, INDEPENDENT), HIGHER)
    assert result.kind == "UNRESOLVED_CONFLICT"
    assert result.selected_version_ids == ("v4",)
    assert set(result.conflicting_version_ids) == {"v1", "v2", "v3"}
    assert result.superseded_version_ids == ()
    assert result.applied_precedence == ()
    assert result.required_companions == ()


def test_circular_precedence_keeps_independent_rule_and_reports_conflict() -> None:
    # v1 beats v3 by delegation, v3 beats v2 by scope, v2 beats v1 by date.
    staff = SubjectRequirement("employment", "Viên chức", "f-staff")
    other = SubjectRequirement("employment", "Hợp đồng", "f-contract")
    ctx = ApplicabilityContext(
        question_facts=(
            SourcedFact("occupation", "Giảng viên", "question"),
            SourcedFact("employment", "Viên chức", "question"),
        ),
    )
    first = replace(
        OLD,
        issuer="Khoa",
        issuer_scope="UNIT",
        issuer_level="UNIT",
        subjects=(LECTURER,),
        delegation_verified=True,
        delegation_source_version_id="mandate",
        delegation_source_fragment_id="clause",
    )
    second = replace(
        NEW, issuer="Khoa", issuer_scope="UNIT", issuer_level="UNIT", subjects=(staff, other)
    )
    third = replace(THIRD, issuer="CTU", subjects=(staff,))
    delegated = replace(NEWER, rule_id="delegated", strategy="DELEGATED_UNIT_SPECIFIC")
    result = resolve((first, second, third, INDEPENDENT), NEWER, SPECIAL, delegated, ctx=ctx)

    assert result.kind == "UNRESOLVED_CONFLICT"
    assert result.conflicts[0].reason == "cyclic_precedence"
    assert result.selected_version_ids == ("v4",)
    assert set(result.conflicting_version_ids) == {"v1", "v2", "v3"}
    assert result.applied_precedence == ()
    assert result.required_companions == ()


def test_uncertain_rule_expiry_can_change_winner() -> None:
    delegated = replace(
        NEW,
        issuer_scope="UNIT",
        issuer_level="UNIT",
        delegation_verified=True,
        delegation_source_version_id="mandate",
        delegation_source_fragment_id="clause",
    )
    governing = replace(OLD, document_class="NORMATIVE")
    expiring = replace(
        NEWER, rule_id="delegate", strategy="DELEGATED_UNIT_SPECIFIC", effective_to=DAY
    )
    result = resolve((governing, delegated), HIGHER, expiring)
    assert result.kind == "UNRESOLVED_CONFLICT"
    assert result.conflicts[0].reason == "precedence_rule_boundary_tbd"


def test_normative_missing_or_mismatched_legal_rank_cannot_pick_winner() -> None:
    # Unspecified legal_rank=0 on one NORMATIVE doc must not let another rank-10 NORMATIVE doc win.
    unranked = replace(OLD, document_class="NORMATIVE", legal_rank=0, issuer="Chính phủ")
    ranked = replace(NEW, document_class="NORMATIVE", legal_rank=10, issuer="Bộ GD&ĐT")
    res_hier = resolve((unranked, ranked), HIGHER)
    assert res_hier.kind == "UNRESOLVED_CONFLICT"
    assert res_hier.selected_version_ids == ()

    # Same issuer but different normative legal_rank must not trigger NEWER_SAME_AUTHORITY.
    decree = replace(OLD, document_class="NORMATIVE", legal_rank=20, issuer="Chính phủ")
    resolution = replace(NEW, document_class="NORMATIVE", legal_rank=15, issuer="Chính phủ")
    res_newer = resolve((decree, resolution), NEWER)
    assert res_newer.kind == "UNRESOLVED_CONFLICT"
    assert res_newer.selected_version_ids == ()

    # Same issuer with unspecified normative legal_rank=0 cannot establish same normative rank either.
    both_unranked = (
        replace(OLD, document_class="NORMATIVE", legal_rank=0, issuer="Chính phủ"),
        replace(NEW, document_class="NORMATIVE", legal_rank=0, issuer="Chính phủ"),
    )
    assert resolve(both_unranked, NEWER).kind == "UNRESOLVED_CONFLICT"
