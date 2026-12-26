"""LangGraph runtime coordinating Router, 4-channel Retrieval, Decision Policy, H1 Verifier, and Budget."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Mapping, Sequence
from dataclasses import replace
from typing import Any, Literal, TypedDict
from uuid import UUID

from langgraph.config import get_stream_writer
from langgraph.graph import END, START, StateGraph
from neo4j import Driver

from ctu_assistant.models import ChatModelPort, EmbeddingPort, RerankerPort

from . import answer as answer_mod
from . import planning
from .public import Answer, Citation, PolicyAction, Run, RunTrace, Stage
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
    TEMPORAL_RULES_VERSION,
    ClaimSignal,
    Decision,
    PolicySignals,
    SourceGap,
    decide,
)

INTRO = (
    "Xin chào Anh/Chị! Trợ lý AI của Đại học Cần Thơ hỗ trợ cán bộ, giảng viên "
    "tra cứu văn bản và quy trình nghiệp vụ của trường.\n\n"
    "Hiện nguồn văn bản chưa sẵn sàng nên Trợ lý chỉ có thể giới thiệu phạm vi hỗ trợ."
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
    INTRO,
    NO_SOURCE,
    UNAVAILABLE_MODEL,
    UNVERIFIED,
    INSUFFICIENT,
    NEEDS_PLANNER,
)


class State(TypedDict, total=False):
    run: Run
    budget: Budget
    draft: str | None
    route: planning.RoutePath
    decision: planning.RouteDecision
    evidences: list[EvidenceItem]
    external_refs: list[ExternalRef]
    resolutions: list[ResolvedUnitEvidence]
    required_companions: dict[str, tuple[str, ...]]
    channels_used: list[str]
    candidates_by_channel: dict[str, int]
    fused_unit_count: int
    allowlist_version: str | None
    fulltext_variant: str | None
    reranker_used: bool
    reranker_fallback: bool
    tried_targets: list[str]
    pending_target: str | None
    generated_draft: answer_mod.GeneratedDraft
    last_verified: answer_mod.VerifiedResult | None
    exact_verbatim: bool
    feedback: str | None
    next_step: Literal["generate_legal", "retrieve_targeted", "__end__"]
    after_targeted: Literal["generate_legal", "verify_legal", "respond_fixed"]
    fixed: Answer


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
    if path == "meta":
        return "generate_meta"
    if path == "direct_lookup":
        return "retrieve_exact"
    if path == "direct_retrieval":
        return "retrieve_hybrid"
    return "respond_fixed"


def route_after_retrieve_exact(state: State) -> Literal["verify_legal", "respond_fixed"]:
    return "respond_fixed" if "fixed" in state else "verify_legal"


def route_after_retrieve_hybrid(state: State) -> Literal["generate_legal", "respond_fixed"]:
    return "respond_fixed" if "fixed" in state else "generate_legal"


def route_after_retrieve_targeted(
    state: State,
) -> Literal["generate_legal", "verify_legal", "respond_fixed"]:
    if "fixed" in state:
        return "respond_fixed"
    return state.get("after_targeted", "generate_legal")


def route_after_generate_legal(state: State) -> Literal["verify_legal", "respond_fixed"]:
    return "respond_fixed" if "fixed" in state else "verify_legal"


def route_after_verify_legal(
    state: State,
) -> Literal["generate_legal", "retrieve_targeted", "__end__"]:
    return state.get("next_step", "__end__")


def _relevant_external_refs(
    question: str,
    evidences: list[EvidenceItem],
    draft: answer_mod.GeneratedDraft,
    external_refs: list[ExternalRef],
) -> list[ExternalRef]:
    """Scope external references to cited claims, top evidence, or explicit target/question matches."""
    if not external_refs:
        return []
    cited_versions = {ref for claim in draft.claims for ref in claim.evidence_refs}
    top_unit = evidences[0].unit_id if evidences else None
    targets = [
        (gap.retrieval_target or "").casefold() for gap in draft.gaps if gap.retrieval_target
    ]
    gap_reasons = {gap.source_gap for gap in draft.gaps if gap.source_gap}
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
            "Văn bản được dẫn chiếu chưa có trong Graph Release hiện hành. "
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
        return address_template(
            "Một số nội dung liên quan trong câu hỏi chưa đủ căn cứ để kết luận. "
            "Trợ lý không suy diễn phần còn thiếu; Anh/Chị vui lòng kiểm tra bản chính thức "
            "hoặc liên hệ đơn vị phụ trách để được hướng dẫn.",
            address,
        )
    return address_template(INSUFFICIENT, address)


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
    ):
        if model_timeout <= 0:
            raise ValueError("Thời gian chờ mô hình phải lớn hơn 0.")
        self.active: dict[UUID, asyncio.Task[Any]] = {}
        self.model = model
        self.retrieval_config = retrieval_config or RetrievalConfig()
        self.budget_config = budget_config or BudgetConfig()
        self.retriever = Retriever(
            graphs, embeddings, reranker=reranker, config=self.retrieval_config
        )
        self.model_timeout = model_timeout

        graph = StateGraph(State)
        graph.add_node("understand", self.understand)
        graph.add_node("respond_fixed", self.respond_fixed)
        graph.add_node("generate_meta", self.generate_meta)
        graph.add_node("verify_meta", self.verify_meta)
        graph.add_node("retrieve_exact", self.retrieve_exact)
        graph.add_node("retrieve_hybrid", self.retrieve_hybrid)
        graph.add_node("retrieve_targeted", self.retrieve_targeted)
        graph.add_node("generate_legal", self.generate_legal)
        graph.add_node("verify_legal", self.verify_legal)

        graph.add_edge(START, "understand")
        graph.add_conditional_edges(
            "understand",
            route_after_understand,
            {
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
            {"verify_legal": "verify_legal", "respond_fixed": "respond_fixed"},
        )
        graph.add_conditional_edges(
            "retrieve_hybrid",
            route_after_retrieve_hybrid,
            {"generate_legal": "generate_legal", "respond_fixed": "respond_fixed"},
        )
        graph.add_conditional_edges(
            "retrieve_targeted",
            route_after_retrieve_targeted,
            {
                "generate_legal": "generate_legal",
                "verify_legal": "verify_legal",
                "respond_fixed": "respond_fixed",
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
                "__end__": END,
            },
        )
        self.graph = graph.compile()

    def _trace(self, state: State) -> RunTrace:
        budget = state.get("budget")
        run = state.get("run")
        return RunTrace(
            route_path=state.get("route"),
            as_of_source=run.as_of_source if run else None,
            temporal_rules_version=TEMPORAL_RULES_VERSION,
            channels_used=list(state.get("channels_used", ())),
            allowlist_version=state.get("allowlist_version"),
            fulltext_variant=state.get("fulltext_variant"),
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
        return Answer(
            text=text,
            status=status,
            model_profile=profile,
            reason=reason,
            claims=claims,
            citations=citations,
            policy_version=version,
            policy_action=action,
            trace=self._trace(state),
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

    async def _clarify_missing_temporal_fact(
        self,
        state: State,
        item: ResolvedUnitEvidence,
        *,
        profile: str,
    ) -> Answer:
        run = state["run"]
        release = run.release
        budget = state["budget"]
        req = item.resolution.missing_fact
        assert req is not None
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
            )
        )
        if pol.action == "CLARIFY":
            try:
                budget.consume_clarification()
            except BudgetExceededError:
                return self._insufficient(state, profile=profile)
        if release is None or not item.companions:
            return self._source_unavailable(state)
        try:
            checked = await answer_mod.verify_draft(
                answer_mod.build_exact_draft(item.companions),
                release=release,
                as_of=run.as_of,
                event_date=run.submission_date,
                as_of_source=run.as_of_source,
                evidences=item.companions,
                retriever=self.retriever,
                model=self.model,
                budget=budget,
                model_timeout=self.model_timeout,
                exact_verbatim=True,
            )
        except SourceUnavailableError:
            return self._source_unavailable(state)
        except BudgetExceededError:
            return self._insufficient(state, profile=profile)
        if not checked.passed:
            return self._insufficient(state, profile=profile)
        citations = checked.citations

        text = "\n".join(item.system_notes) if item.system_notes else INSUFFICIENT
        return self._with_policy(
            state,
            text=text,
            status="ABSTAINED",
            profile=profile,
            reason=pol.reason,
            decision=pol,
            citations=citations,
        )

    async def understand(self, state: State) -> State:
        get_stream_writer()("understanding")
        run = state["run"]
        budget = self.budget_config.create(deadline_seconds=self.model_timeout)
        decision = await planning.route_question(
            run.question,
            has_release=run.release is not None,
            model=self.model,
            budget=budget,
            model_timeout=self.model_timeout,
        )
        return {
            "route": decision.path,
            "decision": decision,
            "budget": budget,
            "evidences": [],
            "external_refs": [],
            "resolutions": [],
            "required_companions": {},
            "channels_used": [],
            "candidates_by_channel": {},
            "fused_unit_count": 0,
            "tried_targets": [],
        }

    async def respond_fixed(self, state: State) -> State:
        if "fixed" in state:
            answer = state["fixed"]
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
        if self.model is None:
            return {"draft": INTRO}
        try:
            budget = state["budget"]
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
                text=INTRO,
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
        try:
            lookup = await self.retriever.exact_lookup(
                release,
                document_number=doc_number,
                unit_labels=decision.unit_labels,
                as_of=run.as_of,
                event_date=run.submission_date,
                as_of_source=run.as_of_source,
                budget=state["budget"],
            )
        except SourceUnavailableError:
            return {"fixed": self._source_unavailable(state)}
        except BudgetExceededError:
            return {"fixed": self._insufficient(state, profile=TEMPLATES)}

        write("checking_validity")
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
                return {
                    **state_view,
                    "fixed": await self._clarify_missing_temporal_fact(
                        state_view, item, profile=TEMPLATES
                    ),
                }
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
        evidences = merge_evidences([*state.get("evidences", []), *res.evidences])
        external_refs = _merge_external_refs(state.get("external_refs", []), res.external_refs)
        resolutions = _merge_resolutions(state.get("resolutions", []), res.resolutions)
        req_comp = dict(state.get("required_companions", {}))
        for vid, companions in res.required_companions.items():
            req_comp[vid] = tuple(dict.fromkeys((*req_comp.get(vid, ()), *companions)))
        return State(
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

    async def retrieve_hybrid(self, state: State) -> State:
        write = get_stream_writer()
        write("retrieving")
        run = state["run"]
        release = run.release
        if release is None:
            return {"fixed": self._source_unavailable(state)}
        doc_numbers, unit_labels = planning.extract_exact_cues(run.question)
        slots = state["decision"].classification.slots
        if slots.document_number and slots.document_number not in doc_numbers:
            doc_numbers = (*doc_numbers, slots.document_number)
        try:
            res = await self.retriever.hybrid_search(
                release,
                query=run.question,
                as_of=run.as_of,
                event_date=run.submission_date,
                as_of_source=run.as_of_source,
                budget=state["budget"],
                document_numbers=doc_numbers,
                unit_labels=unit_labels,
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
            return {
                **updates,
                "fixed": await self._clarify_missing_temporal_fact(
                    merged_state, primary_clarify, profile=TEMPLATES
                ),
            }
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
            if clarify_item is not None:
                return {
                    **updates,
                    "fixed": await self._clarify_missing_temporal_fact(
                        merged_state, clarify_item, profile=TEMPLATES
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
        try:
            state["budget"].consume_iteration()
            res = await self.retriever.targeted_retrieve(
                release,
                target=target,
                seed_unit_ids=[ev.unit_id for ev in state.get("evidences", ())],
                as_of=run.as_of,
                event_date=run.submission_date,
                as_of_source=run.as_of_source,
                budget=state["budget"],
                document_numbers=doc_numbers,
                unit_labels=unit_labels,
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
        old_ev_count = len(state.get("evidences", ()))
        old_ref_count = len(state.get("external_refs", ()))
        updates = self._record_search_result(state, res)
        found_new = (
            len(updates.get("evidences", ())) > old_ev_count
            or len(updates.get("external_refs", ())) > old_ref_count
        )
        return {
            **updates,
            "tried_targets": tried,
            "pending_target": None,
            "feedback": None,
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
        try:
            draft = await answer_mod.generate_short_draft(
                state["run"].question,
                state["evidences"],
                as_of=state["run"].as_of,
                event_date=state["run"].submission_date,
                model=self.model,
                budget=state["budget"],
                model_timeout=self.model_timeout,
                feedback=state.get("feedback"),
                external_refs=state.get("external_refs", ()),
            )
        except BudgetExceededError:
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
        return {"generated_draft": draft, "last_verified": None, "next_step": "__end__"}

    async def verify_legal(self, state: State) -> State:
        write = get_stream_writer()
        cached = state.get("last_verified")
        if cached is None:
            write("verifying")
        run = state["run"]
        release = run.release
        assert release is not None
        budget = state["budget"]
        draft = state["generated_draft"]
        exact_verbatim = state.get("exact_verbatim", False)
        profile = (
            answer_mod.EXACT_PROFILE
            if exact_verbatim
            else (self.model.profile if self.model else TEMPLATES)
        )
        if cached is not None:
            result = cached
        else:
            try:
                result = await answer_mod.verify_draft(
                    draft,
                    release=release,
                    as_of=run.as_of,
                    event_date=run.submission_date,
                    as_of_source=run.as_of_source,
                    evidences=state["evidences"],
                    retriever=self.retriever,
                    model=self.model,
                    budget=budget,
                    model_timeout=self.model_timeout,
                    exact_verbatim=exact_verbatim,
                    required_companions=state.get("required_companions"),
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
                write(self._insufficient(state, profile=profile))
                return {"next_step": "__end__"}

        # Any asserted claim failing H1 rejects the entire draft (no faulty claim ever leaks).
        if not result.passed:
            if (
                not exact_verbatim
                and budget.regenerations < budget.max_regenerations
                and budget.model_calls + 2 <= budget.max_model_calls
            ):
                try:
                    budget.consume_regeneration()
                except BudgetExceededError:
                    write(self._insufficient(state, profile=profile))
                    return {"next_step": "__end__"}
                return {"feedback": result.failure_reason, "next_step": "generate_legal"}
            if not exact_verbatim:
                if budget.regenerations >= budget.max_regenerations:
                    budget.mark_exhausted("max_regenerations")
                elif budget.model_calls + 2 > budget.max_model_calls:
                    budget.mark_exhausted("max_model_calls")
            write(self._insufficient(state, profile=profile))
            return {"next_step": "__end__"}

        # All asserted claims passed H1. Evaluate Decision Policy over verified claims + declared gaps.
        relevant_refs = _relevant_external_refs(
            run.question,
            state.get("evidences", []),
            draft,
            state.get("external_refs", []),
        )
        tried = set(state.get("tried_targets", ()))
        gap_signals: list[ClaimSignal] = []
        for idx, gap in enumerate(draft.gaps, start=1):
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

        unresolved_temporal = _matching_unresolved_temporal(
            state.get("resolutions", []), draft.gaps
        )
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

        all_signals = (*result.claim_signals, *gap_signals, *temporal_signals)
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
                write(
                    await self._clarify_missing_temporal_fact(state, clarify_item, profile=profile)
                )
                return {"next_step": "__end__"}

        if pol.action == "RETRIEVE_MORE" and pol.retrieval_target:
            return {
                "pending_target": pol.retrieval_target,
                "last_verified": result,
                "next_step": "retrieve_targeted",
            }

        if pol.action == "ANSWER":
            cited_notes = _cited_temporal_notes(state.get("resolutions", []), result.citations)
            final_text = (
                f"{result.text}\n\n" + "\n".join(cited_notes) if cited_notes else result.text
            )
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

        address = run.user_context.form_of_address
        unknown_notes = list(
            dict.fromkeys(
                note
                for item in unresolved_temporal
                if item.resolution.status == "UNKNOWN"
                for note in item.system_notes
            )
        )
        note = (
            "\n".join(unknown_notes)
            if unknown_notes and not relevant_refs
            else _build_gap_note(
                pol.reason,
                relevant_refs,
                partial=(pol.action == "PARTIAL"),
                address=address,
            )
        )

        if pol.action == "PARTIAL":
            allowed_ids = set(pol.supported_claims)
            kept_claims = tuple(c for c in result.claims if c.claim_id in allowed_ids)
            kept_citations = tuple(c for c in result.citations if c.claim_id in allowed_ids)
            cited_notes = _cited_temporal_notes(state.get("resolutions", []), kept_citations)
            body = "\n".join(c.text for c in kept_claims)
            extra = [*cited_notes, note] if note else cited_notes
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

        write(
            self._with_policy(
                state,
                text=note,
                status="ABSTAINED",
                profile=profile,
                reason=pol.reason,
                decision=pol,
            )
        )
        return {"next_step": "__end__"}

    async def start_run(self, run: Run) -> AsyncIterator[Stage | Answer]:
        task = asyncio.current_task()
        assert task
        self.active[run.run_id] = task
        try:
            async for event in self.graph.astream(
                State(run=run),
                {"configurable": {"thread_id": str(run.thread_id)}},
                stream_mode="custom",
            ):
                if isinstance(event, dict):
                    raise TypeError("Sự kiện không hợp lệ.")
                if isinstance(event, Answer) and event.text in STATIC_TEMPLATES:
                    event = replace(
                        event, text=address_template(event.text, run.user_context.form_of_address)
                    )
                yield event
        finally:
            self.active.pop(run.run_id, None)

    def cancel_run(self, run_id: UUID) -> None:
        if task := self.active.pop(run_id, None):
            task.cancel()
