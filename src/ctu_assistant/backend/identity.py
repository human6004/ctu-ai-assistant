from base64 import b64encode
from datetime import datetime
from hashlib import sha256
from secrets import token_urlsafe
from typing import Annotated, Literal
from uuid import UUID

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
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


type Address = Literal["Anh/Chị", "Thầy/Cô", "Trung tính"]
type Role = Literal["ADMIN", "LEGAL_OFFICER", "USER"]


class AccountUnit(BaseModel):
    id: UUID
    name: str
    account_only: Literal[True]


class SessionKey(BaseModel):
    login_session_id: UUID
    key: str


class UserProfile(BaseModel):
    login_session_id: UUID
    full_name: str | None = None
    unit: AccountUnit | None
    position: str | None
    form_of_address: Address
    version: int
    id: UUID
    email: str
    role: Role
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


PROFILE_COLUMNS = """
    u.id, u.email, u.full_name, u.role, u.version, u.position,
    CASE WHEN a.id IS NOT NULL THEN
        json_build_object('id', a.id, 'name', a.name, 'account_only', true) END AS unit"""


def session_profile(db: DB, token: str, *, lock: bool = False) -> UserProfile | None:
    row = db.execute(
        f"""SELECT {PROFILE_COLUMNS}, s.login_session_id, u.terms_accepted_at, u.form_of_address
           FROM app.users u JOIN app.sessions s ON u.id = s.user_id
           LEFT JOIN app.account_units a ON a.id = u.unit_id
           WHERE NOT u.locked AND s.access_hash = %s AND s.access_expires_at > clock_timestamp()
             AND (u.role='USER' OR NOT (s.mobile OR %s))"""
        + (" FOR UPDATE OF u,s" if lock else ""),
        (digest(token), token.startswith("apk.")),  # Also cover APK sessions issued before 018.
    ).fetchone()
    return UserProfile(**row) if row else None


def active_session_role(
    db: DB, user_id: UUID, login_session_id: UUID, *, lock: bool = False
) -> Role | None:
    # Evaluate expiration only after acquiring both locks, even if the wait crossed expiry.
    row = db.execute(
        """WITH live AS MATERIALIZED (
            SELECT u.role, s.access_expires_at, s.refresh_expires_at
            FROM app.users u JOIN app.sessions s ON u.id=s.user_id
            WHERE u.id=%s AND s.login_session_id=%s AND NOT u.locked
              AND (u.role='USER' OR NOT s.mobile)
              AND u.terms_accepted_at IS NOT NULL"""
        + (" FOR SHARE OF u,s" if lock else "")
        + """) SELECT role FROM live WHERE access_expires_at>clock_timestamp()
              AND refresh_expires_at>clock_timestamp()""",
        (user_id, login_session_id),
    ).fetchone()
    role: Role | None = row["role"] if row else None
    return role


def session_active(db: DB, user_id: UUID, login_session_id: UUID, *, lock: bool = False) -> bool:
    return active_session_role(db, user_id, login_session_id, lock=lock) is not None


def guard_write(db: DB, user_id: UUID, login_session_id: UUID) -> None:
    # Check after any wait on the destination. Revocation rolls back this whole write.
    if not session_active(db, user_id, login_session_id, lock=True):
        raise HTTPException(401, "Phiên đăng nhập đã thay đổi.")


def authenticated(
    db: DB,
    credentials: HTTPAuthorizationCredentials | None,
    request: Request,
    *,
    lock: bool = False,
) -> UserProfile:
    if credentials and not matches_channel(request, credentials.credentials):
        raise HTTPException(401, "Phiên đăng nhập khác kênh.")
    user = session_profile(db, credentials.credentials) if credentials else None
    if not user:
        raise HTTPException(401, "Phiên đăng nhập không hợp lệ hoặc đã hết hạn.")
    request.state.actor = user.id
    check_account(db, user.email, request.app.state.limits)
    if lock and credentials:
        db.commit()  # Count rejected requests even when the business transaction rolls back.
        user = session_profile(db, credentials.credentials, lock=True)
        if not user:
            raise HTTPException(401, "Phiên đăng nhập đã thay đổi.")
    return user


def is_android(request: Request) -> bool:
    return request.headers.get("x-ctu-client") == "android"


def channel_prefix(request: Request) -> str:
    if is_android(request):
        return "apk."
    headers = request.headers
    agent = headers.get("user-agent", "").lower()
    if (
        headers.get("x-ctu-client") == "mobile-web"
        or headers.get("sec-ch-ua-mobile") == "?1"
        or headers.get("sec-ch-ua-platform", "").strip('"').lower() in {"android", "ios"}
        or any(marker in agent for marker in ("android", "iphone", "ipad", "ipod", "mobile"))
    ):
        return "mobile."
    return ""


def matches_channel(request: Request, token: str) -> bool:
    prefix = channel_prefix(request)
    return token.startswith(prefix) if prefix else "." not in token


def refresh_secret(request: Request, *, strict: bool = True) -> str:
    value = (
        request.headers.get("x-ctu-refresh", "")
        if is_android(request)
        else request.cookies.get(COOKIE, "")
    )
    if value and not matches_channel(request, value):
        if not strict:
            return ""
        raise HTTPException(401, "Phiên đăng nhập khác kênh.")
    return value


def issue_session(
    db: DB, user_id: UUID, request: Request, response: Response, *, previous: bytes | None = None
) -> Token:
    # The channel prefix is part of the hashed credential. Relabelling it invalidates it.
    prefix = channel_prefix(request)
    access, refresh = prefix + token_urlsafe(), prefix + token_urlsafe()
    if previous is None:
        db.execute(
            """INSERT INTO app.sessions
               (access_hash,user_id,access_expires_at,refresh_hash,refresh_expires_at,mobile)
               VALUES (%s,%s,now()+interval '10 minutes',%s,now()+make_interval(secs => %s),%s)""",
            (digest(access), user_id, digest(refresh), REFRESH_SECONDS, bool(prefix)),
        )
    else:
        # Rotate in place. A concurrent logout can still delete the original login by UUID.
        rotated = db.execute(
            """UPDATE app.sessions SET access_hash=%s,access_expires_at=now()+interval '10 minutes',
               refresh_hash=%s,refresh_expires_at=now()+make_interval(secs => %s),mobile=%s
               WHERE user_id=%s AND refresh_hash=%s AND refresh_expires_at>clock_timestamp()
               AND (NOT mobile OR %s)""",
            (
                digest(access),
                digest(refresh),
                REFRESH_SECONDS,
                bool(prefix),
                user_id,
                previous,
                bool(prefix),
            ),
        )
        if not rotated.rowcount:
            raise HTTPException(401, "Phiên đã hết hạn. Vui lòng đăng nhập lại.")
    if is_android(request):
        response.headers["X-CTU-Refresh"] = refresh
    else:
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
        # A concurrent refresh can replace the cookie while login waits on the account.
        previous = db.execute(
            "SELECT login_session_id FROM app.sessions WHERE refresh_hash=%s",
            (digest(refresh_secret(request, strict=False)),),
        ).fetchone()
        check_account(db, email, limits)
        user = db.execute(
            "SELECT id, role, password_hash FROM app.users WHERE email = %s AND NOT locked FOR UPDATE",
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
        if channel_prefix(request) and user["role"] != "USER":
            db.commit()  # Keep quota counters even though the password was correct.
            raise HTTPException(403, "Tài khoản này chỉ đăng nhập được trên máy tính.")
        db.execute(
            "DELETE FROM app.sessions WHERE refresh_expires_at <= now() OR login_session_id=%s",
            (previous["login_session_id"] if previous else None,),
        )
        audit.record(
            db,
            request.state.request_id,
            user["id"],
            AUDITED[LOGIN_PATH],
            "success",
            target=user["id"],
        )
        return issue_session(db, user["id"], request, response)


@router.post("/auth/refresh", operation_id="refresh")
def refresh(request: Request, response: Response) -> Token:
    pool: Pool = request.app.state.pool
    with pool.connection() as db:
        cookie_hash = digest(refresh_secret(request))
        user = db.execute(
            """SELECT u.email,u.id FROM app.users u JOIN app.sessions s ON u.id = s.user_id
               WHERE s.refresh_hash = %s""",
            (cookie_hash,),
        ).fetchone()
        denied = HTTPException(401, "Phiên đã hết hạn. Vui lòng đăng nhập lại.")
        if not user:
            raise denied
        check_account(db, user["email"], request.app.state.limits)
        if not db.execute(
            """SELECT id FROM app.users WHERE id=%s AND NOT locked
               AND (role='USER' OR NOT %s) FOR UPDATE""",
            (user["id"], bool(channel_prefix(request))),
        ).fetchone():
            raise denied
        return issue_session(db, user["id"], request, response, previous=cookie_hash)


@router.post("/auth/logout", status_code=204, operation_id="logout")
def logout(request: Request, response: Response, credentials: Bearer) -> None:
    """Đăng xuất vẫn kiểm tra CSRF và hạn mức IP, miễn hạn mức tài khoản để thu hồi phiên."""
    pool: Pool = request.app.state.pool
    with pool.connection() as db:
        cookie = refresh_secret(request)
        if credentials and not matches_channel(request, credentials.credentials):
            raise HTTPException(401, "Phiên đăng nhập khác kênh.")
        if is_android(request) and not (credentials and cookie):
            raise HTTPException(401, "Thiếu thông tin phiên Android.")
        if not credentials and not cookie:
            raise HTTPException(401, "Chưa đăng nhập.")
        # Bind both presented credentials to one login, even if rotation holds the row lock.
        removed = db.execute(
            """DELETE FROM app.sessions WHERE login_session_id=(
                  SELECT login_session_id FROM app.sessions
                  WHERE (%s OR access_hash=%s) AND (%s OR refresh_hash=%s))""",
            (
                not credentials,
                digest(credentials.credentials if credentials else ""),
                not cookie,
                digest(cookie or ""),
            ),
        )
        if not removed.rowcount:
            raise HTTPException(401, "Phiên đăng nhập đã thay đổi.")
    if not is_android(request):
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


@router.get("/me/session-key", operation_id="getSessionKey")
def session_key(request: Request, credentials: Bearer) -> SessionKey:
    pool: Pool = request.app.state.pool
    with pool.connection() as db:
        user = require_consent(authenticated(db, credentials, request, lock=True))
        if not db.execute(
            """SELECT 1 FROM app.sessions WHERE login_session_id=%s
                           AND refresh_hash=%s AND refresh_expires_at > clock_timestamp()""",
            (user.login_session_id, digest(refresh_secret(request))),
        ).fetchone():
            raise HTTPException(401, "Phiên đăng nhập đã thay đổi.")
        info = b"ctu:web-session:v1:" + user.id.bytes + user.login_session_id.bytes
        key = HKDF(algorithm=hashes.SHA256(), length=32, salt=None, info=info).derive(
            request.app.state.session_key
        )
        return SessionKey(
            login_session_id=user.login_session_id, key=b64encode(key).decode("ascii")
        )


@router.post("/me/terms", operation_id="acceptTerms")
def accept_terms(request: Request, credentials: Bearer, body: Acceptance) -> UserProfile:
    pool: Pool = request.app.state.pool
    with pool.connection() as db:
        user = authenticated(db, credentials, request, lock=True)
        if not body.accepted:
            db.commit()  # Only quota counters have changed.
            raise HTTPException(422, "Cần xác nhận đồng ý.")
        row = db.execute(
            """UPDATE app.users SET terms_accepted_at = coalesce(terms_accepted_at, now()),
               version=version + (terms_accepted_at IS NULL)::integer
               WHERE id = %s RETURNING terms_accepted_at,version""",
            (user.id,),
        ).fetchone()
        assert row
        user.version = row["version"]
        user.terms_accepted_at = row["terms_accepted_at"]
        return user


@router.post(PASSWORD_PATH, status_code=204, operation_id="changePassword")
def change_password(
    request: Request, response: Response, credentials: Bearer, body: PasswordChange
) -> None:
    pool: Pool = request.app.state.pool
    with pool.connection() as db:
        user = authenticated(db, credentials, request, lock=True)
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
            "UPDATE app.users SET password_hash = %s, version=version+1 WHERE id = %s",
            (hasher.hash(body.new_password.get_secret_value()), user.id),
        )
        db.execute("DELETE FROM app.sessions WHERE user_id = %s", (user.id,))
        audit.record(
            db, request.state.request_id, user.id, AUDITED[PASSWORD_PATH], "success", target=user.id
        )
    if not is_android(request):
        response.delete_cookie(COOKIE, httponly=True, secure=True, samesite="strict")


def audit_failure(request: Request, action: str) -> None:
    # Also covers rejected payloads and failures that rolled back the business transaction.
    pool: Pool = request.app.state.pool
    actor = getattr(request.state, "actor", None)
    with pool.connection() as db:
        if not actor and action != AUDITED[LOGIN_PATH]:
            scheme, bearer = get_authorization_scheme_param(request.headers.get("authorization"))
            if scheme.lower() == "bearer" and bearer:
                user = session_profile(db, bearer)
                actor = user.id if user else None
        target = (
            actor
            if action in {AUDITED[PASSWORD_PATH], "update_preferences"}
            else getattr(request.state, "target", None)
        )
        if email := getattr(request.state, "login_email", None):
            owner = db.execute("SELECT id FROM app.users WHERE email = %s", (email,)).fetchone()
            target = owner["id"] if owner else None
        audit.record(db, request.state.request_id, actor, action, "failure", target=target)
