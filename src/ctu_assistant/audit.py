"""Only fixed fields reach the append-only audit log."""

from typing import Literal
from uuid import UUID

from psycopg import Connection
from psycopg.rows import DictRow


def record(
    db: Connection[DictRow],
    request_id: str,
    actor: UUID | None,
    action: str,
    result: Literal["success", "failure"],
    *,
    target: UUID | None,
) -> None:
    db.execute(
        """INSERT INTO app.audit_log (request_id, actor, action, target, result)
           VALUES (%s, %s, %s, %s, %s)""",
        (
            request_id,
            str(actor) if actor else "anonymous",
            action,
            str(target) if target else "account",
            result,
        ),
    )
