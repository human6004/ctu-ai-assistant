import { useState, type SubmitEvent } from "react";
import { UserPlus } from "lucide-react";
import { StateView } from "../app/StateView";
import { Filter, SampleDialog } from "../legal/Controls";
import { passwordRules } from "../transport/session";
import { accounts, units } from "./admin.sample";

function CreateAccount({ close }: { close: () => void }) {
  const [error, setError] = useState<{ field: string; message: string }>();
  const [summary, setSummary] = useState("");
  const { minLength, maxLength } = passwordRules.new_password;

  function validation(field: string) {
    const invalid = error?.field === field;
    return { "aria-invalid": invalid, "aria-describedby": invalid ? "account-error" : undefined };
  }

  function check(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const email = form.querySelector<HTMLInputElement>('[type="email"]')!;
    const password = form.querySelector<HTMLInputElement>('[type="password"]')!;
    const title = form.querySelector<HTMLInputElement>('[name="title"]')!;
    if (!email.validity.valid || accounts.some(item => item.email === email.value.toLowerCase())) {
      setError({ field: "email", message: "Email không hợp lệ hoặc trùng tài khoản mẫu." });
      email.focus();
    } else if (!password.validity.valid || !password.value.trim()) {
      setError({ field: "password", message: `Mật khẩu minh họa cần từ ${minLength} đến ${maxLength} ký tự.` });
      password.focus();
    } else if (!title.value.trim()) {
      setError({ field: "title", message: "Nhập chức danh minh họa." });
      title.focus();
    } else {
      const data = new FormData(form);
      setSummary([email.value, data.get("role"), data.get("unit"), title.value.trim()].join(" · "));
    }
  }

  const alert = error && <p id="account-error" className="admin-error" role="alert">{error.message}</p>;
  return <SampleDialog title="Cấp tài khoản mẫu" action="Cấp tài khoản" onClose={close}>
    <p>Chỉ nhập thông tin minh họa. Không dùng mật khẩu thật.</p>
    <form noValidate className="admin-flow" onSubmit={check} onChange={() => { setError(undefined); setSummary(""); }}>
      <label>Email mẫu<input type="email" className="control" autoComplete="off" required maxLength={254} {...validation("email")} /></label>
      {error?.field === "email" && alert}
      <label>Mật khẩu ban đầu minh họa<input type="password" className="control" autoComplete="new-password"
        required minLength={minLength} maxLength={maxLength} placeholder={`Ít nhất ${minLength} ký tự`} {...validation("password")} /></label>
      {error?.field === "password" && alert}
      <div className="admin-grid">
        <label>Vai trò cấp<select className="control" name="role"><option>USER</option><option>LEGAL_OFFICER</option></select></label>
        <label>Đơn vị<select className="control" name="unit">{units.map(unit => <option key={unit}>{unit}</option>)}</select></label>
      </div>
      <label>Chức danh<input name="title" className="control" autoComplete="off" required {...validation("title")} /></label>
      {error?.field === "title" && alert}
      <button type="submit" className="btn-secondary">Kiểm tra biểu mẫu</button>
      {summary && <p role="status" ref={node => { node?.scrollIntoView({ block: "nearest" }); }}>
        Xem trước · {summary}
      </p>}
    </form>
  </SampleDialog>;
}

type Change = { account: typeof accounts[number]; action: "Khóa" | "Mở khóa" | "Đổi vai trò" };

export function Accounts() {
  const [role, setRole] = useState("");
  const [status, setStatus] = useState("");
  const [dialog, setDialog] = useState<"create" | Change>();
  const filtered = accounts.filter(item => (!role || item.role === role) && (!status || item.status === status));
  const close = () => setDialog(undefined);

  return <section className="shell-card admin-flow">
    <div className="admin-grid">
      <Filter label="Vai trò" options={accounts.map(item => item.role)} value={role} onChange={setRole} />
      <Filter label="Trạng thái" options={accounts.map(item => item.status)} value={status} onChange={setStatus} />
      <div className="action-row">
        {(role || status) && <button type="button" className="btn-secondary" onClick={() => { setRole(""); setStatus(""); }}>Bỏ lọc</button>}
        <button type="button" className="btn-primary" onClick={() => setDialog("create")}><UserPlus />Cấp tài khoản</button>
      </div>
    </div>
    {filtered.length ? <ul className="result-list admin-accounts" aria-label="Tài khoản mẫu">
      {filtered.map(account => {
        const action = account.status === "Đã khóa" ? "Mở khóa" : "Khóa";
        return <li key={account.email}>
          <div><strong>{account.email}</strong><small>{account.role} · {account.unit}</small></div>
          <span className="state-badge">{account.status}</span>
          <div className="action-row">
            <button type="button" className="btn-secondary" onClick={() => setDialog({ account, action: "Đổi vai trò" })}>Đổi vai trò</button>
            <button type="button" className="btn-secondary" onClick={() => setDialog({ account, action })}>{action}</button>
          </div>
        </li>;
      })}
    </ul> : <StateView kind="empty" compact title="Không có tài khoản phù hợp" />}
    {dialog === "create" ? <CreateAccount close={close} /> : dialog &&
      <SampleDialog title={dialog.action + " tài khoản"} action={dialog.action} onClose={close}>
        <strong>{dialog.account.email}</strong>
        <p>{dialog.action === "Đổi vai trò" ?
          dialog.account.role === "USER" ? "USER → LEGAL_OFFICER" : "LEGAL_OFFICER → USER" :
          dialog.action === "Khóa" ? "Đang hoạt động → Đã khóa" : "Đã khóa → Đang hoạt động"}</p>
        <p>Tài khoản và phiên đăng nhập giữ nguyên.</p>
      </SampleDialog>}
  </section>;
}
