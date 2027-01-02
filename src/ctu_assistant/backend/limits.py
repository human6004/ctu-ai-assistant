from hashlib import sha256

from fastapi import HTTPException, Request
from psycopg import Connection
from psycopg.rows import DictRow
from psycopg_pool import ConnectionPool
from pydantic import BaseModel, ConfigDict, PositiveInt


class Limits(BaseModel):
    model_config = ConfigDict(extra="forbid")
    failed_limit: PositiveInt = 5
    lock_seconds: PositiveInt = 300
    ip_limit: PositiveInt = 120
    account_limit: PositiveInt = 60
    window_seconds: PositiveInt = 60


def throttled(seconds: int) -> HTTPException:
    return HTTPException(
        429, "Quá nhiều lần thử. Vui lòng thử lại sau.", headers={"Retry-After": str(seconds)}
    )


def count(db: Connection[DictRow], key: bytes, seconds: int) -> tuple[int, int]:
    row = db.execute(
        """INSERT INTO app.rate_limits AS r (bucket, attempts, expires_at)
           VALUES (%s, 1, clock_timestamp() + make_interval(secs => %s))
           ON CONFLICT (bucket) DO UPDATE SET
             attempts = CASE WHEN r.expires_at <= clock_timestamp() THEN 1 ELSE r.attempts + 1 END,
             expires_at = CASE WHEN r.expires_at <= clock_timestamp()
                               THEN excluded.expires_at ELSE r.expires_at END
           RETURNING attempts, greatest(1, ceil(extract(epoch FROM expires_at - clock_timestamp())))::int AS retry""",
        (key, seconds),
    ).fetchone()
    assert row
    return row["attempts"], row["retry"]


def check_password_attempt(
    db: Connection[DictRow], email: str, limits: Limits
) -> tuple[bytes, int]:
    key = sha256(("failure:" + email).encode()).digest()
    attempts, retry = count(db, key, limits.lock_seconds)
    if attempts > limits.failed_limit:
        raise throttled(retry)
    return key, attempts


def quota_key(request: Request, key: str) -> bytes:
    # Document pages and progress polling must not exhaust session checks.
    if request.url.path.startswith("/api/v1/knowledge"):
        key = "knowledge:" + key
    return sha256(key.encode()).digest()


def check_ip(request: Request) -> None:
    pool: ConnectionPool[Connection[DictRow]] = request.app.state.pool
    limits: Limits = request.app.state.limits
    host = request.client.host if request.client else "unknown"
    with pool.connection() as db:
        hits, retry = count(db, quota_key(request, "ip:" + host), limits.window_seconds)
        if hits > limits.ip_limit:
            raise throttled(retry)
        if hits == 1:
            db.execute("DELETE FROM app.rate_limits WHERE expires_at <= now()")


def check_account(db: Connection[DictRow], email: str, request: Request) -> None:
    limits: Limits = request.app.state.limits
    key = quota_key(request, "account:" + email)
    hits, retry = count(db, key, limits.window_seconds)
    if hits > limits.account_limit:
        raise throttled(retry)
