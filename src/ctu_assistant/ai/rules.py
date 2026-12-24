"""Deterministic Decision Policy (AI_PIPELINE §6). Actions precede H1 verification."""

from dataclasses import dataclass
from typing import Literal

type SupportStatus = Literal[
    "SUPPORTED", "PARTIALLY_SUPPORTED", "UNSUPPORTED", "CONFLICTED", "UNKNOWN"
]

type SourceGap = Literal["missing_data", "unresolved_reference", "insufficient_evidence"]

type DecisionReason = (
    Literal["source_unavailable", "out_of_scope", "missing_fact", "conflict"] | SourceGap
)

POLICY_VERSION = "1"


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
