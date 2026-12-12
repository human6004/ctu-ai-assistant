"""Install the database as its owner before starting the restricted API."""

import os
from pathlib import Path

import psycopg
from argon2 import PasswordHasher
from psycopg import sql
from psycopg.conninfo import make_conninfo
from pydantic import EmailStr, TypeAdapter


def install(dsn: str, api_password: str, admin_email: str, admin_password: str) -> None:
    with psycopg.connect(dsn) as db:
        db.execute("SELECT pg_advisory_xact_lock(101)")
        if not db.execute("SELECT 1 FROM pg_roles WHERE rolname='ctu_api'").fetchone():
            verifier = db.pgconn.encrypt_password(api_password.encode(), b"ctu_api")
            db.execute(sql.SQL("CREATE ROLE ctu_api LOGIN PASSWORD {}").format(verifier.decode()))
        db.execute(Path("migrations/001_identity.sql").read_text(encoding="utf-8"))
        if not db.execute("SELECT 1 FROM app.users WHERE role = 'ADMIN'").fetchone():
            email = TypeAdapter(EmailStr).validate_python(admin_email).lower()
            if not 15 <= len(admin_password) <= 256:
                raise ValueError("Cần mật khẩu khởi tạo từ 15 đến 256 ký tự.")
            db.execute(
                "INSERT INTO app.users (email, password_hash, role) VALUES (%s, %s, 'ADMIN')",
                (email, PasswordHasher().hash(admin_password)),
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
    )
