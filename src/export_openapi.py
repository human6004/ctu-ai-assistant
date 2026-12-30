"""Generate the Web contract without starting a server or accessing PostgreSQL."""

import json
from pathlib import Path
from secrets import token_bytes

from ctu_assistant.api import create_app

Path("client/openapi.json").write_text(
    json.dumps(
        create_app("", message_key=token_bytes(32), session_key=token_bytes(32)).openapi(),
        ensure_ascii=False,
    ),
    encoding="utf-8",
)
