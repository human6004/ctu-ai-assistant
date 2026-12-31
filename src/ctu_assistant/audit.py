"""Only fixed fields reach the append-only audit log."""

from typing import Literal, get_args
from uuid import UUID

from psycopg import Connection
from psycopg.rows import DictRow

Action = Literal[
    "login",
    "change_password",
    "update_preferences",
    "search_users",
    "get_user",
    "create_user",
    "update_user",
    "change_role",
    "lock_user",
    "unlock_user",
    "change_assignment",
    "change_config",
    "submit_feedback",
    "review_feedback",
    "delete_conversation",
    "upload_document",
    "edit_document",
    "approve_document",
    "create_build",
    "approve_release",
    "activate_release",
    "rollback_release",
]
Result = Literal["success", "failure"]


def record(
    db: Connection[DictRow],
    request_id: str,
    actor: UUID | None,
    action: str,
    result: Result,
    *,
    target: UUID | None,
) -> None:
    if action not in get_args(Action):
        raise ValueError("Hành động ngoài danh mục kiểm toán.")
    fallback = {
        "change_config": "configuration",
        "create_build": "build_job",
        "approve_release": "release",
        "activate_release": "release",
        "rollback_release": "release",
    }.get(action, "account")
    db.execute(
        """INSERT INTO app.audit_log (request_id, actor, action, target, result)
           VALUES (%s, %s, %s, %s, %s)""",
        (
            request_id,
            str(actor) if actor else "anonymous",
            action,
            str(target) if target else fallback,
            result,
        ),
    )
