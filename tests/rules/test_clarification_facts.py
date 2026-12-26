"""Seam 3 tests for clarification fact extraction and grounded option derivation (Ticket 19)."""

from __future__ import annotations

from dataclasses import replace
from datetime import date

import pytest

from ctu_assistant.ai.rules import (
    ApplicabilityContext,
    ApplicabilityUnitInput,
    ConditionInput,
    ConditionOp,
    Exclude,
    FactPredicate,
    OrgRequirement,
    SourcedFact,
    SubjectRequirement,
    build_clarification_options,
    evaluate_applicability,
    extract_clarification_facts,
    extract_question_applicability,
)


def _tenure_unit(*predicates: FactPredicate) -> ApplicabilityUnitInput:
    return ApplicabilityUnitInput(
        unit_id="u",
        version_id="v",
        doc_id="d",
        doc_label="01/2026",
        unit_label="Điều 6",
        conditions=tuple(
            ConditionInput(str(i), "thâm niên", "f1", expression=pred)
            for i, pred in enumerate(predicates)
        ),
    )


@pytest.mark.parametrize(
    ("reply", "op", "result"),
    [
        ("Dưới 10 năm", "gte", "UNKNOWN"),
        ("Thâm niên dưới 5 năm", "gte", "NOT_SATISFIED"),
        ("Thâm niên từ đủ 5 năm", "gt", "UNKNOWN"),
        ("Từ 5 năm trở lên", "eq", "UNKNOWN"),
        ("Trên 5 năm", "gt", "SATISFIED"),
        ("Ít hơn 5 năm", "lt", "SATISFIED"),
        ("Chưa đủ 5 năm", "eq", "NOT_SATISFIED"),
    ],
)
def test_tenure_bound_only_settles_conditions_it_proves(
    reply: str, op: ConditionOp, result: str
) -> None:
    facts, _, _ = extract_clarification_facts(reply, asked_facts=("years_of_service",))
    assert len(facts) == 1 and isinstance(facts[0].value, str)
    evaluation = evaluate_applicability(
        _tenure_unit(FactPredicate("years_of_service", op, 5)),
        ApplicabilityContext(state_facts=facts),
        as_of=date(2026, 3, 15),
    )
    assert evaluation.status == result
    assert [f.key for f in evaluation.missing_facts] == (
        ["years_of_service"] if result == "UNKNOWN" else []
    )


@pytest.mark.parametrize(
    ("reply", "result"),
    [
        ("6 năm", "SATISFIED"),
        ("4 năm", "NOT_SATISFIED"),
        ("12 năm", "UNKNOWN"),
        ("Thâm niên từ đủ 5 năm trở lên", "SATISFIED"),
        ("Thâm niên dưới 5 năm", "NOT_SATISFIED"),
    ],
)
def test_clarification_can_refine_a_compatible_question_bound(reply: str, result: str) -> None:
    original = extract_question_applicability("Tôi có thâm niên dưới 10 năm.")
    facts, _, _ = extract_clarification_facts(reply, asked_facts=("years_of_service",))
    evaluation = evaluate_applicability(
        _tenure_unit(FactPredicate("years_of_service", "gte", 5)),
        ApplicabilityContext(question_facts=original.facts, state_facts=facts),
        as_of=date(2026, 3, 15),
    )
    assert evaluation.status == result


def test_missing_source_condition_cannot_be_resolved_by_asking_about_tenure() -> None:
    unit = _tenure_unit(FactPredicate("years_of_service", "gte", 5))
    for condition in (
        ConditionInput("other", "Điều kiện bổ sung", "f2", expression=None),
        replace(unit.conditions[0], verified=False),
    ):
        result = evaluate_applicability(
            replace(unit, conditions=(*unit.conditions, condition)),
            ApplicabilityContext(),
            as_of=date(2026, 3, 15),
        )
        assert result.status == "UNKNOWN" and not result.missing_facts


def test_unfinished_probation_is_still_probation() -> None:
    for reply in ("Chưa hết tập sự", "Tập sự"):
        facts, _, _ = extract_clarification_facts(reply, asked_facts=("on_probation",))
        assert facts == (SourcedFact("on_probation", True, "state"),)
    unknown, _, _ = extract_clarification_facts("Chưa chính thức", asked_facts=("on_probation",))
    assert not unknown
    assert extract_question_applicability("Tôi chưa hết tập sự có được hưởng không?").facts == (
        SourcedFact("on_probation", True, "question"),
    )


def test_tenure_at_the_university_in_question_or_reply() -> None:
    text = "Tôi đã công tác tại trường 6 năm và đã hết tập sự"
    reply, _, _ = extract_clarification_facts(text, asked_facts=("years_of_service",))
    for facts in (extract_question_applicability(text).facts, reply):
        assert {f.key: f.value for f in facts}["years_of_service"] == 6


def test_negated_tenure_is_not_a_positive_threshold() -> None:
    text = "Tôi chưa làm việc đủ 5 năm, đã hết tập sự"
    reply, _, _ = extract_clarification_facts(text, asked_facts=("years_of_service",))
    for facts in (extract_question_applicability(text).facts, reply):
        assert {f.key: f.value for f in facts}["years_of_service"] == "<5"


def test_unrelated_years_never_supply_tenure() -> None:
    question = "Tôi có con dưới 5 năm tuổi có được hưởng phụ cấp không?"
    assert not extract_question_applicability(question).facts
    for reply in ("Con dưới 5 năm", "Con tôi 6 năm tuổi", "6 năm tuổi", "tháng 6 năm 2026"):
        facts, _, _ = extract_clarification_facts(reply, asked_facts=("years_of_service",))
        assert not facts


def test_extract_clarification_facts_tenure_probation_org_and_dates() -> None:
    aliases = (("Khoa Công nghệ Thông tin", "CNTT"), ("Khoa Kinh tế", "KT"))

    # Full sentence reply with tenure + probation.
    facts, excluded, ev_date = extract_clarification_facts(
        "Tôi có thâm niên 6 năm và đã hết tập sự",
        asked_facts=("years_of_service", "on_probation"),
        org_aliases=aliases,
    )
    assert {(f.key, f.value, f.source) for f in facts} == {
        ("years_of_service", 6, "state"),
        ("on_probation", False, "state"),
    }
    assert excluded == ()
    assert ev_date is None

    # Short elliptical reply when tenure was asked ("6 năm, không tập sự").
    facts_short, _, _ = extract_clarification_facts(
        "6 năm, không tập sự",
        asked_facts=("years_of_service", "on_probation"),
    )
    assert {(f.key, f.value) for f in facts_short} == {
        ("years_of_service", 6),
        ("on_probation", False),
    }

    # Bare date reply for event_date clarification MUST NOT parse year 2026 as years_of_service.
    facts_date, _, ev_date = extract_clarification_facts(
        "Ngày 15 tháng 3 năm 2026",
        asked_facts=("event_date",),
    )
    assert ev_date == date(2026, 3, 15)
    assert all(f.key != "years_of_service" for f in facts_date)

    # Compact DMY date reply works when event_date was asked.
    _, _, ev_date_dmy = extract_clarification_facts("15/03/2026", asked_facts=("event_date",))
    assert ev_date_dmy == date(2026, 3, 15)

    # Invalid date or vague reply produces NO fabricated facts.
    facts_bad, _, ev_bad = extract_clarification_facts("31/02/2026", asked_facts=("event_date",))
    assert facts_bad == () and ev_bad is None
    facts_unk, _, ev_unk = extract_clarification_facts(
        "Tôi không nhớ rõ", asked_facts=("years_of_service", "event_date")
    )
    assert facts_unk == () and ev_unk is None

    # Unit reply resolves verified org alias.
    facts_org, _, _ = extract_clarification_facts(
        "Khoa Kinh tế", asked_facts=("organization",), org_aliases=aliases
    )
    assert {(f.key, f.value, f.source) for f in facts_org} == {("organization", "KT", "state")}


@pytest.mark.parametrize(
    "predicates",
    [
        (FactPredicate("years_of_service", "gt", 5),),
        (FactPredicate("years_of_service", "eq", 5),),
        (FactPredicate("years_of_service", "gte", 5.5),),
        (FactPredicate("years_of_service", "gte", 5), FactPredicate("years_of_service", "gte", 10)),
    ],
)
def test_skip_options_when_a_single_cutoff_would_mislead(
    predicates: tuple[FactPredicate, ...],
) -> None:
    units = (_tenure_unit(*predicates),)
    assert build_clarification_options(("years_of_service",), units=units) == ()


def test_build_clarification_options_grounded_in_verified_units_and_conditions() -> None:
    tenure_unit = ApplicabilityUnitInput(
        unit_id="u-tenure",
        version_id="v-tenure",
        doc_id="d1",
        doc_label="01/2026/QĐ-ĐHCT",
        unit_label="Điều 6",
        subjects=(SubjectRequirement("occupation", "Giảng viên", "f1"),),
        conditions=(
            ConditionInput(
                "c1",
                "có thâm niên từ đủ 5 năm trở lên và không trong thời gian tập sự",
                "f1",
                expression=Exclude(
                    base=FactPredicate("years_of_service", "gte", 5),
                    exception=FactPredicate("on_probation", "eq", True),
                ),
            ),
        ),
    )
    opts_tenure = build_clarification_options(
        ("years_of_service", "on_probation"), units=(tenure_unit,)
    )
    assert any("5 năm" in opt for opt in opts_tenure)
    assert any("tập sự" in opt.casefold() for opt in opts_tenure)

    # Choosing the positive option satisfies the verified condition deterministically.
    pos_facts, _, _ = extract_clarification_facts(
        opts_tenure[0], asked_facts=("years_of_service", "on_probation")
    )
    eval_res = evaluate_applicability(
        tenure_unit,
        ApplicabilityContext(
            question_facts=(SourcedFact("occupation", "Giảng viên", "question"),),
            state_facts=pos_facts,
        ),
        as_of=date(2026, 3, 15),
    )
    assert eval_res.status == "SATISFIED"

    # Organization options come strictly from verified OrgRequirement entries.
    u_cntt = ApplicabilityUnitInput(
        unit_id="u1",
        version_id="v1",
        doc_id="d1",
        doc_label="10/2026",
        unit_label="Điều 2",
        organizations=(
            OrgRequirement("CNTT", "Khoa Công nghệ Thông tin", source_fragment_id="f1"),
        ),
    )
    u_kt = ApplicabilityUnitInput(
        unit_id="u2",
        version_id="v2",
        doc_id="d2",
        doc_label="11/2026",
        unit_label="Điều 2",
        organizations=(OrgRequirement("KT", "Khoa Kinh tế", source_fragment_id="f2"),),
    )
    assert build_clarification_options(("organization",), units=(u_cntt, u_kt)) == (
        "Khoa Công nghệ Thông tin",
        "Khoa Kinh tế",
    )

    # Open-ended event_date yields no fabricated calendar date options.
    assert build_clarification_options(("event_date",), units=()) == ()
