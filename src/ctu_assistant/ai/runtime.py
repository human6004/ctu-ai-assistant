import asyncio
import re
import unicodedata
from collections.abc import AsyncIterator
from dataclasses import replace
from typing import Any, Literal, TypedDict
from uuid import UUID

from langgraph.config import get_stream_writer
from langgraph.graph import END, START, StateGraph

from ctu_assistant.models import ChatModelPort

from .public import Answer, Run, Stage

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
TEMPLATES = "ctu-templates-v1"
DEFAULT_MODEL_TIMEOUT = 30.0
UNAVAILABLE_MODEL = "Mô hình tạm thời không khả dụng. Anh/Chị vui lòng thử lại sau."
UNVERIFIED = "Trợ lý chưa thể xác minh câu trả lời. Anh/Chị vui lòng thử lại sau."
META = re.compile(
    r"(?:(?:xin )?chào|hi|hello)(?: (?:bạn|trợ lý|ctu|ctu ai assistant))?(?: nhé| ạ)?"
    r"|(?:(?:xin )?chào(?: bạn)?[,! ]+)?(?:bạn|trợ lý|ctu ai assistant|bạn ơi) "
    r"(?:là ai|(?:có thể )?(?:làm|hỗ trợ|giúp)(?: tôi| mình)?(?: được)? "
    r"(?:những )?gì(?: cho (?:tôi|mình))?(?: hôm nay)?|có (?:những )?(?:khả năng|chức năng) gì)"
    r"|(?:hãy )?giới thiệu (?:về )?(?:bạn|bản thân|khả năng của bạn|trợ lý|ctu ai assistant)"
)
OUT_OF_SCOPE = re.compile(
    r"\b(?:(?:hôm nay |ngày mai |dự báo |xem )?thời tiết"
    r"|(?:viết|làm|sáng tác) (?:một )?(?:bài thơ|thơ|bài hát)"
    r"|(?:cách|công thức) nấu|kết quả bóng đá|kể (?:một )?truyện cười|giá vàng|viết code)\b"
)


class State(TypedDict, total=False):
    run: Run
    draft: str | None
    route: Literal["meta", "outside", "source"]


async def understand(state: State) -> State:
    get_stream_writer()("understanding")
    question = unicodedata.normalize("NFC", state["run"].question.casefold())
    text = " ".join(question.split()).rstrip(" ?!.…")
    if META.fullmatch(text):
        return {"route": "meta"}
    if OUT_OF_SCOPE.search(text) and not re.search(
        r"\b(quy định|quy chế|điều|luật|thủ tục|hồ sơ|quy trình|công tác|ctu)\b", text
    ):
        return {"route": "outside"}
    return {"route": "source"}


def address_template(text: str, address: str) -> str:
    """Render approved templates only, never source text or a model draft."""
    if address == "Trung tính":
        return (
            text.replace("Xin chào Anh/Chị!", "Xin chào!")
            .replace("Anh/Chị có thể", "Có thể")
            .replace("Anh/Chị vui lòng", "Vui lòng")
        )
    return text.replace("Anh/Chị", address)


def route_of(state: State) -> Literal["meta", "outside", "source"]:
    return state["route"]


async def respond_fixed(state: State) -> State:
    answer = {
        "source": Answer(NO_SOURCE, "UNAVAILABLE", TEMPLATES, "source_unavailable"),
        "outside": Answer(OUTSIDE, "ABSTAINED", TEMPLATES, "out_of_scope"),
    }[state["route"]]
    get_stream_writer()(answer)
    return {}


class Runtime:
    def __init__(
        self, model: ChatModelPort | None, *, model_timeout: float = DEFAULT_MODEL_TIMEOUT
    ):
        if model_timeout <= 0:
            raise ValueError("Thời gian chờ mô hình phải lớn hơn 0.")
        self.active: dict[UUID, asyncio.Task[Any]] = {}
        self.model = model
        self.model_timeout = model_timeout
        graph = StateGraph(State)
        graph.add_node("understand", understand)
        graph.add_node("respond_fixed", respond_fixed)
        graph.add_node("generate", self.generate)
        graph.add_node("verify", self.verify)
        graph.add_edge(START, "understand")
        graph.add_conditional_edges(
            "understand",
            route_of,
            {"meta": "generate", "source": "respond_fixed", "outside": "respond_fixed"},
        )
        graph.add_edge("respond_fixed", END)
        graph.add_edge("generate", "verify")
        graph.add_edge("verify", END)
        self.graph = graph.compile()

    async def generate(self, state: State) -> State:
        get_stream_writer()("generating")
        if self.model is None:
            return {"draft": INTRO}
        try:
            async with asyncio.timeout(self.model_timeout):
                return {"draft": await self.model.generate(state["run"].question, max_tokens=256)}
        except asyncio.CancelledError:
            raise
        except Exception:  # noqa: BLE001 - isolate model failures into UNAVAILABLE
            return {"draft": None}

    async def verify(self, state: State) -> State:
        write = get_stream_writer()
        write("verifying")
        # Without a release the entire text must match the template for this route.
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
                if isinstance(event, Answer) and event.text in (
                    INTRO,
                    NO_SOURCE,
                    UNAVAILABLE_MODEL,
                    UNVERIFIED,
                ):
                    event = replace(
                        event, text=address_template(event.text, run.user_context.form_of_address)
                    )
                yield event
        finally:
            self.active.pop(run.run_id, None)

    def cancel_run(self, run_id: UUID) -> None:
        if task := self.active.pop(run_id, None):
            task.cancel()
