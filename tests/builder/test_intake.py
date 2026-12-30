import json
import os
import subprocess
import sys
from collections.abc import Iterator, Sequence
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
from secrets import token_bytes, token_urlsafe
from tempfile import TemporaryDirectory
from threading import Barrier
from typing import Any
from uuid import UUID, uuid4

import psycopg
import pytest
from fastapi.testclient import TestClient
from psycopg import sql
from psycopg.conninfo import make_conninfo
from testcontainers.community.postgres import PostgresContainer

from ctu_assistant.api import create_app
from ctu_assistant.bootstrap import install
from ctu_assistant.worker import run_once

SOURCE = b"CTU06-ONLY-IN-TESTS"
ORIGIN = "https://localhost:8443"
JOBS = "releases/jobs"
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


@pytest.fixture
def web(owner: str) -> Iterator[TestClient]:
    app = create_app(
        make_conninfo(owner, user="ctu_api", password=API_PASSWORD),
        message_key=token_bytes(32),
        session_key=token_bytes(32),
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


def test_job_access_and_rejected_requests_are_audited(web: TestClient) -> None:
    snapshot = str(uuid4())
    body = {"snapshot_id": snapshot}
    assert web.post(JOBS, json=body).status_code == 401
    actor = login(web, "USER")
    denied = web.post(JOBS, json=body)
    assert denied.status_code == 403
    assert web.get(f"{JOBS}/{uuid4()}").status_code == 403
    login(web)
    request_id = denied.headers["X-Request-ID"]
    event = web.get(f"admin/audit/{request_id}").json()
    assert event["actor"] == actor and event["target"] == snapshot
    assert event["action"] == "create_build" and event["result"] == "failure"
    assert event["occurred_at"] and event["request_id"] == request_id
    for field in ("path", "target", "config"):
        assert web.post(JOBS, json={**body, field: "untrusted"}).status_code == 422
    assert web.post(JOBS, json=body).status_code == 404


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


@pytest.mark.parametrize("role", ["ADMIN", "LEGAL_OFFICER"])
def test_dispatch_pins_input_and_free_target(owner: str, web: TestClient, role: str) -> None:
    actor = login(web, role)
    snapshot, _ = prepare(owner, "a" * 64, "neo4j-green")
    body = {"snapshot_id": str(snapshot)}
    created = web.post(JOBS, json=body)
    assert created.status_code == 202
    job_id = created.json()["job_id"]
    assert web.post(JOBS, json=body).status_code == 409
    with psycopg.connect(owner) as db:
        db.execute("UPDATE app.build_settings SET version='v2'")
        assert db.execute(
            "SELECT target, version, snapshot_hash FROM app.build_jobs"
        ).fetchall() == [("neo4j-blue", "v1", "a" * 64)]
    status = web.get(f"{JOBS}/{job_id}").json()
    assert status["state"] == "Draft" and status["progress"] == "queued"
    assert status["job_id"] == job_id and status["report"] is None
    login(web)
    event = web.get("admin/audit/" + created.headers["X-Request-ID"]).json()
    assert event["actor"] == actor and event["target"] == job_id
    assert event["action"] == "create_build" and event["result"] == "success"


def test_only_one_worker_can_claim_without_holding_a_lock(
    owner: str, web: TestClient, tmp_path: Path
) -> None:
    login(web)
    worker = worker_dsn(owner)
    digest = sha256(b"invalid").hexdigest()
    snapshot, _ = prepare(owner, digest)
    job = web.post(JOBS, json={"snapshot_id": str(snapshot)}).json()
    start = Barrier(2, timeout=10)

    def invalid_manifest(data: bytes, version: str) -> list[dict[str, object]]:
        # Probe the PostgreSQL seam while validation is still running.
        assert web.get(f"{JOBS}/{job['job_id']}").json()["progress"] == "checking"
        with psycopg.connect(owner) as db:
            db.execute("SELECT job_id FROM app.build_jobs FOR UPDATE NOWAIT")
        raise ValueError

    def compete() -> bool:
        start.wait()
        return run_once(worker, tmp_path, invalid_manifest)

    path = tmp_path / digest
    path.write_bytes(b"invalid")
    try:
        with ThreadPoolExecutor(2) as pool:
            results = list(pool.map(lambda _: compete(), range(2)))
        assert sorted(results) == [False, True]
        assert web.get(f"{JOBS}/{job['job_id']}").json()["state"] == "Failed"
    finally:
        path.unlink()


def test_worker_cannot_read_accounts_or_change_target(owner: str) -> None:
    worker = worker_dsn(owner)
    with psycopg.connect(worker, autocommit=True) as db:
        for query in (
            "SELECT * FROM app.users",
            "SELECT * FROM app.messages",
            "SELECT * FROM app.audit_log",
            "UPDATE app.build_settings SET version='bad'",
            "UPDATE app.build_jobs SET target='neo4j-blue'",
            "DELETE FROM app.build_jobs",
        ):
            with pytest.raises(psycopg.errors.InsufficientPrivilege):
                db.execute(query)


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


def run_snapshot(
    owner: str,
    web: TestClient,
    tmp_path: Path,
    records: Sequence[object] | bytes,
    *,
    corrupt: bool = False,
) -> dict[str, Any]:
    login(web, "LEGAL_OFFICER")
    with TemporaryDirectory(dir=tmp_path) as directory:
        root = Path(directory)
        manifest = (
            records
            if isinstance(records, bytes)
            else json.dumps({"version": "v1", "records": records}).encode()
        )
        digest = sha256(manifest).hexdigest()
        files = {digest: manifest, sha256(SOURCE).hexdigest(): b"changed" if corrupt else SOURCE}
        for name, content in files.items():
            (root / name).write_bytes(content)
        snapshot, active = prepare(owner, digest)
        job = web.post(JOBS, json={"snapshot_id": str(snapshot)}).json()
        assert job["state"] == "Draft"
        with psycopg.connect(owner) as db:
            db.execute("UPDATE app.build_settings SET version='v2'")
        subprocess.run(
            [sys.executable, "tests/fixtures/intake.py", directory],
            input=worker_dsn(owner),
            env={"PYTHONPATH": "src", "SYSTEMROOT": os.environ.get("SYSTEMROOT", "")},
            text=True,
            check=True,
            timeout=20,
        )
        assert {p.name: p.read_bytes() for p in root.iterdir()} == files
        with psycopg.connect(owner) as db:
            assert db.execute(
                "SELECT active_target, active_release FROM app.build_settings"
            ).fetchall() == [("neo4j-blue", active)]
        result: dict[str, Any] = web.get(f"{JOBS}/{job['job_id']}").json()
        assert result["progress"] == "finished"
        return result


def test_worker_validates_immutable_input(owner: str, web: TestClient, tmp_path: Path) -> None:
    job = run_snapshot(owner, web, tmp_path, [record(), {**record(2), "references": ["D1"]}])
    assert job["state"] == "Validated"
    assert job["report"] == {
        "accepted": [1, 2],
        "excluded": [],
        "omitted_references": [],
        "errors": [],
    }


def test_report_locates_errors_without_changing_source_or_active(
    owner: str, web: TestClient, tmp_path: Path
) -> None:
    missing = record()
    del missing["issuer"]
    broken = {**record(2), "references": ["D4"]}
    reverse = {**record(3), "effective_to": "2026-01-01"}
    job = run_snapshot(owner, web, tmp_path, [missing, broken, reverse])
    assert job["state"] == "Failed"
    assert job["report"]["errors"] == [
        {"record": 1, "code": "missing", "field": "issuer"},
        {"record": 2, "code": "broken_reference", "field": "references"},
        {"record": 3, "code": "reversed_period", "field": "effective_to"},
    ]
    assert not job["report"]["accepted"]


def test_numeric_dates_cannot_silently_become_legal_dates(
    owner: str, web: TestClient, tmp_path: Path
) -> None:
    document = {**record(), "issued": "0", "effective_from": 0, "effective_to": 86400}
    job = run_snapshot(owner, web, tmp_path, [document])
    assert job["state"] == "Failed"
    assert job["report"]["errors"] == [
        {"record": 1, "field": "issued", "code": "invalid"},
        {"record": 1, "field": "effective_from", "code": "invalid"},
        {"record": 1, "field": "effective_to", "code": "invalid"},
    ]


def test_corrupt_source_is_not_accepted(owner: str, web: TestClient, tmp_path: Path) -> None:
    job = run_snapshot(owner, web, tmp_path, [record()], corrupt=True)
    assert job["state"] == "Failed"
    assert job["report"]["errors"] == [
        {"record": 1, "code": "hash_mismatch", "field": "source_hash"}
    ]


def test_rights_are_checked_before_content_and_only_public_metadata_survives(
    owner: str, web: TestClient, tmp_path: Path
) -> None:
    restricted = {**record(2), "distribution": "restricted", "source_hash": "bad"}
    hidden = {**record(3), "distribution": "unknown", "publish_metadata": False}
    undeclared = {**record(4), "publish_metadata": "true"}
    del undeclared["distribution"]
    # The reference exists in the source. Only admitted positions may be used downstream.
    allowed = {**record(), "references": ["D3"]}
    job = run_snapshot(owner, web, tmp_path, [allowed, restricted, hidden, undeclared])
    assert job["state"] == "Validated"
    assert job["report"] == {
        "accepted": [1],
        "omitted_references": [{"record": 1, "position": 1}],
        "errors": [],
        "excluded": [
            {
                "record": 2,
                "reason": "restricted",
                "metadata": {"number": "TEST/2", "title": "Văn bản thử 2"},
            },
            {"record": 3, "reason": "unknown", "metadata": None},
            {"record": 4, "reason": "unknown", "metadata": None},
        ],
    }
    with psycopg.connect(owner) as db:
        assert db.execute("SELECT report FROM app.build_jobs").fetchall() == [(job["report"],)]


def test_private_inputs_are_never_returned_or_accepted(
    owner: str, web: TestClient, tmp_path: Path
) -> None:
    marker = "FORBIDDEN-CTU06"
    records = [
        {**record(i), field: marker}
        for i, field in enumerate(("personal_data", "conversation", "memory", "feedback"), 1)
    ]
    records.append({**record(5), "units": [{"text": "abc", "page": 1, "location": "1", marker: 1}]})
    job = run_snapshot(owner, web, tmp_path, records)
    assert job["state"] == "Failed"
    assert not job["report"]["accepted"]
    assert [error["record"] for error in job["report"]["errors"]] == [1, 2, 3, 4, 5]
    assert marker not in json.dumps(job)


def test_duplicate_keys_cannot_bypass_exclusion(
    owner: str, web: TestClient, tmp_path: Path
) -> None:
    hidden = {**record(), "distribution": "restricted", "publish_metadata": False}
    job = run_snapshot(owner, web, tmp_path, [hidden, record()])
    assert job["state"] == "Failed" and not job["report"]["accepted"]
    assert job["report"]["errors"] == [{"record": 2, "field": "key", "code": "duplicate"}]


@pytest.mark.parametrize(
    ("distribution", "conflict"),
    [("all", '"distribution":"restricted"'), ("restricted", '"publish_metadata":false')],
)
def test_conflicting_permissions_cannot_grant_access(
    owner: str, web: TestClient, tmp_path: Path, distribution: str, conflict: str
) -> None:
    # A dict cannot represent two declarations of the same permission.
    document = json.dumps({**record(), "distribution": distribution})
    manifest = ('{"version":"v1","records":[{' + conflict + "," + document[1:] + "]}").encode()
    job = run_snapshot(owner, web, tmp_path, manifest)
    assert job["state"] == "Failed"
    assert not job["report"]["accepted"] and not job["report"]["excluded"]
    assert job["report"]["errors"] == [
        {"record": None, "field": "manifest", "code": "invalid_manifest"}
    ]


def test_failed_audit_does_not_leave_a_job(owner: str, web: TestClient) -> None:
    actor = login(web)
    snapshot, _ = prepare(owner, "c" * 64)
    body = {"snapshot_id": str(snapshot)}
    with psycopg.connect(owner, autocommit=True) as db:
        db.execute("""ALTER TABLE app.audit_log ADD CONSTRAINT reject_build
                       CHECK (action!='create_build' OR result!='success') NOT VALID""")
        try:
            failed = web.post(JOBS, json=body)
            assert failed.status_code == 500
            event = web.get("admin/audit/" + failed.headers["X-Request-ID"]).json()
            assert event["actor"] == actor and event["result"] == "failure"
            assert event["target"] == str(snapshot)
        finally:
            db.execute("ALTER TABLE app.audit_log DROP CONSTRAINT reject_build")
    assert web.post(JOBS, json=body).status_code == 202


def test_malformed_public_metadata_cannot_block_the_job(
    owner: str, web: TestClient, tmp_path: Path
) -> None:
    restricted = {**record(2), "distribution": "restricted", "title": "invalid\u0000title"}
    job = run_snapshot(owner, web, tmp_path, [record(), restricted])
    assert job["state"] == "Validated"
    assert job["report"]["excluded"] == [{"record": 2, "reason": "restricted", "metadata": None}]


def test_invalid_record_does_not_hide_other_errors(
    owner: str, web: TestClient, tmp_path: Path
) -> None:
    missing = record(3)
    del missing["issuer"]
    job = run_snapshot(owner, web, tmp_path, [record(), None, missing])
    assert job["state"] == "Failed"
    assert job["report"]["errors"] == [
        {"record": 2, "field": "record", "code": "invalid"},
        {"record": 3, "field": "issuer", "code": "missing"},
    ]


def test_first_job_needs_no_fictitious_release(owner: str, web: TestClient) -> None:
    login(web)
    snapshot, _ = prepare(owner, "d" * 64)
    with psycopg.connect(owner) as db:
        db.execute("UPDATE app.build_settings SET active_release=NULL, active_target=NULL")
    assert web.post(JOBS, json={"snapshot_id": str(snapshot)}).status_code == 202
    with psycopg.connect(owner) as db:
        assert db.execute("SELECT target FROM app.build_jobs").fetchone() == ("neo4j-blue",)
