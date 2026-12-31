"""Account management and self-service profile fields."""

from typing import Annotated, Literal, Self
from unicodedata import normalize
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    SecretStr,
    StrictBool,
    StringConstraints,
    model_validator,
)

from ctu_assistant import audit

from . import identity
from .identity import DB, AccountUnit, Bearer, Pool, UserProfile, authenticated, require_consent
from .limits import check_ip

router = APIRouter(dependencies=[Depends(check_ip)])
USERS = "/admin/users"
PREFERENCES = "/me/preferences"
type GrantedRole = Literal["USER", "LEGAL_OFFICER"]
type Label = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, min_length=1, max_length=150, pattern=r"^[^\x00-\x1F\x7F]+$"
    ),
]
type Version = Annotated[int, Field(strict=True, ge=1)]


class Payload(BaseModel):
    model_config = ConfigDict(extra="forbid")


type SearchText = Annotated[
    str, StringConstraints(strip_whitespace=True, max_length=254, pattern=r"^[^\x00]*$")
]


class UserSearch(Payload):
    email: SearchText | None = None
    query: SearchText | None = None
    role: identity.Role | None = None
    locked: StrictBool | None = None
    cursor: UUID | None = None
    limit: int = Field(default=20, ge=1, le=100, strict=True)


class AdminUser(BaseModel):
    id: UUID
    email: str
    full_name: str | None
    role: identity.Role
    locked: bool
    unit: AccountUnit | None
    position: str | None
    version: int


class UserPage(BaseModel):
    items: list[AdminUser]
    next_cursor: UUID | None


class Assignment(Payload):
    full_name: Label | None = None
    unit_id: UUID | None = None
    unit_name: Label | None = None
    position: Label

    @model_validator(mode="after")
    def one_unit(self) -> Self:
        if (self.unit_id is None) == (self.unit_name is None):
            raise ValueError("Chọn hoặc nhập tên đơn vị.")
        return self


class CreateUser(Assignment):
    email: EmailStr
    password: SecretStr = Field(
        min_length=identity.MIN_NEW_PASSWORD, max_length=identity.MAX_PASSWORD
    )
    role: GrantedRole

    @model_validator(mode="after")
    def nonblank(self) -> Self:
        if not self.password.get_secret_value().strip():
            raise ValueError("Mật khẩu trống.")
        return self


class ChangeAssignment(Assignment):
    version: Version

    @property
    def action(self) -> str:
        return "change_assignment"


class ChangeRole(Payload):
    version: Version
    role: GrantedRole

    @property
    def action(self) -> str:
        return "change_role"


class ChangeLock(Payload):
    version: Version
    locked: StrictBool

    @property
    def action(self) -> str:
        return "lock_user" if self.locked else "unlock_user"


class Preferences(Payload):
    version: Version
    full_name: Label | None = None
    unit_id: UUID | None
    position: Label | None
    form_of_address: identity.Address


def management_action(request: Request, path: str) -> str | None:
    if request.method == "PATCH" and path == PREFERENCES:
        return "update_preferences"
    if request.method == "POST":
        return {USERS: "create_user", USERS + "/search": "search_users"}.get(path)
    if request.method in {"GET", "PATCH"} and path.startswith(USERS + "/"):
        try:
            request.state.target = UUID(path.removeprefix(USERS + "/"))
        except ValueError:
            request.state.target = None
        if request.method == "GET":
            return "get_user"
        return str(getattr(request.state, "action", "update_user"))
    return None


def admin_profile(
    db: DB, request: Request, credentials: Bearer, *, lock: bool = True
) -> UserProfile:
    actor = authenticated(db, credentials, request, lock=lock)
    if not lock:
        db.commit()  # Count forbidden requests too, before the business transaction.
    return require_admin(actor)


def require_admin(actor: UserProfile) -> UserProfile:
    if require_consent(actor).role != "ADMIN":
        raise HTTPException(403, "Chỉ ADMIN được thực hiện thao tác này.")
    return actor


def record(db: DB, request: Request, actor: UserProfile, action: str, target: UUID | None) -> None:
    audit.record(db, request.state.request_id, actor.id, action, "success", target=target)


def check_version(current: int, expected: int) -> None:
    if current != expected:
        raise HTTPException(409, "Hồ sơ đã thay đổi. Vui lòng tải lại.")


def check_unit(db: DB, unit_id: UUID | None) -> None:
    if (
        unit_id
        and not db.execute("SELECT 1 FROM app.account_units WHERE id=%s", (unit_id,)).fetchone()
    ):
        raise HTTPException(422, "Đơn vị không tồn tại.")


def unit_for(db: DB, body: Assignment) -> UUID:
    if body.unit_id:
        check_unit(db, body.unit_id)
        return body.unit_id
    assert body.unit_name
    name = normalize("NFC", " ".join(body.unit_name.split()))
    row = db.execute(
        """INSERT INTO app.account_units(name,normalized_name) VALUES (%s,%s)
                       ON CONFLICT DO NOTHING RETURNING id""",
        (name, name.casefold()),
    ).fetchone()
    if not row:
        raise HTTPException(409, "Đơn vị đã có. Hãy chọn từ danh sách.")
    result: UUID = row["id"]
    return result


ADMIN_SELECT = f"""SELECT {identity.PROFILE_COLUMNS}, u.locked
                   FROM app.users u LEFT JOIN app.account_units a ON a.id=u.unit_id"""


def detail(db: DB, target: UUID) -> AdminUser:
    row = db.execute(ADMIN_SELECT + " WHERE u.id=%s", (target,)).fetchone()
    if not row:
        raise HTTPException(404, "Không tìm thấy tài khoản.")
    return AdminUser(**row)


@router.get("/me/units", operation_id="listAccountUnits")
def list_units(request: Request, credentials: Bearer) -> list[AccountUnit]:
    pool: Pool = request.app.state.pool
    with pool.connection() as db:
        authenticated(db, credentials, request)
        return [
            AccountUnit(**row, account_only=True)
            for row in db.execute("SELECT id,name FROM app.account_units ORDER BY normalized_name")
        ]


@router.patch(PREFERENCES, operation_id="updatePreferences")
def preferences(request: Request, credentials: Bearer, body: Preferences) -> UserProfile:
    pool: Pool = request.app.state.pool
    with pool.connection() as db:
        user = authenticated(db, credentials, request, lock=True)
        check_version(user.version, body.version)
        check_unit(db, body.unit_id)
        db.execute(
            """UPDATE app.users SET unit_id=%s,position=%s,form_of_address=%s,full_name=%s,
                      version=version+1 WHERE id=%s""",
            (
                body.unit_id,
                body.position,
                body.form_of_address,
                body.full_name if "full_name" in body.model_fields_set else user.full_name,
                user.id,
            ),
        )
        record(db, request, user, "update_preferences", user.id)
        assert credentials
        result = identity.session_profile(db, credentials.credentials)
        if not result:
            raise HTTPException(401, "Phiên đăng nhập đã thay đổi.")
        return result


@router.post(USERS + "/search", operation_id="searchUsers")
def search_users(request: Request, credentials: Bearer, body: UserSearch) -> UserPage:
    pool: Pool = request.app.state.pool
    with pool.connection() as db:
        actor = admin_profile(db, request, credentials)
        rows = db.execute(
            ADMIN_SELECT
            + """
            WHERE strpos(u.email,%(email)s)>0
              AND (strpos(u.email,%(query)s)>0 OR strpos(lower(u.full_name),%(query)s)>0)
              AND (%(role)s::text IS NULL OR u.role=%(role)s)
              AND (%(locked)s::boolean IS NULL OR u.locked=%(locked)s)
              AND (%(cursor)s::uuid IS NULL OR u.id>%(cursor)s)
            ORDER BY u.id LIMIT %(limit)s""",
            {
                **body.model_dump(),
                "email": (body.email or "").lower(),
                "query": (body.query or "").lower(),
                "limit": body.limit + 1,
            },
        ).fetchall()
        record(db, request, actor, "search_users", None)
        items = [AdminUser(**row) for row in rows[: body.limit]]
        return UserPage(items=items, next_cursor=items[-1].id if len(rows) > body.limit else None)


@router.post(USERS, operation_id="createUser", status_code=201)
def create_user(request: Request, credentials: Bearer, body: CreateUser) -> AdminUser:
    pool: Pool = request.app.state.pool
    with pool.connection() as db:
        actor = admin_profile(db, request, credentials)
        email = body.email.lower()
        request.state.login_email = email
        unit = unit_for(db, body)
        row = db.execute(
            """INSERT INTO app.users(email,password_hash,role,unit_id,position,full_name)
                          VALUES (%s,%s,%s,%s,%s,%s) ON CONFLICT(email) DO NOTHING RETURNING id""",
            (
                email,
                identity.hasher.hash(body.password.get_secret_value()),
                body.role,
                unit,
                body.position,
                body.full_name,
            ),
        ).fetchone()
        if not row:
            raise HTTPException(409, "Email đã được cấp tài khoản.")
        record(db, request, actor, "create_user", row["id"])
        return detail(db, row["id"])


@router.get(USERS + "/{id}", operation_id="getUser")
def get_user(request: Request, credentials: Bearer, id: UUID) -> AdminUser:
    pool: Pool = request.app.state.pool
    with pool.connection() as db:
        actor = admin_profile(db, request, credentials)
        user = detail(db, id)
        record(db, request, actor, "get_user", id)
        return user


@router.patch(USERS + "/{id}", operation_id="updateUser")
def update_user(
    request: Request,
    credentials: Bearer,
    id: UUID,
    body: ChangeRole | ChangeLock | ChangeAssignment,
) -> AdminUser:
    pool: Pool = request.app.state.pool
    request.state.action = body.action
    with pool.connection() as db:
        actor = admin_profile(db, request, credentials, lock=False)
        # A login switching from ADMIN to the target locks the target before deleting
        # the old session. Use the same order, and never lock another ADMIN here.
        target = db.execute(
            """SELECT version,role,locked,full_name FROM app.users
                           WHERE id=%s AND role<>'ADMIN' FOR UPDATE""",
            (id,),
        ).fetchone()
        assert credentials
        current = identity.session_profile(db, credentials.credentials, lock=True)
        if not current or current.login_session_id != actor.login_session_id:
            raise HTTPException(401, "Phiên đăng nhập đã thay đổi.")
        require_admin(current)
        if not target:
            detail(db, id)
            raise HTTPException(403, "Không thể quản trị tài khoản ADMIN.")
        check_version(target["version"], body.version)
        revoke = False
        if isinstance(body, ChangeRole):
            revoke = True
            if target["role"] == body.role:
                raise HTTPException(409, "Vai trò đã được đặt.")
            db.execute(
                "UPDATE app.users SET role=%s, version=version+1 WHERE id=%s", (body.role, id)
            )
        elif isinstance(body, ChangeLock):
            revoke = body.locked
            if target["locked"] == body.locked:
                raise HTTPException(409, "Trạng thái đã được đặt.")
            db.execute(
                "UPDATE app.users SET locked=%s, version=version+1 WHERE id=%s", (body.locked, id)
            )
        else:
            db.execute(
                """UPDATE app.users SET unit_id=%s,position=%s,full_name=%s,version=version+1
                        WHERE id=%s""",
                (
                    unit_for(db, body),
                    body.position,
                    body.full_name if "full_name" in body.model_fields_set else target["full_name"],
                    id,
                ),
            )
        if revoke:
            db.execute("DELETE FROM app.sessions WHERE user_id=%s", (id,))
        record(db, request, actor, body.action, id)
        return detail(db, id)
