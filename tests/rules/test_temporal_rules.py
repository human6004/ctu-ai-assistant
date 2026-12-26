"""Seam 3 temporal Legal Rules tests for Ticket 17 (KNOWLEDGE_GRAPH §4, E-01/E-02/E-04/E-07)."""

from datetime import date

import pytest

from ctu_assistant.ai.rules import (
    TEMPORAL_RULES_VERSION,
    ClaimSignal,
    Decision,
    FactRequirement,
    PolicySignals,
    TemporalDocument,
    TemporalEffect,
    TemporalResolution,
    TemporalTransition,
    TemporalUnitInput,
    TemporalVersion,
    decide,
    resolve_as_of,
    resolve_unit_version,
)


@pytest.mark.parametrize(
    ("question_date", "explicit_as_of", "event_date", "expected_date", "expected_source"),
    [
        pytest.param(
            date(2026, 5, 1),
            date(2026, 1, 15),
            date(2026, 3, 10),
            date(2026, 1, 15),
            "explicit_as_of",
            id="explicit-as-of-wins-over-event-and-question-date",
        ),
        pytest.param(
            date(2026, 5, 1),
            None,
            date(2026, 3, 10),
            date(2026, 3, 10),
            "event_date",
            id="event-date-wins-over-question-date",
        ),
        pytest.param(
            date(2026, 5, 1),
            None,
            None,
            date(2026, 5, 1),
            "question_date",
            id="default-to-question-date",
        ),
    ],
)
def test_ac1_resolve_as_of_priority(
    question_date: date,
    explicit_as_of: date | None,
    event_date: date | None,
    expected_date: date,
    expected_source: str,
) -> None:
    resolved_date, source = resolve_as_of(
        question_date=question_date,
        explicit_as_of=explicit_as_of,
        event_date=event_date,
    )
    assert (resolved_date, source) == (expected_date, expected_source)


def test_ac1_non_legal_dates_never_change_as_of_or_selected_version() -> None:
    v1 = TemporalVersion("v1", "Khoản 1 Điều 5", effective_from=date(2026, 1, 2))
    base = TemporalUnitInput(
        unit_id="u1",
        document=TemporalDocument(
            doc_id="d1",
            effective_from=date(2026, 1, 2),
            issued_date=date(2025, 12, 20),
            recorded_at=date(2026, 1, 5),
            release_activated_at=date(2026, 1, 6),
        ),
        versions=(v1,),
    )
    shifted = TemporalUnitInput(
        unit_id="u1",
        document=TemporalDocument(
            doc_id="d1",
            effective_from=date(2026, 1, 2),
            issued_date=date(2026, 6, 1),
            recorded_at=date(2026, 7, 1),
            release_activated_at=date(2026, 8, 1),
        ),
        versions=(v1,),
    )
    expected = TemporalResolution(
        unit_id="u1",
        status="ACTIVE",
        as_of=date(2026, 2, 10),
        as_of_source="question_date",
        selected_version_id="v1",
        rules_version=TEMPORAL_RULES_VERSION,
    )
    assert resolve_unit_version(base, question_date=date(2026, 2, 10)) == expected
    assert resolve_unit_version(shifted, question_date=date(2026, 2, 10)) == expected


def test_ac2_partial_amendment_and_unaffected_sibling() -> None:
    doc = TemporalDocument(doc_id="d1", effective_from=date(2026, 1, 2))
    amended_unit = TemporalUnitInput(
        unit_id="u-k1",
        document=doc,
        versions=(
            TemporalVersion(
                "k1-v1", "Khoản 1 Điều 5", date(2026, 1, 2), effective_to=date(2026, 2, 1)
            ),
            TemporalVersion("k1-v2", "Khoản 1 Điều 5", date(2026, 2, 1)),
        ),
        effects=(
            TemporalEffect(
                "e-amend",
                "AMEND",
                "UNIT",
                effective_from=date(2026, 2, 1),
                terminates_version_ids=("k1-v1",),
                produces_version_ids=("k1-v2",),
            ),
        ),
    )
    sibling_unit = TemporalUnitInput(
        unit_id="u-k2",
        document=doc,
        versions=(TemporalVersion("k2-v1", "Khoản 2 Điều 5", date(2026, 1, 2)),),
        effects=(
            TemporalEffect(
                "e-doc-amend",
                "AMEND",
                "DOCUMENT",
                effective_from=date(2026, 2, 1),
                target_kind="DOCUMENT",
            ),
        ),
    )
    before = date(2026, 1, 20)
    on_change = date(2026, 2, 1)
    after = date(2026, 3, 1)

    assert resolve_unit_version(amended_unit, question_date=before).selected_version_id == "k1-v1"
    assert (
        resolve_unit_version(amended_unit, question_date=on_change).selected_version_id == "k1-v2"
    )
    assert resolve_unit_version(amended_unit, question_date=after).selected_version_id == "k1-v2"
    assert resolve_unit_version(sibling_unit, question_date=before).selected_version_id == "k2-v1"
    assert resolve_unit_version(sibling_unit, question_date=after).selected_version_id == "k2-v1"


def test_ac2_renumbering_keeps_unit_identity_across_labels() -> None:
    doc = TemporalDocument(doc_id="d1", effective_from=date(2026, 1, 2))
    unit = TemporalUnitInput(
        unit_id="u-renum",
        document=doc,
        versions=(
            TemporalVersion("v1", "Điều 1", date(2026, 1, 2), effective_to=date(2026, 2, 1)),
            TemporalVersion("v2", "Điều 3", date(2026, 2, 1)),
        ),
        effects=(
            TemporalEffect(
                "e-renum",
                "AMEND",
                "UNIT",
                effective_from=date(2026, 2, 1),
                terminates_version_ids=("v1",),
                produces_version_ids=("v2",),
            ),
        ),
    )
    assert resolve_unit_version(unit, question_date=date(2026, 1, 15)).selected_version_id == "v1"
    assert resolve_unit_version(unit, question_date=date(2026, 2, 15)).selected_version_id == "v2"


@pytest.mark.parametrize("effect_type", ["REPLACE", "REPEAL", "EXPIRE"])
def test_ac2_document_wide_replace_repeal_and_expire_without_causer(effect_type: str) -> None:
    doc = TemporalDocument(doc_id="d1", effective_from=date(2026, 1, 2))
    unit = TemporalUnitInput(
        unit_id="u1",
        document=doc,
        versions=(TemporalVersion("v1", "Điều 1", date(2026, 1, 2)),),
        effects=(
            TemporalEffect(
                f"e-{effect_type.lower()}",
                effect_type,  # type: ignore[arg-type]
                "DOCUMENT",
                effective_from=date(2026, 5, 1),
                target_kind="DOCUMENT",
                causing_version_id=None,
            ),
        ),
    )
    assert resolve_unit_version(unit, question_date=date(2026, 4, 30)).status == "ACTIVE"
    res_on = resolve_unit_version(unit, question_date=date(2026, 5, 1))
    assert res_on.status == "INACTIVE" and res_on.selected_version_id is None
    res_after = resolve_unit_version(unit, question_date=date(2026, 6, 1))
    assert res_after.status == "INACTIVE" and res_after.selected_version_id is None


def test_unit_expiry_does_not_require_a_content_change() -> None:
    unit = TemporalUnitInput(
        "u",
        TemporalDocument("doc", date(2026, 1, 1)),
        (TemporalVersion("v", "Điều 1", date(2026, 1, 1)),),
        effects=(TemporalEffect("end", "EXPIRE", "UNIT", date(2026, 4, 15)),),
    )
    assert resolve_unit_version(unit, question_date=date(2026, 4, 14)).status == "ACTIVE"
    assert resolve_unit_version(unit, question_date=date(2026, 4, 15)).status == "INACTIVE"


def test_ac2_multiple_suspend_and_resume_cycles() -> None:
    doc = TemporalDocument(doc_id="d1", effective_from=date(2026, 1, 2))
    unit = TemporalUnitInput(
        unit_id="u1",
        document=doc,
        versions=(TemporalVersion("v1", "Điều 1", date(2026, 1, 2)),),
        effects=(
            TemporalEffect("s1", "SUSPEND", "DOCUMENT", date(2026, 3, 1), target_kind="DOCUMENT"),
            TemporalEffect("r1", "RESUME", "DOCUMENT", date(2026, 4, 1), target_kind="DOCUMENT"),
            TemporalEffect("s2", "SUSPEND", "DOCUMENT", date(2026, 5, 1), target_kind="DOCUMENT"),
            TemporalEffect("r2", "RESUME", "DOCUMENT", date(2026, 6, 1), target_kind="DOCUMENT"),
        ),
    )
    timeline = [
        (date(2026, 2, 15), "ACTIVE", "v1"),
        (date(2026, 3, 15), "INACTIVE", None),
        (date(2026, 4, 15), "ACTIVE", "v1"),
        (date(2026, 5, 15), "INACTIVE", None),
        (date(2026, 6, 15), "ACTIVE", "v1"),
    ]
    for day, expected_status, expected_vid in timeline:
        res = resolve_unit_version(unit, question_date=day)
        assert (res.status, res.selected_version_id) == (expected_status, expected_vid), day


def test_ac2_unverified_correct_does_not_alter_validity_while_verified_correct_applies() -> None:
    doc = TemporalDocument(doc_id="d1", effective_from=date(2026, 1, 2))
    unverified_pending = TemporalUnitInput(
        unit_id="u1",
        document=doc,
        versions=(TemporalVersion("v1", "Điều 1", date(2026, 1, 2)),),
        effects=(
            TemporalEffect(
                "c1",
                "CORRECT",
                "UNIT",
                effective_from=date(2026, 2, 3),
                verification_status="PENDING",
            ),
        ),
    )
    unverified_content = TemporalUnitInput(
        unit_id="u1",
        document=doc,
        versions=(TemporalVersion("v1", "Điều 1", date(2026, 1, 2)),),
        effects=(
            TemporalEffect(
                "c2",
                "CORRECT",
                "UNIT",
                effective_from=date(2026, 2, 3),
                verification_status="VERIFIED",
                terminates_version_ids=(),
                produces_version_ids=(),
            ),
        ),
    )
    verified_correct = TemporalUnitInput(
        unit_id="u1",
        document=doc,
        versions=(
            TemporalVersion("v1", "Điều 1", date(2026, 1, 2), effective_to=date(2026, 2, 3)),
            TemporalVersion("v2", "Điều 1", date(2026, 2, 3)),
        ),
        effects=(
            TemporalEffect(
                "c3",
                "CORRECT",
                "UNIT",
                effective_from=date(2026, 2, 3),
                verification_status="VERIFIED",
                terminates_version_ids=("v1",),
                produces_version_ids=("v2",),
            ),
        ),
    )
    day = date(2026, 3, 1)
    assert resolve_unit_version(unverified_pending, question_date=day).selected_version_id == "v1"
    assert resolve_unit_version(unverified_content, question_date=day).selected_version_id == "v1"
    assert resolve_unit_version(verified_correct, question_date=day).selected_version_id == "v2"


def test_ac3_old_version_keyword_or_label_match_records_difference() -> None:
    doc = TemporalDocument(doc_id="d1", effective_from=date(2026, 1, 2))
    base_unit = TemporalUnitInput(
        unit_id="u1",
        document=doc,
        versions=(
            TemporalVersion("v1", "Điều 1", date(2026, 1, 2), effective_to=date(2026, 2, 1)),
            TemporalVersion("v2", "Điều 3", date(2026, 2, 1)),
        ),
        effects=(
            TemporalEffect(
                "e1",
                "AMEND",
                "UNIT",
                date(2026, 2, 1),
                terminates_version_ids=("v1",),
                produces_version_ids=("v2",),
            ),
        ),
        matched_version_ids=("v1",),
    )
    res_old = resolve_unit_version(base_unit, question_date=date(2026, 3, 1))
    assert res_old.status == "ACTIVE"
    assert res_old.selected_version_id == "v2"
    assert res_old.matched_old_version_id == "v1"
    assert res_old.matched_old_label == "Điều 1"

    matched_current = TemporalUnitInput(
        unit_id=base_unit.unit_id,
        document=base_unit.document,
        versions=base_unit.versions,
        effects=base_unit.effects,
        matched_version_ids=("v2",),
    )
    res_cur = resolve_unit_version(matched_current, question_date=date(2026, 3, 1))
    assert res_cur.status == "ACTIVE"
    assert res_cur.selected_version_id == "v2"
    assert res_cur.matched_old_version_id is None
    assert res_cur.matched_old_label is None

    historical = resolve_unit_version(matched_current, question_date=date(2026, 1, 15))
    assert historical.selected_version_id == "v1"
    assert historical.matched_old_version_id is None


def test_ac3_unverified_merge_cites_original_and_amending_never_merged_draft() -> None:
    doc = TemporalDocument(doc_id="d1", effective_from=date(2026, 1, 2))
    # Case A: verified AMEND effect without PRODUCES (partial phrase replacement not yet merged).
    no_produces = TemporalUnitInput(
        unit_id="u1",
        document=doc,
        versions=(TemporalVersion("v1", "Khoản 1 Điều 5", date(2026, 1, 2)),),
        effects=(
            TemporalEffect(
                "e-amend",
                "AMEND",
                "UNIT",
                effective_from=date(2026, 3, 1),
                verification_status="VERIFIED",
                causing_version_id="v-amend-d3",
            ),
        ),
    )
    before = resolve_unit_version(no_produces, question_date=date(2026, 2, 15))
    assert before.status == "ACTIVE" and before.selected_version_id == "v1"

    after = resolve_unit_version(no_produces, question_date=date(2026, 3, 15))
    assert after.status == "UNVERIFIED_MERGE"
    assert after.selected_version_id == "v1"
    assert after.companion_version_ids == ("v-amend-d3",)
    assert after.reason == "unverified_merged_content"

    # Case B: synthetic merged_unverified version present alongside original -> NEVER selected.
    with_unverified_merged = TemporalUnitInput(
        unit_id="u1",
        document=doc,
        versions=(
            TemporalVersion("v1", "Khoản 1 Điều 5", date(2026, 1, 2)),
            TemporalVersion(
                "v-merged-draft", "Khoản 1 Điều 5", date(2026, 3, 1), merged_unverified=True
            ),
        ),
        effects=(
            TemporalEffect(
                "e-amend",
                "AMEND",
                "UNIT",
                effective_from=date(2026, 3, 1),
                verification_status="VERIFIED",
                produces_version_ids=("v-merged-draft",),
                causing_version_id="v-amend-d3",
            ),
        ),
    )
    res_b = resolve_unit_version(with_unverified_merged, question_date=date(2026, 3, 15))
    assert res_b.status == "UNVERIFIED_MERGE"
    assert res_b.selected_version_id == "v1"
    assert res_b.companion_version_ids == ("v-amend-d3",)
    assert res_b.selected_version_id != "v-merged-draft"

    # Case C: unverified merged content without amending clause source -> UNKNOWN.
    missing_causer = TemporalUnitInput(
        unit_id="u1",
        document=doc,
        versions=(TemporalVersion("v1", "Khoản 1 Điều 5", date(2026, 1, 2)),),
        effects=(
            TemporalEffect(
                "e-amend",
                "AMEND",
                "UNIT",
                effective_from=date(2026, 3, 1),
                verification_status="VERIFIED",
                causing_version_id=None,
            ),
        ),
    )
    res_c = resolve_unit_version(missing_causer, question_date=date(2026, 3, 15))
    assert res_c.status == "UNKNOWN" and res_c.selected_version_id is None


def test_ac4_promulgates_attached_regulation_own_inherited_and_unknown() -> None:
    decision = TemporalDocument(doc_id="dec-1", effective_from=date(2026, 1, 2))
    # 1. Own effective date takes priority over decision's date (2026-03-01 vs 2026-01-02).
    reg_own = TemporalUnitInput(
        unit_id="u-own",
        document=TemporalDocument(
            doc_id="reg-own",
            effective_from=date(2026, 3, 1),
            basis="OWN",
            has_effective_basis_source=True,
            promulgated_by=decision,
        ),
        versions=(TemporalVersion("v-own", "Điều 1", date(2026, 3, 1)),),
    )
    assert resolve_unit_version(reg_own, question_date=date(2026, 2, 1)).status == "INACTIVE"
    assert (
        resolve_unit_version(reg_own, question_date=date(2026, 3, 1)).selected_version_id == "v-own"
    )

    # 2. Inherited effective date with clear source inherits decision's date and document repeal.
    reg_inherited = TemporalUnitInput(
        unit_id="u-inh",
        document=TemporalDocument(
            doc_id="reg-inh",
            effective_from=date(2026, 1, 2),
            basis="INHERITED",
            has_effective_basis_source=True,
            promulgated_by=decision,
        ),
        versions=(TemporalVersion("v-inh", "Điều 1", date(2026, 1, 2)),),
        effects=(
            TemporalEffect(
                "e-rep-dec",
                "REPEAL",
                "DOCUMENT",
                effective_from=date(2026, 6, 1),
                target_kind="PROMULGATING_DOCUMENT",
            ),
        ),
    )
    assert (
        resolve_unit_version(reg_inherited, question_date=date(2026, 2, 1)).selected_version_id
        == "v-inh"
    )
    assert resolve_unit_version(reg_inherited, question_date=date(2026, 6, 1)).status == "INACTIVE"

    # 3. Missing clear inheritance basis -> UNKNOWN (never silently inherit).
    reg_unknown = TemporalUnitInput(
        unit_id="u-unk",
        document=TemporalDocument(
            doc_id="reg-unk",
            effective_from=None,
            basis="UNKNOWN",
            has_effective_basis_source=False,
            promulgated_by=decision,
        ),
        versions=(TemporalVersion("v-unk", "Điều 1", None),),
    )
    res_unk = resolve_unit_version(reg_unknown, question_date=date(2026, 2, 1))
    assert res_unk.status == "UNKNOWN" and res_unk.reason == "missing_effective_basis"

    # 4. Inherited claimed without provenance source -> UNKNOWN.
    reg_no_src = TemporalUnitInput(
        unit_id="u-nosrc",
        document=TemporalDocument(
            doc_id="reg-nosrc",
            effective_from=date(2026, 1, 2),
            basis="INHERITED",
            has_effective_basis_source=False,
            promulgated_by=decision,
        ),
        versions=(TemporalVersion("v-nosrc", "Điều 1", date(2026, 1, 2)),),
    )
    assert resolve_unit_version(reg_no_src, question_date=date(2026, 2, 1)).status == "UNKNOWN"


def test_inherited_period_requires_documented_consistent_parent() -> None:
    day = date(2026, 1, 2)
    for parent in (
        None,
        TemporalDocument("dec", day, has_effective_basis_source=False),
        TemporalDocument("dec", date(2026, 2, 1)),
    ):
        unit = TemporalUnitInput(
            "u",
            TemporalDocument("reg", day, basis="INHERITED", promulgated_by=parent),
            (TemporalVersion("v", "Điều 1", day),),
        )
        assert resolve_unit_version(unit, question_date=date(2026, 3, 1)).status == "UNKNOWN"


def test_ac4_missing_conflicting_sources_and_undetermined_scope_return_unknown() -> None:
    doc = TemporalDocument(doc_id="d1", effective_from=date(2026, 1, 2))
    # Overlapping active versions.
    overlapping = TemporalUnitInput(
        unit_id="u-ov",
        document=doc,
        versions=(
            TemporalVersion("v1", "Điều 1", date(2026, 1, 2)),
            TemporalVersion("v2", "Điều 1", date(2026, 2, 1)),
        ),
    )
    assert resolve_unit_version(overlapping, question_date=date(2026, 3, 1)).status == "UNKNOWN"

    # Missing source fragment on version.
    missing_src = TemporalUnitInput(
        unit_id="u-ms",
        document=doc,
        versions=(TemporalVersion("v1", "Điều 1", date(2026, 1, 2), has_source=False),),
    )
    assert resolve_unit_version(missing_src, question_date=date(2026, 3, 1)).status == "UNKNOWN"

    # Reversed period on document.
    reversed_doc = TemporalUnitInput(
        unit_id="u-rev",
        document=TemporalDocument(
            doc_id="d-rev", effective_from=date(2026, 5, 1), effective_to=date(2026, 4, 1)
        ),
        versions=(TemporalVersion("v1", "Điều 1", date(2026, 5, 1)),),
    )
    assert resolve_unit_version(reversed_doc, question_date=date(2026, 4, 15)).status == "UNKNOWN"

    # Same-day SUSPEND + RESUME conflict.
    same_day_conflict = TemporalUnitInput(
        unit_id="u-sr",
        document=doc,
        versions=(TemporalVersion("v1", "Điều 1", date(2026, 1, 2)),),
        effects=(
            TemporalEffect("s1", "SUSPEND", "DOCUMENT", date(2026, 3, 1), target_kind="DOCUMENT"),
            TemporalEffect("r1", "RESUME", "DOCUMENT", date(2026, 3, 1), target_kind="DOCUMENT"),
        ),
    )
    assert (
        resolve_unit_version(same_day_conflict, question_date=date(2026, 3, 15)).status == "UNKNOWN"
    )

    # UNDETERMINED scope affects target document's unit only, not unrelated unit.
    undetermined = TemporalUnitInput(
        unit_id="u-und",
        document=doc,
        versions=(TemporalVersion("v1", "Điều 1", date(2026, 1, 2)),),
        effects=(
            TemporalEffect(
                "e-und",
                "REPEAL",
                "UNDETERMINED",
                effective_from=date(2026, 4, 1),
                verification_status="PENDING",
                target_kind="DOCUMENT",
            ),
        ),
    )
    unaffected = TemporalUnitInput(
        unit_id="u-ok",
        document=TemporalDocument(doc_id="d2", effective_from=date(2026, 1, 2)),
        versions=(TemporalVersion("v-ok", "Điều 2", date(2026, 1, 2)),),
    )
    assert resolve_unit_version(undetermined, question_date=date(2026, 3, 15)).status == "ACTIVE"
    res_und = resolve_unit_version(undetermined, question_date=date(2026, 4, 15))
    assert res_und.status == "UNKNOWN" and res_und.reason == "undetermined_effect_scope"
    assert resolve_unit_version(unaffected, question_date=date(2026, 4, 15)).status == "ACTIVE"


def test_adjacent_versions_need_verified_termination_to_resolve_boundary() -> None:
    day = date(2026, 4, 1)
    unit = TemporalUnitInput(
        "u",
        TemporalDocument("doc", date(2026, 1, 1)),
        (
            TemporalVersion("v1", "Điều 1", date(2026, 1, 1), day),
            TemporalVersion("v2", "Điều 1", day),
        ),
    )
    result = resolve_unit_version(unit, question_date=day)
    assert result.status == "UNKNOWN" and result.reason == "effective_to_boundary_tbd"


def test_ac4_effective_to_boundary_tbd_returns_unknown_for_affected_part_only() -> None:
    # Standalone document/version effective_to = 2026-06-30 (no terminating effect on that date).
    expiring_doc = TemporalDocument(
        doc_id="d-exp", effective_from=date(2026, 1, 2), effective_to=date(2026, 6, 30)
    )
    expiring_unit = TemporalUnitInput(
        unit_id="u-exp",
        document=expiring_doc,
        versions=(
            TemporalVersion("v-exp", "Điều 1", date(2026, 1, 2), effective_to=date(2026, 6, 30)),
        ),
    )
    assert resolve_unit_version(expiring_unit, question_date=date(2026, 6, 29)).status == "ACTIVE"
    res_boundary = resolve_unit_version(expiring_unit, question_date=date(2026, 6, 30))
    assert res_boundary.status == "UNKNOWN"
    assert res_boundary.reason == "effective_to_boundary_tbd"
    assert resolve_unit_version(expiring_unit, question_date=date(2026, 7, 1)).status == "INACTIVE"

    # Fixed-window SUSPEND hitting effective_to boundary -> UNKNOWN.
    suspend_window = TemporalUnitInput(
        unit_id="u-sw",
        document=TemporalDocument(doc_id="d1", effective_from=date(2026, 1, 2)),
        versions=(TemporalVersion("v1", "Điều 1", date(2026, 1, 2)),),
        effects=(
            TemporalEffect(
                "s-win",
                "SUSPEND",
                "DOCUMENT",
                effective_from=date(2026, 3, 1),
                effective_to=date(2026, 4, 1),
                target_kind="DOCUMENT",
            ),
        ),
    )
    assert (
        resolve_unit_version(suspend_window, question_date=date(2026, 3, 15)).status == "INACTIVE"
    )
    assert (
        resolve_unit_version(suspend_window, question_date=date(2026, 4, 1)).reason
        == "effective_to_boundary_tbd"
    )
    assert resolve_unit_version(suspend_window, question_date=date(2026, 4, 2)).status == "ACTIVE"


def test_ac5_transition_rule_continues_old_version_and_clarifies_missing_submission_date() -> None:
    doc = TemporalDocument(doc_id="d1", effective_from=date(2026, 1, 2))
    unit = TemporalUnitInput(
        unit_id="u-trans",
        document=doc,
        versions=(
            TemporalVersion("v1", "Điều 1", date(2026, 1, 2), effective_to=date(2026, 4, 1)),
            TemporalVersion("v2", "Điều 1", date(2026, 4, 1)),
        ),
        effects=(
            TemporalEffect(
                "e-rep",
                "REPLACE",
                "UNIT",
                effective_from=date(2026, 4, 1),
                terminates_version_ids=("v1",),
                produces_version_ids=("v2",),
            ),
        ),
        transitions=(
            TemporalTransition(
                rule_id="tr-1",
                continues_version_id="v1",
                source_version_id="v-trans-clause",
                before=date(2026, 4, 1),
                effective_from=date(2026, 4, 1),
                effective_to=date(2026, 7, 1),
                source_fragment_id="frag-trans-1",
            ),
        ),
    )

    # 1. Explicit as_of in transition window + event_date before cutoff -> continue v1 + cite transition clause.
    applied = resolve_unit_version(
        unit,
        question_date=date(2026, 5, 1),
        explicit_as_of=date(2026, 5, 1),
        event_date=date(2026, 3, 15),
    )
    assert applied.status == "TRANSITION_APPLIED"
    assert applied.selected_version_id == "v1"
    assert applied.companion_version_ids == ("v-trans-clause",)
    assert applied.transition_before == date(2026, 4, 1)
    assert applied.reason == "transition_rule_applied"

    # 2. event_date on/after cutoff -> transition does not apply -> v2.
    after_cutoff = resolve_unit_version(
        unit,
        question_date=date(2026, 5, 1),
        explicit_as_of=date(2026, 5, 1),
        event_date=date(2026, 4, 1),
    )
    assert after_cutoff.status == "ACTIVE" and after_cutoff.selected_version_id == "v2"

    # 3. Missing event_date when active transition can change conclusion -> NEEDS_CLARIFICATION (never auto-pick v2).
    missing = resolve_unit_version(unit, question_date=date(2026, 5, 1))
    assert missing.status == "NEEDS_CLARIFICATION"
    assert missing.selected_version_id is None
    assert missing.companion_version_ids == ("v-trans-clause",)
    assert missing.transition_before == date(2026, 4, 1)
    assert missing.missing_fact == FactRequirement(
        key="event_date", source_ref="frag-trans-1", changes_conclusion=True
    )
    # Direct handoff into Decision Policy (Ticket 15) produces CLARIFY with missing_fact="event_date".
    policy_decision = decide(
        PolicySignals(
            claims=(
                ClaimSignal(
                    "c1",
                    "UNKNOWN",
                    rules_passed=False,
                    citations_passed=False,
                    requirements=(missing.missing_fact,),
                ),
            ),
            clarifications_left=1,
        )
    )
    assert policy_decision == Decision(
        "CLARIFY", "missing_fact", version="1", missing_fact="event_date"
    )

    # 4. Transition window boundary effective_to (TBD) -> UNKNOWN when transition would matter.
    on_boundary = resolve_unit_version(
        unit,
        question_date=date(2026, 7, 1),
        explicit_as_of=date(2026, 7, 1),
        event_date=date(2026, 3, 15),
    )
    assert on_boundary.status == "UNKNOWN" and on_boundary.reason == "effective_to_boundary_tbd"
    on_boundary_irrelevant = resolve_unit_version(
        unit,
        question_date=date(2026, 7, 1),
        explicit_as_of=date(2026, 7, 1),
        event_date=date(2026, 4, 15),
    )
    assert (
        on_boundary_irrelevant.status == "ACTIVE"
        and on_boundary_irrelevant.selected_version_id == "v2"
    )

    # 5. After transition window expires -> normal v2 even for old submission.
    expired_tr = resolve_unit_version(
        unit,
        question_date=date(2026, 7, 2),
        explicit_as_of=date(2026, 7, 2),
        event_date=date(2026, 3, 15),
    )
    assert expired_tr.status == "ACTIVE" and expired_tr.selected_version_id == "v2"


def test_transition_does_not_override_an_active_suspension() -> None:
    day = date(2026, 4, 1)
    unit = TemporalUnitInput(
        "u",
        TemporalDocument("doc", date(2026, 1, 1)),
        (TemporalVersion("v", "Điều 1", date(2026, 1, 1)),),
        effects=(TemporalEffect("pause", "SUSPEND", "UNIT", date(2026, 4, 15)),),
        transitions=(TemporalTransition("t", "v", "clause", day, day),),
    )
    result = resolve_unit_version(
        unit,
        question_date=date(2026, 5, 1),
        explicit_as_of=date(2026, 5, 1),
        event_date=date(2026, 3, 1),
    )
    assert result.status == "UNKNOWN" and result.selected_version_id is None


def test_ac5_transition_on_repealed_document_and_conflict_or_missing_source() -> None:
    doc = TemporalDocument(doc_id="d-old", effective_from=date(2026, 1, 2))
    repealed_with_transition = TemporalUnitInput(
        unit_id="u-old",
        document=doc,
        versions=(TemporalVersion("v1", "Điều 1", date(2026, 1, 2)),),
        effects=(
            TemporalEffect(
                "e-rep-doc", "REPEAL", "DOCUMENT", date(2026, 4, 1), target_kind="DOCUMENT"
            ),
        ),
        transitions=(
            TemporalTransition(
                rule_id="tr-rep",
                continues_version_id="v1",
                source_version_id="v-tr-doc",
                before=date(2026, 4, 1),
                effective_from=date(2026, 4, 1),
                source_fragment_id="frag-tr-rep",
            ),
        ),
    )
    applied = resolve_unit_version(
        repealed_with_transition,
        question_date=date(2026, 5, 1),
        explicit_as_of=date(2026, 5, 1),
        event_date=date(2026, 3, 20),
    )
    assert applied.status == "TRANSITION_APPLIED" and applied.selected_version_id == "v1"
    missing = resolve_unit_version(repealed_with_transition, question_date=date(2026, 5, 1))
    assert missing.status == "NEEDS_CLARIFICATION" and missing.selected_version_id is None

    # Conflicting active transitions pointing to two different versions -> UNKNOWN.
    conflict = TemporalUnitInput(
        unit_id="u-conf",
        document=doc,
        versions=(
            TemporalVersion("v1", "Điều 1", date(2026, 1, 2), effective_to=date(2026, 3, 1)),
            TemporalVersion("v2", "Điều 1", date(2026, 3, 1), effective_to=date(2026, 4, 1)),
            TemporalVersion("v3", "Điều 1", date(2026, 4, 1)),
        ),
        effects=(
            TemporalEffect(
                "e1",
                "AMEND",
                "UNIT",
                date(2026, 3, 1),
                terminates_version_ids=("v1",),
                produces_version_ids=("v2",),
            ),
            TemporalEffect(
                "e2",
                "AMEND",
                "UNIT",
                date(2026, 4, 1),
                terminates_version_ids=("v2",),
                produces_version_ids=("v3",),
            ),
        ),
        transitions=(
            TemporalTransition(
                "tr-a", "v1", "v-ta", date(2026, 4, 1), date(2026, 4, 1), source_fragment_id="fa"
            ),
            TemporalTransition(
                "tr-b", "v2", "v-tb", date(2026, 4, 1), date(2026, 4, 1), source_fragment_id="fb"
            ),
        ),
    )
    res_conf = resolve_unit_version(
        conflict,
        question_date=date(2026, 5, 1),
        explicit_as_of=date(2026, 5, 1),
        event_date=date(2026, 2, 15),
    )
    assert res_conf.status == "UNKNOWN" and res_conf.reason == "conflicting_transition_rules"

    # Transition missing provenance source -> UNKNOWN.
    no_src = TemporalUnitInput(
        unit_id="u-tr-nosrc",
        document=doc,
        versions=(TemporalVersion("v1", "Điều 1", date(2026, 1, 2)),),
        transitions=(
            TemporalTransition(
                "tr-bad", "v1", "v-ta", date(2026, 4, 1), date(2026, 4, 1), has_source=False
            ),
        ),
    )
    assert resolve_unit_version(no_src, question_date=date(2026, 5, 1)).status == "UNKNOWN"
