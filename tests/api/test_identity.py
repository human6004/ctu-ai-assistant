import json
import logging
from base64 import b64decode
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from secrets import token_bytes, token_urlsafe
from threading import Barrier
from time import sleep
from typing import Annotated, Any
from uuid import UUID, uuid4

import psycopg
import pytest
from argon2 import PasswordHasher
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from psycopg.conninfo import make_conninfo
from psycopg.rows import dict_row
from testcontainers.community.postgres import PostgresContainer

from ctu_assistant import audit
from ctu_assistant.api import create_app
from ctu_assistant.backend import identity
from ctu_assistant.backend.limits import Limits
from ctu_assistant.bootstrap import install

ORIGIN = "https://localhost:8443"
ADMIN = "admin@example.org"
AUDIT = "admin/audit"
SEARCH = AUDIT + "/search"
PASSWORD = token_urlsafe(24)
DB_PASSWORD = token_urlsafe(24)
SESSION_ROOT = token_bytes(32)


@pytest.fixture(scope="session")
def owner() -> Iterator[str]:
    with PostgresContainer("postgres:17.11-bookworm", driver=None) as db:
        yield db.get_connection_url()


@pytest.fixture
def empty_database(owner: str) -> str:
    with psycopg.connect(owner) as db:
        db.execute("DROP SCHEMA IF EXISTS app CASCADE")
    return owner


@pytest.fixture
def database(empty_database: str) -> str:
    owner = empty_database
    install(owner, DB_PASSWORD, ADMIN, PASSWORD)
    with psycopg.connect(owner) as db:
        for role in ("USER", "LEGAL_OFFICER"):
            db.execute(
                "INSERT INTO app.users (email, password_hash, role) VALUES (%s, %s, %s)",
                (role.lower() + "@example.org", PasswordHasher().hash(PASSWORD), role),
            )
    return make_conninfo(owner, user="ctu_api", password=DB_PASSWORD)


def browser(dsn: str, **limits: int) -> TestClient:
    return TestClient(
        create_app(
            dsn,
            message_key=token_bytes(32),
            session_key=SESSION_ROOT,
            origin=ORIGIN,
            limits=Limits(**limits),
        ),
        base_url=ORIGIN + "/api/v1/",
        headers={"Origin": ORIGIN, "X-CTU-Client": "web"},
    )


def login(client: TestClient, email: str = ADMIN, password: str = PASSWORD) -> None:
    response = client.post("auth/login", json={"email": email, "password": password})
    assert response.status_code == 200
    client.headers["Authorization"] = "Bearer " + response.json()["access_token"]


def test_first_admin_can_open_own_profile(database: str) -> None:
    with browser(database) as client:
        login(client)
        response = client.get("me")
        assert response.status_code == 200
        assert response.json()["email"] == ADMIN
        assert response.json()["role"] == "ADMIN"
        assert response.json()["terms_accepted_at"] is None
        assert "password" not in response.text
        assert client.post("auth/register").status_code == 404


def test_api_returns_traceable_problems_without_echoing_input(database: str) -> None:
    with browser(database) as client:
        responses = [
            client.get("me"),
            client.post("auth/login", json={"email": ADMIN, "password": "wrong"}),
            client.post("auth/login", json={"email": "invalid", "password": PASSWORD}),
            client.post("auth/register"),
        ]
        for response, status in zip(responses, [401, 401, 422, 404], strict=True):
            assert response.status_code == status
            assert response.headers["content-type"] == "application/problem+json"
            problem = response.json()
            assert problem["status"] == status
            assert problem["type"] and problem["title"] and problem["detail"]
            assert problem["request_id"] == response.headers["X-Request-ID"]
            assert PASSWORD not in response.text and ADMIN not in response.text
        login(client)
        success = client.get("me")
        assert success.headers["cache-control"] == "no-store"
        ids = {r.headers["X-Request-ID"] for r in [*responses, success]}
        assert len(ids) == 5


def test_acceptance_is_explicit_and_bound_to_the_authenticated_owner(database: str) -> None:
    with browser(database) as web, browser(database) as other:
        login(web, "user@example.org")
        login(other, "legal_officer@example.org")
        peer = other.get("me").json()
        assert peer["role"] == "LEGAL_OFFICER"
        assert web.get("me").json()["role"] == "USER"
        accept = {"accepted": True}
        assert web.post("me/terms", json={"accepted": False}).status_code == 422
        forged = web.post("me/terms", json={**accept, "user_id": peer["id"]})
        assert forged.status_code == 422
        assert web.get("me").json()["terms_accepted_at"] is None
        response = web.post("me/terms", json=accept)
        assert response.status_code == 200
        stamp = response.json()["terms_accepted_at"]
        assert datetime.fromisoformat(stamp).utcoffset() is not None
        assert web.post("me/terms", json=accept).json()["terms_accepted_at"] == stamp
        assert other.get("me").json()["terms_accepted_at"] is None
        login(web, "user@example.org")
        assert web.get("me").json()["terms_accepted_at"] == stamp


def test_cross_site_or_unauthenticated_requests_cannot_change_profile(database: str) -> None:
    with browser(database) as web:
        payload = {"accepted": True}
        assert web.post("me/terms", json=payload).status_code == 401
        login(web)
        for header in ({"Origin": "https://untrusted.invalid"}, {"X-CTU-Client": ""}):
            assert (
                web.post(
                    "auth/login", json={"email": ADMIN, "password": PASSWORD}, headers=header
                ).status_code
                == 403
            )
            password = {"current_password": PASSWORD, "new_password": token_urlsafe()}
            assert web.post("me/password", json=password, headers=header).status_code == 403
            assert web.post("me/terms", json=payload, headers=header).status_code == 403
            assert web.post("auth/refresh", headers=header).status_code == 403
            assert web.post("auth/logout", headers=header).status_code == 403
        del web.headers["Origin"]
        assert web.post("me/terms", json=payload).status_code == 403
        assert web.get("me").json()["terms_accepted_at"] is None


def test_refresh_is_single_use_and_logout_revokes_the_session(database: str) -> None:
    with browser(database) as web, browser(database) as replay:
        login_response = web.post("auth/login", json={"email": ADMIN, "password": PASSWORD})
        cookie = login_response.headers.get("set-cookie", "").lower()
        for flag in ("httponly", "secure", "samesite=strict", "path=/"):
            assert flag in cookie
        initial = web.cookies["__Host-ctu"]
        assert initial not in login_response.text
        original = login_response.json()["access_token"]
        refreshed = web.post("auth/refresh")
        assert refreshed.status_code == 200
        current = web.cookies["__Host-ctu"]
        assert current != initial
        replay.cookies.set("__Host-ctu", initial)
        assert replay.post("auth/refresh").status_code == 401
        web.headers["Authorization"] = "Bearer " + original
        assert web.get("me").status_code == 401
        web.headers["Authorization"] = "Bearer " + refreshed.json()["access_token"]
        assert web.get("me").status_code == 200
        assert web.post("auth/logout").status_code == 204
        assert "__Host-ctu" not in web.cookies
        assert web.get("me").status_code == 401
        replay.cookies.set("__Host-ctu", current)
        assert replay.post("auth/refresh").status_code == 401


def test_password_change_revokes_sessions_and_survives_reinstall(database: str, owner: str) -> None:
    new = token_urlsafe()
    with browser(database) as web, browser(database) as phone:
        login(web)
        login(phone)
        user_id = web.get("me").json()["id"]
        body = {"current_password": PASSWORD, "new_password": new}
        assert web.post("me/password", json={**body, "user_id": user_id}).status_code == 422
        assert web.post("me/password", json={**body, "new_password": "short"}).status_code == 422
        assert (
            web.post("me/password", json={**body, "current_password": "wrong"}).status_code == 403
        )
        assert web.post("me/password", json=body).status_code == 204
        assert web.get("me").status_code == 401
        assert phone.post("auth/refresh").status_code == 401
        install(owner, DB_PASSWORD, ADMIN, PASSWORD)
        install(owner, DB_PASSWORD, "another@example.org", PASSWORD)
        for email in (ADMIN, "another@example.org"):
            denied = web.post("auth/login", json={"email": email, "password": PASSWORD})
            assert denied.status_code == 401
        login(web, password=new)
        assert web.get("me").json()["id"] == user_id


def test_wrong_password_locks_only_that_account_until_timeout(database: str) -> None:
    with browser(database, failed_limit=2, lock_seconds=2) as client:
        invalid = {"email": ADMIN, "password": "wrong"}
        assert client.post("auth/login", json=invalid).status_code == 401
        locked = client.post("auth/login", json=invalid)
        assert locked.status_code == 429
        assert 1 <= int(locked.headers["Retry-After"]) <= 2
        correct = {"email": ADMIN.upper(), "password": PASSWORD}
        assert client.post("auth/login", json=correct).status_code == 429
        login(client, "user@example.org")
        sleep(int(locked.headers["Retry-After"]))
        login(client)


@pytest.mark.parametrize("quota", ["ip_limit", "account_limit"])
def test_quotas_span_sessions_and_ignore_spoofed_ip(database: str, quota: str) -> None:
    with browser(database, **{quota: 2}) as web, browser(database, **{quota: 2}) as peer:
        login(web)
        assert web.get("me").status_code == 200
        blocked = peer.post(
            "auth/login",
            json={"email": ADMIN, "password": PASSWORD},
            headers={"X-Forwarded-For": "192.0.2.12"},
        )
        assert blocked.status_code == 429
        assert 1 <= int(blocked.headers["Retry-After"]) <= 60
        assert blocked.json()["request_id"] == blocked.headers["X-Request-ID"]
        user = peer.post("auth/login", json={"email": "user@example.org", "password": PASSWORD})
        assert user.status_code == (200 if quota == "account_limit" else 429)


def test_openapi_describes_the_actual_problem_format(database: str) -> None:
    with browser(database) as web:
        schema = web.get(ORIGIN + "/openapi.json").json()
        errors = schema["paths"]["/api/v1/me/password"]["post"]["responses"]
        assert "application/problem+json" in errors["422"]["content"]
        assert "Retry-After" in errors["429"]["headers"]
        fields = schema["components"]["schemas"]["PasswordChange"]["properties"]
        assert fields["new_password"]["minLength"] == 15
        assert fields["new_password"]["maxLength"] == 256
        assert fields["current_password"]["minLength"] == 1


def test_wrong_current_password_is_also_throttled(database: str) -> None:
    with browser(database, failed_limit=2) as web:
        login(web)
        body = {"current_password": "bad", "new_password": token_urlsafe()}
        assert web.post("me/password", json=body).status_code == 403
        blocked = web.post("me/password", json=body)
        assert blocked.status_code == 429
        assert int(blocked.headers["Retry-After"]) > 0
        assert (
            web.post("me/password", json={**body, "current_password": PASSWORD}).status_code == 429
        )


def test_stale_tab_cannot_end_another_accounts_session(database: str) -> None:
    with browser(database) as web, browser(database) as replay:
        login(web)
        original = web.headers["Authorization"]
        replay.cookies.set("__Host-ctu", web.cookies["__Host-ctu"])
        login(web, "user@example.org")
        latest = web.headers["Authorization"]
        stale = web.post("auth/logout", headers={"Authorization": original})
        assert stale.status_code == 401
        assert web.get("me", headers={"Authorization": original}).status_code == 401
        assert replay.post("auth/refresh").status_code == 401
        assert web.get("me", headers={"Authorization": latest}).json()["role"] == "USER"
        assert web.post("auth/refresh").status_code == 200


def test_concurrent_refresh_only_rotates_once(database: str) -> None:
    with browser(database) as first, browser(database) as second:
        login(first)
        second.cookies.set("__Host-ctu", first.cookies["__Host-ctu"])
        ready = Barrier(2, timeout=5)

        def refresh_once(tab: TestClient) -> int:
            ready.wait()
            return tab.post("auth/refresh").status_code

        with ThreadPoolExecutor(max_workers=2) as workers:
            assert sorted(workers.map(refresh_once, [first, second])) == [200, 401]
        assert first.get("me").status_code == 401


@pytest.mark.parametrize("action", ["me/terms", "me/password"])
def test_account_quota_counts_rejected_actions_but_allows_logout(
    database: str, action: str
) -> None:
    with browser(database, account_limit=2) as web:
        login(web)
        payload = (
            {"accepted": False}
            if action == "me/terms"
            else {"current_password": PASSWORD, "new_password": PASSWORD}
        )
        assert web.post(action, json=payload).status_code == 422
        blocked = web.get("me")
        assert blocked.status_code == 429 and int(blocked.headers["Retry-After"]) > 0
        assert web.post("auth/logout", headers={"X-CTU-Client": ""}).status_code == 403
        assert web.post("auth/logout").status_code == 204
        assert web.post("auth/refresh").status_code == 401


def test_consent_guard_checks_the_current_account(database: str) -> None:
    with browser(database) as web:
        app = web.app
        assert isinstance(app, FastAPI)

        # Test-only probe of the dependency. No Q&A endpoint in the product.
        @app.post("/api/v1/probe")
        def protected(
            user: Annotated[identity.UserProfile, Depends(identity.require_consent)],
        ) -> str:
            return str(user.id)

        assert web.post("probe").status_code == 401
        login(web, "user@example.org")
        assert web.post("probe").status_code == 403
        accepted = web.post("me/terms", json={"accepted": True}).json()
        assert web.post("probe").json() == accepted["id"]
        login(web, "legal_officer@example.org")
        assert web.post("probe").status_code == 403
        login(web)
        assert web.post("probe").status_code == 403


def test_bootstrap_rejects_bad_email_without_disclosing_input(empty_database: str) -> None:
    invalid = "private@example.invalid"
    with pytest.raises(ValueError) as failure:
        install(empty_database, DB_PASSWORD, invalid, PASSWORD)
    assert invalid not in str(failure.value)
    assert "ADMIN_EMAIL" in str(failure.value)


def read_event(admin: TestClient, key: str) -> dict[str, Any]:
    detail = admin.get(f"{AUDIT}/{key}")
    listing = admin.post(SEARCH, json={"request_id": key})
    assert listing.status_code == detail.status_code == 200
    visible: dict[str, Any] = detail.json()
    assert visible["request_id"] == key
    assert listing.json()["items"] == [visible]
    return visible


def test_integration_security_events_distinguish_actor_and_target(
    database: str, owner: str
) -> None:
    """Compare the stored events with what a new ADMIN session can actually read."""
    with browser(database) as web, psycopg.connect(owner) as reader:
        missing = web.post("auth/login", json={"email": ADMIN.upper()})
        unknown = web.post("auth/login", json={"email": "not-an-email", "password": ""})
        denied = web.post("auth/login", json={"email": ADMIN, "password": "wrong"})
        success = web.post("auth/login", json={"email": ADMIN, "password": PASSWORD})
        web.headers["Authorization"] = "bearer " + success.json()["access_token"]
        account = web.get("me").json()["id"]
        form = {"current_password": PASSWORD, "new_password": token_urlsafe()}
        invalid = web.post("me/password", json={**form, "new_password": "short"})
        wrong = web.post("me/password", json={**form, "current_password": "wrong"})
        changed = web.post("me/password", json=form)
        assert changed.status_code == 204
        login(web, ADMIN, form["new_password"])
        assert web.post("me/terms", json={"accepted": True}).status_code == 200
        events = []
        for response, status in [
            (missing, 422),
            (unknown, 422),
            (denied, 401),
            (success, 200),
            (invalid, 422),
            (wrong, 403),
            (changed, 204),
        ]:
            assert response.status_code == status
            row = reader.execute(
                "SELECT occurred_at, actor, action, target, result FROM app.audit_log WHERE request_id = %s",
                (response.headers["X-Request-ID"],),
            ).fetchone()
            assert row is not None and row[0].utcoffset() is not None
            visible = read_event(web, response.headers["X-Request-ID"])
            assert datetime.fromisoformat(visible["occurred_at"]) == row[0]
            assert tuple(visible[k] for k in ("actor", "action", "target", "result")) == row[1:]
            events.append(row[1:])
        assert events == [
            ("anonymous", "login", account, "failure"),
            ("anonymous", "login", "account", "failure"),
            ("anonymous", "login", account, "failure"),
            (account, "login", account, "success"),
            (account, "change_password", account, "failure"),
            (account, "change_password", account, "failure"),
            (account, "change_password", account, "success"),
        ]


def install_legacy(db: psycopg.Connection[tuple[Any, ...]], versions: tuple[str, ...]) -> None:
    if not db.execute("SELECT 1 FROM pg_roles WHERE rolname='ctu_api'").fetchone():
        verifier = db.pgconn.encrypt_password(DB_PASSWORD.encode(), b"ctu_api")
        db.execute(
            psycopg.sql.SQL("CREATE ROLE ctu_api LOGIN PASSWORD {}").format(verifier.decode())
        )
    for number in versions:
        db.execute(next(Path("migrations").glob(f"{number}_*.sql")).read_text())


def test_reinstall_preserves_waiting_and_expired_runs(empty_database: str) -> None:
    install(empty_database, DB_PASSWORD, ADMIN, PASSWORD)
    with psycopg.connect(empty_database) as db:
        db.execute("INSERT INTO app.conversations(user_id) SELECT id FROM app.users")
        db.execute("""INSERT INTO app.runs
                     (run_id,conversation_id,request_id,key_hash,as_of,execution,status)
                     SELECT gen_random_uuid(),conversation_id,gen_random_uuid(),sha256(state::bytea),
                            current_date,state,outcome FROM app.conversations CROSS JOIN
                     (VALUES ('waiting_clarification','CLARIFY'),('expired',NULL)) v(state,outcome)""")
        before = db.execute("TABLE app.runs ORDER BY run_id").fetchall()
    install(empty_database, DB_PASSWORD, ADMIN, PASSWORD)
    with psycopg.connect(empty_database) as db:
        assert db.execute("TABLE app.runs ORDER BY run_id").fetchall() == before


def test_upgrade_preserves_003_and_rolls_back_failed_ddl(empty_database: str) -> None:
    owner = empty_database
    with psycopg.connect(owner) as db:
        install_legacy(db, ("001", "002", "003"))
        db.execute(
            """INSERT INTO app.users(email,password_hash,role)
                      VALUES (%s,%s,'ADMIN')""",
            (ADMIN, PasswordHasher().hash(PASSWORD)),
        )
        db.execute("""INSERT INTO app.sessions
                   SELECT sha256(i::text::bytea), id, now()+interval '10 minutes',
                          sha256((i+2)::text::bytea), now()+interval '7 days'
                   FROM app.users CROSS JOIN generate_series(1,2) i""")
        db.execute("""INSERT INTO app.audit_log SELECT gen_random_uuid(), now(),
                    'anonymous','login','account','failure'""")
        db.execute("""INSERT INTO app.conversations(user_id,creation_hash)
                       SELECT id, 'c' FROM app.users""")
        db.execute("""INSERT INTO app.runs(run_id,conversation_id,request_id,key_hash,as_of)
                      SELECT gen_random_uuid(),conversation_id,gen_random_uuid(),'r',current_date
                      FROM app.conversations""")
        db.execute("""INSERT INTO app.messages(run_id,role,content)
                      SELECT run_id,'user','ciphertext' FROM app.runs""")
        tables = ["audit_log", "conversations", "runs", "messages"]
        snapshot = [db.execute(f"TABLE app.{t}").fetchall() for t in tables]
        # Migration 013 leaves legacy titles unset so history still uses the first question.
        snapshot[tables.index("conversations")] = [
            (*row, None) for row in snapshot[tables.index("conversations")]
        ]
        # Existing runs have no cancellation, policy/trace, or clarification metadata when upgrading.
        snapshot[tables.index("runs")] = [
            (*row, False, None, None, None, None, None, 0) for row in snapshot[tables.index("runs")]
        ]
        snapshot[tables.index("messages")] = [
            (*row, 1, "question", None) for row in snapshot[tables.index("messages")]
        ]
        sessions = db.execute("TABLE app.sessions ORDER BY access_hash").fetchall()
        db.execute("CREATE TABLE app.account_units (bad_column text)")
    with pytest.raises(psycopg.Error):
        install(owner, DB_PASSWORD, ADMIN, PASSWORD)
    with psycopg.connect(owner) as db:
        assert db.execute("TABLE app.sessions ORDER BY access_hash").fetchall() == sessions
        db.execute("DROP TABLE app.account_units")
    install(owner, DB_PASSWORD, ADMIN, PASSWORD)
    with psycopg.connect(owner) as db:
        upgraded = db.execute("TABLE app.sessions ORDER BY access_hash").fetchall()
        assert [row[:-2] for row in upgraded] == sessions
        assert all(row[-1] is False for row in upgraded)
        assert upgraded[0][-2] and upgraded[0][-2] != upgraded[1][-2]
        with pytest.raises(psycopg.errors.ForeignKeyViolation), db.transaction():
            db.execute("UPDATE app.users SET unit_id = gen_random_uuid()")
        with pytest.raises(psycopg.errors.UniqueViolation), db.transaction():
            db.execute("UPDATE app.sessions SET login_session_id = %s", (upgraded[0][-2],))
    install(owner, DB_PASSWORD, ADMIN, token_urlsafe())
    with psycopg.connect(owner) as db:
        assert db.execute("TABLE app.sessions ORDER BY access_hash").fetchall() == upgraded
        assert [db.execute(f"TABLE app.{t}").fetchall() for t in tables] == snapshot
        assert db.execute("""SELECT to_regclass('app.sessions_user_idx'),
                    to_regclass('app.users_email_key')""").fetchone() == (
            "app.sessions_user_idx",
            "app.users_email_key",
        )
    with browser(make_conninfo(owner, user="ctu_api", password=DB_PASSWORD)) as legacy:
        # Existing fixture hashes come from generate_series(1,2), with refresh offset by 2.
        legacy.headers["Authorization"] = "Bearer 1"
        legacy.cookies.set(identity.COOKIE, "3")
        session = legacy.get("me").json()["login_session_id"]
        rotated = legacy.post("auth/refresh")
        assert rotated.status_code == 200
        legacy.headers["Authorization"] = "Bearer " + rotated.json()["access_token"]
        assert legacy.get("me").json()["login_session_id"] == session
        login(legacy)
        assert legacy.get("me").json()["login_session_id"] != session


def test_session_key_requires_consent_and_matched_cookie_and_survives_rotation(
    database: str,
) -> None:
    with browser(database) as web, browser(database) as second:
        path = "me/session-key"
        assert web.get(path).status_code == 401
        login(web)
        assert web.get(path).status_code == 403
        me = web.post("me/terms", json={"accepted": True}).json()
        assert "key" not in me
        issued = web.get(path)
        assert issued.headers["cache-control"] == "no-store"
        first = issued.json()
        key_length = len(b64decode(first["key"], validate=True))
        assert key_length == 32
        assert first["login_session_id"] == me["login_session_id"]
        original = web.headers["Authorization"]
        missing = second.get(path, headers={"Authorization": original})
        assert missing.status_code == 401
        with browser(database) as restarted:
            restarted.cookies.set(identity.COOKIE, web.cookies[identity.COOKIE])
            resumed = restarted.get(path, headers={"Authorization": original})
            if resumed.json() != first:
                pytest.fail("Key changed across API instances with the same session root")
        login(second)
        mismatch = second.get(path, headers={"Authorization": original})
        assert mismatch.status_code == 401
        other = second.get(path).json()
        if other["key"] == first["key"]:
            pytest.fail("Independent logins received the same key")
        assert other["login_session_id"] != first["login_session_id"]
        rotated = web.post("auth/refresh")
        assert rotated.status_code == 200
        assert web.get(path).status_code == 401
        web.headers["Authorization"] = "Bearer " + rotated.json()["access_token"]
        if web.get(path).json() != first:
            pytest.fail("Refresh changed the session key")
        assert web.get("me").json()["login_session_id"] == first["login_session_id"]
        assert web.post("auth/logout").status_code == 204
        assert web.get(path).status_code == 401
        if second.get(path).json() != other:
            pytest.fail("Logout changed another session's key")
        login(web)
        if web.get(path).json()["key"] == first["key"]:
            pytest.fail("New login reused old key")
        changed = web.post(
            "me/password", json={"current_password": PASSWORD, "new_password": token_urlsafe()}
        )
        assert changed.status_code == 204
        assert second.get(path).status_code == 401


def test_session_secret_is_distinct_and_32_bytes() -> None:
    key = token_bytes(32)
    for invalid in (key, token_bytes(31)):
        with pytest.raises(ValueError):
            create_app("", message_key=key, session_key=invalid)


USERS = "admin/users"
CREATE = {
    "email": "new@example.org",
    "password": PASSWORD,
    "role": "USER",
    "unit_name": "Khoa Tin học",
    "position": "Giảng viên",
}


def consent(web: TestClient, email: str = ADMIN) -> dict[str, Any]:
    login(web, email)
    me: dict[str, Any] = web.post("me/terms", json={"accepted": True}).json()
    return me


@pytest.mark.parametrize("role", ["USER", "LEGAL_OFFICER"])
def test_admin_create_and_search_accounts_and_deny_non_admin(database: str, role: str) -> None:
    with browser(database) as admin, browser(database) as web:
        login(admin)
        denied = admin.post(USERS, json=CREATE)
        assert denied.status_code == 403
        actor = admin.post("me/terms", json={"accepted": True}).json()["id"]
        payload = {**CREATE, "email": CREATE["email"].upper(), "role": role}
        created = admin.post(USERS, json=payload)
        assert created.status_code == 201
        user = created.json()
        assert set(user) == {
            "id",
            "email",
            "full_name",
            "role",
            "version",
            "unit",
            "locked",
            "position",
        }
        assert user["version"] == 1 and not user["locked"] and user["role"] == role
        assert user["unit"]["name"] == CREATE["unit_name"] and user["unit"]["account_only"] is True
        assert user["email"] == CREATE["email"] and user["position"] == CREATE["position"]
        assert admin.get(f"{USERS}/{user['id']}").json() == user
        duplicate = admin.post(USERS, json=CREATE)
        assert duplicate.status_code == 409
        conflict = admin.post(
            USERS, json={**CREATE, "email": "a@example.org", "unit_name": "  khoa  tin HỌC "}
        )
        assert conflict.status_code == 409
        for invalid in (
            {"role": "ADMIN"},
            {"password": " " * 18},
            {"password": "short"},
            {"locked": False},
            {"position": " "},
            {"unit_id": str(uuid4())},
        ):
            rejected = admin.post(USERS, json={**payload, **invalid})
            assert rejected.status_code == 422
        items = []
        cursor = None
        while True:
            page = admin.post(USERS + "/search", json={"limit": 2, "cursor": cursor}).json()
            items.extend(page["items"])
            cursor = page["next_cursor"]
            if not cursor:
                break
            assert len(items) <= 4
        assert len(items) == len({i["id"] for i in items}) == 4
        assert {i["role"] for i in items} == {"USER", "LEGAL_OFFICER", "ADMIN"}
        for filters, want in [
            ({"email": "NEw@", "role": role, "locked": False}, [user]),
            ({"locked": True}, []),
            ({"email": "%"}, []),
        ]:
            assert admin.post(USERS + "/search", json=filters).json()["items"] == want
        profile = consent(web, CREATE["email"])
        assert profile["role"] == role and profile["id"] == user["id"]
        forbidden = web.post(USERS, json=payload)
        assert forbidden.status_code == 403
        assert web.post(USERS + "/search", json={}).status_code == 403
        assert web.get(f"{USERS}/{actor}").status_code == 403
        assert web.patch(f"{USERS}/{actor}", json={"version": 1, "locked": True}).status_code == 403


def test_full_name_search_and_profile_updates_preserve_omitted_fields(database: str) -> None:
    with browser(database) as admin, browser(database) as web:
        consent(admin)
        created = admin.post(USERS, json={**CREATE, "full_name": "  Nguyễn An  "}).json()
        assert created["full_name"] == "Nguyễn An"
        path = f"{USERS}/{created['id']}"
        assert admin.post(USERS + "/search", json={"query": "NGUYỄN"}).json()["items"] == [created]
        assert admin.post(USERS + "/search", json={"query": "NEW@"}).json()["items"] == [created]
        assert admin.post(USERS + "/search", json={"email": "nguyễn"}).json()["items"] == []
        assignment = {"version": 1, "position": "Chuyên viên", "unit_id": created["unit"]["id"]}
        assert admin.patch(path, json=assignment).json()["full_name"] == "Nguyễn An"
        changed = admin.patch(path, json={**assignment, "version": 2, "full_name": "Lê An"})
        assert changed.json()["full_name"] == "Lê An"
        me = consent(web, CREATE["email"])
        assert me["full_name"] == "Lê An"
        prefs = {**assignment, "version": me["version"], "form_of_address": "Thầy/Cô"}
        assert web.patch("me/preferences", json={**prefs, "full_name": "a\nb"}).status_code == 422
        assert web.patch("me/preferences", json=prefs).json()["full_name"] == "Lê An"
        prefs["version"] += 1
        assert web.patch("me/preferences", json={**prefs, "full_name": None}).status_code == 200
        assert admin.get(path).json()["full_name"] is None


def test_profile_ownership_and_admin_optimistic_updates(database: str, owner: str) -> None:
    with browser(database) as admin, browser(database) as web, psycopg.connect(owner) as db:
        me = consent(admin)
        peer = db.execute(
            """INSERT INTO app.users(email,role,password_hash) VALUES ('peer@example.org','ADMIN','x') RETURNING id"""
        ).fetchone()
        assert peer
        db.commit()
        for target in (peer[0], me["id"]):
            for change in ({"locked": True}, {"role": "USER"}, {"unit_name": "C", "position": "D"}):
                assert (
                    admin.patch(f"{USERS}/{target}", json={"version": 1, **change}).status_code
                    == 403
                )
        user = admin.post(USERS, json=CREATE).json()
        path = f"{USERS}/{user['id']}"
        assert admin.get(f"{USERS}/{uuid4()}").status_code == 404
        changed = admin.patch(
            path, json={"version": 1, "position": "Trưởng phòng", "unit_name": "Đơn vị mới"}
        ).json()
        profile = consent(web, CREATE["email"])
        assert profile["unit"] == changed["unit"] and profile["position"] == "Trưởng phòng"
        assert {u["id"] for u in web.get("me/units").json()} == {
            user["unit"]["id"],
            changed["unit"]["id"],
        }
        prefs = {
            "unit_id": user["unit"]["id"],
            "position": " Trợ lý ",
            "form_of_address": "Thầy/Cô",
            "version": profile["version"],
        }
        for extra in (
            {"email": ADMIN},
            {"role": "ADMIN"},
            {"unit_name": "Khoa"},
            {"id": me["id"]},
            {"unit_id": str(uuid4())},
            {"position": "  "},
        ):
            assert web.patch("me/preferences", json={**prefs, **extra}).status_code == 422
        saved = web.patch("me/preferences", json=prefs)
        assert saved.status_code == 200
        assert web.get("me").json() == saved.json()
        assert saved.json()["unit"] == user["unit"] and saved.json()["position"] == "Trợ lý"
        assert saved.json()["form_of_address"] == "Thầy/Cô" and saved.json()["role"] == "USER"
        assert web.patch("me/preferences", json=prefs).status_code == 409
        assert (
            admin.patch(
                path, json={"version": profile["version"], "role": "LEGAL_OFFICER"}
            ).status_code
            == 409
        )
        assert (
            admin.patch("me/preferences", json={**prefs, "version": me["version"]}).status_code
            == 200
        )
        for invalid in (
            {"role": "ADMIN"},
            {"role": "USER", "locked": True},
            {"form_of_address": "Trung tính"},
            {"password": PASSWORD},
        ):
            rejected = admin.patch(path, json={"version": saved.json()["version"], **invalid})
            assert rejected.status_code == 422
        assert web.get("me/session-key").status_code == 200


def test_parallel_creation_and_management_audit(
    database: str, owner: str, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO, logger="ctu.requests")
    with browser(database) as admin, psycopg.connect(owner) as db:
        actor = consent(admin)["id"]
        ready = Barrier(2, timeout=5)

        def create(i: int) -> Any:
            ready.wait()
            return admin.post(USERS, json={**CREATE, "unit_name": f"Đơn vị {i}"})

        with ThreadPoolExecutor(max_workers=2) as workers:
            created, duplicate = sorted(workers.map(create, range(2)), key=lambda r: r.status_code)
        assert (created.status_code, duplicate.status_code) == (201, 409)
        assert len(admin.get("me/units").json()) == 1
        target = created.json()["id"]
        path = f"{USERS}/{target}"
        invalid = admin.patch(path, json={"version": 1, "role": "ADMIN"})
        csrf = admin.patch(path, json={}, headers={"Origin": "invalid"})
        role = admin.patch(path, json={"version": 1, "role": "LEGAL_OFFICER"})
        stale = admin.patch(path, json={"version": 1, "locked": True})
        locked = admin.patch(path, json={"version": 2, "locked": True})
        unlocked = admin.patch(path, json={"version": 3, "locked": False})
        for response, status, action in [
            (locked, 200, "lock_user"),
            (unlocked, 200, "unlock_user"),
            (created, 201, "create_user"),
            (duplicate, 409, "create_user"),
            (invalid, 422, "update_user"),
            (csrf, 403, "update_user"),
            (role, 200, "change_role"),
            (stale, 409, "lock_user"),
        ]:
            assert response.status_code == status
            event = db.execute(
                "SELECT actor,target,action,result FROM app.audit_log WHERE request_id=%s",
                (response.headers["X-Request-ID"],),
            ).fetchone()
            assert event == (actor, target, action, "success" if status < 400 else "failure")
            visible = read_event(admin, response.headers["X-Request-ID"])
            assert tuple(visible[k] for k in ("actor", "target", "action", "result")) == event
        traces = [json.loads(r.getMessage()) for r in caplog.records if r.name == "ctu.requests"]
        assert traces and all(set(t) == {"request_id", "status"} for t in traces)
        for sensitive in (
            *CREATE.values(),
            admin.cookies[identity.COOKIE],
            admin.headers["Authorization"],
            "Đơn vị",
        ):
            if sensitive in caplog.text:
                pytest.fail("Private account data reached request logs")


@pytest.mark.parametrize("relogin", [False, True])
def test_logout_while_refresh_rotates_revokes_same_login(
    database: str, owner: str, relogin: bool
) -> None:
    with (
        browser(database) as web,
        browser(database) as peer,
        psycopg.connect(owner, autocommit=True) as db,
        ThreadPoolExecutor(2) as pool,
    ):
        consent(web)
        peer.headers["Authorization"] = web.headers["Authorization"]
        peer.cookies.set(identity.COOKIE, web.cookies[identity.COOKIE])
        db.execute("""CREATE FUNCTION app.pause_rotation() RETURNS trigger LANGUAGE plpgsql AS $$
                      BEGIN PERFORM pg_advisory_xact_lock(29001); RETURN coalesce(NEW,OLD); END $$""")
        db.execute("""CREATE TRIGGER pause_rotation BEFORE UPDATE OR DELETE ON app.sessions
                       FOR EACH ROW EXECUTE FUNCTION app.pause_rotation()""")
        db.execute("SELECT pg_advisory_lock(29001)")
        try:
            refreshing = pool.submit(web.post, "auth/refresh")
            for _ in range(100):
                if db.execute(
                    "SELECT 1 FROM pg_locks WHERE objid=29001 AND NOT granted"
                ).fetchone():
                    break
                sleep(0.02)
            else:
                pytest.fail("Refresh did not reach barrier")
            action = (
                pool.submit(peer.post, "auth/login", json={"email": ADMIN, "password": PASSWORD})
                if relogin
                else pool.submit(peer.post, "auth/logout")
            )
            for _ in range(100):
                if db.execute(
                    "SELECT 1 FROM pg_locks WHERE locktype='transactionid' AND NOT granted"
                ).fetchone():
                    break
                sleep(0.02)
            else:
                pytest.fail("Replacement did not reach barrier")
        finally:
            db.execute("SELECT pg_advisory_unlock(29001)")
        rotated = refreshing.result()
        assert rotated.status_code == 200
        assert action.result().status_code == (200 if relogin else 204)
        web.headers["Authorization"] = "Bearer " + rotated.json()["access_token"]
        assert web.get("me/session-key").status_code == 401
        assert web.post("auth/refresh").status_code == 401


@pytest.mark.parametrize("change", [{"locked": True}, {"role": "LEGAL_OFFICER"}])
def test_management_racing_refresh_revokes_all_logins(
    database: str, change: dict[str, Any]
) -> None:
    with (
        browser(database) as admin,
        browser(database) as web,
        browser(database) as second,
        ThreadPoolExecutor(2) as pool,
    ):
        consent(admin)
        email = "user@example.org"
        user = consent(web, email)
        login(second, email)
        assert web.get("me/session-key").status_code == 200
        path = f"{USERS}/{user['id']}"
        barrier = Barrier(2, timeout=5)

        def refresh() -> Any:
            barrier.wait()
            return web.post("auth/refresh")

        refreshing = pool.submit(refresh)
        barrier.wait()
        updated = admin.patch(path, json={"version": user["version"], **change})
        assert updated.status_code == 200
        response = refreshing.result()
        assert response.status_code in (200, 401)
        if response.status_code == 200:
            web.headers["Authorization"] = "Bearer " + response.json()["access_token"]
        if "locked" in change:
            blocked = web.post("auth/login", json={"email": email, "password": PASSWORD})
            assert blocked.status_code == 401
            assert (
                admin.patch(
                    path, json={"version": updated.json()["version"], "locked": False}
                ).status_code
                == 200
            )
        for client in web, second:
            assert client.get("me").status_code == 401
            assert client.get("me/session-key").status_code == 401
            assert client.post("auth/refresh").status_code == 401
        login(web, email)
        profile = web.get("me").json()
        assert profile["role"] == change.get("role", "USER")
        if "role" in change:
            assert (
                admin.patch(path, json={"version": profile["version"], "role": "USER"}).status_code
                == 200
            )
            assert web.post("auth/refresh").status_code == 401
            assert web.get("me/session-key").status_code == 401


def test_management_audit_failure_rolls_back_revocation(database: str, owner: str) -> None:
    with (
        browser(database) as admin,
        browser(database) as web,
        psycopg.connect(owner, autocommit=True) as db,
    ):
        actor = consent(admin)
        user = consent(web, "user@example.org")
        path = f"{USERS}/{user['id']}"
        db.execute("""ALTER TABLE app.audit_log ADD CONSTRAINT reject_success
                    CHECK (action!='lock_user' OR result!='success') NOT VALID""")
        result = admin.patch(path, json={"version": user["version"], "locked": True})
        assert result.status_code == 500
        assert web.get("me").json() == user
        audit_row = db.execute(
            "SELECT actor,target,action,result FROM app.audit_log WHERE request_id=%s",
            (result.headers["X-Request-ID"],),
        ).fetchone()
        assert audit_row == (actor["id"], user["id"], "lock_user", "failure")
        visible = read_event(admin, result.headers["X-Request-ID"])
        assert tuple(visible[k] for k in ("actor", "target", "action", "result")) == audit_row
        denied = web.patch(f"{USERS}/{actor['id']}", json={"version": 1, "locked": True})
        assert denied.status_code == 403
        assert db.execute(
            "SELECT actor,target,result FROM app.audit_log WHERE request_id=%s",
            (denied.headers["X-Request-ID"],),
        ).fetchone() == (user["id"], actor["id"], "failure")


def test_switch_from_admin_while_patch_waits_for_target(database: str, owner: str) -> None:
    with (
        browser(database) as admin,
        browser(database) as switch,
        psycopg.connect(owner, autocommit=True) as db,
        ThreadPoolExecutor(2) as pool,
    ):
        consent(admin)
        switch.cookies.set(identity.COOKIE, admin.cookies[identity.COOKIE])
        email = "user@example.org"
        target = db.execute("SELECT id FROM app.users WHERE email=%s", (email,)).fetchone()
        assert target
        # Pause successful login with the target row locked, before replacing the ADMIN cookie.
        db.execute("""CREATE FUNCTION app.pause_switch() RETURNS trigger LANGUAGE plpgsql AS $$
                      BEGIN PERFORM pg_advisory_xact_lock(29002); RETURN OLD; END $$""")
        db.execute("""CREATE TRIGGER pause_switch BEFORE DELETE ON app.rate_limits
                      FOR EACH ROW EXECUTE FUNCTION app.pause_switch()""")
        db.execute("SELECT pg_advisory_lock(29002)")
        try:
            signing_in = pool.submit(
                switch.post, "auth/login", json={"email": email, "password": PASSWORD}
            )
            for _ in range(250):
                if db.execute(
                    "SELECT 1 FROM pg_locks WHERE objid=29002 AND NOT granted"
                ).fetchone():
                    break
                sleep(0.02)
            else:
                pytest.fail("Login did not reach barrier")
            patch = pool.submit(
                admin.patch, f"{USERS}/{target[0]}", json={"version": 1, "locked": True}
            )
            for _ in range(250):
                if db.execute(
                    "SELECT 1 FROM pg_locks WHERE locktype='transactionid' AND NOT granted"
                ).fetchone():
                    break
                sleep(0.02)
            else:
                pytest.fail("Admin did not wait for target")
        finally:
            db.execute("SELECT pg_advisory_unlock(29002)")
        assert signing_in.result().status_code == 200
        assert patch.result().status_code == 401
        assert admin.get("me").status_code == 401
        assert switch.post("auth/refresh").status_code == 200


def test_forbidden_admin_patch_counts_towards_account_limit(database: str) -> None:
    with browser(database, account_limit=3) as web:
        actor = consent(web, "user@example.org")
        forbidden = web.patch(f"{USERS}/{actor['id']}", json={"version": 1, "locked": True})
        assert forbidden.status_code == 403
        assert web.get("me").status_code == 429
        assert web.post("auth/logout").status_code == 204


def test_expiry_during_profile_update_rolls_back(database: str, owner: str) -> None:
    with browser(database) as web, psycopg.connect(owner, autocommit=True) as db:
        before = consent(web)
        db.execute("""CREATE FUNCTION app.expire_access() RETURNS trigger LANGUAGE plpgsql AS $$
                      BEGIN UPDATE app.sessions SET access_expires_at=clock_timestamp()
                      WHERE user_id=NEW.id; RETURN NEW; END $$""")
        db.execute("""CREATE TRIGGER expire_access AFTER UPDATE ON app.users
                      FOR EACH ROW EXECUTE FUNCTION app.expire_access()""")
        response = web.patch(
            "me/preferences",
            json={
                "version": before["version"],
                "unit_id": None,
                "position": "Trợ lý",
                "form_of_address": "Thầy/Cô",
            },
        )
        assert response.status_code == 401
        assert web.get("me").json() == before


def test_overview_only_returns_aggregates_to_admin(database: str) -> None:
    with browser(database) as web:
        assert web.get("admin/overview").status_code == 401
        for email in ("user@example.org", "legal_officer@example.org"):
            consent(web, email)
            assert web.get("admin/overview").status_code == 403
        consent(web)
        details = web.get("admin/overview")
        assert details.status_code == 200
        assert details.json() == {
            "users": 3,
            "documents": 0,
            "questions": 0,
            "pending": 0,
            "feedback": 0,
            "failed_imports": 0,
            "failed_build": False,
            "worker": False,
            "active": False,
            "model": None,
        }


def test_audit_admin_can_find_login_and_account_by_request(database: str) -> None:
    with browser(database) as admin:
        actor = consent(admin)["id"]
        created = admin.post(USERS, json=CREATE)
        assert created.status_code == 201
        response = admin.post(SEARCH, json={})
        assert response.status_code == 200
        assert response.headers["cache-control"] == "no-store"
        latest, first = response.json()["items"]
        assert datetime.fromisoformat(latest["occurred_at"]).utcoffset() is not None
        assert latest == {
            "request_id": created.headers["X-Request-ID"],
            "occurred_at": latest["occurred_at"],
            "actor": actor,
            "action": "create_user",
            "target": created.json()["id"],
            "result": "success",
        }
        assert first["actor"] == first["target"] == actor
        assert first["action"] == "login"
        assert response.json()["next_cursor"] is None


def test_audit_upgrade_004_atomic_repeatable_and_append_only(empty_database: str) -> None:
    with psycopg.connect(empty_database) as owner:
        install_legacy(owner, ("001", "002", "003", "004"))
        row = owner.execute("""INSERT INTO app.audit_log SELECT gen_random_uuid(), now(),
                             'anonymous','login','account','failure' RETURNING *""").fetchone()
        owner.commit()
        # The missing result column breaks the grant after index creation.
        owner.execute("ALTER TABLE app.audit_log RENAME COLUMN result TO bad_result")
        owner.commit()
        with pytest.raises(psycopg.Error):
            install(empty_database, DB_PASSWORD, ADMIN, PASSWORD)
        assert owner.execute("SELECT to_regclass('app.audit_recent')").fetchone() == (None,)
        assert owner.execute("""SELECT has_column_privilege(
            'ctu_api','app.audit_log','actor','SELECT')""").fetchone() == (False,)
        owner.execute("ALTER TABLE app.audit_log RENAME COLUMN bad_result TO result")
        owner.commit()
    for _ in range(2):
        install(empty_database, DB_PASSWORD, ADMIN, PASSWORD)
    with psycopg.connect(empty_database, user="ctu_api", password=DB_PASSWORD) as api:
        assert api.execute("TABLE app.audit_log").fetchall() == [row]
        for statement in (
            "UPDATE app.audit_log SET actor='anonymous'",
            "DELETE FROM app.audit_log",
            "TRUNCATE app.audit_log",
        ):
            with pytest.raises(psycopg.errors.InsufficientPrivilege), api.transaction():
                api.execute(statement)


def test_audit_detail_is_admin_only_and_read_only(database: str, owner: str) -> None:
    with browser(database) as admin, browser(database) as web, psycopg.connect(owner) as db:
        login(admin)
        assert admin.post(SEARCH, json={}).status_code == 403
        assert admin.get(f"{AUDIT}/{uuid4()}").status_code == 403
        actor = consent(admin)["id"]
        event = admin.post(SEARCH, json={}).json()["items"][0]
        path = f"{AUDIT}/{event['request_id']}"
        assert admin.get(path).json() == event
        assert admin.get(f"{AUDIT}/{uuid4()}").status_code == 404
        assert admin.get(f"{AUDIT}/invalid").status_code == 422
        for method in ("PATCH", "DELETE", "PUT", "POST"):
            assert admin.request(method, path).status_code == 405
        for route in (AUDIT, SEARCH):
            for method in ("PATCH", "DELETE", "PUT"):
                assert admin.request(method, route).status_code in {404, 405}

        def denied(client: TestClient, code: int) -> None:
            for response in (client.get(path), client.post(SEARCH, json={})):
                assert response.status_code == code
                assert actor not in response.text and event["request_id"] not in response.text

        denied(web, 401)
        login(web, "user@example.org")
        denied(web, 403)
        for email in ("user@example.org", "legal_officer@example.org"):
            consent(web, email)
            denied(web, 403)
        db.execute("UPDATE app.sessions SET access_expires_at=now() WHERE user_id=%s", (actor,))
        db.commit()
        denied(admin, 401)
        login(admin)
        assert admin.post("auth/logout").status_code == 204
        denied(admin, 401)
        login(admin)
        db.execute("UPDATE app.users SET locked=true WHERE id=%s", (actor,))
        db.commit()
        denied(admin, 401)


def test_audit_filters_boundaries_and_cursor(database: str, owner: str) -> None:
    with browser(database) as admin, psycopg.connect(owner) as db:
        actor = consent(admin)["id"]
        ids = [str(uuid4()) for _ in range(6)]
        start = "2026-12-01T00:00:00+07:00"
        end = "2026-12-02T00:00:00+07:00"
        for i, key in enumerate(ids):
            db.execute(
                "INSERT INTO app.audit_log VALUES (%s,%s,%s,'change_config','configuration',%s)",
                (
                    key,
                    end if i == 5 else start,
                    actor if i != 4 else "anonymous",
                    "success" if i < 3 else "failure",
                ),
            )
        db.commit()

        def keys(**filters: object) -> list[str]:
            response = admin.post(SEARCH, json=filters)
            assert response.status_code == 200
            return [row["request_id"] for row in response.json()["items"]]

        ordered = [ids[5], *sorted(ids[:5], reverse=True)]
        assert keys(target="configuration") == ordered
        assert keys(action="change_config") == ordered
        assert keys(result="failure") == [key for key in ordered if key in ids[3:]]
        assert keys(actor="anonymous") == [ids[4]]
        assert keys(request_id=ids[1]) == [ids[1]]
        assert keys(since=start, until=end, action="change_config") == ordered[1:]
        assert keys(
            since="2026-11-30T17:00:00Z",
            until=end,
            actor=actor,
            action="change_config",
            target="configuration",
            result="failure",
        ) == [ids[3]]
        assert keys(action="login", target="configuration") == []
        cursor = None
        found: list[str] = []
        for _ in range(3):
            page = admin.post(
                SEARCH, json={"action": "change_config", "limit": 2, "cursor": cursor}
            ).json()
            assert len(page["items"]) == 2
            found.extend(row["request_id"] for row in page["items"])
            cursor = page["next_cursor"]
        assert cursor is None and found == ordered

        # A newer event between pages must not push older entries across a cursor.
        first = admin.post(SEARCH, json={"action": "change_config", "limit": 2}).json()
        assert [row["request_id"] for row in first["items"]] == ordered[:2]
        newest = str(uuid4())
        db.execute(
            """INSERT INTO app.audit_log VALUES
               (%s,'2026-12-03T00:00:00+07:00',%s,'change_config','configuration','success')""",
            (newest, actor),
        )
        db.commit()
        for _ in range(2):
            assert keys(action="change_config", cursor=first["next_cursor"]) == ordered[2:]
        assert keys(action="change_config") == [newest, *ordered]

        for invalid in (
            {"limit": 0},
            {"limit": 101},
            {"limit": True},
            {"limit": "2"},
            {"cursor": "invalid"},
            {"cursor": str(uuid4())},
            {"request_id": 1},
            {"actor": ADMIN},
            {"target": "not-a-target"},
            {"action": "unknown"},
            {"result": "error"},
            {"extra": True},
            {"until": "2026-12-01T00:00:00"},
            {"since": 12345},
            {"since": "12345"},
            {"since": end, "until": start},
            {"since": start, "until": start},
        ):
            rejected = admin.post(SEARCH, json=invalid)
            assert rejected.status_code == 422 and ADMIN not in rejected.text


def test_audit_no_private_fields_even_for_legacy_text(
    database: str, owner: str, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO, logger="ctu.requests")
    with browser(database) as admin, psycopg.connect(owner) as db:
        actor = consent(admin)["id"]
        private = [
            ADMIN,
            "0900000038",
            "000038000038",
            "0000380000380000",
            PASSWORD,
            admin.headers["Authorization"].split()[1],
            admin.cookies[identity.COOKIE],
            admin.get("me/session-key").json()["key"],
            "api-key-" + token_urlsafe(),
            "secret-" + token_urlsafe(),
            "question-" + token_urlsafe(),
            "answer-" + token_urlsafe(),
            "memory-" + token_urlsafe(),
            "private-chat-" + token_urlsafe(),
        ]
        hashed = db.execute("SELECT password_hash FROM app.users WHERE id=%s", (actor,)).fetchone()
        assert hashed
        private.append(hashed[0])
        payload = " ".join(private)
        rejected = admin.post(USERS, json={**CREATE, "extra": payload})
        assert rejected.status_code == 422
        stored = db.execute("TABLE app.audit_log").fetchall()
        # Simulate a legacy writer separately. New HTTP writes must be clean at rest.
        key = str(uuid4())
        db.execute(
            "INSERT INTO app.audit_log VALUES (%s,clock_timestamp(),%s,%s,%s,'failure')",
            (key, payload, payload, payload),
        )
        db.execute("""INSERT INTO app.audit_log VALUES
                       (gen_random_uuid(),now(),'account','login','anonymous','failure')""")
        db.commit()
        page = admin.post(SEARCH, json={})
        detail = admin.get(f"{AUDIT}/{key}")
        invalid = admin.post(SEARCH, json={"action": payload})
        assert invalid.status_code == 422
        assert page.status_code == detail.status_code == 200
        assert rejected.headers["X-Request-ID"] in caplog.text
        for marker in private:
            if any(
                marker in surface
                for surface in (
                    str(stored),
                    page.text,
                    detail.text,
                    caplog.text,
                    invalid.text,
                    rejected.text,
                )
            ):
                pytest.fail("Private marker reached audit or logs")
        assert detail.json() == page.json()["items"][0]
        assert all(detail.json()[field] is None for field in ("actor", "action", "target"))


@pytest.mark.parametrize("detail", [False, True])
@pytest.mark.parametrize("missing", [False, True])
@pytest.mark.parametrize("change", ["expired", "revoked", "demoted"])
def test_audit_session_changes_while_waiting_for_read(
    database: str, owner: str, detail: bool, change: str, missing: bool
) -> None:
    with browser(database) as admin, psycopg.connect(owner) as db, ThreadPoolExecutor() as pool:
        actor = consent(admin)["id"]
        event = admin.post(SEARCH, json={}).json()["items"][0]
        key = str(uuid4()) if missing else event["request_id"]
        filters = {"cursor": key} if missing else {}
        db.execute("SET LOCAL lock_timeout = '3s'")
        db.execute("LOCK TABLE app.audit_log IN ACCESS EXCLUSIVE MODE")
        try:
            read = (
                pool.submit(admin.get, f"{AUDIT}/{key}")
                if detail
                else pool.submit(admin.post, SEARCH, json=filters)
            )
            for _ in range(500):
                if db.execute("""SELECT 1 FROM pg_locks WHERE relation='app.audit_log'::regclass
                              AND NOT granted""").fetchone():
                    break
                sleep(0.01)
            else:
                pytest.fail("Audit read did not reach the locked table")
            if change == "demoted":
                db.execute("UPDATE app.users SET role='USER' WHERE id=%s", (actor,))
            elif change == "revoked":
                db.execute("DELETE FROM app.sessions WHERE user_id=%s", (actor,))
            else:
                db.execute(
                    "UPDATE app.sessions SET access_expires_at=clock_timestamp() WHERE user_id=%s",
                    (actor,),
                )
        finally:
            db.commit()
        response = read.result(timeout=5)
        assert response.status_code == (403 if change == "demoted" else 401)
        assert event["request_id"] not in response.text


def test_audit_configuration_event_from_fixture(database: str) -> None:
    with browser(database) as admin:
        actor = consent(admin)["id"]
        key = str(uuid4())
        with psycopg.connect(database, row_factory=dict_row) as fixture:
            audit.record(fixture, key, UUID(actor), "change_config", "success", target=None)
        event = admin.get(f"{AUDIT}/{key}").json()
        assert event["action"] == "change_config"
        assert event["actor"] == actor and event["target"] == "configuration"


@pytest.mark.parametrize("detail", [False, True])
def test_audit_expiry_while_waiting_for_session_lock(
    database: str, owner: str, detail: bool
) -> None:
    with browser(database) as admin, psycopg.connect(owner) as db, ThreadPoolExecutor() as pool:
        actor = consent(admin)["id"]
        event = admin.post(SEARCH, json={}).json()["items"][0]
        db.execute(
            "UPDATE app.sessions SET access_expires_at=clock_timestamp()+interval '3 seconds' WHERE user_id=%s",
            (actor,),
        )
        db.commit()
        db.execute("SELECT 1 FROM app.sessions WHERE user_id=%s FOR UPDATE", (actor,))
        try:
            read = (
                pool.submit(admin.get, f"{AUDIT}/{event['request_id']}")
                if detail
                else pool.submit(admin.post, SEARCH, json={})
            )
            for _ in range(250):
                if db.execute(
                    "SELECT 1 FROM pg_locks WHERE pg_backend_pid()=ANY(pg_blocking_pids(pid))"
                ).fetchone():
                    break
                sleep(0.01)
            else:
                pytest.fail("Audit reader did not wait for session lock")
            db.execute(
                """SELECT pg_sleep(greatest(0, extract(epoch FROM
                        access_expires_at-clock_timestamp()))+0.1) FROM app.sessions WHERE user_id=%s""",
                (actor,),
            )
        finally:
            db.commit()
        assert read.result(timeout=5).status_code == 401


@pytest.mark.parametrize("email", [ADMIN, "legal_officer@example.org"])
def test_mobile_rejects_privileged_accounts_without_issuing_credentials(
    database: str, email: str
) -> None:
    with browser(database) as phone:
        for headers in (
            {"X-CTU-Client": "mobile-web"},
            {"Sec-CH-UA-Mobile": "?1"},
            {"Sec-CH-UA-Platform": '"Android"'},
            {"User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X)"},
            {"X-CTU-Client": "android"},
        ):
            if headers.get("X-CTU-Client") == "android":
                del phone.headers["Origin"]
            result = phone.post(
                "auth/login", headers=headers, json={"email": email, "password": PASSWORD}
            )
            assert result.status_code == 403 and "máy tính" in result.json()["detail"]
            assert "set-cookie" not in result.headers and "x-ctu-refresh" not in result.headers
            assert "access_token" not in result.json()
        assert (
            phone.post(
                "auth/login",
                headers={"X-CTU-Client": "android"},
                json={"email": email, "password": "wrong"},
            ).status_code
            == 401
        )


def test_mobile_web_credentials_are_bound_and_new_role_ends_all_sessions(database: str) -> None:
    with browser(database) as phone, browser(database) as web:
        consent(web)
        mobile = {"X-CTU-Client": "mobile-web"}
        assert web.get("me", headers=mobile).status_code == 401
        assert web.post("auth/refresh", headers={"Sec-CH-UA-Mobile": "?1"}).status_code == 401
        assert web.post(USERS + "/search", headers=mobile, json={}).status_code in (401, 403)
        phone.headers.update(mobile)
        user = consent(phone, "user@example.org")
        assert user["role"] == "USER"
        assert phone.post("auth/refresh", headers={"X-CTU-Client": "web"}).status_code == 401
        rotated = phone.post("auth/refresh")
        phone.headers["Authorization"] = "Bearer " + rotated.json()["access_token"]
        assert phone.get("me").json()["login_session_id"] == user["login_session_id"]
        assert phone.get("me", headers={"X-CTU-Client": "web"}).status_code == 401
        assert phone.post(USERS + "/search", json={}).status_code == 403
        changed = web.patch(
            f"{USERS}/{user['id']}", json={"version": user["version"], "role": "LEGAL_OFFICER"}
        )
        assert changed.status_code == 200
        assert phone.get("me").status_code == phone.post("auth/refresh").status_code == 401


def test_existing_mobile_session_cannot_acquire_privileges(database: str, owner: str) -> None:
    with browser(database) as phone, psycopg.connect(owner) as db:
        phone.headers["X-CTU-Client"] = "mobile-web"
        user = consent(phone, "user@example.org")
        db.execute("UPDATE app.users SET role='ADMIN' WHERE id=%s", (user["id"],))
        db.commit()
        assert phone.get("me").status_code == phone.post("auth/refresh").status_code == 401
        assert phone.post(USERS + "/search", json={}).status_code in (401, 403)
        with psycopg.connect(database, row_factory=dict_row) as api:
            assert not identity.session_active(
                api, UUID(user["id"]), UUID(user["login_session_id"])
            )


def test_android_native_login_and_rotation_do_not_use_browser_cookies(database: str) -> None:
    with browser(database) as phone:
        del phone.headers["Origin"]
        phone.headers["X-CTU-Client"] = "android"
        first = phone.post("auth/login", json={"email": "user@example.org", "password": PASSWORD})
        assert first.status_code == 200
        assert "set-cookie" not in first.headers
        assert set(first.json()) == {"access_token"}
        refresh = {"X-CTU-Refresh": first.headers["X-CTU-Refresh"]}
        rotated = phone.post("auth/refresh", headers=refresh)
        assert rotated.status_code == 200
        assert "set-cookie" not in rotated.headers
        assert rotated.headers["X-CTU-Refresh"] != refresh["X-CTU-Refresh"]
        assert phone.post("auth/refresh", headers=refresh).status_code == 401
        phone.headers["X-CTU-Refresh"] = rotated.headers["X-CTU-Refresh"]
        phone.headers["Authorization"] = "Bearer " + rotated.json()["access_token"]
        assert phone.post("auth/logout").status_code == 204
        assert phone.post("auth/refresh").status_code == 401


APP_ORIGIN = "https://ctu.localhost"


def test_android_binds_session_key_to_native_refresh_and_limits_webview(database: str) -> None:
    with browser(database) as phone, browser(database) as web:
        del phone.headers["Origin"]
        phone.headers["X-CTU-Client"] = "android"
        body = {"email": "user@example.org", "password": PASSWORD}
        token = phone.post("auth/login", json=body)
        secret = {"X-CTU-Refresh": token.headers["X-CTU-Refresh"]}
        phone.headers["Authorization"] = "Bearer " + token.json()["access_token"]
        view = {"Origin": APP_ORIGIN}
        preflight = phone.options(
            "me/terms",
            headers={
                **view,
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "content-type,authorization,x-ctu-client",
            },
        )
        assert preflight.headers.get("access-control-allow-origin") == APP_ORIGIN
        assert "access-control-allow-credentials" not in preflight.headers
        assert phone.get("me/session-key", headers=secret).status_code == 403
        accepted = phone.post("me/terms", headers=view, json={"accepted": True})
        assert accepted.status_code == 200
        assert accepted.headers.get("access-control-allow-origin") == APP_ORIGIN
        assert phone.get("me/session-key").status_code == 401
        key = phone.get("me/session-key", headers=secret)
        assert key.status_code == 200
        assert key.json()["login_session_id"] == accepted.json()["login_session_id"]
        assert phone.get("me/session-key", headers={**view, **secret}).status_code == 403
        assert phone.post("auth/login", headers=view, json=body).status_code == 403
        assert phone.post("admin/users/search", headers=view, json={}).status_code == 403
        assert web.post(
            "admin/users/search", headers={"Authorization": phone.headers["Authorization"]}, json={}
        ).status_code in (401, 403)
        web.cookies.set("__Host-ctu", secret["X-CTU-Refresh"])
        assert web.post("auth/refresh").status_code == 401
        login(web)
        assert web.post("auth/refresh", headers={"X-CTU-Client": "android"}).status_code == 403
        assert web.post("auth/refresh").status_code == 200
        assert phone.post("auth/refresh", headers=secret).status_code == 200


@pytest.mark.parametrize("missing", ["Authorization", "X-CTU-Refresh"])
def test_android_logout_needs_both_credentials(database: str, missing: str) -> None:
    with browser(database) as phone:
        del phone.headers["Origin"]
        phone.headers["X-CTU-Client"] = "android"
        login_response = phone.post(
            "auth/login", json={"email": "user@example.org", "password": PASSWORD}
        )
        pair = {
            "Authorization": "Bearer " + login_response.json()["access_token"],
            "X-CTU-Refresh": login_response.headers["X-CTU-Refresh"],
        }
        incomplete = {key: value for key, value in pair.items() if key != missing}
        assert phone.post("auth/logout", headers=incomplete).status_code == 401
        assert phone.post("auth/logout", headers=pair).status_code == 204


def test_android_logout_cannot_revoke_a_web_session_or_the_reverse(database: str) -> None:
    with browser(database) as web, browser(database) as phone, browser(database) as fresh:
        login(web)
        del phone.headers["Origin"]
        phone.headers["X-CTU-Client"] = "android"
        result = phone.post("auth/login", json={"email": "user@example.org", "password": PASSWORD})
        native = {"Authorization": "Bearer " + result.json()["access_token"]}
        web_access = {"Authorization": web.headers["Authorization"]}
        assert phone.post("auth/logout", headers=web_access).status_code == 401
        assert fresh.post("auth/logout", headers=native).status_code == 401
        mismatched = {**native, "X-CTU-Refresh": web.cookies["__Host-ctu"]}
        assert phone.post("auth/logout", headers=mismatched).status_code == 401
        assert web.get("me").status_code == 200
        assert phone.get("me", headers={**native, "Origin": APP_ORIGIN}).status_code == 200
