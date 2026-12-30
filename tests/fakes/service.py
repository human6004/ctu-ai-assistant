import asyncio
import json
import logging
import os
from collections.abc import Sequence
from email.message import Message
from urllib.error import HTTPError

from psycopg.conninfo import make_conninfo

from ctu_assistant.ai.runtime import INTRO
from ctu_assistant.api import create_app, from_env
from ctu_assistant.backend.limits import Limits
from ctu_assistant.models import ChatMessage


class Script:
    is_local = True
    profile = "script-v1"

    async def generate(self, question: str, *, max_tokens: int) -> str:
        print("test-model:call", flush=True)
        if question == "Chào trợ lý":
            try:
                await asyncio.sleep(20)
            except asyncio.CancelledError:
                print("test-model:cancel", flush=True)
                await asyncio.sleep(0.15)
                print("test-model:late", flush=True)
                return INTRO
        if question == "Bạn là ai?":
            return INTRO + " <script>UNSAFE_DRAFT</script> Theo Điều 99, được nghỉ 88 ngày."
        if question == "Hello":
            raise TimeoutError("PRIVATE_MODEL_ERROR")
        if question == "Hi":
            raise RuntimeError("PRIVATE_RUNTIME_ERROR")
        if question == "Xin chào trợ lý":
            raise HTTPError("http://model.local", 502, "PRIVATE_HTTP_502", Message(), None)
        if question == "Chào bạn":
            await asyncio.sleep(6)
        return INTRO

    async def structured(
        self,
        task: str,
        messages: Sequence[ChatMessage],
        schema: dict[str, object],
        *,
        max_tokens: int,
    ) -> object:
        if task == "extract_memory":
            text = json.loads(messages[1].content)["text"]
            items = []
            if "Tôi là giảng viên. Trả lời ngắn gọn." in text:
                items = [
                    {"key": "role", "value": "Giảng viên"},
                    {"key": "presentation", "value": "Ngắn gọn"},
                ]
            return {"items": items}
        raise NotImplementedError(task)


logging.basicConfig(level=logging.INFO)
if "WEB_ORIGIN" in os.environ:
    app = from_env(model=Script(), automatic_memory=True)
else:
    app = create_app(
        make_conninfo(
            host="postgres", dbname="ctu", user="ctu_api", password=os.environ["TEST_PASSWORD"]
        ),
        # Long-history tests send 100+ turns from one account. Ticket 01 tests cover the real quotas.
        limits=Limits(ip_limit=1000, account_limit=1000),
        event_ttl=2,
        queue_timeout=8,
        session_key=bytes.fromhex(os.environ["TEST_SESSION_KEY"]),
        message_key=bytes.fromhex(os.environ["TEST_KEY"]),
        model=Script(),
    )
