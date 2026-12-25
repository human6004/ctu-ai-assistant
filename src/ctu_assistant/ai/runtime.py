"""LangGraph runtime coordinating Router, read-only Retrieval, H1 Verifier, and Budget."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Mapping
from dataclasses import replace
from typing import Any, Literal, TypedDict
from uuid import UUID

from langgraph.config import get_stream_writer
from langgraph.graph import END, START, StateGraph
from neo4j import Driver

from ctu_assistant.models import ChatModelPort, EmbeddingPort

from . import answer as answer_mod
from . import planning
from .public import Answer, Run, Stage
from .retrieval import (
    Budget,
    BudgetExceededError,
    EvidenceItem,
    Retriever,
    SourceUnavailableError,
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
    generated_draft: answer_mod.GeneratedDraft
    exact_verbatim: bool
    feedback: str | None
    retry_generate: bool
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
        return "retrieve_vector"
    return "respond_fixed"


def route_after_retrieve_exact(state: State) -> Literal["verify_legal", "respond_fixed"]:
    return "respond_fixed" if "fixed" in state else "verify_legal"


def route_after_retrieve_vector(state: State) -> Literal["generate_legal", "respond_fixed"]:
    return "respond_fixed" if "fixed" in state else "generate_legal"


def route_after_generate_legal(state: State) -> Literal["verify_legal", "respond_fixed"]:
    return "respond_fixed" if "fixed" in state else "verify_legal"


def route_after_verify_legal(state: State) -> Literal["generate_legal", "__end__"]:
    return "generate_legal" if state.get("retry_generate") else "__end__"


class Runtime:
    explicit_as_of = staticmethod(planning.explicit_as_of)

    def __init__(
        self,
        model: ChatModelPort | None,
        *,
        embeddings: EmbeddingPort | None = None,
        graphs: Mapping[str, Driver] | None = None,
        model_timeout: float = DEFAULT_MODEL_TIMEOUT,
    ):
        if model_timeout <= 0:
            raise ValueError("Thời gian chờ mô hình phải lớn hơn 0.")
        self.active: dict[UUID, asyncio.Task[Any]] = {}
        self.model = model
        self.retriever = Retriever(graphs, embeddings)
        self.model_timeout = model_timeout

        graph = StateGraph(State)
        graph.add_node("understand", self.understand)
        graph.add_node("respond_fixed", self.respond_fixed)
        graph.add_node("generate_meta", self.generate_meta)
        graph.add_node("verify_meta", self.verify_meta)
        graph.add_node("retrieve_exact", self.retrieve_exact)
        graph.add_node("retrieve_vector", self.retrieve_vector)
        graph.add_node("generate_legal", self.generate_legal)
        graph.add_node("verify_legal", self.verify_legal)

        graph.add_edge(START, "understand")
        graph.add_conditional_edges(
            "understand",
            route_after_understand,
            {
                "generate_meta": "generate_meta",
                "retrieve_exact": "retrieve_exact",
                "retrieve_vector": "retrieve_vector",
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
            "retrieve_vector",
            route_after_retrieve_vector,
            {"generate_legal": "generate_legal", "respond_fixed": "respond_fixed"},
        )
        graph.add_conditional_edges(
            "generate_legal",
            route_after_generate_legal,
            {"verify_legal": "verify_legal", "respond_fixed": "respond_fixed"},
        )
        graph.add_conditional_edges(
            "verify_legal",
            route_after_verify_legal,
            {"generate_legal": "generate_legal", "__end__": END},
        )
        self.graph = graph.compile()

    async def understand(self, state: State) -> State:
        get_stream_writer()("understanding")
        run = state["run"]
        budget = Budget(deadline_seconds=self.model_timeout)
        decision = await planning.route_question(
            run.question,
            has_release=run.release is not None,
            model=self.model,
            budget=budget,
            model_timeout=self.model_timeout,
        )
        return {"route": decision.path, "decision": decision, "budget": budget}

    async def respond_fixed(self, state: State) -> State:
        if "fixed" in state:
            answer = state["fixed"]
        else:
            profile = self.model.profile if self.model else TEMPLATES
            answer = {
                "no_source": Answer(NO_SOURCE, "UNAVAILABLE", TEMPLATES, "source_unavailable"),
                "out_of_scope": Answer(OUTSIDE, "ABSTAINED", TEMPLATES, "out_of_scope"),
                "needs_planner": Answer(NEEDS_PLANNER, "ABSTAINED", TEMPLATES, "needs_planner"),
                "model_unavailable": Answer(
                    UNAVAILABLE_MODEL, "UNAVAILABLE", profile, "model_unavailable"
                ),
            }[state["route"]]
        get_stream_writer()(answer)
        return {}

    async def generate_meta(self, state: State) -> State:
        get_stream_writer()("generating")
        if self.model is None:
            return {"draft": INTRO}
        try:
            budget = state["budget"]
            budget.consume_model(state["run"].question)
            async with asyncio.timeout(budget.remaining_seconds()):
                return {"draft": await self.model.generate(state["run"].question, max_tokens=256)}
        except asyncio.CancelledError:
            raise
        except Exception:  # noqa: BLE001 - isolate model failures into UNAVAILABLE
            return {"draft": None}

    async def verify_meta(self, state: State) -> State:
        write = get_stream_writer()
        write("verifying")
        allowed = Answer(INTRO, "ANSWERED", self.model.profile if self.model else TEMPLATES)
        if state["draft"] != allowed.text:
            missing = state["draft"] is None
            allowed = Answer(
                UNAVAILABLE_MODEL if missing else UNVERIFIED,
                "UNAVAILABLE",
                allowed.model_profile,
                "model_unavailable" if missing else "verification_failed",
            )
        write(allowed)
        return {}

    async def retrieve_exact(self, state: State) -> State:
        write = get_stream_writer()
        write("retrieving")
        run = state["run"]
        release = run.release
        if release is None:
            return {"fixed": Answer(NO_SOURCE, "UNAVAILABLE", TEMPLATES, "source_unavailable")}
        decision = state["decision"]
        doc_number = decision.classification.slots.document_number
        if not doc_number or len(doc_number) > 128 or not decision.unit_labels:
            return {"fixed": Answer(INSUFFICIENT, "ABSTAINED", TEMPLATES, "insufficient_evidence")}
        try:
            evidences = await self.retriever.exact_lookup(
                release,
                document_number=doc_number,
                unit_labels=decision.unit_labels,
                as_of=run.as_of,
                budget=state["budget"],
            )
        except SourceUnavailableError:
            return {"fixed": Answer(NO_SOURCE, "UNAVAILABLE", TEMPLATES, "source_unavailable")}
        except BudgetExceededError:
            return {"fixed": Answer(INSUFFICIENT, "ABSTAINED", TEMPLATES, "insufficient_evidence")}

        write("checking_validity")
        if len(evidences) != 1:
            return {"fixed": Answer(INSUFFICIENT, "ABSTAINED", TEMPLATES, "insufficient_evidence")}
        return {
            "evidences": evidences,
            "generated_draft": answer_mod.build_exact_draft(evidences[0]),
            "exact_verbatim": True,
        }

    async def retrieve_vector(self, state: State) -> State:
        write = get_stream_writer()
        write("retrieving")
        run = state["run"]
        release = run.release
        if release is None:
            return {"fixed": Answer(NO_SOURCE, "UNAVAILABLE", TEMPLATES, "source_unavailable")}
        try:
            evidences = await self.retriever.vector_search(
                release,
                query=run.question,
                as_of=run.as_of,
                budget=state["budget"],
            )
        except SourceUnavailableError:
            return {"fixed": Answer(NO_SOURCE, "UNAVAILABLE", TEMPLATES, "source_unavailable")}
        except BudgetExceededError:
            return {"fixed": Answer(INSUFFICIENT, "ABSTAINED", TEMPLATES, "insufficient_evidence")}

        write("checking_validity")
        if not evidences:
            return {"fixed": Answer(INSUFFICIENT, "ABSTAINED", TEMPLATES, "insufficient_evidence")}
        return {"evidences": evidences, "exact_verbatim": False}

    async def generate_legal(self, state: State) -> State:
        get_stream_writer()("generating")
        if self.model is None:
            return {
                "fixed": Answer(UNAVAILABLE_MODEL, "UNAVAILABLE", TEMPLATES, "model_unavailable")
            }
        try:
            draft = await answer_mod.generate_short_draft(
                state["run"].question,
                state["evidences"],
                as_of=state["run"].as_of,
                model=self.model,
                budget=state["budget"],
                model_timeout=self.model_timeout,
                feedback=state.get("feedback"),
            )
        except answer_mod.GeneratorUnavailableError:
            return {
                "fixed": Answer(
                    UNAVAILABLE_MODEL, "UNAVAILABLE", self.model.profile, "model_unavailable"
                )
            }
        return {"generated_draft": draft, "retry_generate": False}

    async def verify_legal(self, state: State) -> State:
        write = get_stream_writer()
        write("verifying")
        run = state["run"]
        release = run.release
        assert release is not None
        budget = state["budget"]
        exact_verbatim = state.get("exact_verbatim", False)
        profile = (
            answer_mod.EXACT_PROFILE
            if exact_verbatim
            else (self.model.profile if self.model else TEMPLATES)
        )
        try:
            result = await answer_mod.verify_draft(
                state["generated_draft"],
                release=release,
                as_of=run.as_of,
                evidences=state["evidences"],
                retriever=self.retriever,
                model=self.model,
                budget=budget,
                model_timeout=self.model_timeout,
                exact_verbatim=exact_verbatim,
            )
        except SourceUnavailableError:
            write(Answer(NO_SOURCE, "UNAVAILABLE", TEMPLATES, "source_unavailable"))
            return {"retry_generate": False}
        except answer_mod.VerifierUnavailableError:
            write(Answer(UNAVAILABLE_MODEL, "UNAVAILABLE", profile, "model_unavailable"))
            return {"retry_generate": False}
        except BudgetExceededError:
            write(Answer(INSUFFICIENT, "ABSTAINED", profile, "insufficient_evidence"))
            return {"retry_generate": False}

        if result.passed:
            write(
                Answer(
                    result.text,
                    "ANSWERED",
                    profile,
                    None,
                    claims=result.claims,
                    citations=result.citations,
                )
            )
            return {"retry_generate": False}

        if (
            not exact_verbatim
            and budget.regenerations < budget.max_regenerations
            and budget.model_calls + 2 <= budget.max_model_calls
        ):
            budget.regenerations += 1
            return {"feedback": result.failure_reason, "retry_generate": True}

        write(Answer(INSUFFICIENT, "ABSTAINED", profile, "insufficient_evidence"))
        return {"retry_generate": False}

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
