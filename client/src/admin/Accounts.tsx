import { useLayoutEffect, useRef, useState, type SubmitEvent } from "react";
import { UserPlus } from "lucide-react";
import { roles, type AccountProps } from "../account/Account";
import { accountError, useAccountData } from "../account/Settings";
import { StateView } from "../app/StateView";
import {
  Conflict, createUser, searchUsers, units, updateUser,
  type AccountUnit, type AdminUser, type GrantedRole, type UserSearch, type UpdateUserData,
} from "../transport/accounts";
import { passwordRules } from "../transport/session";
import "./admin.css";

function Filter({ label, value, options, onChange }: {
  label: string;
  value: string;
  options: string[];
  onChange: (value: string) => void;
}) {
  return <label>{label}
    <select className="control" value={value} onChange={event => onChange(event.target.value)}>
      <option value="">Tất cả</option>
      {Array.from(new Set(options)).map(option => <option value={option} key={option}>{Object.hasOwn(roles, option) ? roles[option as keyof typeof roles] : option}</option>)}
    </select>
  </label>;
}

const actionLabels = {
  lock: "Khóa", unlock: "Mở khóa", role: "Đổi vai trò", assignment: "Sửa công tác", create: "Cấp tài khoản",
};
type Action = "lock" | "unlock" | "role";
type Change = { account: AdminUser; action: Action | "assignment" };
type Row = { email: string; role: keyof typeof roles; unit: string; locked: boolean; position?: string | null };

function AccountList<T extends Row>({ items, label, change, edit }: {
  items: T[];
  label: string;
  change: (event: { account: T; action: Action }) => void;
  edit?: (account: T) => void;
}) {
  if (!items.length) return <StateView kind="empty" compact title="Không có tài khoản phù hợp" />;
  return <ul className="result-list admin-accounts" aria-label={label}>
    {items.map(account => {
      const action = account.locked ? "unlock" : "lock";
      return <li key={account.email}>
        <div>
          <strong>{account.email}</strong>
          <small>{[roles[account.role], account.unit, account.position].filter(Boolean).join(" · ")}</small>
        </div>
        <span className="state-badge">{status(account.locked)}</span>
        {account.role !== "ADMIN" && <div className="action-row">
          {edit && <button type="button" className="btn-secondary" onClick={() => edit(account)}>Sửa công tác</button>}
          <button type="button" className="btn-secondary" onClick={() => change({ account, action: "role" })}>{actionLabels.role}</button>
          <button type="button" className="btn-secondary" onClick={() => change({ account, action })}>{actionLabels[action]}</button>
        </div>}
      </li>;
    })}
  </ul>;
}

function Assignment({ offices, account }: { offices: AccountUnit[]; account?: AdminUser }) {
  const [unit, setUnit] = useState(account?.unit?.id ?? "");
  return <>
    <label>Đơn vị
      <select className="control" required name="unit" value={unit} onChange={event => setUnit(event.target.value)}>
        <option value="">Chọn đơn vị</option>
        <option value="new">Thêm đơn vị mới</option>
        {offices.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}
      </select>
    </label>
    {unit === "new" && <label>Tên đơn vị mới
      <input name="unit_name" className="control" required pattern=".*\S.*" maxLength={150} autoComplete="off" />
    </label>}
    <label>Chức danh
      <input name="position" className="control" required pattern=".*\S.*" maxLength={150}
        defaultValue={account?.position ?? ""} autoComplete="off" />
    </label>
    <small>Đơn vị chỉ dùng cho tài khoản, không xác định đối tượng áp dụng văn bản.</small>
  </>;
}

async function loadOffices(sid: string, required: boolean) {
  return required ? units(sid) : [];
}

function AccountDialog({ props, change, close }: {
  props: AccountProps; change: Change | "create"; close: (saved?: AdminUser, reload?: boolean) => void;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [error, setError] = useState<Error>();
  const [pending, setPending] = useState(false);
  const sid = props.user.login_session_id;
  const account = change === "create" ? undefined : change.account;
  const action = change === "create" ? "create" : change.action;
  const role = account?.role === "USER" ? "LEGAL_OFFICER" : "USER";
  const { value, state } = useAccountData(props, loadOffices, !account || action === "assignment");
  const { minLength, maxLength } = passwordRules.new_password;

  useLayoutEffect(() => {
    const element = dialog.current!;
    element.showModal();
    return () => element.close();
  }, []);

  async function submit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    if (pending) return;
    const data = new FormData(event.currentTarget);
    const unit = data.get("unit");
    if ((!account || action === "assignment") && !unit) return;
    const assignment = {
      position: String(data.get("position")).trim(),
      ...(unit === "new" ? { unit_name: String(data.get("unit_name")).trim() } : { unit_id: String(unit) }),
    };
    setError(undefined);
    setPending(true);
    try {
      if (!account) {
        close(await createUser(sid, {
          ...assignment, email: String(data.get("email")).trim(), password: String(data.get("password")),
          role: data.get("role") as GrantedRole,
        }));
      } else {
        const version = account.version;
        const body: UpdateUserData["body"] = action === "assignment" ? { ...assignment, version }
          : action === "role" ? { role, version } : { locked: !account.locked, version };
        close(await updateUser(sid, account.id, body));
      }
    } catch (error) {
      accountError(props, error, setError);
    } finally {
      setPending(false);
    }
  }

  return <dialog ref={dialog} className="preview-dialog" aria-label={actionLabels[action]}
    onCancel={event => { event.preventDefault(); if (!pending) close(); }}>
    <h2>{actionLabels[action]}</h2>
    <form className="preview-content admin-flow" id="account-action" onSubmit={submit} inert={pending} aria-busy={pending}>
      {account ? <strong>{account.email}</strong> : <>
        <label>Email<input className="control" required name="email" type="email" maxLength={254} autoComplete="off" /></label>
        <label>Mật khẩu ban đầu
          <input type="password" className="control" name="password" required pattern=".*\S.*"
            minLength={minLength} maxLength={maxLength} autoComplete="new-password" placeholder={`Ít nhất ${minLength} ký tự`} />
        </label>
        <label>Vai trò cấp<select className="control" name="role"><option value="USER">{roles.USER}</option><option value="LEGAL_OFFICER">{roles.LEGAL_OFFICER}</option></select></label>
      </>}
      {!account || action === "assignment" ? state ?? <Assignment offices={value ?? []} account={account} /> : <>
        <p>{action === "role" ? roles[account.role] + " → " + roles[role] :
          action === "lock" ? "Đang hoạt động → Đã khóa" : "Đã khóa → Đang hoạt động"}</p>
        <p>{action === "unlock" ? "Người dùng cần đăng nhập lại." :
          "Tất cả phiên đăng nhập của tài khoản này sẽ kết thúc. Thay đổi chưa lưu có thể mất."}</p>
      </>}
    </form>
    {error && <p className="admin-error" role="alert">{error.message}</p>}
    <div className="preview-actions">
      <button type="button" className="btn-secondary" disabled={pending} onClick={() => close()}>Hủy</button>
      {error instanceof Conflict && account ?
        <button type="button" className="btn-primary" onClick={() => close(undefined, true)}>Tải lại danh sách</button> :
        <button form="account-action" type="submit" className="btn-primary" disabled={pending || !!state}>
          {pending ? "Đang lưu…" : !account ? "Xác nhận cấp" : action === "assignment" ? "Lưu công tác" : "Xác nhận"}
        </button>}
    </div>
  </dialog>;
}

function status(locked: boolean) {
  return locked ? "Đã khóa" : "Đang hoạt động";
}

export function Accounts(props: AccountProps) {
  const [query, search] = useState<UserSearch>({});
  const [email, setEmail] = useState("");
  const [dialog, setDialog] = useState<"create" | Change>();
  const [notice, setNotice] = useState("");
  const { value, state } = useAccountData(props, searchUsers, query);
  function filter(filters: UserSearch) {
    setNotice("");
    search({ email: email.trim(), role: query.role, locked: query.locked, ...filters });
  }

  function close(saved?: AdminUser, reload?: boolean) {
    setDialog(undefined);
    if (saved) {
      setNotice((dialog === "create" ? "Đã cấp tài khoản " : "Đã cập nhật ") + saved.email + ".");
      if (dialog === "create") {
        setEmail(saved.email);
        search({ email: saved.email });
      } else search({ ...query });
    } else if (reload) search({ ...query });
  }

  return <section className="admin">
    <div className="shell-card admin-flow">
      <div className="page-tools">
        <h2>Quản lý tài khoản</h2>
        <button type="button" className="btn-primary" onClick={() => setDialog("create")}><UserPlus />Cấp tài khoản</button>
      </div>
      <form className="admin-grid" onSubmit={event => { event.preventDefault(); filter({}); }}>
        <label>Tìm theo email
          <input type="search" className="control" autoComplete="off" maxLength={254} value={email} onChange={event => setEmail(event.target.value)} />
        </label>
        <Filter label="Vai trò" options={["USER", "LEGAL_OFFICER", "ADMIN"]} value={query.role ?? ""}
          onChange={value => filter({ role: (value || null) as UserSearch["role"] })} />
        <Filter label="Trạng thái" options={[status(false), status(true)]} value={query.locked == null ? "" : status(query.locked)}
          onChange={value => filter({ locked: value ? value === status(true) : null })} />
        <div className="action-row">
          <button type="submit" className="btn-secondary">Tìm</button>
          {(email || query.email || query.role || query.locked != null) &&
            <button type="button" className="btn-secondary" onClick={() => { setEmail(""); setNotice(""); search({}); }}>Bỏ lọc</button>}
        </div>
      </form>
      {notice && <p role="status">{notice}</p>}
      {state ?? <AccountList label="Tài khoản" items={(value?.items ?? []).map(user => ({
        ...user, original: user, unit: user.unit?.name ?? "",
      }))} change={({ account, action }) => setDialog({ account: account.original, action })}
        edit={account => setDialog({ account: account.original, action: "assignment" })} />}
      {(query.cursor || value?.next_cursor) && <div className="action-row">
        {query.cursor && <button type="button" className="btn-secondary" onClick={() => search({ ...query, cursor: null })}>Trang đầu</button>}
        {value?.next_cursor && <button type="button" className="btn-secondary"
          onClick={() => search({ ...query, cursor: value.next_cursor })}>Trang sau</button>}
      </div>}
      {dialog && <AccountDialog props={props} change={dialog} close={close} />}
    </div>
  </section>;
}
