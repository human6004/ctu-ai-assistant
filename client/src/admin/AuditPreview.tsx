import { useState } from "react";
import { AuditList } from "./Audit";
import { Filter } from "../legal/Controls";
import { audit } from "./admin.sample";

export function AuditPreview() {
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
    <AuditList events={filtered.map(event => ({ ...event, result: event.error ? "failure" : "success" }))} />
  </section>;
}
