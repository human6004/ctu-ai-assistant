"""S3 examples from AI_PIPELINE §6. Expected decisions are literal, including version."""

from dataclasses import replace

import pytest

from ctu_assistant.ai.rules import ClaimSignal, Decision, FactRequirement, PolicySignals, decide

TENURE = FactRequirement("years_of_service", source_ref="art-5", changes_conclusion=True)
CONTRACT = FactRequirement("contract", source_ref="art-6", changes_conclusion=True)
RATE = ClaimSignal(
    "rate", "UNKNOWN", rules_passed=False, citations_passed=True, requirements=(TENURE,)
)
QUESTION = PolicySignals(claims=(RATE,), clarifications_left=1)
LIMIT = ClaimSignal(
    "limit",
    "UNSUPPORTED",
    rules_passed=False,
    citations_passed=False,
    source_gap="unresolved_reference",
    retrieval_target="art-7/ref-2",
)
SEARCH = PolicySignals(claims=(LIMIT,), clarifications_left=1, retrievals_left=1)

FORM = ClaimSignal("form", "SUPPORTED", rules_passed=True, citations_passed=True)
DISPUTED = ClaimSignal("fee", "CONFLICTED", rules_passed=True, citations_passed=True)


@pytest.mark.parametrize(
    ("signals", "expected"),
    [
        pytest.param(
            replace(QUESTION, source_unavailable=True, out_of_scope=True),
            Decision("UNAVAILABLE", "source_unavailable", version="1"),
            id="required-source-failure-before-scope-and-missing-fact",
        ),
        pytest.param(
            replace(QUESTION, out_of_scope=True),
            Decision("ABSTAIN", "out_of_scope", version="1"),
            id="scope-before-missing-fact",
        ),
        pytest.param(
            QUESTION,
            Decision("CLARIFY", "missing_fact", missing_fact="years_of_service", version="1"),
            id="sourced-condition-needs-tenure",
        ),
        pytest.param(
            replace(QUESTION, clarifications_left=0),
            Decision("ABSTAIN", "insufficient_evidence", version="1"),
            id="no-clarification-left",
        ),
        pytest.param(
            replace(
                QUESTION, claims=(replace(RATE, requirements=(replace(TENURE, source_ref=None),)),)
            ),
            Decision("ABSTAIN", "insufficient_evidence", version="1"),
            id="no-source-for-condition",
        ),
        pytest.param(
            replace(
                QUESTION,
                claims=(replace(RATE, requirements=(replace(TENURE, changes_conclusion=False),)),),
            ),
            Decision("ABSTAIN", "insufficient_evidence", version="1"),
            id="irrelevant-fact",
        ),
        pytest.param(
            replace(QUESTION, question_facts=frozenset({"years_of_service"})),
            Decision("ABSTAIN", "insufficient_evidence", version="1"),
            id="already-in-question",
        ),
        pytest.param(
            replace(QUESTION, state_facts=frozenset({"years_of_service"})),
            Decision("ABSTAIN", "insufficient_evidence", version="1"),
            id="already-in-state",
        ),
        pytest.param(
            replace(QUESTION, short_term_facts=frozenset({"years_of_service"})),
            Decision("ABSTAIN", "insufficient_evidence", version="1"),
            id="already-in-short_term",
        ),
        pytest.param(
            replace(QUESTION, long_term_facts=frozenset({"years_of_service"})),
            Decision("ABSTAIN", "insufficient_evidence", version="1"),
            id="already-in-long_term",
        ),
        pytest.param(
            replace(SEARCH, claims=(LIMIT, RATE)),
            Decision("CLARIFY", "missing_fact", missing_fact="years_of_service", version="1"),
            id="clarify-before-earlier-source-gap",
        ),
        pytest.param(
            SEARCH,
            Decision(
                "RETRIEVE_MORE", "unresolved_reference", retrieval_target="art-7/ref-2", version="1"
            ),
            id="retrieve-only-missing-reference",
        ),
        pytest.param(
            replace(SEARCH, claims=(RATE, LIMIT), clarifications_left=0),
            Decision(
                "RETRIEVE_MORE", "unresolved_reference", retrieval_target="art-7/ref-2", version="1"
            ),
            id="clarification-limit-still-allows-retrieval",
        ),
        pytest.param(
            replace(SEARCH, claims=(replace(LIMIT, source_gap=None),)),
            Decision(
                "RETRIEVE_MORE",
                "insufficient_evidence",
                retrieval_target="art-7/ref-2",
                version="1",
            ),
            id="search-path-without-gap-label-is-not-skipped",
        ),
        pytest.param(
            replace(SEARCH, retrievals_left=0),
            Decision("ABSTAIN", "unresolved_reference", version="1"),
            id="retrieval-budget-exhausted",
        ),
        pytest.param(
            replace(SEARCH, claims=(replace(LIMIT, retrieval_target=None),)),
            Decision("ABSTAIN", "unresolved_reference", version="1"),
            id="no-remaining-path",
        ),
        pytest.param(
            replace(
                SEARCH,
                claims=(replace(LIMIT, source_gap="missing_data", retrieval_target=None),),
            ),
            Decision("ABSTAIN", "missing_data", version="1"),
            id="verified-reference-document-absent",
        ),
        pytest.param(
            replace(SEARCH, claims=(replace(LIMIT, required=False),)),
            Decision("ABSTAIN", "insufficient_evidence", version="1"),
            id="no-required-claim",
        ),
        pytest.param(
            replace(QUESTION, claims=()),
            Decision("ABSTAIN", "insufficient_evidence", version="1"),
            id="empty-is-not-an-answer",
        ),
        pytest.param(
            replace(
                SEARCH,
                claims=(
                    replace(LIMIT, required=False),
                    replace(
                        LIMIT,
                        claim_id="fee",
                        source_gap="missing_data",
                        retrieval_target="fee-schedule",
                    ),
                ),
            ),
            Decision("RETRIEVE_MORE", "missing_data", retrieval_target="fee-schedule", version="1"),
            id="skip-optional-gap",
        ),
        pytest.param(
            PolicySignals((DISPUTED,)),
            Decision("ABSTAIN", "conflict", version="1"),
            id="conflict-in-support-status",
        ),
        pytest.param(
            PolicySignals((replace(FORM, conflict=True), LIMIT)),
            Decision("ABSTAIN", "conflict", version="1"),
            id="legal-conflict-overrides-positive-support-and-gap",
        ),
        pytest.param(
            replace(SEARCH, claims=(DISPUTED, LIMIT)),
            Decision(
                "RETRIEVE_MORE", "unresolved_reference", retrieval_target="art-7/ref-2", version="1"
            ),
            id="retrieval-before-conflict",
        ),
        pytest.param(
            PolicySignals((DISPUTED, FORM, replace(FORM, claim_id="total", conflict=True))),
            Decision("PARTIAL", "conflict", supported_claims=("form",), version="1"),
            id="only-independent-claim-survives-conflict",
        ),
        pytest.param(
            PolicySignals(
                (FORM, replace(FORM, claim_id="deadline"), replace(LIMIT, required=False))
            ),
            Decision("ANSWER", None, supported_claims=("form", "deadline"), version="1"),
            id="all-required-supported",
        ),
        pytest.param(
            PolicySignals((replace(FORM, rules_passed=False), DISPUTED)),
            Decision("ABSTAIN", "conflict", version="1"),
            id="failed-rules-cannot-survive-conflict",
        ),
        pytest.param(
            PolicySignals((replace(FORM, citations_passed=False), DISPUTED)),
            Decision("ABSTAIN", "conflict", version="1"),
            id="failed-citation-cannot-survive-conflict",
        ),
        pytest.param(
            PolicySignals((replace(FORM, rules_passed=False),)),
            Decision("ABSTAIN", "insufficient_evidence", version="1"),
            id="support-cannot-override-legal-rules",
        ),
        pytest.param(
            PolicySignals((replace(FORM, citations_passed=False),)),
            Decision("ABSTAIN", "insufficient_evidence", version="1"),
            id="support-cannot-override-citations",
        ),
        pytest.param(
            PolicySignals((replace(FORM, source_gap="missing_data"),)),
            Decision("ABSTAIN", "missing_data", version="1"),
            id="positive-support-cannot-supply-missing-document",
        ),
        pytest.param(
            PolicySignals((replace(FORM, requirements=(TENURE,)),)),
            Decision("ABSTAIN", "insufficient_evidence", version="1"),
            id="no-guess-after-last-clarification",
        ),
        pytest.param(
            replace(
                QUESTION,
                claims=(replace(FORM, requirements=(TENURE,)),),
                state_facts=frozenset({"years_of_service"}),
            ),
            Decision("ANSWER", None, supported_claims=("form",), version="1"),
            id="known-fact-and-all-checks-pass",
        ),
        pytest.param(
            PolicySignals((FORM, LIMIT)),
            Decision("PARTIAL", "unresolved_reference", supported_claims=("form",), version="1"),
            id="partial-after-retrieval-budget",
        ),
        pytest.param(
            PolicySignals((FORM, replace(LIMIT, source_gap="missing_data"))),
            Decision("PARTIAL", "missing_data", supported_claims=("form",), version="1"),
            id="partial-absent-document",
        ),
        pytest.param(
            PolicySignals(
                (FORM, replace(FORM, claim_id="fee", support_status="PARTIALLY_SUPPORTED"))
            ),
            Decision("PARTIAL", "insufficient_evidence", supported_claims=("form",), version="1"),
            id="partial-support-is-not-a-complete-claim",
        ),
        pytest.param(
            PolicySignals((replace(FORM, support_status="UNKNOWN"),)),
            Decision("ABSTAIN", "insufficient_evidence", version="1"),
            id="unknown-despite-valid-rules-and-citations",
        ),
        pytest.param(
            PolicySignals((replace(FORM, support_status="UNSUPPORTED"),)),
            Decision("ABSTAIN", "insufficient_evidence", version="1"),
            id="unsupported-despite-valid-rules-and-citations",
        ),
        pytest.param(
            PolicySignals((FORM, replace(FORM, claim_id="fee", requirements=(TENURE,)))),
            Decision("PARTIAL", "insufficient_evidence", supported_claims=("form",), version="1"),
            id="only-independent-claim-after-last-question",
        ),
        pytest.param(
            replace(SEARCH, claims=(FORM, replace(LIMIT, source_gap="insufficient_evidence"))),
            Decision(
                "RETRIEVE_MORE",
                "insufficient_evidence",
                retrieval_target="art-7/ref-2",
                version="1",
            ),
            id="try-actionable-gap-before-partial",
        ),
        pytest.param(
            replace(QUESTION, claims=(replace(RATE, requirements=(TENURE, CONTRACT)),)),
            Decision("CLARIFY", "missing_fact", missing_fact="years_of_service", version="1"),
            id="first-actionable-condition-in-input-order",
        ),
        pytest.param(
            replace(
                QUESTION,
                claims=(replace(RATE, requirements=(TENURE, CONTRACT)),),
                question_facts=frozenset({"years_of_service"}),
            ),
            Decision("CLARIFY", "missing_fact", missing_fact="contract", version="1"),
            id="skip-known-condition-and-ask-next",
        ),
        pytest.param(
            replace(
                QUESTION, claims=(replace(FORM, requirements=(replace(TENURE, source_ref=None),)),)
            ),
            Decision("ABSTAIN", "insufficient_evidence", version="1"),
            id="unsourced-material-condition-cannot-be-asked-or-assumed",
        ),
    ],
)
def test_decision_policy(signals: PolicySignals, expected: Decision) -> None:
    actual = decide(signals)
    assert actual == expected, (actual, expected)
