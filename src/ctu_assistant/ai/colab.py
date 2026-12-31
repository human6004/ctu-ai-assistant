"""Optional terminal-only ToolModel. No Colab dependencies on the application host."""

import asyncio
import json
import os
import re
import sys
from collections.abc import Callable, Sequence
from datetime import date, datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

import psycopg
from psycopg.rows import dict_row

from ctu_assistant import endpoints, files, ingestion, registry
from ctu_assistant.graph.control import graph_driver
from ctu_assistant.models import ChatMessage, EmbeddingProfile

from . import agent
from .answer import VerificationReport
from .public import Answer, GraphRelease, PreviousTurn, Run, UserContext
from .runtime import Runtime


def native(text: str) -> dict[str, Any]:
    # Only decode the documented Qwen envelope. Never infer or repair an action.
    m = re.fullmatch(r"\s*<tool_call>\s*(.*?)\s*</tool_call>\s*", text, re.DOTALL)
    if not m:
        raise ValueError("Expected one Qwen tool call")
    call = json.loads(m[1], object_pairs_hook=files.unique_fields)
    if (
        not isinstance(call, dict)
        or set(call) != {"name", "arguments"}
        or not isinstance(call["arguments"], dict)
    ):
        raise ValueError("Unexpected function shape")
    fn = {
        "name": call["name"],
        "arguments": json.dumps(call["arguments"], ensure_ascii=False, allow_nan=False),
    }
    return {
        "role": "assistant",
        "content": "",
        "tool_calls": [{"type": "function", "function": fn}],
    }


class Colab:
    def __init__(
        self,
        profile: str,
        release: UUID,
        inputs: Sequence[str],
        exchange: Callable[[dict[str, Any]], str],
    ) -> None:
        self.profile = profile
        self.release = release
        self.inputs = frozenset(inputs)
        self.exchange = exchange

    def allowed(self, release_id: UUID | None, *inputs: str) -> bool:
        return release_id == self.release and bool(inputs) and all(x in self.inputs for x in inputs)

    async def complete(
        self, messages: list[dict[str, Any]], max_tokens: int, **options: Any
    ) -> dict[str, Any]:
        tools = options.get("tools")
        if options.get("tool_choice") != "required" or not tools:
            raise ValueError("Expected a required tool")
        raw = await asyncio.to_thread(
            self.exchange,
            {
                "task": "agent",
                "messages": messages,
                "tools": tools,
                "tool_choice": "required",
                "limit": max_tokens,
            },
        )
        msg = native(raw)
        name, _ = agent.action(msg)
        if name not in {t["function"]["name"] for t in tools}:
            raise ValueError("Tool not offered")
        return msg

    async def structured(
        self, task: str, messages: Sequence[ChatMessage], schema: dict[str, Any], *, max_tokens: int
    ) -> object:
        output: type[VerificationReport | ingestion.Suggestion]
        if task == "document":
            output = ingestion.Suggestion
        elif task == "verifier":
            output = VerificationReport
        else:
            raise ValueError("Unsupported task")
        if schema != (ingestion.schema() if task == "document" else output.model_json_schema()):
            raise ValueError("Unsupported task")
        raw = await asyncio.to_thread(
            self.exchange,
            {
                "task": task,
                "messages": [m.model_dump() for m in messages],
                "schema": schema,
                "limit": min(max_tokens, 512),
            },
        )
        output.model_validate(json.loads(raw, object_pairs_hook=files.unique_fields))
        return raw


def public_inputs() -> list[str]:
    inputs = json.loads(os.getenv("AI_PUBLIC_INPUTS") or "[]")
    if (
        not isinstance(inputs, list)
        or not inputs
        or not all(isinstance(q, str) and q.strip() for q in inputs)
    ):
        raise ValueError("Missing public inputs")
    if urlsplit(os.environ["EMBEDDING_BASE_URL"]).hostname not in {
        "localhost",
        "127.0.0.1",
        "::1",
        "host.docker.internal",
    }:
        raise ValueError("Local embedding required")
    return inputs


def exchange(request: dict[str, Any]) -> str:
    print(json.dumps({"request": request}, allow_nan=False), flush=True)
    raw = json.loads(input())["raw"]
    if not isinstance(raw, str):
        raise TypeError("Missing model output")
    return raw


def terminal_run(question: str, today: date, release: GraphRelease) -> Run:
    as_of, submitted, source = Runtime.resolve_dates(question, question_date=today)
    return Run(
        str(uuid4()),
        uuid4(),
        uuid4(),
        UserContext(uuid4()),
        question,
        as_of,
        release,
        submitted,
        source,
    )


async def terminal(profile: str) -> None:
    inputs = public_inputs()
    model = Colab(profile, UUID(os.environ["AI_PUBLIC_RELEASE"]), inputs, exchange)
    embedding = endpoints.embeddings()
    if not embedding or not embedding.allowed(model.release, *inputs):
        raise ValueError("Embedding unavailable")
    timezone = ZoneInfo(os.getenv("APP_TIMEZONE", "Asia/Ho_Chi_Minh"))
    previous: PreviousTurn | None = None

    def read_turn(_: Run, prior: UUID | None) -> PreviousTurn | None:
        return previous if prior is None else None

    while True:
        print(json.dumps({"choices": inputs}), flush=True)
        line = sys.stdin.readline()
        if not line:
            return
        index = json.loads(line)
        if type(index) is not int or not 1 <= index <= len(inputs):
            raise ValueError("Unknown question")
        question = inputs[index - 1]
        with psycopg.connect(
            host="postgres",
            dbname="ctu",
            user="ctu_api",
            password=Path("/run/secrets/api_password").read_text().strip(),
            row_factory=dict_row,
        ) as db:
            row = registry.pin(db)
            if not row or not model.allowed(row["release_id"], question):
                raise ValueError("Active release not approved")
            # Release the active pointer after admission. Only the graph stays pinned during inference.
            db.commit()
            if registry.pinned_release(db, model.release) != row:
                raise ValueError("Approved graph no longer available")
            release = GraphRelease(
                row["release_id"], row["target"], EmbeddingProfile.model_validate(row["embedding"])
            )
            if question.startswith("/document "):
                proposal = await ingestion.suggest(
                    model, list(enumerate(question.removeprefix("/document ").split("\n")))
                )
                print(
                    json.dumps(
                        {"status": "DRAFT", "result": proposal.model_dump_json(), "sources": []}
                    ),
                    flush=True,
                )
                continue
            color = release.target.removeprefix("neo4j-")
            with graph_driver(color) as driver:
                runtime = Runtime(
                    model,
                    embeddings=embedding,
                    graphs={release.target: driver},
                    model_timeout=90,
                    read_turn=read_turn,
                )
                run = terminal_run(question, datetime.now(timezone).date(), release)
                async for event in runtime.start_run(run):
                    if isinstance(event, str):
                        continue
                    units = [f"{c.document.number} · {c.unit_path}" for c in event.citations]
                    if isinstance(event, Answer):
                        previous = PreviousTurn(
                            run_id=str(run.run_id),
                            message_id=str(uuid4()),
                            as_of=run.as_of.isoformat(),
                            as_of_source=run.as_of_source,
                            question=question,
                            replies=[],
                            documents=[
                                c.document.number for c in event.citations if c.document.number
                            ],
                            source_units=units[:4],
                        )
                    print(
                        json.dumps(
                            {
                                "result": event.text
                                if isinstance(event, Answer)
                                else event.question,
                                "sources": units,
                                "status": event.status if isinstance(event, Answer) else "CLARIFY",
                            }
                        ),
                        flush=True,
                    )


if __name__ == "__main__":
    asyncio.run(terminal(sys.argv[1]))
