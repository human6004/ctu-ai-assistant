import { useState } from "react";
import { formatDate } from "../app/date";
import { StateView } from "../app/StateView";
import { Filter } from "../legal/Controls";
import { audit } from "./admin.sample";

export function Audit() {
  const [actor, setActor] = useState("");
  const [date, setDate] = useState("");
  const [action, setAction] = useState("");
  const filtered = audit.filter(event => (!actor || event.actor === actor) &&
    (!date || event.date === date) && (!action || event.action === action));

  return <section className="shell-card admin-flow">
    <div className="page-tools">
      <h3>Nhật ký thao tác · Chỉ đọc</h3>
      <button type="button" className="btn-secondary"
        onClick={() => { setActor(""); setDate(""); setAction(""); }}>Bỏ lọc</button>
    </div>
    <div className="admin-grid">
      <Filter label="Người thực hiện" value={actor} onChange={setActor} options={audit.map(event => event.actor)} />
      <label>Ngày thực hiện<input type="date" className="control" value={date} onChange={event => setDate(event.target.value)} /></label>
      <Filter label="Hành động" value={action} onChange={setAction} options={audit.map(event => event.action)} />
    </div>
    {filtered.length ? <ul className="result-list" aria-label="Nhật ký thao tác">
      {filtered.map(event => {
        const result = event.error ? "Thất bại" : "Thành công";
        return <li key={event.request_id}>
          <details className="admin-event">
            <summary>
              <span>{event.action} · {event.target}</span>
              <span className="state-badge" data-status={result}>{result}</span>
              <small>{event.actor} · {event.time} · {formatDate(event.date)}</small>
            </summary>
            <p>Đối tượng · {event.target}</p>
            <p>request_id · <code>{event.request_id}</code></p>
            {event.error && <p className="admin-error">{event.error}</p>}
          </details>
        </li>;
      })}
    </ul> : <StateView kind="empty" compact title="Không có sự kiện phù hợp" />}
  </section>;
}
