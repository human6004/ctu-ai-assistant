"""Install the database as its owner before starting the restricted API."""

import os
from pathlib import Path

import psycopg
from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.store.postgres import PostgresStore
from neo4j import GraphDatabase
from psycopg import sql
from psycopg.conninfo import make_conninfo
from psycopg.types.json import Jsonb

from ctu_assistant.backend.identity import MAX_PASSWORD, MIN_NEW_PASSWORD, hasher, normalized_email
from ctu_assistant.endpoints import embeddings
from ctu_assistant.graph.control import credentials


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
        db.execute(Path("migrations/015_knowledge.sql").read_text(encoding="utf-8"))
        db.execute(Path("migrations/016_imports.sql").read_text(encoding="utf-8"))
        db.execute(Path("migrations/017_model_settings.sql").read_text(encoding="utf-8"))
        db.execute(Path("migrations/018_account_profile.sql").read_text(encoding="utf-8"))
        db.execute(Path("migrations/019_feedback.sql").read_text(encoding="utf-8"))
        db.execute(Path("migrations/020_catalog.sql").read_text(encoding="utf-8"))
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


def provision(dsn: str, secrets: Path) -> None:
    with psycopg.connect(dsn) as db:
        verifier = db.pgconn.encrypt_password(
            (secrets / "builder_password").read_bytes().strip(), b"ctu_builder"
        )
        db.execute(sql.SQL("ALTER ROLE ctu_builder LOGIN PASSWORD {}").format(verifier.decode()))
        for color in ("blue", "green"):
            with GraphDatabase.driver(
                os.environ[f"CTU_{color.upper()}_URI"], auth=("neo4j", credentials(color))
            ) as driver:
                database = driver.execute_query(
                    "CALL db.info() YIELD id RETURN id", database_="neo4j"
                ).records[0][0]
                target = "neo4j-" + color
                db.execute(
                    "INSERT INTO app.graph_targets(target,database_id) VALUES (%s,%s) ON CONFLICT(target) DO NOTHING",
                    (target, database),
                )
                if (
                    db.execute(
                        "SELECT FROM app.graph_targets WHERE target=%s AND database_id=%s",
                        (target, database),
                    ).fetchone()
                    is None
                ):
                    raise ValueError("Sai định danh Neo4j. Kiểm tra volume trước khi tiếp tục.")
        if db.execute("SELECT 1 FROM app.model_settings WHERE scope='embedding'").fetchone():
            return
        port = embeddings()
        if not port:
            raise ValueError("Cần cấu hình embedding cho Builder.")
        db.execute(
            """INSERT INTO app.build_settings(version,embedding) VALUES ('manual-v1',%s)
            ON CONFLICT(singleton) DO UPDATE SET version=excluded.version, embedding=excluded.embedding""",
            (Jsonb(port.profile.model_dump()),),
        )


if __name__ == "__main__":
    secrets = Path("/run/secrets")
    dsn = make_conninfo(
        host="postgres",
        dbname="ctu",
        user="postgres",
        password=(secrets / "pg_password").read_text().strip(),
    )
    install(
        dsn,
        (secrets / "api_password").read_text().strip(),
        os.environ["ADMIN_EMAIL"],
        (secrets / "admin_password").read_text().strip(),
        memory_journal=Path("/var/lib/ctu-deletions/memory.jsonl"),
    )
    if os.getenv("CTU_GRAPH_ALWAYS_ON") == "1":
        provision(dsn, secrets)
