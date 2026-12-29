"""Install the database as its owner before starting the restricted API."""

import os
from pathlib import Path

import psycopg
from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.store.postgres import PostgresStore
from psycopg import sql
from psycopg.conninfo import make_conninfo

from ctu_assistant.backend.identity import MAX_PASSWORD, MIN_NEW_PASSWORD, hasher, normalized_email


def install(
    dsn: str,
    api_password: str,
    admin_email: str,
    admin_password: str,
    *,
    memory_journal: Path | None = None,
) -> None:
    with psycopg.connect(dsn) as db:
        db.execute("SELECT pg_advisory_xact_lock(101)")
        if memory_journal is not None and not memory_journal.is_file():
            if db.execute("SELECT 1 WHERE to_regclass('ai.store') IS NOT NULL").fetchone():
                raise FileNotFoundError("Thiếu nhật ký xóa bộ nhớ hiện hành.")
            memory_journal.touch(mode=0o600, exist_ok=False)
        if not db.execute("SELECT 1 FROM pg_roles WHERE rolname='ctu_api'").fetchone():
            verifier = db.pgconn.encrypt_password(api_password.encode(), b"ctu_api")
            db.execute(sql.SQL("CREATE ROLE ctu_api LOGIN PASSWORD {}").format(verifier.decode()))
        db.execute(Path("migrations/001_identity.sql").read_text(encoding="utf-8"))
        db.execute(Path("migrations/002_conversations.sql").read_text(encoding="utf-8"))
        db.execute(Path("migrations/003_run_lifecycle.sql").read_text(encoding="utf-8"))
        db.execute(Path("migrations/004_account_session.sql").read_text(encoding="utf-8"))
        db.execute(Path("migrations/005_audit_reader.sql").read_text(encoding="utf-8"))
        db.execute(Path("migrations/006_build_jobs.sql").read_text(encoding="utf-8"))
        db.execute(Path("migrations/007_staging.sql").read_text(encoding="utf-8"))
        db.execute(Path("migrations/008_verification.sql").read_text(encoding="utf-8"))
        db.execute(Path("migrations/009_release.sql").read_text(encoding="utf-8"))
        db.execute(Path("migrations/010_hybrid_retrieval.sql").read_text(encoding="utf-8"))
        db.execute(Path("migrations/011_clarification.sql").read_text(encoding="utf-8"))
        db.execute(Path("migrations/012_contact_guidance.sql").read_text(encoding="utf-8"))
        db.execute(Path("migrations/013_conversation_title.sql").read_text(encoding="utf-8"))
        db.execute(Path("migrations/014_follow_up.sql").read_text(encoding="utf-8"))
        if not db.execute("SELECT 1 FROM app.users WHERE role = 'ADMIN'").fetchone():
            email = normalized_email(admin_email)
            if email is None:
                raise ValueError("Cấu hình ADMIN_EMAIL không hợp lệ.")
            if not MIN_NEW_PASSWORD <= len(admin_password) <= MAX_PASSWORD:
                raise ValueError(
                    f"Cần mật khẩu khởi tạo từ {MIN_NEW_PASSWORD} đến {MAX_PASSWORD} ký tự."
                )
            db.execute(
                "INSERT INTO app.users (email, password_hash, role) VALUES (%s, %s, 'ADMIN')",
                (email, hasher.hash(admin_password)),
            )
    # LangGraph manages its own checkpoint tables inside schema ai; ctu_api gets DML only.
    with PostgresSaver.from_conn_string(
        make_conninfo(dsn, options="-c search_path=ai")
    ) as checkpointer:
        checkpointer.setup()
    with PostgresStore.from_conn_string(make_conninfo(dsn, options="-c search_path=ai")) as store:
        store.setup()
    with psycopg.connect(dsn) as db:
        db.execute(
            """GRANT SELECT, INSERT, UPDATE, DELETE
                   ON ai.store, ai.checkpoints, ai.checkpoint_blobs, ai.checkpoint_writes
                   TO ctu_api;
               GRANT SELECT ON ai.checkpoint_migrations TO ctu_api;"""
        )


if __name__ == "__main__":
    secrets = Path("/run/secrets")
    install(
        make_conninfo(
            host="postgres",
            dbname="ctu",
            user="postgres",
            password=(secrets / "pg_password").read_text().strip(),
        ),
        (secrets / "api_password").read_text().strip(),
        os.environ["ADMIN_EMAIL"],
        (secrets / "admin_password").read_text().strip(),
        memory_journal=Path("/var/lib/ctu-deletions/memory.jsonl"),
    )
