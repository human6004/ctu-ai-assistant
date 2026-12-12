from datetime import datetime
from hashlib import sha256
from secrets import token_urlsafe
from typing import Annotated, Literal
from uuid import UUID

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from fastapi.security.utils import get_authorization_scheme_param
from psycopg import Connection
from psycopg.rows import DictRow
from psycopg_pool import ConnectionPool
from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    SecretStr,
    StrictBool,
    TypeAdapter,
    ValidationError,
)

from ctu_assistant import audit

from .limits import Limits, check_account, check_ip, check_password_attempt, throttled

router = APIRouter(dependencies=[Depends(check_ip)])
LOGIN_PATH = "/auth/login"
PASSWORD_PATH = "/me/password"
AUDITED = {LOGIN_PATH: "login", PASSWORD_PATH: "change_password"}
COOKIE = "__Host-ctu"
REFRESH_SECONDS = 7 * 86400
MIN_NEW_PASSWORD = 15
MAX_PASSWORD = 256
hasher = PasswordHasher()
dummy_hash = hasher.hash(token_urlsafe())
email_adapter = TypeAdapter(EmailStr)
type DB = Connection[DictRow]
type Pool = ConnectionPool[DB]
Bearer = Annotated[HTTPAuthorizationCredentials | None, Depends(HTTPBearer(auto_error=False))]


class Credentials(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: EmailStr
    password: SecretStr = Field(min_length=1, max_length=MAX_PASSWORD)


class Token(BaseModel):
    access_token: str


class Acceptance(BaseModel):
    model_config = ConfigDict(extra="forbid")
    accepted: StrictBool


class PasswordChange(BaseModel):
    model_config = ConfigDict(extra="forbid")
    current_password: SecretStr = Field(min_length=1, max_length=MAX_PASSWORD)
    new_password: SecretStr = Field(min_length=MIN_NEW_PASSWORD, max_length=MAX_PASSWORD)


class UserProfile(BaseModel):
    id: UUID
    email: str
    role: Literal["ADMIN", "LEGAL_OFFICER", "USER"]
    terms_accepted_at: datetime | None


def digest(value: str) -> bytes:
    return sha256(value.encode()).digest()


def normalized_email(value: object) -> str | None:
    """Validate email independently of credentials without propagating sensitive input."""
    try:
        return email_adapter.validate_python(value).lower()
    except ValidationError:
        return None


def verify_password(
    db: DB,
    email: str,
    encoded: str | None,
    password: SecretStr,
    limits: Limits,
    denied: HTTPException,
) -> None:
    key, attempts = check_password_attempt(db, email, limits)
    try:
        hasher.verify(encoded or dummy_hash, password.get_secret_value())
    except VerifyMismatchError:
        if attempts == limits.failed_limit:
            db.execute(
                """UPDATE app.rate_limits SET expires_at = clock_timestamp()
                   + make_interval(secs => %s) WHERE bucket = %s""",
                (limits.lock_seconds, key),
            )
            denied = throttled(limits.lock_seconds)
        # Preserve the failed attempt even when the request is rejected.
        db.commit()
        raise denied from None
    if encoded is None:
        raise denied
    db.execute("DELETE FROM app.rate_limits WHERE bucket = %s", (key,))


def session_profile(db: DB, token: str) -> UserProfile | None:
    row = db.execute(
        """SELECT u.id, u.email, u.role, u.terms_accepted_at
           FROM app.sessions s JOIN app.users u ON u.id = s.user_id
           WHERE s.access_hash = %s AND s.access_expires_at > now()""",
        (digest(token),),
    ).fetchone()
    return UserProfile(**row) if row else None


def authenticated(
    db: DB, credentials: HTTPAuthorizationCredentials | None, request: Request
) -> UserProfile:
    user = session_profile(db, credentials.credentials) if credentials else None
    if not user:
        raise HTTPException(401, "Phiên đăng nhập không hợp lệ hoặc đã hết hạn.")
    request.state.actor = user.id
    check_account(db, user.email, request.app.state.limits)
    return user


def issue_session(db: DB, user_id: UUID, response: Response) -> Token:
    access, refresh = token_urlsafe(), token_urlsafe()
    db.execute(
        """INSERT INTO app.sessions
           (access_hash, user_id, access_expires_at, refresh_hash, refresh_expires_at)
           VALUES (%s, %s, now() + interval '10 minutes', %s, now() + make_interval(secs => %s))""",
        (digest(access), user_id, digest(refresh), REFRESH_SECONDS),
    )
    response.set_cookie(
        COOKIE, refresh, max_age=REFRESH_SECONDS, httponly=True, secure=True, samesite="strict"
    )
    return Token(access_token=access)


@router.post(LOGIN_PATH, operation_id="login")
def login(request: Request, response: Response, body: Credentials) -> Token:
    pool: Pool = request.app.state.pool
    with pool.connection() as db:
        limits: Limits = request.app.state.limits
        email = body.email.lower()
        request.state.login_email = email
        check_account(db, email, limits)
        user = db.execute(
            "SELECT id, password_hash FROM app.users WHERE email = %s FOR UPDATE",
            (email,),
        ).fetchone()
        verify_password(
            db,
            email,
            user["password_hash"] if user else None,
            body.password,
            limits,
            HTTPException(401, "Email hoặc mật khẩu không đúng."),
        )
        assert user
        db.execute(
            "DELETE FROM app.sessions WHERE refresh_expires_at <= now() OR refresh_hash = %s",
            (digest(request.cookies.get(COOKIE, "")),),
        )
        audit.record(
            db,
            request.state.request_id,
            user["id"],
            AUDITED[LOGIN_PATH],
            "success",
            target=user["id"],
        )
        return issue_session(db, user["id"], response)


@router.post("/auth/refresh", operation_id="refresh")
def refresh(request: Request, response: Response) -> Token:
    pool: Pool = request.app.state.pool
    with pool.connection() as db:
        cookie_hash = digest(request.cookies.get(COOKIE, ""))
        user = db.execute(
            """SELECT u.email FROM app.sessions s JOIN app.users u ON u.id = s.user_id
               WHERE s.refresh_hash = %s""",
            (cookie_hash,),
        ).fetchone()
        if user:
            check_account(db, user["email"], request.app.state.limits)
        # One transaction consumes the old cookie and issues its replacement.
        old = db.execute(
            """DELETE FROM app.sessions WHERE refresh_hash = %s AND refresh_expires_at > now()
               RETURNING user_id""",
            (cookie_hash,),
        ).fetchone()
        if not old:
            raise HTTPException(401, "Phiên đã hết hạn. Vui lòng đăng nhập lại.")
        return issue_session(db, old["user_id"], response)


@router.post("/auth/logout", status_code=204, operation_id="logout")
def logout(request: Request, response: Response, credentials: Bearer) -> None:
    """Đăng xuất vẫn kiểm tra CSRF và hạn mức IP, miễn hạn mức tài khoản để thu hồi phiên."""
    pool: Pool = request.app.state.pool
    with pool.connection() as db:
        cookie = request.cookies.get(COOKIE)
        if credentials:
            # Access belongs to this tab. The cookie may have changed in a different tab.
            removed = db.execute(
                """DELETE FROM app.sessions WHERE access_hash = %s
                   AND (%s OR refresh_hash = %s)""",
                (digest(credentials.credentials), not cookie, digest(cookie or "")),
            )
            if not removed.rowcount:
                raise HTTPException(401, "Phiên đăng nhập đã thay đổi.")
        elif cookie:
            db.execute("DELETE FROM app.sessions WHERE refresh_hash = %s", (digest(cookie),))
        else:
            raise HTTPException(401, "Chưa đăng nhập.")
    response.delete_cookie(COOKIE, httponly=True, secure=True, samesite="strict")


@router.get("/me", operation_id="getProfile")
def profile(request: Request, credentials: Bearer) -> UserProfile:
    pool: Pool = request.app.state.pool
    with pool.connection() as db:
        return authenticated(db, credentials, request)


def require_consent(user: Annotated[UserProfile, Depends(profile)]) -> UserProfile:
    """Guard for Q&A routes, including streams. Read consent from the authenticated profile."""
    if user.terms_accepted_at is None:
        raise HTTPException(403, "Cần đồng ý xử lý dữ liệu cá nhân trước khi hỏi đáp.")
    return user


@router.post("/me/terms", operation_id="acceptTerms")
def accept_terms(request: Request, credentials: Bearer, body: Acceptance) -> UserProfile:
    pool: Pool = request.app.state.pool
    with pool.connection() as db:
        user = authenticated(db, credentials, request)
        if not body.accepted:
            db.commit()  # Only quota counters have changed.
            raise HTTPException(422, "Cần xác nhận đồng ý.")
        row = db.execute(
            """UPDATE app.users SET terms_accepted_at = coalesce(terms_accepted_at, now())
               WHERE id = %s RETURNING terms_accepted_at""",
            (user.id,),
        ).fetchone()
        assert row
        user.terms_accepted_at = row["terms_accepted_at"]
        return user


@router.post(PASSWORD_PATH, status_code=204, operation_id="changePassword")
def change_password(
    request: Request, response: Response, credentials: Bearer, body: PasswordChange
) -> None:
    pool: Pool = request.app.state.pool
    with pool.connection() as db:
        user = authenticated(db, credentials, request)
        row = db.execute(
            "SELECT password_hash FROM app.users WHERE id = %s FOR UPDATE", (user.id,)
        ).fetchone()
        verify_password(
            db,
            user.email,
            row["password_hash"] if row else None,
            body.current_password,
            request.app.state.limits,
            HTTPException(403, "Mật khẩu hiện tại không đúng."),
        )
        if body.current_password == body.new_password:
            db.commit()  # Keep rate limits without writing a new password.
            raise HTTPException(422, "Mật khẩu mới phải khác mật khẩu hiện tại.")
        db.execute(
            "UPDATE app.users SET password_hash = %s WHERE id = %s",
            (hasher.hash(body.new_password.get_secret_value()), user.id),
        )
        db.execute("DELETE FROM app.sessions WHERE user_id = %s", (user.id,))
        audit.record(
            db, request.state.request_id, user.id, AUDITED[PASSWORD_PATH], "success", target=user.id
        )
    response.delete_cookie(COOKIE, httponly=True, secure=True, samesite="strict")


def audit_failure(request: Request, action: str) -> None:
    # Also covers rejected payloads and failures that rolled back the business transaction.
    pool: Pool = request.app.state.pool
    actor = getattr(request.state, "actor", None)
    with pool.connection() as db:
        if not actor and action == AUDITED[PASSWORD_PATH]:
            scheme, bearer = get_authorization_scheme_param(request.headers.get("authorization"))
            if scheme.lower() == "bearer" and bearer:
                user = session_profile(db, bearer)
                actor = user.id if user else None
        target = actor
        if email := getattr(request.state, "login_email", None):
            owner = db.execute("SELECT id FROM app.users WHERE email = %s", (email,)).fetchone()
            target = owner["id"] if owner else None
        audit.record(db, request.state.request_id, actor, action, "failure", target=target)
