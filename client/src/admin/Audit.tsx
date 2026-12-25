import { useState, type SubmitEvent } from "react";
import { ArrowLeft } from "lucide-react";
import type { AccountProps } from "../account/Account";
import { useAccountData } from "../account/Settings";
import { formatDate } from "../app/date";
import { StateView } from "../app/StateView";
import { auditDetail, searchAudit, type AuditEvent, type AuditSearch } from "../transport/audit";

const actions = {
  create_build: "Tạo tác vụ Builder", approve_release: "Xác nhận nội dung Graph Release",
  activate_release: "Kích hoạt Graph Release", rollback_release: "Rollback Graph Release",
  login: "Đăng nhập", change_password: "Đổi mật khẩu", update_preferences: "Cập nhật hồ sơ",
  search_users: "Tìm tài khoản", get_user: "Xem tài khoản", create_user: "Cấp tài khoản",
  update_user: "Sửa tài khoản", change_role: "Đổi vai trò", lock_user: "Khóa tài khoản",
  unlock_user: "Mở khóa tài khoản", change_assignment: "Sửa công tác", change_config: "Đổi cấu hình",
} satisfies Record<NonNullable<AuditEvent["action"]>, string>;

const targets: Record<string, string> = {
  account: "Tài khoản", configuration: "Cấu hình hệ thống", build_job: "Tác vụ Builder", release: "Graph Release",
};

const timeZone = "Asia/Ho_Chi_Minh";
const hidden = "Đã ẩn";
function display(event: AuditEvent) {
  const at = new Date(event.occurred_at);
  return {
    request_id: event.request_id,
    date: at.toLocaleDateString("sv-SE", { timeZone }),
    time: at.toLocaleTimeString("vi-VN", { timeZone, hourCycle: "h23" }),
    action: event.action ? actions[event.action] : hidden,
    actor: event.actor === "anonymous" ? "Chưa xác thực" : event.actor ?? hidden,
    target: event.target ? targets[event.target] ?? event.target : hidden,
    result: event.result,
  };
}

type Row = ReturnType<typeof display> & { error?: string };

function Detail({ account, id }: { account: AccountProps; id: string }) {
  const { state, value } = useAccountData(account, auditDetail, id);
  if (!value) return state;
  const row = display(value);
  return <>
    <p>Người thực hiện · {row.actor}</p>
    <p>Đối tượng · {row.target}</p>
    <p>request_id · <code>{row.request_id}</code></p>
    <p>Thời điểm · <time dateTime={value.occurred_at}>{row.time} · {formatDate(row.date)}</time></p>
  </>;
}

function Entry({ event, account }: { event: Row; account?: AccountProps }) {
  const [open, setOpen] = useState(false);
  const result = event.result === "failure" ? "Thất bại" : "Thành công";
  return <li>
    <details className="admin-event" onToggle={e => setOpen(e.currentTarget.open)}>
      <summary>
        <span>{event.action} · {event.target}</span>
        <span className="state-badge" data-status={result}>{result}</span>
        <small>{event.actor} · {event.time} · {formatDate(event.date)}</small>
      </summary>
      {account ? open && <Detail account={account} id={event.request_id} /> : <>
        <p>Đối tượng · {event.target}</p>
        <p>request_id · <code>{event.request_id}</code></p>
        {event.error && <p className="admin-error">{event.error}</p>}
      </>}
    </details>
  </li>;
}

export function AuditList({ events, account }: { events: Row[]; account?: AccountProps }) {
  return events.length ? <ul className="result-list" aria-label="Nhật ký thao tác">
    {events.map(event => <Entry key={event.request_id} event={event} account={account} />)}
  </ul> : <StateView kind="empty" compact title="Không có sự kiện phù hợp" />;
}

type Search = { filters: AuditSearch; cursors: string[] };

function Results({ account, search, change }: {
  account: AccountProps; search: Search; change: (next: Search) => void;
}) {
  const { filters, cursors } = search;
  const { state, value } = useAccountData(account, searchAudit, filters);
  if (!value) return state;
  function move(next: string[]) {
    change({ filters: { ...filters, cursor: next.at(-1) }, cursors: next });
  }
  const cursor = value.next_cursor;
  return <>
    <div className="page-tools">
      <span role="status">Trang {cursors.length + 1} · {value.items.length} sự kiện</span>
      <div className="action-row">
        {cursors.length > 0 && <button className="btn-secondary" onClick={() => move(cursors.slice(0, -1))}>Trang trước</button>}
        {cursor && <button className="btn-secondary" onClick={() => move([...cursors, cursor])}>Trang sau</button>}
      </div>
    </div>
    <AuditList events={value.items.map(display)} account={account} />
  </>;
}

const uuid = "[a-fA-F0-9]{8}(-[a-fA-F0-9]{4}){3}-[a-fA-F0-9]{12}";
const initial: Search = { filters: {}, cursors: [] };

export function Audit(account: AccountProps) {
  const [search, change] = useState(initial);
  const [invalid, setInvalid] = useState(false);

  function submit(e: SubmitEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = new FormData(e.currentTarget);
    const field = (key: string) => String(form.get(key)).trim() || null;
    const start = field("start");
    const end = field("end");
    if (start && end && start > end) return setInvalid(true);
    setInvalid(false);
    // Both date inputs include the selected day in Vietnam. The API excludes the upper bound.
    change({ cursors: [], filters: {
      request_id: field("request_id"), actor: field("actor"), target: field("target"),
      action: field("action") as AuditSearch["action"], result: field("result") as AuditSearch["result"],
      since: start && start + "T00:00:00+07:00",
      until: end && end + "T17:00:00Z",
    } });
  }

  return <div className="shell-page admin">
    <div className="admin-flow">
      <div className="page-tools admin-bar">
        <a href="#/admin"><ArrowLeft />Tổng quan quản trị</a>
      </div>
      <h2>Audit Log</h2>
      <section className="shell-card admin-flow">
        <div className="page-tools">
          <h3>Nhật ký thao tác · Chỉ đọc</h3>
          <small>Giờ Việt Nam (UTC+7)</small>
        </div>
        <form className="admin-grid" onSubmit={submit} autoComplete="off"
          onReset={() => { setInvalid(false); change(initial); }}>
          <label>Người thực hiện<input className="control" name="actor" list="actors" placeholder="UUID hoặc anonymous"
            pattern={uuid + "|anonymous"} maxLength={36} /></label>
          <datalist id="actors"><option value={account.user.id}>Tôi</option><option value="anonymous">Chưa xác thực</option></datalist>
          <label>Hành động<select className="control" name="action">
            <option value="">Tất cả</option>
            {Object.entries(actions).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
          </select></label>
          <label>Đối tượng<input className="control" name="target" list="targets" placeholder="UUID hoặc loại đối tượng"
            pattern={[uuid, ...Object.keys(targets)].join("|")} maxLength={36} /></label>
          <datalist id="targets">
            {Object.entries(targets).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
          </datalist>
          <label>Kết quả<select className="control" name="result">
            <option value="">Tất cả</option><option value="success">Thành công</option><option value="failure">Thất bại</option>
          </select></label>
          <label>Từ ngày<input type="date" className="control" name="start" max="9999-12-31" /></label>
          <label>Đến ngày<input type="date" className="control" name="end" max="9999-12-31" /></label>
          <label>Mã yêu cầu<input className="control" name="request_id" placeholder="request_id" pattern={uuid} maxLength={36} /></label>
          <div className="action-row">
            <button className="btn-primary">Tra cứu</button>
            <button type="reset" className="btn-secondary">Bỏ lọc</button>
          </div>
        </form>
        {invalid ? <p role="alert">Ngày kết thúc phải từ ngày bắt đầu trở đi.</p> :
          <Results key={JSON.stringify(search.filters)} account={account} search={search} change={change} />}
      </section>
    </div>
  </div>;
}
