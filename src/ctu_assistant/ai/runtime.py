"""LangGraph runtime coordinating Router, 4-channel Retrieval, Decision Policy, H1 Verifier, and Budget."""

from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import AsyncIterator, Callable, Mapping, Sequence
from dataclasses import replace
from datetime import date
from hashlib import sha256
from time import monotonic
from typing import Any, Literal, TypedDict
from uuid import UUID

from cryptography.exceptions import InvalidTag
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.config import get_stream_writer
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, Interrupt, interrupt
from neo4j import Driver

from ctu_assistant.models import ChatModelPort, EmbeddingPort, RerankerPort, ToolModel

from . import agent, memory, planning
from . import answer as answer_mod
from .public import (
    Answer,
    Citation,
    ClarificationRequest,
    ContactGuidance,
    PersonalMemory,
    PolicyAction,
    PreviousTurn,
    Run,
    RunTrace,
    Stage,
    UserContext,
)
from .retrieval import (
    Budget,
    BudgetConfig,
    BudgetExceededError,
    EvidenceItem,
    ExternalRef,
    HybridSearchResult,
    ResolvedUnitEvidence,
    RetrievalConfig,
    Retriever,
    SourceUnavailableError,
    merge_evidences,
)
from .rules import (
    APPLICABILITY_RULES_VERSION,
    CONFLICT_RULES_VERSION,
    TEMPORAL_RULES_VERSION,
    ApplicabilityUnitInput,
    ClaimSignal,
    Decision,
    PolicySignals,
    RegulationResolution,
    SourcedFact,
    SourceGap,
    build_clarification_options,
    clarification_mentions_date,
    decide,
    extract_clarification_facts,
    extract_question_applicability,
    extract_subject_dimensions,
)

GREETING = (
    "Xin chào Anh/Chị! Trợ lý AI của Đại học Cần Thơ hỗ trợ cán bộ, giảng viên "
    "tra cứu văn bản và quy trình nghiệp vụ của trường."
)
INTRO = GREETING + (
    "\n\nHiện nguồn văn bản chưa sẵn sàng nên Trợ lý chỉ có thể giới thiệu phạm vi hỗ trợ."
)
NO_SOURCE = (
    "Nguồn văn bản hiện chưa sẵn sàng. Trợ lý chưa thể kiểm tra căn cứ để trả lời câu hỏi này. "
    "Anh/Chị có thể thử lại sau hoặc liên hệ đơn vị phụ trách để được hướng dẫn."
)
OUTSIDE = (
    "Câu hỏi này nằm ngoài phạm vi hỗ trợ. "
    "Trợ lý hỗ trợ tra cứu văn bản và quy trình nghiệp vụ tại Đại học Cần Thơ."
)
INSUFFICIENT = (
    "Trợ lý chưa tìm thấy hoặc chưa xác minh đủ căn cứ tại thời điểm xét để kết luận câu hỏi này. "
    "Anh/Chị vui lòng kiểm tra lại văn bản gốc hoặc liên hệ đơn vị phụ trách để được hướng dẫn."
)
NEEDS_PLANNER = (
    "Câu hỏi gồm nhiều ý định hoặc yêu cầu phức tạp nên không thể gộp vào một đáp án ngắn. "
    "Anh/Chị vui lòng tách thành từng câu hỏi riêng để Trợ lý tra cứu chính xác."
)
TEMPLATES = "ctu-templates-v1"
DEFAULT_MODEL_TIMEOUT = 30.0
UNAVAILABLE_MODEL = "Mô hình tạm thời không khả dụng. Anh/Chị vui lòng thử lại sau."
UNVERIFIED = "Trợ lý chưa thể xác minh câu trả lời. Anh/Chị vui lòng thử lại sau."

STATIC_TEMPLATES = (
    GREETING,
    INTRO,
    NO_SOURCE,
    UNAVAILABLE_MODEL,
    UNVERIFIED,
    INSUFFICIENT,
    NEEDS_PLANNER,
)

_STAGES: dict[str, Stage] = {
    "queued": "queued",
    "understanding": "understanding",
    "retrieving": "retrieving",
    "checking_validity": "checking_validity",
    "generating": "generating",
    "verifying": "verifying",
}


class State(TypedDict, total=False):
    run: Run
    rewritten: str | None
    history: memory.History | None
    other: bool
    personal_sources: list[bool]
    subject_question: str
    user_facts: dict[str, dict[str, Any]]
    excluded_state_facts: list[tuple[str, str]]
    clarify_replies: list[str]
    clarify_event_date: str | None
    preserve_as_of: bool
    pending_clarification: dict[str, Any] | None
    draft: str | None
    route: planning.RoutePath
    decision: planning.RouteDecision
    evidences: list[EvidenceItem]
    external_refs: list[ExternalRef]
    resolutions: list[ResolvedUnitEvidence]
    required_companions: dict[str, tuple[str, ...]]
    regulation_resolution: RegulationResolution | None
    disallowed_version_ids: frozenset[str]
    conflicting_version_ids: frozenset[str]
    conflicting_evidences: list[EvidenceItem]
    clarify_evidences: list[EvidenceItem]
    clarify_units: tuple[ApplicabilityUnitInput, ...]
    org_aliases: tuple[tuple[str, str], ...]
    channels_used: list[str]
    candidates_by_channel: dict[str, int]
    fused_unit_count: int
    allowlist_version: str | None
    fulltext_variant: str | None
    reranker_used: bool
    reranker_fallback: bool
    tried_targets: list[str]
    pending_target: str | None
    generated_draft: answer_mod.GeneratedDraft | None
    last_verified: answer_mod.VerifiedResult | None
    exact_verbatim: bool
    feedback: str | None
    retry_result: answer_mod.VerifiedResult | None
    retry_topics: dict[str, str]
    retry_gaps: tuple[answer_mod.EvidenceGap, ...]
    next_step: Literal["generate_legal", "retrieve_targeted", "await_clarification", "__end__"]
    after_targeted: Literal[
        "generate_legal", "verify_legal", "respond_fixed", "await_clarification"
    ]
    fixed: Answer | None


def address_template(text: str, address: str) -> str:
    """Render approved templates only, never source text or a model draft."""
    if address == "Trung tính":
        return (
            text.replace("Xin chào Anh/Chị!", "Xin chào!")
            .replace("Anh/Chị có thể", "Có thể")
            .replace("Anh/Chị vui lòng", "Vui lòng")
        )
    return text.replace("Anh/Chị", address)


def route_after_understand(state: State) -> str:
    path = state["route"]
    if path == "agent":
        return "agent"
    if path == "meta":
        return "generate_meta"
    if path == "direct_lookup":
        return "retrieve_exact"
    if path == "direct_retrieval":
        return "retrieve_hybrid"
    return "respond_fixed"


def route_after_retrieve_exact(
    state: State,
) -> Literal["verify_legal", "respond_fixed", "await_clarification"]:
    if state.get("pending_clarification") is not None:
        return "await_clarification"
    return (
        "respond_fixed"
        if state.get("fixed") is not None or state.get("route") == "model_unavailable"
        else "verify_legal"
    )


def route_after_retrieve_hybrid(
    state: State,
) -> Literal["generate_legal", "respond_fixed", "await_clarification"]:
    if state.get("pending_clarification") is not None:
        return "await_clarification"
    return "respond_fixed" if state.get("fixed") is not None else "generate_legal"


def route_after_retrieve_targeted(
    state: State,
) -> Literal["generate_legal", "verify_legal", "respond_fixed", "await_clarification"]:
    if state.get("pending_clarification") is not None:
        return "await_clarification"
    if state.get("fixed") is not None:
        return "respond_fixed"
    return state.get("after_targeted", "generate_legal")


def route_after_generate_legal(state: State) -> Literal["verify_legal", "respond_fixed"]:
    return "respond_fixed" if state.get("fixed") is not None else "verify_legal"


def route_after_verify_legal(
    state: State,
) -> Literal["generate_legal", "retrieve_targeted", "await_clarification", "__end__"]:
    return state.get("next_step", "__end__")


def _relevant_external_refs(
    question: str,
    evidences: list[EvidenceItem],
    result: answer_mod.VerifiedResult,
    gaps: Sequence[answer_mod.EvidenceGap],
    external_refs: list[ExternalRef],
) -> list[ExternalRef]:
    """Scope external references to cited claims, top evidence, or explicit target/question matches."""
    if not external_refs:
        return []
    cited_versions = {ref for claim in result.claims for ref in claim.evidence_refs}
    top_unit = evidences[0].unit_id if evidences else None
    targets = [(gap.retrieval_target or "").casefold() for gap in gaps if gap.retrieval_target]
    gap_reasons = {gap.source_gap for gap in gaps if gap.source_gap}
    q_low = question.casefold()
    matched: list[ExternalRef] = []
    for ref in external_refs:
        if ref.source_version_id in cited_versions:
            matched.append(ref)
            continue
        cues = [
            cue.casefold()
            for cue in (ref.target_doc_number, ref.reference_text)
            if cue and len(cue) >= 3
        ]
        if any(cue in q_low or any(cue in target for target in targets) for cue in cues):
            matched.append(ref)
            continue
        expected_reason = (
            "missing_data" if ref.status == "MISSING_DOCUMENT" else "unresolved_reference"
        )
        if ref.source_unit_id == top_unit and (not gap_reasons or expected_reason in gap_reasons):
            matched.append(ref)
    return matched


def _resolve_gap_reason(gap: answer_mod.EvidenceGap, relevant_refs: list[ExternalRef]) -> SourceGap:
    """Prefer verified Neo4j external-reference status when a scoped reference matches."""
    if (
        any(ref.status == "MISSING_DOCUMENT" for ref in relevant_refs)
        and gap.source_gap != "unresolved_reference"
    ):
        return "missing_data"
    if (
        any(ref.status == "UNRESOLVED" for ref in relevant_refs)
        and gap.source_gap != "missing_data"
    ):
        return "unresolved_reference"
    return gap.source_gap or "insufficient_evidence"


def _norm_target(target: str) -> str:
    return " ".join(target.casefold().split())


def _merge_resolutions(
    existing: list[ResolvedUnitEvidence], incoming: list[ResolvedUnitEvidence]
) -> list[ResolvedUnitEvidence]:
    merged = list(existing)
    seen = {item.resolution.unit_id for item in existing}
    for item in incoming:
        if item.resolution.unit_id not in seen:
            seen.add(item.resolution.unit_id)
            merged.append(item)
    return merged


def _cited_temporal_notes(
    resolutions: Sequence[ResolvedUnitEvidence],
    citations: Sequence[Citation],
) -> list[str]:
    cited_versions = {cit.version.version_id for cit in citations}
    notes: list[str] = []
    for item in resolutions:
        sel = item.resolution.selected_version_id
        if sel and sel in cited_versions:
            for note in item.system_notes:
                if note and note not in notes:
                    notes.append(note)
    return notes


def _find_primary_clarification(
    resolutions: Sequence[ResolvedUnitEvidence],
) -> ResolvedUnitEvidence | None:
    if not resolutions:
        return None
    top = resolutions[0]
    if top.resolution.status == "NEEDS_CLARIFICATION" and top.resolution.missing_fact is not None:
        return top
    top_vid = top.resolution.selected_version_id
    if top_vid:
        for item in resolutions[1:]:
            if (
                item.resolution.status == "NEEDS_CLARIFICATION"
                and item.resolution.missing_fact is not None
                and top_vid in item.resolution.companion_version_ids
            ):
                return item
    return None


def _matching_unresolved_temporal(
    resolutions: Sequence[ResolvedUnitEvidence],
    gaps: Sequence[answer_mod.EvidenceGap],
) -> list[ResolvedUnitEvidence]:
    """Identify UNKNOWN / NEEDS_CLARIFICATION units relevant to the question or declared gaps."""
    matched: list[ResolvedUnitEvidence] = []
    seen: set[str] = set()

    def add(item: ResolvedUnitEvidence) -> None:
        uid = item.resolution.unit_id
        if uid not in seen:
            seen.add(uid)
            matched.append(item)

    if resolutions and resolutions[0].resolution.status in ("UNKNOWN", "NEEDS_CLARIFICATION"):
        add(resolutions[0])
    for gap in gaps:
        haystack = f"{gap.description} {gap.retrieval_target or ''}".casefold()
        for item in resolutions:
            if item.resolution.status not in ("UNKNOWN", "NEEDS_CLARIFICATION"):
                continue
            cues = (
                item.resolution.unit_id.casefold(),
                item.unit_label.casefold(),
                item.doc_label.casefold(),
            )
            if any(cue and len(cue) >= 3 and cue in haystack for cue in cues):
                add(item)
    return matched


def _merge_external_refs(
    existing: list[ExternalRef], incoming: list[ExternalRef]
) -> list[ExternalRef]:
    merged = list(existing)
    seen = {ref.ref_id for ref in existing}
    for ref in incoming:
        if ref.ref_id not in seen:
            seen.add(ref.ref_id)
            merged.append(ref)
    return merged


def _build_gap_note(
    reason: str | None,
    external_refs: list[ExternalRef],
    *,
    partial: bool,
    address: str,
    missing_part: str | None = None,
) -> str:
    """Render deterministic gap/missing-reference explanation; never echo unverified LLM gap text."""
    matching = [
        ref
        for ref in external_refs
        if (reason == "missing_data" and ref.status == "MISSING_DOCUMENT")
        or (reason == "unresolved_reference" and ref.status == "UNRESOLVED")
    ]
    if matching:
        advice = address_template("Anh/Chị vui lòng tra cứu bản chính thức.", address)
        return answer_mod.format_external_references(matching, advice=advice)
    if reason == "missing_data":
        return address_template(
            "Văn bản được dẫn chiếu chưa có trong kho tài liệu hiện tại. "
            "Trợ lý không suy diễn nội dung đích; Anh/Chị vui lòng tra cứu bản chính thức.",
            address,
        )
    if reason == "unresolved_reference":
        return address_template(
            "Căn cứ hiện có chứa dẫn chiếu chưa xác định được văn bản hoặc điều khoản đích. "
            "Trợ lý không suy diễn nội dung đích; Anh/Chị vui lòng tra cứu bản chính thức.",
            address,
        )
    if partial:
        limit = (
            f"Trợ lý chưa đủ căn cứ để kết luận về {missing_part}. "
            if missing_part
            else "Một số nội dung liên quan trong câu hỏi chưa đủ căn cứ để kết luận. "
        )
        return address_template(
            limit + "Anh/Chị vui lòng kiểm tra bản chính thức "
            "hoặc liên hệ đơn vị phụ trách để được hướng dẫn.",
            address,
        )
    return address_template(INSUFFICIENT, address)


def _empty_evidence() -> State:
    return State(
        fixed=None,
        evidences=[],
        external_refs=[],
        resolutions=[],
        required_companions={},
        regulation_resolution=None,
        disallowed_version_ids=frozenset(),
        conflicting_version_ids=frozenset(),
        conflicting_evidences=[],
        clarify_evidences=[],
        clarify_units=(),
        generated_draft=None,
        last_verified=None,
        retry_result=None,
        retry_topics={},
        retry_gaps=(),
        feedback=None,
        pending_target=None,
    )


class Runtime:
    explicit_as_of = staticmethod(planning.explicit_as_of)
    resolve_dates = staticmethod(planning.resolve_dates)

    def __init__(
        self,
        model: ChatModelPort | None,
        *,
        embeddings: EmbeddingPort | None = None,
        graphs: Mapping[str, Driver] | None = None,
        reranker: RerankerPort | None = None,
        retrieval_config: RetrievalConfig | None = None,
        budget_config: BudgetConfig | None = None,
        model_timeout: float = DEFAULT_MODEL_TIMEOUT,
        memories: PersonalMemory | None = None,
        checkpointer: BaseCheckpointSaver[Any] | None = None,
        read_turn: Callable[[Run, UUID | None], PreviousTurn | None] | None = None,
        read_originals: Callable[[UUID, tuple[Citation, ...]], dict[str, str]] | None = None,
    ):
        if model_timeout <= 0:
            raise ValueError("Thời gian chờ mô hình phải lớn hơn 0.")
        self.active: dict[UUID, asyncio.Task[Any]] = {}
        self._budgets: dict[UUID, Budget] = {}
        self.memories = memories
        # Per wave, outside checkpointed State. A resume always reads a fresh snapshot.
        self._personal: dict[UUID, dict[str, str]] = {}
        self.model = model
        self.read_turn = read_turn
        self.read_originals = read_originals
        self.retrieval_config = retrieval_config or RetrievalConfig()
        self.budget_config = budget_config or (
            BudgetConfig(
                max_iterations=4, max_regenerations=0, deadline_ms=int(model_timeout * 1000)
            )
            if isinstance(model, ToolModel)
            else BudgetConfig()
        )
        self.retriever = Retriever(
            graphs, embeddings, reranker=reranker, config=self.retrieval_config
        )
        self.model_timeout = model_timeout
        self.checkpointer: BaseCheckpointSaver[Any] = checkpointer or InMemorySaver()

        graph = StateGraph(State)
        graph.add_node("understand", self.understand)
        graph.add_node("agent", self.agent_loop)
        graph.add_conditional_edges("agent", route_after_retrieve_exact)
        graph.add_node("respond_fixed", self.respond_fixed)
        graph.add_node("generate_meta", self.generate_meta)
        graph.add_node("verify_meta", self.verify_meta)
        graph.add_node("retrieve_exact", self.retrieve_exact)
        graph.add_node("retrieve_hybrid", self.retrieve_hybrid)
        graph.add_node("retrieve_targeted", self.retrieve_targeted)
        graph.add_node("generate_legal", self.generate_legal)
        graph.add_node("verify_legal", self.verify_legal)
        graph.add_node("await_clarification", self.await_clarification)

        graph.add_edge(START, "understand")
        graph.add_conditional_edges(
            "understand",
            route_after_understand,
            {
                "agent": "agent",
                "generate_meta": "generate_meta",
                "retrieve_exact": "retrieve_exact",
                "retrieve_hybrid": "retrieve_hybrid",
                "respond_fixed": "respond_fixed",
            },
        )
        graph.add_edge("respond_fixed", END)
        graph.add_edge("generate_meta", "verify_meta")
        graph.add_edge("verify_meta", END)
        graph.add_conditional_edges(
            "retrieve_exact",
            route_after_retrieve_exact,
            {
                "verify_legal": "verify_legal",
                "respond_fixed": "respond_fixed",
                "await_clarification": "await_clarification",
            },
        )
        graph.add_conditional_edges(
            "retrieve_hybrid",
            route_after_retrieve_hybrid,
            {
                "generate_legal": "generate_legal",
                "respond_fixed": "respond_fixed",
                "await_clarification": "await_clarification",
            },
        )
        graph.add_conditional_edges(
            "retrieve_targeted",
            route_after_retrieve_targeted,
            {
                "generate_legal": "generate_legal",
                "verify_legal": "verify_legal",
                "respond_fixed": "respond_fixed",
                "await_clarification": "await_clarification",
            },
        )
        graph.add_conditional_edges(
            "generate_legal",
            route_after_generate_legal,
            {"verify_legal": "verify_legal", "respond_fixed": "respond_fixed"},
        )
        graph.add_conditional_edges(
            "verify_legal",
            route_after_verify_legal,
            {
                "generate_legal": "generate_legal",
                "retrieve_targeted": "retrieve_targeted",
                "await_clarification": "await_clarification",
                "__end__": END,
            },
        )
        graph.add_edge("await_clarification", "understand")
        self.graph = graph.compile(checkpointer=self.checkpointer)

    def _budget(self, state: State) -> Budget:
        run_id = state["run"].run_id
        budget = self._budgets.get(run_id)
        if budget is None:
            budget = self.budget_config.create(deadline_seconds=self.model_timeout)
            self._budgets[run_id] = budget
        return budget

    def _context(self, state: State) -> dict[str, str]:
        if state.get("other"):
            return {}
        return self._personal.get(state["run"].run_id, {})

    def _state_facts(self, state: State) -> tuple[SourcedFact, ...]:
        context = self._context(state)
        role = context.get("role", "")
        hints = extract_subject_dimensions(role)
        if role.casefold() in ("hợp đồng", "hop dong"):
            hints["employment"] = "Hợp đồng lao động"
        elif role and not hints:
            hints["occupation"] = role
        if unit := context.get("unit"):
            hints["organization"] = unit
        raw = state.get("user_facts") or {}
        return tuple(
            SourcedFact(key, value, "long_term_memory") for key, value in hints.items()
        ) + tuple(
            SourcedFact(
                key,
                entry["value"],
                "short_term_memory" if "message_id" in entry else "state",
                label=entry.get("label"),
            )
            for key, entry in raw.items()
            if isinstance(entry, dict) and "value" in entry
        )

    @staticmethod
    def _user_facts_payload(state: State) -> dict[str, object]:
        raw = state.get("user_facts") or {}
        payload: dict[str, object] = {
            key: entry["value"]
            for key, entry in raw.items()
            if isinstance(entry, dict) and "value" in entry
        }
        if ev := state.get("clarify_event_date"):
            payload["event_date"] = ev
        return payload

    @staticmethod
    def _effective_dates(
        state: State,
    ) -> tuple[date, date | None, Literal["explicit_as_of", "event_date", "question_date"]]:
        run = state["run"]
        ev_raw = state.get("clarify_event_date")
        ev_date = date.fromisoformat(ev_raw) if ev_raw else run.submission_date
        source: Literal["explicit_as_of", "event_date", "question_date"] = (
            "explicit_as_of" if state.get("preserve_as_of") else run.as_of_source
        )
        return run.as_of, ev_date, source

    @staticmethod
    def _question_standalone(state: State) -> str | None:
        replies = state.get("clarify_replies") or ()
        if not replies:
            return state.get("rewritten")
        question = state.get("rewritten") or state["run"].question
        return f"{question} (Bổ sung: {'; '.join(replies)})"

    def _trace(self, state: State) -> RunTrace:
        run = state.get("run")
        budget = self._budgets.get(run.run_id) if run is not None else None
        reg_res = state.get("regulation_resolution")
        as_of_source = (
            "explicit_as_of" if state.get("preserve_as_of") else (run.as_of_source if run else None)
        )
        return RunTrace(
            route_path=state.get("route"),
            as_of_source=as_of_source,
            temporal_rules_version=TEMPORAL_RULES_VERSION,
            applicability_rules_version=APPLICABILITY_RULES_VERSION,
            conflict_rules_version=CONFLICT_RULES_VERSION,
            reasoning_rule_ids=(
                [ap.rule_id for ap in reg_res.applied_precedence] if reg_res is not None else []
            ),
            used_assumption_sources=(
                list(dict.fromkeys(a.source for a in reg_res.used_assumptions))
                if reg_res is not None
                else []
            ),
            channels_used=list(state.get("channels_used", ())),
            allowlist_version=state.get("allowlist_version"),
            fulltext_variant=state.get("fulltext_variant"),
            structured_conditions_enabled=self.retrieval_config.structured_conditions_enabled,
            reranker_enabled=self.retrieval_config.reranker_enabled,
            reranker_used=bool(state.get("reranker_used", False)),
            reranker_fallback=bool(state.get("reranker_fallback", False)),
            retrieval_iterations=budget.iterations if budget else 0,
            tool_calls=budget.tool_calls if budget else 0,
            model_calls=budget.model_calls if budget else 0,
            regenerations=budget.regenerations if budget else 0,
            candidates_by_channel=dict(state.get("candidates_by_channel", {})),
            fused_unit_count=state.get("fused_unit_count", 0),
            evidence_count=len(state.get("evidences", ())),
            budget_exhausted=budget.exhausted_reason if budget else None,
        )

    def _with_policy(
        self,
        state: State,
        *,
        text: str,
        status: Literal["ANSWERED", "PARTIAL", "ABSTAINED", "UNAVAILABLE"],
        profile: str,
        reason: str | None,
        decision: Decision | None,
        claims: tuple[Any, ...] = (),
        citations: tuple[Any, ...] = (),
    ) -> Answer:
        action: PolicyAction | None = decision.action if decision else None
        version = decision.version if decision else None
        if (
            status in ("ANSWERED", "PARTIAL")
            and claims
            and answer_mod.needs_disclaimer(claims, state["decision"].classification.intents)
        ):
            text += "\n\n" + address_template(
                answer_mod.DISCLAIMER, state["run"].user_context.form_of_address
            )
        return Answer(
            text=text,
            status=status,
            model_profile=profile,
            reason=reason,
            question_standalone=self._question_standalone(state),
            claims=claims,
            citations=citations,
            policy_version=version,
            policy_action=action,
            trace=self._trace(state),
            evidence_version_ids=frozenset(ev.version_id for ev in state.get("evidences", ())),
        )

    def _source_unavailable(self, state: State) -> Answer:
        pol = decide(PolicySignals(claims=(), source_unavailable=True))
        return self._with_policy(
            state,
            text=NO_SOURCE,
            status="UNAVAILABLE",
            profile=TEMPLATES,
            reason=pol.reason,
            decision=pol,
        )

    def _insufficient(self, state: State, *, profile: str) -> Answer:
        pol = decide(PolicySignals(claims=()))
        return self._with_policy(
            state,
            text=INSUFFICIENT,
            status="ABSTAINED",
            profile=profile,
            reason=pol.reason,
            decision=pol,
        )

    def _temporal_abstain(
        self,
        state: State,
        items: Sequence[ResolvedUnitEvidence],
        *,
        profile: str,
    ) -> Answer:
        pol = decide(
            PolicySignals(
                claims=(
                    ClaimSignal(
                        "temporal",
                        "UNKNOWN",
                        rules_passed=False,
                        citations_passed=False,
                        source_gap="insufficient_evidence",
                    ),
                )
            )
        )
        unknown_notes = [
            note
            for item in items
            if item.resolution.status == "UNKNOWN"
            for note in item.system_notes
        ]
        notes = list(dict.fromkeys(unknown_notes))
        text = "\n".join(notes) if notes else INSUFFICIENT
        return self._with_policy(
            state,
            text=text,
            status="ABSTAINED",
            profile=profile,
            reason=pol.reason,
            decision=pol,
        )

    def _clarify_checkpoint_update(
        self,
        state: State,
        *,
        request: ClarificationRequest,
        asks_event_date: bool,
    ) -> State:
        budget = self._budget(state)
        return State(
            pending_clarification={
                "clarifications": budget.clarifications,
                "elapsed": monotonic() - budget.started,
                "request": request,
                "org_aliases": list(state.get("org_aliases", ())),
                "asks_event_date": asks_event_date,
                "run_id": str(state["run"].run_id),
            },
            **_empty_evidence(),
        )

    async def _clarify_missing_temporal_fact(
        self,
        state: State,
        item: ResolvedUnitEvidence,
        *,
        profile: str,
    ) -> State:
        run = state["run"]
        release = run.release
        budget = self._budget(state)
        _, event_date, _ = self._effective_dates(state)
        req = item.resolution.missing_fact
        assert req is not None
        known_state = frozenset({"event_date"}) if event_date is not None else frozenset()
        pol = decide(
            PolicySignals(
                claims=(
                    ClaimSignal(
                        f"temporal:{item.resolution.unit_id}",
                        "UNKNOWN",
                        rules_passed=False,
                        citations_passed=False,
                        requirements=(req,),
                    ),
                ),
                clarifications_left=budget.clarifications_remaining(),
                state_facts=known_state,
            )
        )
        if release is None or not item.companions:
            return {"fixed": self._source_unavailable(state)}
        try:
            citations = await self._verify_quotes(state, item.companions)
        except SourceUnavailableError:
            return {"fixed": self._source_unavailable(state)}
        except BudgetExceededError:
            return {"fixed": self._insufficient(state, profile=profile)}
        if not citations:
            return {"fixed": self._insufficient(state, profile=profile)}
        text = "\n".join(item.system_notes) if item.system_notes else INSUFFICIENT

        if pol.action != "CLARIFY":
            if budget.clarifications >= budget.max_clarify_per_turn:
                budget.mark_exhausted("max_clarify_per_turn")
            exhausted_note = address_template(
                "Đã hết lượt hỏi làm rõ nhưng vẫn chưa đủ dữ kiện thời điểm để xác định "
                "quy định áp dụng. Trợ lý không suy đoán; Anh/Chị vui lòng đặt câu hỏi mới "
                "kèm đầy đủ ngày nộp hồ sơ hoặc liên hệ đơn vị phụ trách.",
                run.user_context.form_of_address,
            )
            return {
                "fixed": self._with_policy(
                    state,
                    text=exhausted_note,
                    status="ABSTAINED",
                    profile=profile,
                    reason=pol.reason or "insufficient_evidence",
                    decision=pol,
                    citations=citations,
                )
            }
        try:
            budget.consume_clarification()
        except BudgetExceededError:
            return {"fixed": self._insufficient(state, profile=profile)}

        missing_keys = (req.key,)
        clarify_req = ClarificationRequest(
            question=text,
            missing_facts=missing_keys,
            options=build_clarification_options(missing_keys),
            model_profile=profile,
            reason=pol.reason or "missing_fact",
            citations=citations,
            policy_version=pol.version,
            policy_action="CLARIFY",
            trace=self._trace(state),
        )
        return self._clarify_checkpoint_update(
            state, request=clarify_req, asks_event_date=(req.key == "event_date")
        )

    async def _clarify_missing_applicability_fact(
        self,
        state: State,
        reg_res: RegulationResolution,
        *,
        profile: str,
    ) -> State:
        run = state["run"]
        release = run.release
        budget = self._budget(state)
        # Applicability already evaluated state. A range may leave a threshold unresolved.
        pol = decide(
            PolicySignals(
                claims=(
                    ClaimSignal(
                        "applicability:missing",
                        "UNKNOWN",
                        rules_passed=False,
                        citations_passed=False,
                        requirements=reg_res.missing_facts,
                    ),
                ),
                clarifications_left=budget.clarifications_remaining(),
            )
        )
        clarify_evs = state.get("clarify_evidences", [])[: answer_mod.MAX_CLAIMS]
        citations: tuple[Citation, ...] = ()
        if release is not None and clarify_evs:
            try:
                citations = await self._verify_quotes(state, clarify_evs)
            except SourceUnavailableError:
                return {"fixed": self._source_unavailable(state)}
            except BudgetExceededError:
                return {"fixed": self._insufficient(state, profile=profile)}
            if not citations:
                return {"fixed": self._insufficient(state, profile=profile)}
        address = run.user_context.form_of_address
        if pol.action != "CLARIFY":
            if budget.clarifications >= budget.max_clarify_per_turn:
                budget.mark_exhausted("max_clarify_per_turn")
            exhausted_parts = [
                address_template(
                    "Đã hết lượt hỏi làm rõ nhưng vẫn chưa đủ dữ kiện để xác định "
                    "quy định áp dụng. Trợ lý không suy đoán; Anh/Chị vui lòng đặt câu hỏi mới "
                    "kèm đầy đủ dữ kiện liên quan hoặc liên hệ đơn vị phụ trách.",
                    address,
                )
            ]
            if assumption := answer_mod.format_assumptions_note(
                reg_res.used_assumptions, address=address
            ):
                exhausted_parts.append(assumption)
            return {
                "fixed": self._with_policy(
                    state,
                    text="\n\n".join(exhausted_parts),
                    status="ABSTAINED",
                    profile=profile,
                    reason=pol.reason or "insufficient_evidence",
                    decision=pol,
                    citations=citations,
                )
            }
        try:
            budget.consume_clarification()
        except BudgetExceededError:
            return {"fixed": self._insufficient(state, profile=profile)}

        parts = [
            answer_mod.format_applicability_clarification(
                reg_res.missing_facts, clarify_evs, address=address
            )
        ]
        if assumption := answer_mod.format_assumptions_note(
            reg_res.used_assumptions, address=address
        ):
            parts.append(assumption)
        missing_keys = tuple(dict.fromkeys(req.key for req in reg_res.missing_facts))
        options = build_clarification_options(missing_keys, units=state.get("clarify_units", ()))
        clarify_req = ClarificationRequest(
            question="\n\n".join(parts),
            missing_facts=missing_keys,
            options=options,
            model_profile=profile,
            reason=pol.reason or "missing_fact",
            citations=citations,
            policy_version=pol.version,
            policy_action="CLARIFY",
            trace=self._trace(state),
        )
        return self._clarify_checkpoint_update(
            state, request=clarify_req, asks_event_date=("event_date" in missing_keys)
        )

    async def await_clarification(self, state: State) -> State:
        pending = state.get("pending_clarification")
        assert pending is not None
        resume_payload = interrupt(pending["request"])
        reply_text = (
            str(resume_payload["reply"])
            if isinstance(resume_payload, dict)
            else str(resume_payload)
        )
        run = state["run"]
        if isinstance(resume_payload, dict):
            run = replace(
                run,
                request_id=str(resume_payload.get("request_id") or run.request_id),
                user_context=resume_payload.get("user_context") or run.user_context,
                release=resume_payload.get("release", run.release),
            )
        req: ClarificationRequest = pending["request"]
        # Resume the same budget, excluding time spent waiting for the user.
        budget = self._budget(state)
        budget.started -= pending["elapsed"]
        budget.clarifications = pending["clarifications"]
        if req.trace is not None:
            budget.iterations = req.trace.retrieval_iterations
            budget.tool_calls = req.trace.tool_calls
            budget.model_calls = req.trace.model_calls
            budget.regenerations = req.trace.regenerations
        if req.missing_facts == ("date",) and isinstance(self.model, ToolModel):
            cutoff = planning.explicit_as_of(reply_text)
            if cutoff:
                run = replace(run, as_of=cutoff, as_of_source="explicit_as_of")
        raw_aliases = pending.get("org_aliases") or ()
        org_aliases = tuple((str(a), str(b)) for a, b in raw_aliases)
        new_facts, new_excluded, new_event_date = extract_clarification_facts(
            reply_text,
            asked_facts=req.missing_facts,
            org_aliases=org_aliases,
        )
        merged_facts = dict(state.get("user_facts") or {})
        merged_excluded = list(state.get("excluded_state_facts") or ())
        other = state.get("other", False)
        subject_question = state.get("subject_question") or run.question
        event_iso = state.get("clarify_event_date")
        if changed := memory.changed_subject(
            state.get("history"),
            reply_text,
            other,
            org_aliases,
            asks_event_date="event_date" in req.missing_facts,
        ):
            subject_question = reply_text
            subject, other = changed
            merged_facts, merged_excluded = subject["user_facts"], subject["excluded"]
            run = replace(run, submission_date=None)
            event_iso = merged_facts.get("event_date", {}).get("value")
        memory.merge_supplied(merged_facts, merged_excluded, new_facts, new_excluded)
        replies = [*list(state.get("clarify_replies") or ()), reply_text]
        if new_event_date:
            event_iso = new_event_date.isoformat()
            merged_facts.pop("event_date", None)
        elif pending.get("asks_event_date") and clarification_mentions_date(reply_text):
            event_iso = None
            merged_facts.pop("event_date", None)
            run = replace(run, submission_date=None)
        preserve = bool(
            state.get("preserve_as_of") or (pending.get("asks_event_date") and event_iso)
        )
        return {
            "run": run,
            "user_facts": merged_facts,
            "other": other,
            "subject_question": subject_question,
            "excluded_state_facts": merged_excluded,
            "clarify_replies": replies,
            "clarify_event_date": event_iso,
            "preserve_as_of": preserve,
            "pending_clarification": None,
            "fixed": None,
            "next_step": "__end__",
        }

    async def _verify_quotes(
        self, state: State, evidences: Sequence[EvidenceItem]
    ) -> tuple[Citation, ...]:
        run = state["run"]
        release = run.release
        if release is None or not evidences:
            return ()
        if len(evidences) > answer_mod.MAX_CLAIMS:
            return ()
        draft = answer_mod.build_exact_draft(evidences)
        as_of, event_date, as_of_source = self._effective_dates(state)
        checked = await answer_mod.verify_draft(
            draft,
            release=release,
            as_of=as_of,
            event_date=event_date,
            as_of_source=as_of_source,
            evidences=evidences,
            retriever=self.retriever,
            model=self.model,
            budget=self._budget(state),
            model_timeout=self.model_timeout,
            exact_verbatim=True,
        )
        return checked.citations if checked.passed else ()

    async def _conflict_abstain(
        self,
        state: State,
        reg_res: RegulationResolution,
        *,
        profile: str,
    ) -> Answer:
        run = state["run"]
        address = run.user_context.form_of_address
        conflicting_evs = state.get("conflicting_evidences", [])
        pol = decide(
            PolicySignals(
                claims=tuple(
                    ClaimSignal(
                        f"conflict:{idx}",
                        "CONFLICTED",
                        rules_passed=False,
                        citations_passed=True,
                        conflict=True,
                    )
                    for idx in range(1, max(2, len(reg_res.conflicts) + 1))
                )
            )
        )
        try:
            conflict_citations = await self._verify_quotes(state, conflicting_evs)
        except SourceUnavailableError:
            return self._source_unavailable(state)
        except BudgetExceededError:
            conflict_citations = ()
        parts = [
            answer_mod.format_conflict_warning(
                reg_res, conflict_citations, as_of=run.as_of, address=address
            )
        ]
        if assumption := answer_mod.format_assumptions_note(
            reg_res.used_assumptions, address=address
        ):
            parts.append(assumption)
        return self._with_policy(
            state,
            text="\n\n".join(parts),
            status="ABSTAINED",
            profile=profile,
            reason=pol.reason,
            decision=pol,
            citations=conflict_citations,
        )

    async def understand(self, state: State) -> State:
        get_stream_writer()("understanding")
        run = state["run"]
        budget = self._budget(state)
        history = state.get("history")
        other = state.get("other", False)
        if (
            self.model
            and not isinstance(self.model, ToolModel)
            and run.release
            and self.read_turn
            and not state.get("clarify_replies")
            and (turn := await asyncio.to_thread(self.read_turn, run, None))
        ):
            if run.as_of_source != "explicit_as_of" and planning.references_previous_date(
                run.question
            ):
                run = replace(
                    run, as_of=date.fromisoformat(turn["as_of"]), as_of_source="explicit_as_of"
                )
            aliases = state.get("org_aliases", ())
            rewritten = None
            previous_dates = planning.extract_temporal_dates(turn["question"])
            prior_key = history.get("last_question_key") if history else None
            prior_text = planning.normalize_text(turn["question"]).casefold().rstrip(" ?!.…")
            if not planning.META.fullmatch(prior_text):
                prior_key = sha256(prior_text.encode()).hexdigest()
            history, older = memory.extend_history(
                history,
                turn,
                budget,
                aliases=aliases,
                filing=previous_dates.submission_date,
                invalid_filing=previous_dates.invalid_filing,
            )
            if prior_key:
                history["last_question_key"] = prior_key
            try:
                await memory.summarize(history, older, self.model, budget, self.model_timeout)
                while deferred := history["deferred"]:
                    prior = await asyncio.to_thread(self.read_turn, run, UUID(deferred[0]))
                    if not prior:
                        raise ValueError("Không đọc được lượt chờ tóm tắt.")
                    deferred.pop(0)
                    await memory.summarize(history, [prior], self.model, budget, self.model_timeout)
                explicit = extract_question_applicability(run.question, org_aliases=aliases)
                subject, other = memory.applicable_facts(history, run.question, explicit)
                facts = subject["user_facts"]
                dates = planning.extract_temporal_dates(run.question, question_date=run.as_of)
                if dates.submission_date or dates.invalid_filing:
                    facts.pop("event_date", None)
                current_text = planning.normalize_text(run.question).casefold().rstrip(" ?!.…")
                is_meta = planning.META.fullmatch(current_text) is not None
                # Route the original invalid cutoff as usual. Rewriting it can
                # hide the error and produce an answer for the wrong day.
                if not is_meta and not (dates.invalid_date and dates.submission_date):
                    rewritten = await planning.rewrite_question(
                        self.model, budget, self.model_timeout, run.question, history, facts
                    )
            except BudgetExceededError:
                return {"run": run, "history": history, "route": "budget_exceeded"}
            except Exception:  # noqa: BLE001 - isolate model failures without logging private data
                # The user's message remains valid even if the adapter failed.
                return {"run": run, "history": history, "route": "model_unavailable"}
            if not rewritten and sha256(current_text.encode()).hexdigest() != prior_key:
                previous = history["colleague"] if other else history["speaker"]
                if facts.pop("event_date", None) and previous and not is_meta:
                    previous["user_facts"].pop("event_date", None)
            elif filing := facts.get("event_date"):
                submitted = date.fromisoformat(filing["value"])
                run = replace(run, submission_date=submitted)
                if run.as_of_source == "question_date":
                    if filing.get("as_of") and not planning.CURRENT_DAY_CUE.search(run.question):
                        run = replace(
                            run,
                            as_of=date.fromisoformat(filing["as_of"]),
                            as_of_source=filing["as_of_source"],
                        )
                    else:
                        run = replace(run, as_of_source="explicit_as_of")
            state = {
                **state,
                "run": run,
                "rewritten": rewritten,
                "user_facts": facts,
                "excluded_state_facts": subject["excluded"],
            }
        if other:
            user = run.user_context
            run = replace(
                run, user_context=UserContext(user.user_id, form_of_address=user.form_of_address)
            )
        decision = await planning.route_question(
            self._question_standalone(state) or run.question,
            has_release=run.release is not None,
            model=self.model,
            budget=budget,
            model_timeout=self.model_timeout,
        )
        return {
            "run": run,
            "history": history,
            "other": other,
            "personal_sources": [*state.get("personal_sources", []), not other],
            "excluded_state_facts": state["excluded_state_facts"],
            "rewritten": state.get("rewritten"),
            "user_facts": state["user_facts"],
            "route": decision.path,
            "decision": decision,
            "pending_clarification": None,
            "fixed": None,
            "evidences": [],
            "external_refs": [],
            "resolutions": [],
            "required_companions": {},
            "regulation_resolution": None,
            "disallowed_version_ids": frozenset(),
            "conflicting_version_ids": frozenset(),
            "conflicting_evidences": [],
            "clarify_evidences": [],
            "clarify_units": (),
            "org_aliases": (),
            "channels_used": [],
            "candidates_by_channel": {},
            "fused_unit_count": 0,
            "tried_targets": [],
            "pending_target": None,
            "generated_draft": None,
            "last_verified": None,
            "retry_result": None,
            "retry_topics": {},
            "retry_gaps": (),
            "feedback": None,
            "exact_verbatim": False,
        }

    async def _responsible_unit(self, state: State) -> State:
        run = state["run"]
        assert run.release is not None
        write = get_stream_writer()
        as_of, event_date, source = self._effective_dates(state)
        question = self._question_standalone(state) or run.question
        budget = self._budget(state)
        try:
            documents, labels = planning.extract_exact_cues(question)
            located: list[str] = []
            if len(documents) == 1 and labels and planning.asks_only_about_provision(question):
                lookup = await self.retriever.exact_lookup(
                    run.release,
                    document_number=documents[0],
                    unit_labels=labels,
                    as_of=as_of,
                    event_date=event_date,
                    as_of_source=source,
                    budget=budget,
                )
                located = [ev.version_id for ev in lookup.evidences]
            assignments, result = await self.retriever.find_assignments(
                run.release,
                question=question,
                original_question=state.get("subject_question") or run.question,
                user_context=run.user_context,
                state_facts=self._state_facts(state),
                excluded_state_facts=state.get("excluded_state_facts") or (),
                exact_cues=(documents, labels),
                located=located,
                as_of=as_of,
                event_date=event_date,
                as_of_source=source,
                budget=budget,
            )
            policy = result.regulation_resolution if result else None
            if result:
                state = {**state, **self._record_search_result(state, result)}
                if primary := _find_primary_clarification(result.resolutions):
                    return await self._clarify_missing_temporal_fact(
                        state, primary, profile=TEMPLATES
                    )
                if policy and policy.kind == "NEEDS_CLARIFICATION":
                    return await self._clarify_missing_applicability_fact(
                        state, policy, profile=TEMPLATES
                    )
                if policy and policy.conflicts:
                    conflict = await self._conflict_abstain(state, policy, profile=TEMPLATES)
                    if conflict.status == "UNAVAILABLE":
                        return {"fixed": conflict}
                    guidance, _ = await answer_mod.assignment_guidance(
                        [
                            a
                            for a in assignments
                            if any(
                                c.version.version_id == a.evidence.version_id
                                for c in conflict.citations
                            )
                        ],
                        run,
                        self.retriever,
                        budget,
                        conflict.citations,
                    )
                    return {"fixed": self._attach_guidance(conflict, guidance, False, budget)}
            write("verifying")
            guidance, checked = await answer_mod.assignment_guidance(
                assignments,
                replace(run, submission_date=event_date, as_of_source=source),
                self.retriever,
                budget,
            )
        except SourceUnavailableError:
            return {"fixed": self._source_unavailable(state)}
        except BudgetExceededError:
            return {
                "fixed": self._attach_guidance(
                    self._insufficient(state, profile=TEMPLATES),
                    ContactGuidance(kind="unknown", units=[]),
                    False,
                    budget,
                )
            }
        pol = decide(PolicySignals(claims=checked.claim_signals))
        claims, citations = checked.claims, checked.citations
        text = (
            f"Đơn vị được giao tại ngày {as_of:%d/%m/%Y}: "
            + ", ".join(u.name for u in guidance.units)
            + "."
            if claims
            else "Chưa xác định được đơn vị được giao theo văn bản tại thời điểm xét."
        )
        if policy and claims:
            for line in answer_mod.format_scope_and_precedence_notes(policy, citations):
                text += "\n\n" + line
        if policy and (
            note := answer_mod.format_assumptions_note(
                policy.used_assumptions, address=run.user_context.form_of_address
            )
        ):
            text += "\n\n" + note
        answer = self._with_policy(
            state,
            text=text,
            status="ANSWERED" if claims else "ABSTAINED",
            profile=TEMPLATES,
            reason=pol.reason,
            decision=pol,
            claims=claims,
            citations=citations,
        )
        return {"fixed": self._attach_guidance(answer, guidance, checked.passed, budget)}

    async def respond_fixed(self, state: State) -> State:
        fixed = state.get("fixed")
        if fixed is not None:
            answer = fixed
        else:
            profile = self.model.profile if self.model else TEMPLATES
            route = state["route"]
            if route == "no_source":
                answer = self._source_unavailable(state)
            elif route == "out_of_scope":
                pol = decide(PolicySignals(claims=(), out_of_scope=True))
                answer = self._with_policy(
                    state,
                    text=OUTSIDE,
                    status="ABSTAINED",
                    profile=TEMPLATES,
                    reason=pol.reason,
                    decision=pol,
                )
            elif route == "budget_exceeded":
                answer = self._insufficient(state, profile=profile)
            elif route == "needs_planner":
                answer = self._with_policy(
                    state,
                    text=NEEDS_PLANNER,
                    status="ABSTAINED",
                    profile=TEMPLATES,
                    reason="needs_planner",
                    decision=None,
                )
            else:
                answer = self._with_policy(
                    state,
                    text=UNAVAILABLE_MODEL,
                    status="UNAVAILABLE",
                    profile=profile,
                    reason="model_unavailable",
                    decision=None,
                )
        get_stream_writer()(answer)
        return {}

    async def generate_meta(self, state: State) -> State:
        get_stream_writer()("generating")
        if self.model is None or isinstance(self.model, ToolModel):
            return {"draft": INTRO}
        try:
            budget = self._budget(state)
            out_tokens = budget.consume_model(
                state["run"].question, max_output_tokens=min(256, budget.max_output_tokens)
            )
            async with asyncio.timeout(budget.remaining_seconds()):
                return {
                    "draft": await self.model.generate(state["run"].question, max_tokens=out_tokens)
                }
        except asyncio.CancelledError:
            raise
        except Exception:  # noqa: BLE001 - isolate model failures into UNAVAILABLE
            return {"draft": None}

    async def verify_meta(self, state: State) -> State:
        write = get_stream_writer()
        write("verifying")
        profile = self.model.profile if self.model else TEMPLATES
        if state["draft"] == INTRO:
            allowed = self._with_policy(
                state,
                text=GREETING if state["run"].release else INTRO,
                status="ANSWERED",
                profile=profile,
                reason=None,
                decision=None,
            )
        else:
            missing = state["draft"] is None
            allowed = self._with_policy(
                state,
                text=UNAVAILABLE_MODEL if missing else UNVERIFIED,
                status="UNAVAILABLE",
                profile=profile,
                reason="model_unavailable" if missing else "verification_failed",
                decision=None,
            )
        write(allowed)
        return {}

    async def retrieve_exact(self, state: State) -> State:
        write = get_stream_writer()
        write("retrieving")
        run = state["run"]
        release = run.release
        if release is None:
            return {"fixed": self._source_unavailable(state)}
        decision = state["decision"]
        doc_number = decision.classification.slots.document_number
        if not doc_number or len(doc_number) > 128 or not decision.unit_labels:
            return {"fixed": self._insufficient(state, profile=TEMPLATES)}
        as_of, event_date, as_of_source = self._effective_dates(state)
        try:
            lookup = await self.retriever.exact_lookup(
                release,
                document_number=doc_number,
                unit_labels=decision.unit_labels,
                as_of=as_of,
                event_date=event_date,
                as_of_source=as_of_source,
                budget=self._budget(state),
            )
        except SourceUnavailableError:
            return {"fixed": self._source_unavailable(state)}
        except BudgetExceededError:
            return {"fixed": self._insufficient(state, profile=TEMPLATES)}

        write("checking_validity")
        # Never treat extra instructions between the unit and number as a title.
        if decision.document_title and not any(
            planning.normalize_text(ev.doc_title).casefold().partition(" (")[0]
            == decision.document_title
            for ev in lookup.evidences
        ):
            if not isinstance(self.model, ToolModel):
                return {"fixed": self._insufficient(state, profile=TEMPLATES)}
            agent_state: State = {**state, "route": "agent"}
            return {"route": "agent", **await self.agent_loop(agent_state)}
        updated_channels = ["exact"] if lookup.resolutions else []
        state_view: State = {
            **state,
            "evidences": lookup.evidences,
            "resolutions": lookup.resolutions,
            "required_companions": lookup.required_companions,
            "channels_used": updated_channels,
            "candidates_by_channel": {"exact": len(lookup.resolutions)},
            "fused_unit_count": len(lookup.resolutions),
        }
        if not lookup.resolutions:
            return {"fixed": self._insufficient(state_view, profile=TEMPLATES)}
        if len(lookup.resolutions) == 1:
            item = lookup.resolutions[0]
            if item.resolution.status == "NEEDS_CLARIFICATION" and item.resolution.missing_fact:
                clarify_update = await self._clarify_missing_temporal_fact(
                    state_view, item, profile=TEMPLATES
                )
                return {**state_view, **clarify_update}
            if item.resolution.status in ("UNKNOWN", "INACTIVE") or item.evidence is None:
                return {
                    **state_view,
                    "fixed": self._temporal_abstain(state_view, [item], profile=TEMPLATES),
                }
            exact_evs = [item.evidence, *item.companions]
            if len(exact_evs) > answer_mod.MAX_CLAIMS:
                return {"fixed": self._insufficient(state_view, profile=TEMPLATES)}
            return {
                "evidences": exact_evs,
                "resolutions": lookup.resolutions,
                "required_companions": lookup.required_companions,
                "channels_used": updated_channels,
                "candidates_by_channel": {"exact": len(lookup.resolutions)},
                "fused_unit_count": len(lookup.resolutions),
                "generated_draft": answer_mod.build_exact_draft(exact_evs),
                "exact_verbatim": True,
            }
        # Multiple matched units: disambiguate only if a single unit is resolved; otherwise abstain safely.
        return {"fixed": self._insufficient(state_view, profile=TEMPLATES)}

    def _record_search_result(self, state: State, res: HybridSearchResult) -> State:
        channels = list(dict.fromkeys([*state.get("channels_used", ()), *res.channels_used]))
        counts = dict(state.get("candidates_by_channel", {}))
        for ch, num in res.candidates_by_channel.items():
            counts[ch] = counts.get(ch, 0) + num
        evidences = (
            res.evidences
            if res.regulation_resolution
            else merge_evidences([*state.get("evidences", []), *res.evidences])
        )
        external_refs = _merge_external_refs(state.get("external_refs", []), res.external_refs)
        resolutions = _merge_resolutions(state.get("resolutions", []), res.resolutions)
        req_comp = dict(state.get("required_companions", {}))
        for vid, companions in res.required_companions.items():
            req_comp[vid] = tuple(dict.fromkeys((*req_comp.get(vid, ()), *companions)))
        updates: State = State(
            evidences=evidences,
            external_refs=external_refs,
            resolutions=resolutions,
            required_companions=req_comp,
            channels_used=channels,
            candidates_by_channel=counts,
            fused_unit_count=max(state.get("fused_unit_count", 0), res.fused_unit_count),
            allowlist_version=res.allowlist_version,
            fulltext_variant=res.fulltext_variant,
            reranker_used=bool(state.get("reranker_used", False) or res.reranker_used),
            reranker_fallback=bool(state.get("reranker_fallback", False) or res.reranker_fallback),
        )
        if res.regulation_resolution is not None:
            updates["regulation_resolution"] = res.regulation_resolution
            updates["disallowed_version_ids"] = res.disallowed_version_ids
            updates["conflicting_version_ids"] = res.conflicting_version_ids
            updates["conflicting_evidences"] = list(res.conflicting_evidences)
            updates["clarify_evidences"] = list(res.clarify_evidences)
            updates["clarify_units"] = res.clarify_units
            updates["org_aliases"] = res.org_aliases
        return updates

    async def agent_loop(self, state: State) -> State:
        model = self.model
        run = state["run"]
        release = run.release
        assert isinstance(model, ToolModel) and release
        write = get_stream_writer()
        budget = self._budget(state)
        question = self._question_standalone(state) or run.question
        if not model.allowed(release.release_id, run.question, *state.get("clarify_replies", ())):
            logging.getLogger("ctu.requests").warning(
                "LLM access denied: check endpoint, key, release and approved inputs"
            )
            return {"route": "model_unavailable"}
        as_of, event_date, source = self._effective_dates(state)
        messages: list[dict[str, Any]] = [{"role": "system", "content": agent.SYSTEM}]
        if self.read_turn:
            previous = await asyncio.to_thread(self.read_turn, run, None)
            if previous and (units := previous.get("source_units")):
                question = (
                    "Nguồn lượt trước, chỉ để định hướng nếu hỏi tiếp, cần tra lại: "
                    + ", ".join(units)
                    + "\nCâu hỏi: "
                    + question
                )
        messages[0]["content"] += f" Ngày xét: {as_of.isoformat()}."
        messages.append({"role": "user", "content": question})
        refs: dict[int, EvidenceItem] = {}
        ref_ids: dict[str, int] = {}
        seeds: set[int] = set()
        seen: set[tuple[str, str]] = set()
        updates: State = {}
        available = set(agent.ACTIONS)
        if not self.retriever.can_embed(release):
            available.remove("vector")
        try:
            while True:
                choices = available.copy()
                if seen or not budget.clarifications_remaining():
                    choices.discard("clarify")
                if not refs:
                    choices -= {"traversal", "answer"}
                # Reserve readbacks for claims and conflicts, even after a resume.
                # Scope checks can take five reads, plus one embedding for vector.
                search_budget = budget.max_tool_calls - budget.tool_calls - 2
                if search_budget < 6:
                    choices.discard("vector")
                if (
                    not budget.retrievals_remaining()
                    or search_budget < 5
                    or budget.max_model_calls - budget.model_calls <= 2
                ):
                    if not refs:
                        break
                    choices &= {"answer", "abstain"}
                if choices == {"answer", "abstain"}:
                    messages.append({"role": "user", "content": agent.FINAL_STEP})
                tools = agent.tools(choices)
                if refs:
                    write("generating")
                tokens = budget.consume_model(json.dumps([messages, tools], ensure_ascii=False))
                async with asyncio.timeout(budget.remaining_seconds()):
                    message = await model.complete(
                        messages, tokens, tools=tools, tool_choice="required"
                    )
                if not message.get("tool_calls"):
                    logging.getLogger("ctu.requests").warning(
                        "Expected native tool_calls, received none"
                    )
                    return {**updates, "route": "model_unavailable"}
                name, args = agent.action(message)
                call = message["tool_calls"][0]
                if name not in choices:
                    break
                if isinstance(args, agent.Finish):
                    claims = [
                        answer_mod.DraftClaim(
                            claim_id=f"c{i}",
                            text=point.text or refs[point.refs[0]].quote,
                            evidence_refs=[
                                refs[ref].version_id for ref in dict.fromkeys(point.refs)
                            ],
                        )
                        for i, point in enumerate(args.claims, 1)
                        if all(ref in refs for ref in point.refs)
                    ]
                    if not claims:
                        break
                    missing = args.missing
                    if len(claims) != len(args.claims) and missing == "none":
                        missing = "other"
                    gaps = (
                        [answer_mod.EvidenceGap(gap_id=missing, description="Thiếu căn cứ")]
                        if missing != "none"
                        else []
                    )
                    return {
                        **updates,
                        "generated_draft": answer_mod.GeneratedDraft(claims=claims, gaps=gaps),
                    }
                if isinstance(args, agent.Clarify):
                    budget.consume_clarification()
                    request = ClarificationRequest(
                        question=agent.QUESTIONS[args.fact],
                        missing_facts=(args.fact,),
                        model_profile=model.profile,
                        trace=self._trace(state),
                    )
                    return self._clarify_checkpoint_update(
                        state, request=request, asks_event_date=False
                    )
                if isinstance(args, agent.Traverse) and (
                    args.ref not in refs or args.ref not in seeds
                ):
                    break
                key = (name, " ".join(args.model_dump_json().casefold().split()))
                if name == "abstain" or (key in seen and not refs):
                    break
                if key in seen:
                    available &= {"answer", "abstain"}
                    agent.result(messages, name, args, {"error": "duplicate_query"}, call)
                    continue
                seen.add(key)
                budget.consume_iteration()
                started = monotonic()
                write("retrieving")
                try:
                    result = await self.retriever.hybrid_search(
                        release,
                        channel=name,
                        query=args.query if isinstance(args, agent.Search) else run.question,
                        document_numbers=(args.document,) if isinstance(args, agent.Exact) else (),
                        unit_labels=(args.unit,) if isinstance(args, agent.Exact) else (),
                        seed=refs[args.ref].unit_id if isinstance(args, agent.Traverse) else None,
                        prior_units=[
                            r.resolution.unit_id
                            for r in state["resolutions"]
                            if r.evidence and r.evidence.version_id in ref_ids
                        ],
                        original_question=run.question,
                        as_of=as_of,
                        event_date=event_date,
                        as_of_source=source,
                        user_context=run.user_context,
                        budget=budget,
                        state_facts=self._state_facts(state),
                        excluded_state_facts=state.get("excluded_state_facts", ()),
                    )
                except SourceUnavailableError as exc:
                    if name != "vector" or str(exc) not in {
                        "embedding_failed",
                        "invalid_query_vector",
                        "embedding_unavailable_or_mismatch",
                    }:
                        raise
                    available.discard("vector")
                    agent.result(messages, name, args, {"error": "embedding_unavailable"}, call)
                    continue
                write("checking_validity")
                updates.update(self._record_search_result(state, result))
                state = {**state, **updates}
                logging.getLogger("ctu.requests").info(
                    json.dumps(
                        {
                            "tool": name,
                            "step": budget.iterations,
                            "hits": len(result.evidences),
                            "elapsed_ms": round((monotonic() - started) * 1000),
                        }
                    )
                )
                if item := _find_primary_clarification(result.resolutions):
                    return await self._clarify_missing_temporal_fact(
                        state, item, profile=model.profile
                    )
                reg = result.regulation_resolution
                if reg and reg.kind == "NEEDS_CLARIFICATION" and reg.missing_facts:
                    return await self._clarify_missing_applicability_fact(
                        state, reg, profile=model.profile
                    )
                rows = []
                if result.regulation_resolution:
                    refs.clear()
                for ev in result.evidences:
                    ref = ref_ids.setdefault(ev.version_id, len(ref_ids) + 1)
                    refs[ref] = ev
                    if ev.unit_id in result.direct_units:
                        seeds.add(ref)
                    rows.append(
                        {
                            "ref": ref,
                            "document": ev.doc_number,
                            "unit": ev.unit_path,
                            "text": ev.quote,
                        }
                    )
                agent.result(messages, name, args, rows, call)
        except SourceUnavailableError:
            return {"fixed": self._source_unavailable(state)}
        except BudgetExceededError:
            return {"fixed": self._insufficient(state, profile=model.profile)}
        except Exception as exc:  # noqa: BLE001 - isolate endpoint errors
            logging.getLogger("ctu.requests").warning("Agent action failed: %s", type(exc).__name__)
            return {**updates, "route": "model_unavailable"}
        if (reg := state.get("regulation_resolution")) and reg.conflicts:
            return {
                **updates,
                "fixed": await self._conflict_abstain(state, reg, profile=model.profile),
            }
        return {**updates, "fixed": self._insufficient(state, profile=model.profile)}

    async def retrieve_hybrid(self, state: State) -> State:
        write = get_stream_writer()
        write("retrieving")
        if state["decision"].classification.intents == ["responsible_unit"]:
            return await self._responsible_unit(state)
        run = state["run"]
        release = run.release
        if release is None:
            return {"fixed": self._source_unavailable(state)}
        as_of, event_date, as_of_source = self._effective_dates(state)
        query = state.get("rewritten") or run.question
        doc_numbers, unit_labels = planning.extract_exact_cues(query)
        slots = state["decision"].classification.slots
        if slots.document_number and slots.document_number not in doc_numbers:
            doc_numbers = (*doc_numbers, slots.document_number)
        try:
            res = await self.retriever.hybrid_search(
                release,
                query=query,
                original_question=state.get("subject_question") or run.question,
                as_of=as_of,
                event_date=event_date,
                as_of_source=as_of_source,
                budget=self._budget(state),
                document_numbers=doc_numbers,
                unit_labels=unit_labels,
                user_context=run.user_context,
                state_facts=self._state_facts(state),
                excluded_state_facts=state.get("excluded_state_facts") or (),
            )
        except SourceUnavailableError:
            return {"fixed": self._source_unavailable(state)}
        except BudgetExceededError:
            return {"fixed": self._insufficient(state, profile=TEMPLATES)}

        write("checking_validity")
        updates = self._record_search_result(state, res)
        merged_state: State = {**state, **updates}
        resolutions = updates.get("resolutions", [])
        if primary_clarify := _find_primary_clarification(resolutions):
            clarify_update = await self._clarify_missing_temporal_fact(
                merged_state, primary_clarify, profile=TEMPLATES
            )
            return {**updates, **clarify_update}
        reg_res = updates.get("regulation_resolution")
        if reg_res is not None and reg_res.kind == "NEEDS_CLARIFICATION" and reg_res.missing_facts:
            clarify_update = await self._clarify_missing_applicability_fact(
                merged_state, reg_res, profile=TEMPLATES
            )
            return {**updates, **clarify_update}
        if not updates.get("evidences"):
            clarify_item = next(
                (
                    r
                    for r in resolutions
                    if r.resolution.status == "NEEDS_CLARIFICATION"
                    and r.resolution.missing_fact is not None
                ),
                None,
            )
            # A scoped rule was evaluated already. A lower-ranked unrelated hit
            # cannot make its missing filing date relevant to this subject.
            if clarify_item is not None and reg_res is None:
                clarify_update = await self._clarify_missing_temporal_fact(
                    merged_state, clarify_item, profile=TEMPLATES
                )
                return {**updates, **clarify_update}
            if reg_res is not None and reg_res.kind in ("NONE_APPLICABLE", "UNKNOWN"):
                address = run.user_context.form_of_address
                base_msg = (
                    "Không tìm thấy quy định phù hợp với nhóm đối tượng và đơn vị đang xét tại "
                    "thời điểm này."
                    if reg_res.kind == "NONE_APPLICABLE"
                    else "Điều kiện áp dụng của quy định liên quan chưa được xác minh hoặc không "
                    "đủ dữ kiện để kiểm tra xác định; Trợ lý không suy đoán."
                )
                parts = [base_msg]
                if assumption := answer_mod.format_assumptions_note(
                    reg_res.used_assumptions, address=address
                ):
                    parts.append(assumption)
                pol = decide(PolicySignals(claims=()))
                return {
                    **updates,
                    "fixed": self._with_policy(
                        merged_state,
                        text="\n\n".join(parts),
                        status="ABSTAINED",
                        profile=TEMPLATES,
                        reason=pol.reason,
                        decision=pol,
                    ),
                }
            if resolutions:
                return {
                    **updates,
                    "fixed": self._temporal_abstain(merged_state, resolutions, profile=TEMPLATES),
                }
            return {**updates, "fixed": self._insufficient(merged_state, profile=TEMPLATES)}
        return {**updates, "exact_verbatim": False}

    async def retrieve_targeted(self, state: State) -> State:
        write = get_stream_writer()
        write("retrieving")
        run = state["run"]
        release = run.release
        assert release is not None
        target = state.get("pending_target") or ""
        tried = list(state.get("tried_targets", ()))
        norm_target = _norm_target(target)
        if norm_target and norm_target not in tried:
            tried.append(norm_target)
        doc_numbers, unit_labels = planning.extract_exact_cues(target)
        as_of, event_date, as_of_source = self._effective_dates(state)
        budget = self._budget(state)
        try:
            budget.consume_iteration()
            res = await self.retriever.targeted_retrieve(
                release,
                target=target,
                question=state.get("subject_question") or run.question,
                user_context=run.user_context,
                seed_unit_ids=[ev.unit_id for ev in state.get("evidences", ())],
                as_of=as_of,
                event_date=event_date,
                as_of_source=as_of_source,
                budget=budget,
                document_numbers=doc_numbers,
                unit_labels=unit_labels,
                state_facts=self._state_facts(state),
                excluded_state_facts=state.get("excluded_state_facts") or (),
            )
        except SourceUnavailableError:
            return {
                "tried_targets": tried,
                "pending_target": None,
                "fixed": self._source_unavailable(state),
            }
        except BudgetExceededError:
            if state.get("last_verified") is not None:
                return {
                    "tried_targets": tried,
                    "pending_target": None,
                    "after_targeted": "verify_legal",
                }
            return {
                "tried_targets": tried,
                "pending_target": None,
                "fixed": self._insufficient(
                    state, profile=self.model.profile if self.model else TEMPLATES
                ),
            }

        write("checking_validity")
        updates = self._record_search_result(state, res)
        merged_state: State = {**state, **updates}
        if primary_clarify := _find_primary_clarification(res.resolutions):
            clarify_update = await self._clarify_missing_temporal_fact(
                merged_state, primary_clarify, profile=TEMPLATES
            )
            return {**updates, **clarify_update}
        if (
            not res.evidences
            and res.resolutions
            and all(r.resolution.status == "UNKNOWN" for r in res.resolutions)
        ):
            return {
                **updates,
                "fixed": self._temporal_abstain(merged_state, res.resolutions, profile=TEMPLATES),
            }
        reg = res.regulation_resolution
        if reg and reg.kind == "NEEDS_CLARIFICATION":
            clarify_update = await self._clarify_missing_applicability_fact(
                merged_state, reg, profile=TEMPLATES
            )
            return {**updates, **clarify_update}
        if reg and not res.evidences:
            return {**updates, "fixed": self._insufficient(merged_state, profile=TEMPLATES)}
        found_new = (
            {ev.version_id for ev in updates["evidences"]}
            != {ev.version_id for ev in state.get("evidences", ())}
            or len(updates["external_refs"]) > len(state.get("external_refs", ()))
            or reg != state.get("regulation_resolution")
        )
        return {
            **updates,
            "tried_targets": tried,
            "pending_target": None,
            "feedback": None,
            "retry_result": None if found_new else state.get("retry_result"),
            "retry_topics": {} if found_new else state.get("retry_topics", {}),
            "retry_gaps": () if found_new else state.get("retry_gaps", ()),
            "last_verified": None if found_new else state.get("last_verified"),
            "after_targeted": "generate_legal" if found_new else "verify_legal",
        }

    async def generate_legal(self, state: State) -> State:
        get_stream_writer()("generating")
        if self.model is None:
            return {
                "fixed": self._with_policy(
                    state,
                    text=UNAVAILABLE_MODEL,
                    status="UNAVAILABLE",
                    profile=TEMPLATES,
                    reason="model_unavailable",
                    decision=None,
                )
            }
        as_of, event_date, _ = self._effective_dates(state)
        previous = state.get("retry_result")
        try:
            draft = await answer_mod.generate_short_draft(
                state.get("rewritten") or state["run"].question,
                state["evidences"],
                as_of=as_of,
                event_date=event_date,
                model=self.model,
                budget=self._budget(state),
                model_timeout=self.model_timeout,
                feedback=state.get("feedback"),
                retry_claim_ids=tuple(state.get("retry_topics", {})),
                external_refs=state.get("external_refs", ()),
                regulation_resolution=state.get("regulation_resolution"),
                user_facts=self._user_facts_payload(state) or None,
                memory_context={
                    k: v for k, v in self._context(state).items() if k in ("presentation", "topic")
                },
            )
        except BudgetExceededError:
            if previous:
                return {"last_verified": previous}
            return {"fixed": self._insufficient(state, profile=self.model.profile)}
        except answer_mod.GeneratorUnavailableError:
            return {
                "fixed": self._with_policy(
                    state,
                    text=UNAVAILABLE_MODEL,
                    status="UNAVAILABLE",
                    profile=self.model.profile,
                    reason="model_unavailable",
                    decision=None,
                )
            }
        if state.get("retry_topics"):
            # Repeating one statement under a second ID cannot repair an omitted topic.
            unique: dict[tuple[str, frozenset[str]], answer_mod.DraftClaim] = {}
            for claim in draft.claims:
                key = (answer_mod.claim_key(claim.text), frozenset(claim.evidence_refs))
                unique.setdefault(key, claim)
            draft = draft.model_copy(update={"claims": list(unique.values())})
        return {"generated_draft": draft, "last_verified": None, "next_step": "__end__"}

    async def verify_legal(self, state: State) -> State:
        write = get_stream_writer()
        cached = state.get("last_verified")
        previous = state.get("retry_result")
        if cached is None:
            write("verifying")
        run = state["run"]
        release = run.release
        assert release is not None
        budget = self._budget(state)
        as_of, event_date, as_of_source = self._effective_dates(state)
        draft = state["generated_draft"]
        assert draft is not None
        exact_verbatim = state.get("exact_verbatim", False)
        profile = (
            answer_mod.EXACT_PROFILE
            if exact_verbatim
            else (self.model.profile if self.model else TEMPLATES)
        )
        disallowed_ids = state.get("disallowed_version_ids", frozenset())
        conflicting_ids = state.get("conflicting_version_ids", frozenset())
        reg_res = state.get("regulation_resolution")
        if cached is not None:
            result = cached
        else:
            try:
                result = await answer_mod.verify_draft(
                    draft,
                    release=release,
                    as_of=as_of,
                    event_date=event_date,
                    as_of_source=as_of_source,
                    evidences=state["evidences"],
                    retriever=self.retriever,
                    model=self.model,
                    budget=budget,
                    model_timeout=self.model_timeout,
                    exact_verbatim=exact_verbatim,
                    required_companions=state.get("required_companions"),
                    disallowed_version_ids=disallowed_ids,
                    conflicting_version_ids=conflicting_ids,
                    resolution=reg_res,
                    fallback=previous,
                    question=(self._question_standalone(state) or run.question)
                    if state.get("route") == "agent"
                    else None,
                )
            except SourceUnavailableError:
                write(self._source_unavailable(state))
                return {"next_step": "__end__"}
            except answer_mod.VerifierUnavailableError:
                write(
                    self._with_policy(
                        state,
                        text=UNAVAILABLE_MODEL,
                        status="UNAVAILABLE",
                        profile=profile,
                        reason="model_unavailable",
                        decision=None,
                    )
                )
                return {"next_step": "__end__"}
            except BudgetExceededError:
                if not previous:
                    write(self._insufficient(state, profile=profile))
                    return {"next_step": "__end__"}
                result = previous

        # Recheck the complete replacement before releasing any part of it.
        retry_topics = state.get("retry_topics", {})
        if result.claim_signals and not result.claims:
            previous = None
        # Without new evidence a retry cannot resolve an outstanding gap by omission.
        gaps = tuple(dict.fromkeys((*state.get("retry_gaps", ()), *draft.gaps)))
        retry_limit = None
        if not result.passed:
            if (
                not exact_verbatim
                and state.get("route") != "agent"
                and budget.regenerations < budget.max_regenerations
                and budget.model_calls + 2 <= budget.max_model_calls
                and budget.tool_calls < budget.max_tool_calls
                and not budget.exhausted_reason
                and not budget.is_expired()
            ):
                try:
                    budget.consume_regeneration()
                except BudgetExceededError:
                    pass  # Deadline crossed. Finish with the verified subset.
                else:
                    return {
                        "feedback": result.failure_reason,
                        "retry_result": result if result.claims else previous,
                        "retry_topics": {
                            **retry_topics,
                            **{c.claim_id: answer_mod.missing_part(c) for c in draft.claims},
                        },
                        "retry_gaps": gaps,
                        "next_step": "generate_legal",
                    }
            if not exact_verbatim:
                if budget.regenerations >= budget.max_regenerations:
                    retry_limit = "max_regenerations"
                elif budget.model_calls + 2 > budget.max_model_calls:
                    retry_limit = "max_model_calls"
                elif budget.tool_calls >= budget.max_tool_calls:
                    retry_limit = "max_tool_calls"

        # A gap-only retry cannot erase independent support from the same evidence and facts.
        # A source or verifier outage has already returned UNAVAILABLE above.
        if not result.claims and previous:
            result = previous
        if not result.claims and not gaps:
            if retry_limit:
                budget.mark_exhausted(retry_limit)
            if reg_res is not None and reg_res.conflicts:
                write(await self._conflict_abstain(state, reg_res, profile=profile))
            else:
                write(self._insufficient(state, profile=profile))
            return {"next_step": "__end__"}

        # Only verified claims can be rendered. Failed signals keep the decision partial.
        relevant_refs = _relevant_external_refs(
            state.get("rewritten") or run.question,
            state.get("evidences", []),
            result,
            gaps,
            state.get("external_refs", []),
        )
        tried = set(state.get("tried_targets", ()))
        gap_signals: list[ClaimSignal] = []
        current_ids = {c.claim_id for c in draft.claims} | {c.claim_id for c in result.claims}
        omitted = [topic for key, topic in retry_topics.items() if key not in current_ids]
        if omitted:
            gap_signals.append(ClaimSignal("gap:omitted", "UNSUPPORTED", False, False))
        for idx, gap in enumerate(gaps, start=1):
            target = (gap.retrieval_target or "").strip() or None
            if target and _norm_target(target) in tried:
                target = None
            gap_signals.append(
                ClaimSignal(
                    claim_id=f"gap:{idx}:{gap.gap_id}",
                    support_status="UNSUPPORTED",
                    rules_passed=False,
                    citations_passed=False,
                    source_gap=_resolve_gap_reason(gap, relevant_refs),
                    retrieval_target=target,
                )
            )

        retrievals_left = budget.retrievals_remaining()
        if retrievals_left == 0 and any(g.retrieval_target for g in gap_signals):
            if budget.tool_calls >= budget.max_tool_calls:
                budget.mark_exhausted("max_tool_calls")
            elif budget.iterations >= budget.max_iterations:
                budget.mark_exhausted("max_iterations")
            elif budget.is_expired():
                budget.mark_exhausted("deadline_ms")

        unresolved_temporal = _matching_unresolved_temporal(state.get("resolutions", []), gaps)
        temporal_signals: list[ClaimSignal] = []
        for idx, item in enumerate(unresolved_temporal, start=1):
            if item.resolution.status == "NEEDS_CLARIFICATION" and item.resolution.missing_fact:
                temporal_signals.append(
                    ClaimSignal(
                        claim_id=f"temporal:{idx}:{item.resolution.unit_id}",
                        support_status="UNKNOWN",
                        rules_passed=False,
                        citations_passed=False,
                        requirements=(item.resolution.missing_fact,),
                    )
                )
            elif item.resolution.status == "UNKNOWN":
                temporal_signals.append(
                    ClaimSignal(
                        claim_id=f"temporal:{idx}:{item.resolution.unit_id}",
                        support_status="UNKNOWN",
                        rules_passed=False,
                        citations_passed=False,
                        source_gap="insufficient_evidence",
                    )
                )

        conflict_signals: list[ClaimSignal] = []
        if reg_res is not None and reg_res.conflicts:
            for idx, _ in enumerate(reg_res.conflicts, start=1):
                conflict_signals.append(
                    ClaimSignal(
                        claim_id=f"conflict:{idx}",
                        support_status="CONFLICTED",
                        rules_passed=False,
                        citations_passed=True,
                        conflict=True,
                    )
                )

        all_signals = (*result.claim_signals, *gap_signals, *temporal_signals, *conflict_signals)
        pol = decide(
            PolicySignals(
                claims=all_signals,
                clarifications_left=budget.clarifications_remaining(),
                retrievals_left=retrievals_left,
            )
        )

        if pol.action == "CLARIFY":
            clarify_item = next(
                (
                    item
                    for item in unresolved_temporal
                    if item.resolution.status == "NEEDS_CLARIFICATION"
                    and item.resolution.missing_fact is not None
                ),
                None,
            )
            if clarify_item is not None:
                clarify_update = await self._clarify_missing_temporal_fact(
                    state, clarify_item, profile=profile
                )
                if clarify_update.get("pending_clarification") is not None:
                    return {**clarify_update, "next_step": "await_clarification"}
                if fixed_ans := clarify_update.get("fixed"):
                    write(fixed_ans)
                return {"next_step": "__end__"}

        if pol.action == "RETRIEVE_MORE" and pol.retrieval_target:
            return {
                "pending_target": pol.retrieval_target,
                "last_verified": result,
                "next_step": "retrieve_targeted",
            }

        if retry_limit:
            budget.mark_exhausted(retry_limit)
        address = run.user_context.form_of_address
        assumption_note = (
            answer_mod.format_assumptions_note(reg_res.used_assumptions, address=address)
            if reg_res is not None
            else None
        )

        if "event_date" in state.get("user_facts", {}) and event_date:
            filing_note = f"Giả định theo hội thoại này, ngày nộp hồ sơ là {event_date:%d/%m/%Y}."
            assumption_note = "\n".join(filter(None, (assumption_note, filing_note)))

        async def answer_body(citations: tuple[Citation, ...], text: str) -> str:
            if not exact_verbatim and "nguyên văn" not in run.question.casefold():
                return text
            originals = (
                await asyncio.to_thread(self.read_originals, release.release_id, citations)
                if self.read_originals
                else {}
            )
            quotes = answer_mod.render_exact_text(citations, originals)
            if exact_verbatim or text == "\n".join(c.quote for c in citations):
                return quotes
            return f"{quotes}\n\nTheo bản đã duyệt\n{text}"

        if pol.action == "ANSWER":
            extra_notes = _cited_temporal_notes(state.get("resolutions", []), result.citations)
            if reg_res is not None:
                extra_notes.extend(
                    answer_mod.format_scope_and_precedence_notes(reg_res, result.citations)
                )
            if assumption_note:
                extra_notes.append(assumption_note)
            extra_notes = list(dict.fromkeys(extra_notes))
            final_text = await answer_body(result.citations, result.text)
            if extra_notes:
                final_text += "\n\n" + "\n".join(extra_notes)
            write(
                self._with_policy(
                    state,
                    text=final_text,
                    status="ANSWERED",
                    profile=profile,
                    reason=None,
                    decision=pol,
                    claims=result.claims,
                    citations=result.citations,
                )
            )
            return {"next_step": "__end__"}

        if pol.reason == "conflict" and reg_res is not None and reg_res.conflicts:
            conflicting_evs = state.get("conflicting_evidences", [])
            try:
                conflict_citations = await self._verify_quotes(state, conflicting_evs)
            except SourceUnavailableError:
                write(self._source_unavailable(state))
                return {"next_step": "__end__"}
            except BudgetExceededError:
                conflict_citations = ()
            warning = answer_mod.format_conflict_warning(
                reg_res, conflict_citations, as_of=run.as_of, address=address
            )
            if pol.action == "PARTIAL":
                allowed_ids = set(pol.supported_claims)
                kept_claims = tuple(c for c in result.claims if c.claim_id in allowed_ids)
                kept_citations = tuple(c for c in result.citations if c.claim_id in allowed_ids)
                cited_notes = _cited_temporal_notes(state.get("resolutions", []), kept_citations)
                body = await answer_body(kept_citations, "\n".join(c.text for c in kept_claims))
                extra = [
                    *cited_notes,
                    *answer_mod.format_scope_and_precedence_notes(reg_res, kept_citations),
                    warning,
                ]
                if assumption_note:
                    extra.append(assumption_note)
                combined = f"{body}\n\n" + "\n".join(extra) if body else "\n\n".join(extra)
                write(
                    self._with_policy(
                        state,
                        text=combined,
                        status="PARTIAL",
                        profile=profile,
                        reason=pol.reason,
                        decision=pol,
                        claims=kept_claims,
                        citations=(*kept_citations, *conflict_citations),
                    )
                )
                return {"next_step": "__end__"}
            extra_abstain = [warning, assumption_note] if assumption_note else [warning]
            write(
                self._with_policy(
                    state,
                    text="\n\n".join(extra_abstain),
                    status="ABSTAINED",
                    profile=profile,
                    reason=pol.reason,
                    decision=pol,
                    citations=conflict_citations,
                )
            )
            return {"next_step": "__end__"}

        unknown_notes = list(
            dict.fromkeys(
                note
                for item in unresolved_temporal
                if item.resolution.status == "UNKNOWN"
                for note in item.system_notes
            )
        )
        if state.get("route") == "agent":
            topic = answer_mod.missing_topic([g.gap_id for g in gaps])
            if topic and any(answer_mod.missing_part(c) == topic for c in result.claims):
                topic = None
        else:
            topic = answer_mod.missing_topic(state["decision"].classification.intents)
        note = (
            "\n".join(unknown_notes)
            if unknown_notes and not relevant_refs
            else _build_gap_note(
                pol.reason,
                relevant_refs,
                partial=(pol.action == "PARTIAL"),
                address=address,
                missing_part=", ".join(
                    dict.fromkeys(part for part in (result.missing_part, *omitted) if part)
                )
                or (previous.missing_part if previous else None)
                or topic,
            )
        )

        if pol.action == "PARTIAL":
            allowed_ids = set(pol.supported_claims)
            kept_claims = tuple(c for c in result.claims if c.claim_id in allowed_ids)
            kept_citations = tuple(c for c in result.citations if c.claim_id in allowed_ids)
            cited_notes = _cited_temporal_notes(state.get("resolutions", []), kept_citations)
            body = await answer_body(kept_citations, "\n".join(c.text for c in kept_claims))
            if reg_res:
                cited_notes.extend(
                    answer_mod.format_scope_and_precedence_notes(reg_res, kept_citations)
                )
            extra = [*cited_notes, note] if note else list(cited_notes)
            if assumption_note:
                extra.append(assumption_note)
            combined = f"{body}\n\n" + "\n".join(extra) if body and extra else (body or note)
            write(
                self._with_policy(
                    state,
                    text=combined,
                    status="PARTIAL",
                    profile=profile,
                    reason=pol.reason,
                    decision=pol,
                    claims=kept_claims,
                    citations=kept_citations,
                )
            )
            return {"next_step": "__end__"}

        final_abstain = f"{note}\n\n{assumption_note}" if assumption_note else note
        write(
            self._with_policy(
                state,
                text=final_abstain,
                status="ABSTAINED",
                profile=profile,
                reason=pol.reason,
                decision=pol,
            )
        )
        return {"next_step": "__end__"}

    async def _with_guidance(self, run: Run, answer: Answer, state: State) -> Answer:
        question = answer.question_standalone or run.question
        exact = answer.trace is not None and answer.trace.route_path == "direct_lookup"
        if (
            run.release is None
            or isinstance(self.model, ToolModel)
            or answer.contact_guidance is not None
            or not answer_mod.needs_guidance(
                question, answer.status, answer.reason, answer.citations
            )
        ):
            return answer
        if answer.status == "UNAVAILABLE":
            return replace(answer, contact_guidance=ContactGuidance(kind="unknown", units=[]))
        budget = self._budgets[run.run_id]
        try:
            assignments, result = await self.retriever.find_assignments(
                run.release,
                question=question,
                original_question=state.get("subject_question") or run.question,
                user_context=run.user_context,
                state_facts=self._state_facts(state),
                excluded_state_facts=state.get("excluded_state_facts") or (),
                exact_cues=planning.extract_exact_cues(question),
                cited_only=exact,
                as_of=run.as_of,
                event_date=run.submission_date,
                as_of_source=run.as_of_source,
                budget=budget,
                cited=[c.version.version_id for c in answer.citations],
            )
            guidance, checked = await answer_mod.assignment_guidance(
                assignments, run, self.retriever, budget, answer.citations
            )
        except SourceUnavailableError:
            failed = self._source_unavailable({**state, "run": run})
            return replace(
                failed,
                question_standalone=answer.question_standalone,
                trace=answer.trace.model_copy(update={"tool_calls": budget.tool_calls})
                if answer.trace
                else failed.trace,
                text=address_template(failed.text, run.user_context.form_of_address),
            )
        except BudgetExceededError:
            return self._attach_guidance(
                answer, ContactGuidance(kind="unknown", units=[]), False, budget
            )
        policy = result.regulation_resolution if result else None
        text = answer.text
        if policy and guidance.units:
            note = answer_mod.format_assumptions_note(
                policy.used_assumptions, address=run.user_context.form_of_address
            )
            if note and note not in text:
                text += "\n\n" + note
        return self._attach_guidance(
            replace(
                answer,
                text=text,
                claims=answer.claims + checked.claims,
                citations=answer.citations + checked.citations,
            ),
            guidance,
            checked.passed and not (policy and (policy.conflicts or policy.missing_facts)),
            budget,
            result,
        )

    @staticmethod
    def _attach_guidance(
        answer: Answer,
        guidance: ContactGuidance,
        complete: bool,
        budget: Budget,
        result: HybridSearchResult | None = None,
    ) -> Answer:
        trace = answer.trace
        if trace:
            policy = result.regulation_resolution if result else None
            rules = [p.rule_id for p in policy.applied_precedence] if policy else []
            sources = [a.source for a in policy.used_assumptions] if policy else []
            trace = trace.model_copy(
                update={
                    "tool_calls": budget.tool_calls,
                    "budget_exhausted": budget.exhausted_reason,
                    "channels_used": list(dict.fromkeys([*trace.channels_used, "assignments"])),
                    "reasoning_rule_ids": list(dict.fromkeys([*trace.reasoning_rule_ids, *rules])),
                    "used_assumption_sources": list(
                        dict.fromkeys([*trace.used_assumption_sources, *sources])
                    ),
                    "reranker_used": trace.reranker_used or bool(result and result.reranker_used),
                    "reranker_fallback": trace.reranker_fallback
                    or bool(result and result.reranker_fallback),
                    "candidates_by_channel": {
                        **trace.candidates_by_channel,
                        "assignments": budget.assignment_candidates,
                    },
                    "evidence_count": len(
                        answer.evidence_version_ids
                        | {c.version.version_id for c in answer.citations}
                    ),
                }
            )
        return replace(
            answer, contact_guidance=guidance, allow_contact_suggestion=complete, trace=trace
        )

    async def _consume(
        self, run: Run, graph_input: State | Command[Any]
    ) -> AsyncIterator[Stage | ClarificationRequest | Answer]:
        task = asyncio.current_task()
        assert task
        self.active[run.run_id] = task
        resumed: State = {}
        try:
            if self.memories:
                items = await asyncio.to_thread(self.memories.list_items, run.user_context.user_id)
                self._personal[run.run_id] = {item.key: item.value for item in items}
            async for mode, event in self.graph.astream(
                graph_input,
                {"configurable": {"thread_id": str(run.thread_id)}},
                stream_mode=["custom", "updates"],
            ):
                if mode == "custom":
                    if isinstance(event, Answer):
                        if event.text in STATIC_TEMPLATES:
                            event = replace(
                                event,
                                text=address_template(event.text, run.user_context.form_of_address),
                            )
                        yield await self._with_guidance(
                            run,
                            replace(
                                event,
                                as_of=run.as_of,
                                personal_sources=tuple(resumed.get("personal_sources", ())),
                            ),
                            resumed,
                        )
                    elif isinstance(event, str) and event in _STAGES:
                        yield _STAGES[event]
                    else:
                        raise TypeError("Sự kiện không hợp lệ.")
                elif (
                    mode == "updates"
                    and isinstance(event, dict)
                    and ("understand" in event or "await_clarification" in event)
                ):
                    # Guidance uses the same facts and dates as the main search.
                    resumed.update(event.get("understand") or event["await_clarification"])
                    _, event_date, source = self._effective_dates(resumed)
                    run = replace(resumed["run"], submission_date=event_date, as_of_source=source)
                elif mode == "updates" and isinstance(event, dict) and "__interrupt__" in event:
                    interrupts = event["__interrupt__"]
                    if interrupts and isinstance(interrupts[0], Interrupt):
                        payload = interrupts[0].value
                        if isinstance(payload, ClarificationRequest):
                            yield replace(payload, as_of=run.as_of)
        finally:
            self.active.pop(run.run_id, None)
            self._budgets.pop(run.run_id, None)
            self._personal.pop(run.run_id, None)

    async def start_run(self, run: Run) -> AsyncIterator[Stage | ClarificationRequest | Answer]:
        initial = State(
            **_empty_evidence(),
            run=run,
            rewritten=None,
            other=extract_question_applicability(run.question).asking_for_other,
            personal_sources=[],
            subject_question=run.question,
            user_facts={},
            excluded_state_facts=[],
            clarify_replies=[],
            clarify_event_date=None,
            preserve_as_of=False,
            pending_clarification=None,
            draft=None,
            channels_used=[],
            allowlist_version=None,
            fulltext_variant=None,
            reranker_used=False,
            reranker_fallback=False,
            candidates_by_channel={},
            fused_unit_count=0,
            tried_targets=[],
            exact_verbatim=False,
            next_step="__end__",
        )
        async for event in self._consume(run, initial):
            yield event

    async def resume_run(
        self, run: Run, reply: str
    ) -> AsyncIterator[Stage | ClarificationRequest | Answer]:
        cmd: Command[Any] = Command(
            resume={
                "reply": reply,
                "request_id": run.request_id,
                "user_context": run.user_context,
                "release": run.release,
            }
        )
        async for event in self._consume(run, cmd):
            yield event

    async def has_pending_clarification(self, thread_id: UUID, run_id: UUID) -> bool:
        try:
            snapshot = await self.checkpointer.aget_tuple(
                {"configurable": {"thread_id": str(thread_id)}}
            )
        except (InvalidTag, ValueError):
            return False
        if snapshot is None or not snapshot.pending_writes:
            return False
        has_interrupt = any(channel == "__interrupt__" for _, channel, _ in snapshot.pending_writes)
        if not has_interrupt:
            return False
        values = snapshot.checkpoint.get("channel_values") or {}
        pending = values.get("pending_clarification")
        return isinstance(pending, dict) and pending.get("run_id") == str(run_id)

    def cancel_run(self, run_id: UUID) -> None:
        if task := self.active.pop(run_id, None):
            task.cancel()
