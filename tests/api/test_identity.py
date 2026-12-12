from collections.abc import Iterator
from datetime import datetime
from secrets import token_urlsafe
from time import sleep

import psycopg
import pytest
from argon2 import PasswordHasher
from fastapi.testclient import TestClient
from psycopg.conninfo import make_conninfo
from testcontainers.community.postgres import PostgresContainer

from ctu_assistant.api import create_app
from ctu_assistant.bootstrap import install

ORIGIN = "https://localhost:8443"
ADMIN = "admin@example.org"
PASSWORD = token_urlsafe(24)
DB_PASSWORD = token_urlsafe(24)


@pytest.fixture(scope="session")
def owner() -> Iterator[str]:
    with PostgresContainer("postgres:17.11-bookworm", driver=None) as db:
        yield db.get_connection_url()


@pytest.fixture
def database(owner: str) -> str:
    with psycopg.connect(owner) as db:
        db.execute("DROP SCHEMA IF EXISTS app CASCADE")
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
        create_app(dsn, origin=ORIGIN, **limits),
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
