"""Seam 3 Applicability & Conflict Legal Rules tests for Ticket 18 (E-03, E-05, FR-QA-06/16/18)."""

from datetime import date

import pytest

from ctu_assistant.ai.rules import (
    APPLICABILITY_RULES_VERSION,
    CONFLICT_RULES_VERSION,
    AllOf,
    AnyOf,
    ApplicabilityContext,
    ApplicabilityUnitInput,
    ClaimSignal,
    ConditionInput,
    Decision,
    EvaluatedRegulation,
    Exclude,
    FactPredicate,
    OrgRequirement,
    PolicySignals,
    PrecedenceRule,
    ProfileHint,
    SourcedFact,
    SubjectRequirement,
    UsedAssumption,
    decide,
    evaluate_applicability,
    extract_question_applicability,
    resolve_applicable_rules,
)

DAY = date(2026, 3, 15)


def test_explicit_correction_excludes_negated_subject_and_unit() -> None:
    facts = extract_question_applicability(
        "Tôi không phải giảng viên mà là chuyên viên. Tôi không thuộc Khoa CNTT mà thuộc Khoa KT.",
        org_aliases=(("Khoa CNTT", "CNTT"), ("Khoa KT", "KT")),
    )
    assert {f.key: f.value for f in facts.facts} == {
        "occupation": "Chuyên viên",
        "organization": "KT",
    }

    deputy = extract_question_applicability("Tôi không phải phó trưởng phòng mà là trưởng phòng.")
    assert {f.key: f.value for f in deputy.facts} == {"position": "Trưởng phòng"}

    trailing = extract_question_applicability(
        "Chuyên viên tại Khoa Kinh tế được hỗ trợ bao nhiêu? (Tôi hỏi thay đồng nghiệp)",
        org_aliases=(("Khoa CNTT", "CNTT"), ("Khoa Kinh tế", "KT")),
    )
    assert trailing.asking_for_other
    assert {f.key: f.value for f in trailing.facts} == {
        "occupation": "Chuyên viên",
        "organization": "KT",
    }

    speaker_only = extract_question_applicability(
        "Tôi là giảng viên ở Khoa CNTT, hỏi thay đồng nghiệp về mức hỗ trợ bồi dưỡng?",
        org_aliases=(("Khoa CNTT", "CNTT"), ("Khoa Kinh tế", "KT")),
    )
    assert speaker_only.asking_for_other
    assert speaker_only.facts == ()


def test_negating_own_profile_without_replacement_clears_stale_profile_hint() -> None:
    cntt_rule = ApplicabilityUnitInput(
        unit_id="u-cntt",
        version_id="v-cntt",
        doc_id="d-cntt",
        doc_label="10/2026/QĐ-CNTT",
        unit_label="Điều 2",
        organizations=(
            OrgRequirement(
                "CNTT", "Khoa Công nghệ Thông tin", date(2026, 1, 1), source_fragment_id="f-o"
            ),
        ),
        issuer_scope="UNIT",
        issuer_level="UNIT",
    )
    extracted = extract_question_applicability(
        "Tôi không thuộc Khoa Công nghệ Thông tin, mức hỗ trợ bồi dưỡng là bao nhiêu?",
        org_aliases=(("Khoa Công nghệ Thông tin", "CNTT"),),
    )
    ctx = ApplicabilityContext(
        question_facts=extracted.facts,
        excluded_facts=extracted.excluded_facts,
        profile=ProfileHint(
            organization_name="Khoa Công nghệ Thông tin",
            position="Viên chức giảng dạy",
        ),
        org_aliases=(("Khoa Công nghệ Thông tin", "CNTT"),),
        verified_org_keys=frozenset({"CTU", "CNTT"}),
    )
    res = evaluate_applicability(cntt_rule, ctx, as_of=DAY)
    assert res.status == "UNKNOWN"
    assert [f.key for f in res.missing_facts] == ["organization"]
    assert res.used_assumptions == ()


def test_ac1_colleague_facts_exclude_the_speaker_and_preserve_deputy_title() -> None:
    target = extract_question_applicability(
        "Tôi là giảng viên ở Khoa CNTT, hỏi thay đồng nghiệp là chuyên viên, "
        "phó trưởng phòng tại Khoa Kinh tế.",
        org_aliases=(("Khoa CNTT", "CNTT"), ("Khoa Kinh tế", "KT")),
    )
    assert target.asking_for_other
    assert {f.key: f.value for f in target.facts} == {
        "occupation": "Chuyên viên",
        "position": "Phó trưởng phòng",
        "organization": "KT",
    }


def test_ac1_question_subject_overrides_profile_and_records_assumptions_only_when_used() -> None:
    lecturer_cntt = ApplicabilityUnitInput(
        unit_id="u-cntt-gv",
        version_id="v-cntt-gv",
        doc_id="d-cntt",
        doc_label="10/2026/QĐ-CNTT",
        unit_label="Điều 2",
        subjects=(
            SubjectRequirement("occupation", "Giảng viên", source_fragment_id="f-1"),
            SubjectRequirement("employment", "Viên chức", source_fragment_id="f-1"),
        ),
        organizations=(
            OrgRequirement(
                "CNTT", "Khoa Công nghệ Thông tin", date(2026, 1, 1), source_fragment_id="f-org-1"
            ),
        ),
        issuer_scope="UNIT",
        issuer_level="UNIT",
    )
    specialist_kt = ApplicabilityUnitInput(
        unit_id="u-kt-cv",
        version_id="v-kt-cv",
        doc_id="d-kt",
        doc_label="11/2026/QĐ-KT",
        unit_label="Điều 2",
        subjects=(SubjectRequirement("occupation", "Chuyên viên", source_fragment_id="f-2"),),
        organizations=(
            OrgRequirement("KT", "Khoa Kinh tế", date(2026, 1, 1), source_fragment_id="f-org-2"),
        ),
        issuer_scope="UNIT",
        issuer_level="UNIT",
    )
    profile_a = ProfileHint(
        organization_name="Khoa Công nghệ Thông tin",
        position="Viên chức giảng dạy",
        software_role="USER",
    )
    aliases = (
        ("khoa công nghệ thông tin", "CNTT"),
        ("khoa kinh tế", "KT"),
    )
    verified_orgs = frozenset({"CTU", "CNTT", "KT"})

    # 1. Profile hint used when question omits subject/org -> SATISFIED + explicit profile assumptions.
    ctx_self = ApplicabilityContext(
        profile=profile_a,
        org_aliases=aliases,
        verified_org_keys=verified_orgs,
    )
    res_self = evaluate_applicability(lecturer_cntt, ctx_self, as_of=DAY)
    assert res_self.status == "SATISFIED"
    assert res_self.rules_version == APPLICABILITY_RULES_VERSION
    assert {a.key for a in res_self.used_assumptions} == {
        "occupation",
        "employment",
        "organization",
    }
    assert all(a.source == "profile" for a in res_self.used_assumptions)

    # 2. Asking on behalf of a colleague explicitly stating occupation + org -> question WINS, ZERO profile assumptions.
    ctx_colleague = ApplicabilityContext(
        question_facts=(
            SourcedFact("occupation", "Chuyên viên", "question"),
            SourcedFact("organization", "KT", "question", label="Khoa Kinh tế"),
        ),
        profile=profile_a,
        asking_for_other=True,
        org_aliases=aliases,
        verified_org_keys=verified_orgs,
    )
    res_colleague_kt = evaluate_applicability(specialist_kt, ctx_colleague, as_of=DAY)
    res_colleague_cntt = evaluate_applicability(lecturer_cntt, ctx_colleague, as_of=DAY)
    assert res_colleague_kt.status == "SATISFIED"
    assert res_colleague_kt.used_assumptions == ()
    assert res_colleague_cntt.status == "NOT_SATISFIED"
    assert res_colleague_cntt.used_assumptions == ()

    # 3. Asking for a colleague with ONLY occupation stated -> requester's profile org/LTM MUST NOT leak onto colleague!
    ctx_colleague_no_org = ApplicabilityContext(
        question_facts=(SourcedFact("occupation", "Chuyên viên", "question"),),
        long_term_facts=(
            SourcedFact("organization", "KT", "long_term_memory", label="Khoa Kinh tế"),
        ),
        profile=profile_a,
        asking_for_other=True,
        org_aliases=aliases,
        verified_org_keys=verified_orgs,
    )
    res_no_leak = evaluate_applicability(specialist_kt, ctx_colleague_no_org, as_of=DAY)
    assert res_no_leak.status == "UNKNOWN"
    assert res_no_leak.used_assumptions == ()
    assert [f.key for f in res_no_leak.missing_facts] == ["organization"]

    # 4. Long-term memory used when asking for self -> stated as assumption with source="long_term_memory".
    ctx_ltm = ApplicabilityContext(
        long_term_facts=(SourcedFact("employment", "Viên chức", "long_term_memory"),),
        profile=ProfileHint(organization_name="Khoa Công nghệ Thông tin", position="Giảng viên"),
        org_aliases=aliases,
        verified_org_keys=verified_orgs,
    )
    res_ltm = evaluate_applicability(lecturer_cntt, ctx_ltm, as_of=DAY)
    assert res_ltm.status == "SATISFIED"
    assert UsedAssumption("employment", "Viên chức", "long_term_memory") in res_ltm.used_assumptions


@pytest.mark.parametrize("role", ["USER", "LEGAL_OFFICER", "ADMIN"])
def test_ac1_software_role_never_equated_to_subject_and_account_only_unit_not_legal_org(
    role: str,
) -> None:
    admin_subject_rule = ApplicabilityUnitInput(
        unit_id="u-role",
        version_id="v-role",
        doc_id="d1",
        doc_label="01/2026/QĐ-ĐHCT",
        unit_label="Điều 1",
        subjects=(SubjectRequirement("position", "LEGAL_OFFICER", source_fragment_id="f-1"),),
    )
    ctx_role = ApplicabilityContext(
        profile=ProfileHint(software_role=role, position=None),  # type: ignore[arg-type]
    )
    res_role = evaluate_applicability(admin_subject_rule, ctx_role, as_of=DAY)
    assert res_role.status == "UNKNOWN"
    assert res_role.used_assumptions == ()

    # Account-only unit not in verified_org_keys cannot satisfy a verified Organization rule.
    cntt_rule = ApplicabilityUnitInput(
        unit_id="u-cntt",
        version_id="v-cntt",
        doc_id="d-cntt",
        doc_label="10/2026/QĐ-CNTT",
        unit_label="Điều 1",
        organizations=(
            OrgRequirement(
                "CNTT", "Khoa Công nghệ Thông tin", date(2026, 1, 1), source_fragment_id="f-org"
            ),
        ),
        issuer_scope="UNIT",
        issuer_level="UNIT",
    )
    ctx_unverified_unit = ApplicabilityContext(
        profile=ProfileHint(
            org_id="LOCAL-ONLY-UUID",
            organization_name="Tổ dự án nội bộ chưa xác minh",
            account_only_unit=True,
        ),
        verified_org_keys=frozenset({"CTU", "CNTT"}),
        org_aliases=(("khoa công nghệ thông tin", "CNTT"),),
    )
    res_unit = evaluate_applicability(cntt_rule, ctx_unverified_unit, as_of=DAY)
    assert res_unit.status == "UNKNOWN"
    assert [f.key for f in res_unit.missing_facts] == ["organization"]


def test_ac2_multi_group_subjects_org_hierarchy_and_conditions_three_valued_logic() -> None:
    # Rule: (Giảng viên OR Nghiên cứu viên) AND Viên chức AND (CNTT or sub-unit)
    #       AND ((years_of_service >= 5 OR has_phd == True) EXCLUDE on_probation == True)
    cond_expr = Exclude(
        base=AnyOf(
            (
                FactPredicate("years_of_service", "gte", 5),
                FactPredicate("has_phd", "eq", True),
            )
        ),
        exception=FactPredicate("on_probation", "eq", True),
    )
    unit = ApplicabilityUnitInput(
        unit_id="u-allowance",
        version_id="v-allowance-2",
        doc_id="d-cntt",
        doc_label="10/2026/QĐ-CNTT",
        unit_label="Điều 4",
        subjects=(
            SubjectRequirement("occupation", "Giảng viên", source_fragment_id="f-s"),
            SubjectRequirement("occupation", "Nghiên cứu viên", source_fragment_id="f-s"),
            SubjectRequirement("employment", "Viên chức", source_fragment_id="f-s"),
        ),
        organizations=(
            OrgRequirement(
                "CNTT",
                "Khoa Công nghệ Thông tin",
                effective_from=date(2026, 1, 1),
                effective_to=date(2026, 12, 31),
                source_fragment_id="f-o",
            ),
        ),
        conditions=(
            ConditionInput(
                condition_id="c-tenure",
                text="Có thâm niên từ đủ 5 năm hoặc có bằng tiến sĩ, trừ trường hợp đang tập sự.",
                source_fragment_id="f-c",
                verified=True,
                expression=cond_expr,
            ),
        ),
        issuer_scope="UNIT",
        issuer_level="UNIT",
    )
    parents = (("BM_KHMT", "CNTT"), ("CNTT", "CTU"))
    verified = frozenset({"CTU", "CNTT", "BM_KHMT"})

    # 1. All satisfied via sub-unit BM_KHMT -> CNTT, OR-match Nghiên cứu viên, years=6, not on probation.
    ctx_ok = ApplicabilityContext(
        question_facts=(
            SourcedFact("occupation", "Nghiên cứu viên", "question"),
            SourcedFact("employment", "Viên chức", "question"),
            SourcedFact("organization", "BM_KHMT", "question"),
            SourcedFact("years_of_service", 6, "question"),
            SourcedFact("on_probation", False, "question"),
        ),
        organization_parents=parents,
        verified_org_keys=verified,
    )
    res_ok = evaluate_applicability(unit, ctx_ok, as_of=DAY)
    assert res_ok.status == "SATISFIED"
    assert res_ok.missing_facts == ()
    assert res_ok.verbatim_conditions == (
        ("Có thâm niên từ đủ 5 năm hoặc có bằng tiến sĩ, trừ trường hợp đang tập sự.", "f-c"),
    )

    # 2. Exception triggered (on_probation=True) -> NOT_SATISFIED even with years=6.
    ctx_excluded = ApplicabilityContext(
        question_facts=(
            SourcedFact("occupation", "Giảng viên", "question"),
            SourcedFact("employment", "Viên chức", "question"),
            SourcedFact("organization", "CNTT", "question"),
            SourcedFact("years_of_service", 6, "question"),
            SourcedFact("on_probation", True, "question"),
        ),
        organization_parents=parents,
        verified_org_keys=verified,
    )
    res_exc = evaluate_applicability(unit, ctx_excluded, as_of=DAY)
    assert res_exc.status == "NOT_SATISFIED"
    assert res_exc.condition_status == "NOT_SATISFIED"
    assert res_exc.missing_facts == ()

    # 3. Missing years_of_service & has_phd can change conclusion -> UNKNOWN + CLARIFY via decide().
    ctx_missing_material = ApplicabilityContext(
        question_facts=(
            SourcedFact("occupation", "Giảng viên", "question"),
            SourcedFact("employment", "Viên chức", "question"),
            SourcedFact("organization", "CNTT", "question"),
            SourcedFact("on_probation", False, "question"),
        ),
        organization_parents=parents,
        verified_org_keys=verified,
    )
    res_miss = evaluate_applicability(unit, ctx_missing_material, as_of=DAY)
    assert res_miss.status == "UNKNOWN"
    assert [f.key for f in res_miss.missing_facts] == ["years_of_service", "has_phd"]
    pol = decide(
        PolicySignals(
            claims=(
                ClaimSignal(
                    "c1",
                    "UNKNOWN",
                    rules_passed=False,
                    citations_passed=True,
                    requirements=res_miss.missing_facts,
                ),
            ),
            clarifications_left=1,
        )
    )
    assert pol == Decision("CLARIFY", "missing_fact", version="1", missing_fact="years_of_service")

    # 4. Missing years_of_service CANNOT change conclusion when occupation is Chuyên viên -> NOT_SATISFIED, NO CLARIFY!
    ctx_immaterial = ApplicabilityContext(
        question_facts=(
            SourcedFact("occupation", "Chuyên viên", "question"),
            SourcedFact("employment", "Viên chức", "question"),
            SourcedFact("organization", "CNTT", "question"),
        ),
        organization_parents=parents,
        verified_org_keys=verified,
    )
    res_imm = evaluate_applicability(unit, ctx_immaterial, as_of=DAY)
    assert res_imm.status == "NOT_SATISFIED"
    assert res_imm.missing_facts == ()

    # 5. Missing has_phd CANNOT change conclusion when years_of_service=6 already satisfies AnyOf -> SATISFIED!
    assert res_ok.status == "SATISFIED" and res_ok.missing_facts == ()

    # 6. Organization effective_to boundary (TBD) -> UNKNOWN without guessing.
    res_boundary = evaluate_applicability(unit, ctx_ok, as_of=date(2026, 12, 31))
    assert res_boundary.status == "UNKNOWN"
    assert res_boundary.organization_status == "UNKNOWN"

    # 7. AllOf short-circuit: if first predicate fails, second missing fact does not trigger CLARIFY.
    and_unit = ApplicabilityUnitInput(
        unit_id="u-and",
        version_id="v-and",
        doc_id="d1",
        doc_label="01/2026/QĐ-ĐHCT",
        unit_label="Điều 1",
        conditions=(
            ConditionInput(
                "c-and",
                "Thâm niên >= 3 năm và hợp đồng không xác định thời hạn.",
                source_fragment_id="f-and",
                expression=AllOf(
                    (
                        FactPredicate("years_of_service", "gte", 3),
                        FactPredicate("contract_type", "eq", "indefinite"),
                    )
                ),
            ),
        ),
    )
    res_and_fail = evaluate_applicability(
        and_unit,
        ApplicabilityContext(question_facts=(SourcedFact("years_of_service", 1, "question"),)),
        as_of=DAY,
    )
    assert res_and_fail.status == "NOT_SATISFIED" and res_and_fail.missing_facts == ()


def test_ac2_unverified_or_unencoded_free_text_never_guesses_or_clarifies_unsourced() -> None:
    # Unverified subject label -> UNKNOWN, no CLARIFY.
    unverified_subj = ApplicabilityUnitInput(
        unit_id="u-uv",
        version_id="v-uv",
        doc_id="d1",
        doc_label="01/2026/QĐ-ĐHCT",
        unit_label="Điều 1",
        subjects=(
            SubjectRequirement(
                "occupation", "Giảng viên", source_fragment_id="f-1", verified=False
            ),
        ),
    )
    ctx_gv = ApplicabilityContext(
        question_facts=(SourcedFact("occupation", "Giảng viên", "question"),)
    )
    res_uv = evaluate_applicability(unverified_subj, ctx_gv, as_of=DAY)
    assert res_uv.status == "UNKNOWN" and res_uv.missing_facts == ()

    # Unencoded free-text condition (no structured expression) -> UNKNOWN, keeps verbatim text + source!
    free_text = ApplicabilityUnitInput(
        unit_id="u-ft",
        version_id="v-ft",
        doc_id="d1",
        doc_label="01/2026/QĐ-ĐHCT",
        unit_label="Điều 2",
        subjects=(SubjectRequirement("occupation", "Giảng viên", source_fragment_id="f-1"),),
        conditions=(
            ConditionInput(
                "c-ft",
                "Chỉ áp dụng khi được Hội đồng khoa học đơn vị đánh giá xuất sắc.",
                source_fragment_id="f-ft",
                verified=True,
            ),
        ),
    )
    res_ft = evaluate_applicability(free_text, ctx_gv, as_of=DAY)
    assert res_ft.status == "UNKNOWN"
    assert res_ft.condition_status == "UNKNOWN"
    assert res_ft.missing_facts == ()
    assert res_ft.verbatim_conditions == (
        ("Chỉ áp dụng khi được Hội đồng khoa học đơn vị đánh giá xuất sắc.", "f-ft"),
    )


def test_ac3_prioritizes_unit_specific_while_keeping_general_ctu_and_audience_is_hint_only() -> (
    None
):
    ctu_general = ApplicabilityUnitInput(
        unit_id="u-ctu-gen",
        version_id="v-ctu-gen",
        doc_id="d-ctu",
        doc_label="01/2026/QĐ-ĐHCT",
        unit_label="Điều 5",
        subjects=(SubjectRequirement("occupation", "Giảng viên", source_fragment_id="f-g"),),
        organizations=(
            OrgRequirement(
                "CTU",
                "Đại học Cần Thơ",
                date(2026, 1, 1),
                source_fragment_id="f-ctu",
                is_general=True,
            ),
        ),
        audience_hints=("Sinh viên",),  # Mismatched audience MUST NOT filter out!
        issuer_scope="CTU",
        issuer_level="UNIVERSITY",
        topic="Hội thảo",
        norm_aspect="base_support",
        norm_value="500000",
    )
    cntt_unit = ApplicabilityUnitInput(
        unit_id="u-cntt-sup",
        version_id="v-cntt-sup",
        doc_id="d-cntt",
        doc_label="10/2026/QĐ-CNTT",
        unit_label="Điều 3",
        subjects=(SubjectRequirement("occupation", "Giảng viên", source_fragment_id="f-u"),),
        organizations=(
            OrgRequirement(
                "CNTT", "Khoa Công nghệ Thông tin", date(2026, 1, 1), source_fragment_id="f-cntt"
            ),
        ),
        audience_hints=("Giảng viên",),
        issuer_scope="UNIT",
        issuer_level="UNIT",
        topic="Hội thảo",
        norm_aspect="unit_extra_support",  # Complementary aspect!
        norm_value="300000",
        complementary_to=("u-ctu-gen",),
    )
    wrong_subject_but_matching_audience = ApplicabilityUnitInput(
        unit_id="u-wrong-subj",
        version_id="v-wrong-subj",
        doc_id="d-other",
        doc_label="12/2026/QĐ-ĐHCT",
        unit_label="Điều 2",
        subjects=(SubjectRequirement("occupation", "Chuyên viên", source_fragment_id="f-cv"),),
        audience_hints=(
            "Giảng viên",
        ),  # Matching audience MUST NOT override NOT_SATISFIED Subject!
        issuer_scope="CTU",
        issuer_level="UNIVERSITY",
        topic="Hội thảo",
        norm_aspect="base_support",
        norm_value="999000",
    )
    ctx = ApplicabilityContext(
        profile=ProfileHint(organization_name="Khoa Công nghệ Thông tin", position="Giảng viên"),
        organization_parents=(("CNTT", "CTU"),),
        verified_org_keys=frozenset({"CTU", "CNTT"}),
        org_aliases=(("khoa công nghệ thông tin", "CNTT"),),
    )

    evals = [
        EvaluatedRegulation(u, evaluate_applicability(u, ctx, as_of=DAY), date(2026, 1, 2))
        for u in (ctu_general, cntt_unit, wrong_subject_but_matching_audience)
    ]
    assert evals[0].applicability.status == "SATISFIED"
    assert evals[0].applicability.audience_hint_matched is False
    assert evals[2].applicability.status == "NOT_SATISFIED"
    assert evals[2].applicability.audience_hint_matched is True

    res = resolve_applicable_rules(evals, (), as_of=DAY, release_id="rel-1")
    assert res.kind == "COMPLEMENTARY"
    # Unit-specific prioritized first, general CTU strictly retained!
    assert res.selected_version_ids == ("v-cntt-sup", "v-ctu-gen")
    assert res.unit_specific_version_ids == ("v-cntt-sup",)
    assert res.general_version_ids == ("v-ctu-gen",)
    assert res.complementary_version_ids == ("v-cntt-sup", "v-ctu-gen")
    assert res.conflicting_version_ids == ()


def test_ac4_distinguishes_complementary_vs_conflict_and_selects_only_with_verified_rule() -> None:
    ctu_cap = ApplicabilityUnitInput(
        unit_id="u-ctu-cap",
        version_id="v-ctu-cap",
        doc_id="d-ctu",
        doc_label="01/2026/QĐ-ĐHCT",
        unit_label="Khoản 1 Điều 5",
        subjects=(SubjectRequirement("occupation", "Giảng viên", source_fragment_id="f-1"),),
        organizations=(
            OrgRequirement(
                "CTU",
                "Đại học Cần Thơ",
                date(2026, 1, 1),
                source_fragment_id="f-o1",
                is_general=True,
            ),
        ),
        issuer_scope="CTU",
        issuer_level="UNIVERSITY",
        document_class="ADMINISTRATIVE",
        topic="Hội thảo",
        norm_aspect="conference_cap",
        norm_value="500000",
        authority_verified=True,
    )
    cntt_delegated_cap = ApplicabilityUnitInput(
        unit_id="u-cntt-cap",
        version_id="v-cntt-cap",
        doc_id="d-cntt",
        doc_label="10/2026/QĐ-CNTT",
        unit_label="Khoản 1 Điều 2",
        subjects=(SubjectRequirement("occupation", "Giảng viên", source_fragment_id="f-2"),),
        organizations=(
            OrgRequirement(
                "CNTT", "Khoa Công nghệ Thông tin", date(2026, 1, 1), source_fragment_id="f-o2"
            ),
        ),
        issuer_scope="UNIT",
        issuer_level="UNIT",
        document_class="ADMINISTRATIVE",
        topic="Hội thảo",
        norm_aspect="conference_cap",
        norm_value="800000",
        authority_verified=True,
        delegation_verified=True,
        delegation_source_version_id="v-ctu-delegation",
        delegation_source_fragment_id="f-deleg",
    )
    ctx = ApplicabilityContext(
        question_facts=(
            SourcedFact("occupation", "Giảng viên", "question"),
            SourcedFact("organization", "CNTT", "question"),
        ),
        organization_parents=(("CNTT", "CTU"),),
        verified_org_keys=frozenset({"CTU", "CNTT"}),
    )
    evals = [
        EvaluatedRegulation(
            ctu_cap, evaluate_applicability(ctu_cap, ctx, as_of=DAY), date(2026, 1, 2)
        ),
        EvaluatedRegulation(
            cntt_delegated_cap,
            evaluate_applicability(cntt_delegated_cap, ctx, as_of=DAY),
            date(2026, 2, 1),
        ),
    ]
    verified_rule = PrecedenceRule(
        rule_id="pr-deleg-1",
        version="1.0",
        release_id="rel-1",
        strategy="DELEGATED_UNIT_SPECIFIC",
        source_version_id="v-rule-deleg",
        source_fragment_id="f-rule-deleg",
        description="Quy định riêng của đơn vị được phân cấp hợp lệ ưu tiên áp dụng cho cán bộ đơn vị.",
        verified=True,
        effective_from=date(2026, 1, 1),
        requires_delegation=True,
    )

    res = resolve_applicable_rules(evals, (verified_rule,), as_of=DAY, release_id="rel-1")
    assert res.kind == "RESOLVED_CONFLICT"
    assert res.selected_version_ids == ("v-cntt-cap",)
    # General CTU rule is retained in general_version_ids for context transparency (AC3)!
    assert res.general_version_ids == ("v-ctu-cap",)
    assert res.conflicting_version_ids == ()
    assert len(res.applied_precedence) == 1
    applied = res.applied_precedence[0]
    assert applied.rule_id == "pr-deleg-1"
    assert applied.rule_version == "1.0"
    assert applied.release_id == "rel-1"
    assert applied.source_version_id == "v-rule-deleg"
    assert applied.delegation_source_version_id == "v-ctu-delegation"
    assert applied.winner_version_id == "v-cntt-cap"
    assert applied.superseded_version_id == "v-ctu-cap"
    assert dict(res.required_companions)["v-cntt-cap"] == ("v-rule-deleg", "v-ctu-delegation")

    # Legal hierarchy (NORMATIVE Decree vs ADMINISTRATIVE CTU rule) with verified HIGHER_LEGAL_HIERARCHY rule.
    decree = ApplicabilityUnitInput(
        unit_id="u-decree",
        version_id="v-decree",
        doc_id="d-nd",
        doc_label="05/2025/NĐ-CP",
        unit_label="Điều 4",
        issuer_scope="EXTERNAL",
        issuer_level="CENTRAL",
        document_class="NORMATIVE",
        legal_rank=20,
        topic="Nghỉ phép",
        norm_aspect="annual_leave_days",
        norm_value="12",
        authority_verified=True,
    )
    internal = ApplicabilityUnitInput(
        unit_id="u-internal",
        version_id="v-internal",
        doc_id="d-ctu-leave",
        doc_label="09/2026/QĐ-ĐHCT",
        unit_label="Điều 3",
        issuer_scope="CTU",
        issuer_level="UNIVERSITY",
        document_class="ADMINISTRATIVE",
        legal_rank=5,
        topic="Nghỉ phép",
        norm_aspect="annual_leave_days",
        norm_value="10",
        authority_verified=True,
    )
    hierarchy_rule = PrecedenceRule(
        rule_id="pr-hier-1",
        version="2.0",
        release_id="rel-1",
        strategy="HIGHER_LEGAL_HIERARCHY",
        source_version_id="v-rule-hier",
        source_fragment_id="f-rule-hier",
        description="VBQPPL có thứ bậc pháp lý cao hơn ưu tiên hơn văn bản hành chính nội bộ trái nội dung.",
        verified=True,
        effective_from=date(2026, 1, 1),
    )
    evals_h = [
        EvaluatedRegulation(
            decree, evaluate_applicability(decree, ctx, as_of=DAY), date(2025, 1, 1)
        ),
        EvaluatedRegulation(
            internal, evaluate_applicability(internal, ctx, as_of=DAY), date(2026, 2, 1)
        ),
    ]
    res_h = resolve_applicable_rules(evals_h, (hierarchy_rule,), as_of=DAY, release_id="rel-1")
    assert res_h.kind == "RESOLVED_CONFLICT"
    assert res_h.selected_version_ids == ("v-decree",)
    assert res_h.applied_precedence[0].rule_id == "pr-hier-1"
    assert dict(res_h.required_companions)["v-decree"] == ("v-rule-hier",)


@pytest.mark.parametrize(
    (
        "case_id",
        "question_facts",
        "as_of",
        "delegated",
        "authority_ok",
        "rules",
        "expected_kind",
        "expected_selected",
        "expected_reason",
    ),
    [
        pytest.param(
            "verified-delegation-and-active-rule",
            (
                SourcedFact("occupation", "Giảng viên", "question"),
                SourcedFact("organization", "CNTT", "question"),
            ),
            date(2026, 3, 15),
            True,
            True,
            (
                PrecedenceRule(
                    "pr-1",
                    "1.0",
                    "rel-1",
                    "DELEGATED_UNIT_SPECIFIC",
                    "v-rule",
                    "f-rule",
                    "Đơn vị được phân cấp hợp lệ ưu tiên áp dụng.",
                    verified=True,
                    effective_from=date(2026, 2, 1),
                    effective_to=date(2026, 6, 30),
                    requires_delegation=True,
                ),
            ),
            "RESOLVED_CONFLICT",
            ("v-cntt",),
            None,
            id="same-situation-verified-delegation-wins",
        ),
        pytest.param(
            "no-precedence-rule-never-defaults-newer-specific-or-higher-org",
            (
                SourcedFact("occupation", "Giảng viên", "question"),
                SourcedFact("organization", "CNTT", "question"),
            ),
            date(2026, 3, 15),
            True,
            True,
            (),
            "UNRESOLVED_CONFLICT",
            (),
            "missing_verified_precedence_rule",
            id="same-situation-no-rule-blocks-defaults",
        ),
        pytest.param(
            "missing-delegation-basis",
            (
                SourcedFact("occupation", "Giảng viên", "question"),
                SourcedFact("organization", "CNTT", "question"),
            ),
            date(2026, 3, 15),
            False,
            True,
            (
                PrecedenceRule(
                    "pr-1",
                    "1.0",
                    "rel-1",
                    "DELEGATED_UNIT_SPECIFIC",
                    "v-rule",
                    "f-rule",
                    "Đơn vị được phân cấp hợp lệ ưu tiên áp dụng.",
                    verified=True,
                    effective_from=date(2026, 2, 1),
                    requires_delegation=True,
                ),
            ),
            "UNRESOLVED_CONFLICT",
            (),
            "missing_delegation_basis",
            id="same-situation-missing-delegation",
        ),
        pytest.param(
            "unverified-authority",
            (
                SourcedFact("occupation", "Giảng viên", "question"),
                SourcedFact("organization", "CNTT", "question"),
            ),
            date(2026, 3, 15),
            True,
            False,
            (
                PrecedenceRule(
                    "pr-1",
                    "1.0",
                    "rel-1",
                    "DELEGATED_UNIT_SPECIFIC",
                    "v-rule",
                    "f-rule",
                    "Đơn vị được phân cấp hợp lệ ưu tiên áp dụng.",
                    verified=True,
                    effective_from=date(2026, 2, 1),
                    requires_delegation=True,
                ),
            ),
            "UNRESOLVED_CONFLICT",
            (),
            "unverified_authority",
            id="same-situation-unverified-authority",
        ),
        pytest.param(
            "before-rule-effective-from",
            (
                SourcedFact("occupation", "Giảng viên", "question"),
                SourcedFact("organization", "CNTT", "question"),
            ),
            date(2026, 1, 15),
            True,
            True,
            (
                PrecedenceRule(
                    "pr-1",
                    "1.0",
                    "rel-1",
                    "DELEGATED_UNIT_SPECIFIC",
                    "v-rule",
                    "f-rule",
                    "Đơn vị được phân cấp hợp lệ ưu tiên áp dụng.",
                    verified=True,
                    effective_from=date(2026, 2, 1),
                    requires_delegation=True,
                ),
            ),
            "UNRESOLVED_CONFLICT",
            (),
            "missing_verified_precedence_rule",
            id="same-situation-date-before-rule-active",
        ),
        pytest.param(
            "rule-effective-to-boundary-tbd",
            (
                SourcedFact("occupation", "Giảng viên", "question"),
                SourcedFact("organization", "CNTT", "question"),
            ),
            date(2026, 6, 30),
            True,
            True,
            (
                PrecedenceRule(
                    "pr-1",
                    "1.0",
                    "rel-1",
                    "DELEGATED_UNIT_SPECIFIC",
                    "v-rule",
                    "f-rule",
                    "Đơn vị được phân cấp hợp lệ ưu tiên áp dụng.",
                    verified=True,
                    effective_from=date(2026, 2, 1),
                    effective_to=date(2026, 6, 30),
                    requires_delegation=True,
                ),
            ),
            "UNRESOLVED_CONFLICT",
            (),
            "precedence_rule_boundary_tbd",
            id="same-situation-date-on-rule-boundary-tbd",
        ),
        pytest.param(
            "wrong-release-id",
            (
                SourcedFact("occupation", "Giảng viên", "question"),
                SourcedFact("organization", "CNTT", "question"),
            ),
            date(2026, 3, 15),
            True,
            True,
            (
                PrecedenceRule(
                    "pr-1",
                    "1.0",
                    "rel-OTHER",
                    "DELEGATED_UNIT_SPECIFIC",
                    "v-rule",
                    "f-rule",
                    "Rule thuộc release khác.",
                    verified=True,
                    effective_from=date(2026, 2, 1),
                    requires_delegation=True,
                ),
            ),
            "UNRESOLVED_CONFLICT",
            (),
            "missing_verified_precedence_rule",
            id="same-situation-wrong-release-id",
        ),
        pytest.param(
            "unverified-or-unsourced-rule",
            (
                SourcedFact("occupation", "Giảng viên", "question"),
                SourcedFact("organization", "CNTT", "question"),
            ),
            date(2026, 3, 15),
            True,
            True,
            (
                PrecedenceRule(
                    "pr-unv",
                    "1.0",
                    "rel-1",
                    "DELEGATED_UNIT_SPECIFIC",
                    "v-rule",
                    "f-rule",
                    "Chưa xác minh.",
                    verified=False,
                    effective_from=date(2026, 2, 1),
                ),
                PrecedenceRule(
                    "pr-nosrc",
                    "1.0",
                    "rel-1",
                    "DELEGATED_UNIT_SPECIFIC",
                    None,
                    None,
                    "Thiếu nguồn.",
                    verified=True,
                    effective_from=date(2026, 2, 1),
                ),
            ),
            "UNRESOLVED_CONFLICT",
            (),
            "missing_verified_precedence_rule",
            id="same-situation-unverified-or-unsourced-rule",
        ),
        pytest.param(
            "different-subject-avoids-conflict",
            (
                SourcedFact("occupation", "Chuyên viên", "question"),
                SourcedFact("organization", "CNTT", "question"),
            ),
            date(2026, 3, 15),
            False,
            True,
            (),
            "SINGLE",
            ("v-ctu",),
            None,
            id="same-situation-subject-chuyen-vien-only-ctu-applies",
        ),
        pytest.param(
            "different-org-avoids-conflict",
            (
                SourcedFact("occupation", "Giảng viên", "question"),
                SourcedFact("organization", "KT", "question"),
            ),
            date(2026, 3, 15),
            False,
            True,
            (),
            "SINGLE",
            ("v-ctu",),
            None,
            id="same-situation-org-kt-only-ctu-applies",
        ),
        pytest.param(
            "missing-org-needs-clarification",
            (SourcedFact("occupation", "Giảng viên", "question"),),
            date(2026, 3, 15),
            False,
            True,
            (),
            "NEEDS_CLARIFICATION",
            (),
            None,
            id="same-situation-missing-org-clarifies",
        ),
    ],
)
def test_ac5_same_situation_table_varying_subject_date_and_authority(
    case_id: str,
    question_facts: tuple[SourcedFact, ...],
    as_of: date,
    delegated: bool,
    authority_ok: bool,
    rules: tuple[PrecedenceRule, ...],
    expected_kind: str,
    expected_selected: tuple[str, ...],
    expected_reason: str | None,
) -> None:
    ctu_general = ApplicabilityUnitInput(
        unit_id="u-ctu",
        version_id="v-ctu",
        doc_id="d-ctu",
        doc_label="01/2026/QĐ-ĐHCT",
        unit_label="Điều 5",
        organizations=(
            OrgRequirement(
                "CTU",
                "Đại học Cần Thơ",
                date(2025, 1, 1),
                source_fragment_id="f-ctu",
                is_general=True,
            ),
        ),
        issuer_scope="CTU",
        issuer_level="UNIVERSITY",
        document_class="ADMINISTRATIVE",
        legal_rank=10,
        topic="Hội thảo",
        norm_aspect="conference_cap",
        norm_value="500000",
        authority_verified=True,
    )
    cntt_specific = ApplicabilityUnitInput(
        unit_id="u-cntt",
        version_id="v-cntt",
        doc_id="d-cntt",
        doc_label="10/2026/QĐ-CNTT",
        unit_label="Điều 2",
        subjects=(SubjectRequirement("occupation", "Giảng viên", source_fragment_id="f-gv"),),
        organizations=(
            OrgRequirement(
                "CNTT", "Khoa Công nghệ Thông tin", date(2025, 1, 1), source_fragment_id="f-cntt"
            ),
        ),
        issuer_scope="UNIT",
        issuer_level="UNIT",
        document_class="ADMINISTRATIVE",
        legal_rank=5,
        topic="Hội thảo",
        norm_aspect="conference_cap",
        norm_value="800000",
        authority_verified=authority_ok,
        delegation_verified=delegated,
        delegation_source_version_id="v-deleg" if delegated else None,
        delegation_source_fragment_id="f-deleg" if delegated else None,
    )
    ctx = ApplicabilityContext(
        question_facts=question_facts,
        organization_parents=(("CNTT", "CTU"), ("KT", "CTU")),
        verified_org_keys=frozenset({"CTU", "CNTT", "KT"}),
    )
    evals = [
        EvaluatedRegulation(
            ctu_general, evaluate_applicability(ctu_general, ctx, as_of=as_of), date(2026, 1, 2)
        ),
        EvaluatedRegulation(
            cntt_specific, evaluate_applicability(cntt_specific, ctx, as_of=as_of), date(2026, 2, 1)
        ),
    ]
    res = resolve_applicable_rules(evals, rules, as_of=as_of, release_id="rel-1")
    assert res.kind == expected_kind, case_id
    assert res.selected_version_ids == expected_selected, case_id
    if expected_reason is not None:
        assert res.conflicts and res.conflicts[0].reason == expected_reason, case_id
        assert set(res.conflicting_version_ids) == {"v-ctu", "v-cntt"}


def test_ac5_higher_org_level_not_legal_hierarchy_and_conflict_handoff_to_decision_policy() -> None:
    # Higher org level (UNIVERSITY vs UNIT) both ADMINISTRATIVE -> HIGHER_LEGAL_HIERARCHY does NOT pick UNIVERSITY!
    ctu_admin = ApplicabilityUnitInput(
        unit_id="u-ctu",
        version_id="v-ctu",
        doc_id="d-ctu",
        doc_label="01/2026/QĐ-ĐHCT",
        unit_label="Điều 5",
        issuer_scope="CTU",
        issuer_level="UNIVERSITY",
        document_class="ADMINISTRATIVE",
        legal_rank=10,
        topic="Hội thảo",
        norm_aspect="cap",
        norm_value="500000",
    )
    unit_admin = ApplicabilityUnitInput(
        unit_id="u-cntt",
        version_id="v-cntt",
        doc_id="d-cntt",
        doc_label="10/2026/QĐ-CNTT",
        unit_label="Điều 2",
        issuer_scope="UNIT",
        issuer_level="UNIT",
        document_class="ADMINISTRATIVE",
        legal_rank=5,
        topic="Hội thảo",
        norm_aspect="cap",
        norm_value="800000",
    )
    independent_print = ApplicabilityUnitInput(
        unit_id="u-print",
        version_id="v-print",
        doc_id="d-print",
        doc_label="02/2026/QĐ-ĐHCT",
        unit_label="Điều 3",
        issuer_scope="CTU",
        issuer_level="UNIVERSITY",
        document_class="ADMINISTRATIVE",
        topic="In ấn",
        norm_aspect="print_cap",
        norm_value="200000",
    )
    ctx = ApplicabilityContext()
    evals = [
        EvaluatedRegulation(
            ctu_admin, evaluate_applicability(ctu_admin, ctx, as_of=DAY), date(2026, 1, 2)
        ),
        EvaluatedRegulation(
            unit_admin, evaluate_applicability(unit_admin, ctx, as_of=DAY), date(2026, 2, 1)
        ),
        EvaluatedRegulation(
            independent_print,
            evaluate_applicability(independent_print, ctx, as_of=DAY),
            date(2026, 1, 2),
        ),
    ]
    hier_only = PrecedenceRule(
        "pr-hier",
        "1.0",
        "rel-1",
        "HIGHER_LEGAL_HIERARCHY",
        "v-rule-hier",
        "f-rule-hier",
        "VBQPPL ưu tiên hơn văn bản hành chính.",
        verified=True,
        effective_from=date(2026, 1, 1),
    )
    res = resolve_applicable_rules(evals, (hier_only,), as_of=DAY, release_id="rel-1")
    assert res.kind == "UNRESOLVED_CONFLICT"
    assert res.selected_version_ids == ("v-print",)
    assert set(res.conflicting_version_ids) == {"v-ctu", "v-cntt"}

    # Handoff to Decision Policy:
    # 1. With untried search path & budget left -> RETRIEVE_MORE before conflict!
    conflict_sig_searchable = ClaimSignal(
        "conflict:cap",
        "CONFLICTED",
        rules_passed=False,
        citations_passed=True,
        conflict=True,
        retrieval_target="delegation:10/2026/QĐ-CNTT",
    )
    indep_sig = ClaimSignal("c-print", "SUPPORTED", rules_passed=True, citations_passed=True)
    assert decide(
        PolicySignals(claims=(indep_sig, conflict_sig_searchable), retrievals_left=1)
    ) == Decision(
        "RETRIEVE_MORE",
        "insufficient_evidence",
        version="1",
        retrieval_target="delegation:10/2026/QĐ-CNTT",
    )

    # 2. After search exhausted + independent verified claim -> PARTIAL with conflict!
    conflict_sig_final = ClaimSignal(
        "conflict:cap", "CONFLICTED", rules_passed=False, citations_passed=True, conflict=True
    )
    assert decide(
        PolicySignals(claims=(indep_sig, conflict_sig_final), retrievals_left=0)
    ) == Decision("PARTIAL", "conflict", version="1", supported_claims=("c-print",))

    # 3. After search exhausted + NO independent claim -> ABSTAIN with conflict!
    assert decide(PolicySignals(claims=(conflict_sig_final,), retrievals_left=0)) == Decision(
        "ABSTAIN", "conflict", version="1"
    )


def test_ac4_ac5_newer_same_authority_contradictory_rules_and_version_specific_subjects() -> None:
    doc_old = ApplicabilityUnitInput(
        authority_verified=True,
        issuer="CTU",
        unit_id="u-old",
        version_id="v-old",
        doc_id="d-old",
        doc_label="01/2025/QĐ-ĐHCT",
        unit_label="Điều 2",
        issuer_scope="CTU",
        issuer_level="UNIVERSITY",
        document_class="ADMINISTRATIVE",
        topic="Công tác phí",
        norm_aspect="meal",
        norm_value="200000",
    )
    doc_new = ApplicabilityUnitInput(
        authority_verified=True,
        issuer="CTU",
        unit_id="u-new",
        version_id="v-new",
        doc_id="d-new",
        doc_label="02/2026/QĐ-ĐHCT",
        unit_label="Điều 2",
        issuer_scope="CTU",
        issuer_level="UNIVERSITY",
        document_class="ADMINISTRATIVE",
        topic="Công tác phí",
        norm_aspect="meal",
        norm_value="300000",
    )
    ctx = ApplicabilityContext()
    evals = [
        EvaluatedRegulation(
            doc_old, evaluate_applicability(doc_old, ctx, as_of=DAY), date(2025, 1, 1)
        ),
        EvaluatedRegulation(
            doc_new, evaluate_applicability(doc_new, ctx, as_of=DAY), date(2026, 1, 1)
        ),
    ]

    # Without verified rule: newer date NEVER defaults to winning!
    res_no_rule = resolve_applicable_rules(evals, (), as_of=DAY, release_id="rel-1")
    assert res_no_rule.kind == "UNRESOLVED_CONFLICT"
    assert res_no_rule.rules_version == CONFLICT_RULES_VERSION

    # With verified NEWER_SAME_AUTHORITY rule: newer same-authority wins with citation & reason.
    newer_rule = PrecedenceRule(
        "pr-newer",
        "1.0",
        "rel-1",
        "NEWER_SAME_AUTHORITY",
        "v-rule-newer",
        "f-rule-newer",
        "Hai văn bản cùng thẩm quyền ban hành có hiệu lực khác nhau thì áp dụng văn bản có hiệu lực sau.",
        verified=True,
        effective_from=date(2025, 1, 1),
    )
    res_newer = resolve_applicable_rules(evals, (newer_rule,), as_of=DAY, release_id="rel-1")
    assert res_newer.kind == "RESOLVED_CONFLICT"
    assert res_newer.selected_version_ids == ("v-new",)
    assert res_newer.applied_precedence[0].rule_id == "pr-newer"

    # Contradictory precedence rules pointing to opposite winners -> UNRESOLVED_CONFLICT!
    unit_a = ApplicabilityUnitInput(
        authority_verified=True,
        issuer="CTU",
        unit_id="u-a",
        version_id="v-a",
        doc_id="d-a",
        doc_label="01/2025/NĐ-CP",
        unit_label="Điều 1",
        issuer_scope="CTU",
        issuer_level="UNIVERSITY",
        document_class="NORMATIVE",
        legal_rank=20,
        topic="Nghỉ phép",
        norm_aspect="days",
        norm_value="14",
    )
    unit_b = ApplicabilityUnitInput(
        authority_verified=True,
        issuer="Khoa CNTT",
        unit_id="u-b",
        version_id="v-b",
        doc_id="d-b",
        doc_label="02/2026/QĐ-CNTT",
        unit_label="Điều 1",
        issuer_scope="UNIT",
        issuer_level="UNIT",
        document_class="ADMINISTRATIVE",
        legal_rank=5,
        topic="Nghỉ phép",
        norm_aspect="days",
        norm_value="10",
        delegation_verified=True,
        delegation_source_version_id="v-deleg",
        delegation_source_fragment_id="f-deleg",
    )
    evals_clash = [
        EvaluatedRegulation(
            unit_a, evaluate_applicability(unit_a, ctx, as_of=DAY), date(2025, 1, 1)
        ),
        EvaluatedRegulation(
            unit_b, evaluate_applicability(unit_b, ctx, as_of=DAY), date(2026, 1, 1)
        ),
    ]
    r_hier = PrecedenceRule(
        "pr-hier",
        "1.0",
        "rel-1",
        "HIGHER_LEGAL_HIERARCHY",
        "v-rh",
        "f-rh",
        "VBQPPL cao hơn",
        effective_from=date(2025, 1, 1),
    )
    r_deleg = PrecedenceRule(
        "pr-deleg",
        "1.0",
        "rel-1",
        "DELEGATED_UNIT_SPECIFIC",
        "v-rd",
        "f-rd",
        "Đơn vị phân cấp",
        effective_from=date(2025, 1, 1),
        requires_delegation=True,
    )
    res_clash = resolve_applicable_rules(
        evals_clash, (r_hier, r_deleg), as_of=DAY, release_id="rel-1"
    )
    assert res_clash.kind == "UNRESOLVED_CONFLICT"
    assert res_clash.conflicts[0].reason == "multiple_conflicting_precedence_rules"

    # Subject attached to LegalUnitVersion: V1 only Giảng viên, V2 adds Chuyên viên.
    v1 = ApplicabilityUnitInput(
        unit_id="u-same",
        version_id="v1",
        doc_id="d1",
        doc_label="01/2026/QĐ-ĐHCT",
        unit_label="Điều 3",
        subjects=(SubjectRequirement("occupation", "Giảng viên", source_fragment_id="f-v1"),),
    )
    v2 = ApplicabilityUnitInput(
        unit_id="u-same",
        version_id="v2",
        doc_id="d1",
        doc_label="01/2026/QĐ-ĐHCT",
        unit_label="Điều 3",
        subjects=(
            SubjectRequirement("occupation", "Giảng viên", source_fragment_id="f-v2"),
            SubjectRequirement("occupation", "Chuyên viên", source_fragment_id="f-v2"),
        ),
    )
    ctx_cv = ApplicabilityContext(
        question_facts=(SourcedFact("occupation", "Chuyên viên", "question"),)
    )
    assert evaluate_applicability(v1, ctx_cv, as_of=date(2026, 1, 15)).status == "NOT_SATISFIED"
    assert evaluate_applicability(v2, ctx_cv, as_of=date(2026, 3, 15)).status == "SATISFIED"


def test_edge_cases_contradicting_question_clears_stale_profile_and_unknown_blocks_silent_winner() -> (
    None
):
    # 1. Question contradicts profile occupation WITHOUT saying "đồng nghiệp" ->
    #    requester's profile employment/org MUST NOT bleed onto the target subject!
    kt_cv_vc = ApplicabilityUnitInput(
        unit_id="u-kt-cv-vc",
        version_id="v-kt-cv-vc",
        doc_id="d-kt",
        doc_label="11/2026/QĐ-KT",
        unit_label="Điều 2",
        subjects=(
            SubjectRequirement("occupation", "Chuyên viên", source_fragment_id="f-1"),
            SubjectRequirement("employment", "Viên chức", source_fragment_id="f-1"),
        ),
        organizations=(
            OrgRequirement("KT", "Khoa Kinh tế", date(2026, 1, 1), source_fragment_id="f-o"),
        ),
        issuer_scope="UNIT",
        issuer_level="UNIT",
    )
    ctx_override = ApplicabilityContext(
        question_facts=(
            SourcedFact("occupation", "Chuyên viên", "question"),
            SourcedFact("organization", "KT", "question"),
        ),
        profile=ProfileHint(
            organization_name="Khoa Công nghệ Thông tin",
            position="Viên chức giảng dạy",
        ),
        asking_for_other=False,
        org_aliases=(("khoa công nghệ thông tin", "CNTT"), ("khoa kinh tế", "KT")),
        verified_org_keys=frozenset({"CTU", "CNTT", "KT"}),
    )
    res_override = evaluate_applicability(kt_cv_vc, ctx_override, as_of=DAY)
    assert res_override.status == "UNKNOWN"
    assert [f.key for f in res_override.missing_facts] == ["employment"]
    assert res_override.used_assumptions == ()

    # 2. UNKNOWN candidate (unverified condition) on same incompatible (topic, norm_aspect)
    #    prevents silently declaring another provision as sole winner.
    ctu_ok = ApplicabilityUnitInput(
        authority_verified=True,
        issuer="CTU",
        unit_id="u-ctu",
        version_id="v-ctu",
        doc_id="d-ctu",
        doc_label="01/2026/QĐ-ĐHCT",
        unit_label="Điều 5",
        issuer_scope="CTU",
        topic="Hội thảo",
        norm_aspect="cap",
        norm_value="500000",
    )
    cntt_unknown = ApplicabilityUnitInput(
        unit_id="u-cntt-unk",
        version_id="v-cntt-unk",
        doc_id="d-cntt",
        doc_label="10/2026/QĐ-CNTT",
        unit_label="Điều 2",
        issuer_scope="UNIT",
        topic="Hội thảo",
        norm_aspect="cap",
        norm_value="800000",
        conditions=(
            ConditionInput(
                "c-unk", "Điều kiện chưa mã hóa.", source_fragment_id="f-c", verified=True
            ),
        ),
    )
    ctx_plain = ApplicabilityContext()
    evals_unk = [
        EvaluatedRegulation(
            ctu_ok, evaluate_applicability(ctu_ok, ctx_plain, as_of=DAY), date(2026, 1, 2)
        ),
        EvaluatedRegulation(
            cntt_unknown,
            evaluate_applicability(cntt_unknown, ctx_plain, as_of=DAY),
            date(2026, 2, 1),
        ),
    ]
    res_unk = resolve_applicable_rules(evals_unk, (), as_of=DAY, release_id="rel-1")
    assert res_unk.kind == "UNKNOWN"
    assert res_unk.selected_version_ids == ()

    # 3. PrecedenceRule with blank version is rejected.
    blank_ver = PrecedenceRule(
        "pr-bad",
        "   ",
        "rel-1",
        "NEWER_SAME_AUTHORITY",
        "v-r",
        "f-r",
        "Empty version",
        effective_from=date(2025, 1, 1),
    )
    ctu_new = ApplicabilityUnitInput(
        authority_verified=True,
        issuer="CTU",
        unit_id="u-ctu-2",
        version_id="v-ctu-2",
        doc_id="d-ctu-2",
        doc_label="02/2026/QĐ-ĐHCT",
        unit_label="Điều 5",
        issuer_scope="CTU",
        topic="Hội thảo",
        norm_aspect="cap",
        norm_value="700000",
    )
    evals_pair = [
        EvaluatedRegulation(
            ctu_ok, evaluate_applicability(ctu_ok, ctx_plain, as_of=DAY), date(2026, 1, 2)
        ),
        EvaluatedRegulation(
            ctu_new, evaluate_applicability(ctu_new, ctx_plain, as_of=DAY), date(2026, 2, 1)
        ),
    ]
    res_blank = resolve_applicable_rules(evals_pair, (blank_ver,), as_of=DAY, release_id="rel-1")
    assert res_blank.kind == "UNRESOLVED_CONFLICT"


def test_ac2_empty_condition_never_grants_entitlement_or_requests_immaterial_facts() -> None:
    unit = ApplicabilityUnitInput(
        "u",
        "v",
        "d",
        "Quy định",
        "Điều 1",
        subjects=(SubjectRequirement("occupation", "Giảng viên", "f"),),
        conditions=(
            ConditionInput("c", "Điều kiện chưa mã hóa đầy đủ", "f", expression=AllOf(())),
        ),
    )
    result = evaluate_applicability(unit, ApplicabilityContext(), as_of=DAY)
    assert result.condition_status == "UNKNOWN"
    assert not result.missing_facts


def test_ac1_unknown_and_clarify_preserve_used_profile_assumptions() -> None:
    tenure = ApplicabilityUnitInput(
        unit_id="u-tenure",
        version_id="v-tenure",
        doc_id="d-ctu",
        doc_label="01/2026/QĐ-ĐHCT",
        unit_label="Điều 6",
        subjects=(
            SubjectRequirement("occupation", "Giảng viên", source_fragment_id="f-1"),
            SubjectRequirement("employment", "Viên chức", source_fragment_id="f-1"),
        ),
        conditions=(
            ConditionInput(
                "c-tenure",
                "Thâm niên từ đủ 5 năm",
                source_fragment_id="f-1",
                expression=FactPredicate("years_of_service", "gte", 5),
            ),
        ),
    )
    ctx = ApplicabilityContext(profile=ProfileHint(position="Viên chức giảng dạy"))
    ev = evaluate_applicability(tenure, ctx, as_of=DAY)
    res = resolve_applicable_rules(
        [EvaluatedRegulation(tenure, ev, date(2026, 1, 2))], (), as_of=DAY, release_id="rel-1"
    )
    assert res.kind == "NEEDS_CLARIFICATION"
    assert {a.key for a in res.used_assumptions} == {"occupation", "employment"}


def test_inactive_regulation_never_triggers_clarify_or_blocks_active_regulation() -> None:
    active_rule = ApplicabilityUnitInput(
        unit_id="u-active",
        version_id="v-active",
        doc_id="d1",
        doc_label="01/2026/QĐ-ĐHCT",
        unit_label="Điều 1",
        topic="Hội thảo",
        norm_aspect="cap",
        norm_value="500000",
        temporal_status="ACTIVE",
    )
    expired_rule = ApplicabilityUnitInput(
        unit_id="u-expired",
        version_id="v-expired",
        doc_id="d0",
        doc_label="01/2020/QĐ-ĐHCT",
        unit_label="Điều 1",
        subjects=(SubjectRequirement("occupation", "Giảng viên", source_fragment_id="f-0"),),
        topic="Hội thảo",
        norm_aspect="cap",
        norm_value="300000",
        temporal_status="INACTIVE",
    )
    ctx = ApplicabilityContext()
    evals = [
        EvaluatedRegulation(
            active_rule, evaluate_applicability(active_rule, ctx, as_of=DAY), date(2026, 1, 2)
        ),
        EvaluatedRegulation(
            expired_rule, evaluate_applicability(expired_rule, ctx, as_of=DAY), date(2020, 1, 2)
        ),
    ]
    res = resolve_applicable_rules(evals, (), as_of=DAY, release_id="rel-1")
    assert res.kind == "SINGLE"
    assert res.selected_version_ids == ("v-active",)
    assert res.missing_facts == ()


def test_format_scope_and_precedence_notes_handles_missing_companion_citations() -> None:
    from ctu_assistant.ai.answer import format_scope_and_precedence_notes
    from ctu_assistant.ai.public import (
        Citation,
        CitationDocument,
        CitationSource,
        CitationVersion,
    )
    from ctu_assistant.ai.rules import AppliedPrecedence, RegulationResolution

    winner_cit = Citation(
        claim_id="c1",
        document=CitationDocument(
            doc_id="d2", number="10/2026/QĐ-CNTT", title="CNTT", issuer="CNTT"
        ),
        unit_id="u2",
        unit_path="Điều 3",
        version=CitationVersion(version_id="v-win", valid_from="2026-02-01"),
        quote="Mức hỗ trợ 800.000 đồng.",
        source_ref="abc#page=1&offset=0&length=10&fragment=f1",
        source=CitationSource(fragment_id="f1", page=1, offset=0, length=10, sha256="abc"),
    )
    resolution = RegulationResolution(
        kind="RESOLVED_CONFLICT",
        selected_version_ids=("v-win",),
        general_version_ids=("v-lose",),
        unit_specific_version_ids=("v-win",),
        complementary_version_ids=(),
        conflicting_version_ids=(),
        superseded_version_ids=("v-lose",),
        applied_precedence=(
            AppliedPrecedence(
                rule_id="pr-1",
                rule_version="1.0",
                release_id="rel-1",
                strategy="DELEGATED_UNIT_SPECIFIC",
                source_version_id="v-rule",
                source_fragment_id="f-rule",
                winner_version_id="v-win",
                superseded_version_id="v-lose",
                delegation_source_version_id="v-deleg",
                reason="Phân cấp",
            ),
        ),
    )
    # Missing v-lose / v-rule / v-deleg citations must not raise KeyError.
    assert format_scope_and_precedence_notes(resolution, (winner_cit,)) == []
