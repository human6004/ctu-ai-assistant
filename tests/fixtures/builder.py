from collections.abc import Iterator
from hashlib import sha256
from secrets import token_bytes, token_urlsafe
from uuid import UUID, uuid4

import psycopg
import pytest
from fastapi.testclient import TestClient
from psycopg import sql
from psycopg.conninfo import make_conninfo
from testcontainers.community.postgres import PostgresContainer

from ctu_assistant.api import create_app
from ctu_assistant.backend.limits import Limits
from ctu_assistant.bootstrap import install

SOURCE = b"CTU06-ONLY-IN-TESTS"
PASSWORD = token_urlsafe(24)
BUILDER_PASSWORD = token_urlsafe(24)
API_PASSWORD = token_urlsafe(24)


@pytest.fixture(scope="module")
def owner() -> Iterator[str]:
    with PostgresContainer("postgres:17.11-bookworm", driver=None) as pg:
        dsn = pg.get_connection_url()
        install(dsn, API_PASSWORD, "admin@example.org", PASSWORD)
        with psycopg.connect(dsn) as db:
            verifier = db.pgconn.encrypt_password(BUILDER_PASSWORD.encode(), b"ctu_builder")
            db.execute(
                sql.SQL("ALTER ROLE ctu_builder LOGIN PASSWORD {}").format(verifier.decode())
            )
            for role in ("USER", "LEGAL_OFFICER"):
                db.execute(
                    """INSERT INTO app.users (email, password_hash, role)
                       SELECT %s, password_hash, %s FROM app.users WHERE role='ADMIN'""",
                    (role.lower() + "@example.org", role),
                )
        yield dsn


def worker_dsn(owner: str) -> str:
    return make_conninfo(owner, user="ctu_builder", password=BUILDER_PASSWORD)


def prepare(owner: str, digest: str, active_target: str = "neo4j-blue") -> tuple[UUID, UUID]:
    snapshot, active = uuid4(), uuid4()
    with psycopg.connect(owner) as db:
        db.execute("DELETE FROM app.build_jobs")
        db.execute("DELETE FROM app.build_settings")
        db.execute("INSERT INTO app.data_snapshots VALUES (%s,%s)", (snapshot, digest))
        db.execute(
            """INSERT INTO app.build_settings (active_target, active_release, version)
                      VALUES (%s, %s, 'v1')""",
            (active_target, active),
        )
    return snapshot, active


def record(number: int = 1) -> dict[str, object]:
    return {
        "key": f"D{number}",
        "kind": "Decision",
        "number": f"TEST/{number}",
        "title": f"Văn bản thử {number}",
        "issuer": "Đơn vị thử",
        "issued": "2026-01-01",
        "effective_from": "2026-01-02",
        "units": [{"text": "CTU06-ONLY-IN-TESTS", "page": 1, "location": "Điều 1"}],
        "method": "manual",
        "source_hash": sha256(SOURCE).hexdigest(),
        "distribution": "all",
        "publish_metadata": True,
    }


ORIGIN = "https://localhost:8443"


@pytest.fixture
def web(owner: str) -> Iterator[TestClient]:
    app = create_app(
        make_conninfo(owner, user="ctu_api", password=API_PASSWORD),
        message_key=token_bytes(32),
        session_key=token_bytes(32),
        # One IP bucket spans the module. Quotas are covered in tests/api/test_identity.py.
        limits=Limits(ip_limit=1000, account_limit=1000),
    )
    with TestClient(
        app, base_url=ORIGIN + "/api/v1/", headers={"Origin": ORIGIN, "X-CTU-Client": "web"}
    ) as client:
        yield client


def login(web: TestClient, role: str = "ADMIN") -> str:
    body = {"email": role.lower() + "@example.org", "password": PASSWORD}
    token = web.post("auth/login", json=body).json()["access_token"]
    web.headers["Authorization"] = "Bearer " + token
    return str(web.post("me/terms", json={"accepted": True}).json()["id"])
