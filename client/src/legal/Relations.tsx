import { useState } from "react";
import { Plus } from "lucide-react";
import { formatDate } from "../app/date";
import { SampleDialog } from "./Controls";
import { checks, documents, isVerified, relations, type LegalDocument } from "./legal.sample";

export function Versions({ doc }: { doc: LegalDocument }) {
  const [version, setVersion] = useState(doc.versions[0]);
  return <section className="shell-card legal-flow">
    <h3>Phiên bản và hiệu lực</h3>
    <div className="legal-timeline">
      {doc.versions.map(item => <button key={item.from} aria-pressed={version === item}
        onClick={() => setVersion(item)}>
        {item.until ? formatDate(item.from) + " – " + formatDate(item.until) : "Từ " + formatDate(item.from)}
      </button>)}
    </div>
    <div aria-live="polite">
      <strong>{version.basis}</strong>
      {version.clauses.map(clause => <p key={clause}>{clause}</p>)}
      <p>Điều khoản chuyển tiếp · {doc.transition || "Chưa có thông tin trong mẫu."}</p>
    </div>
  </section>;
}

function RelationList({ doc, incoming }: { doc: LegalDocument; incoming: boolean }) {
  const label = incoming ? "Tác động vào" : "Quan hệ đi ra";
  const items = relations.filter(item => (incoming ? item.to : item.from) === doc);
  return <div>
    <h4>{label}</h4>
    {items.length ? <ul className="legal-relations" aria-label={label}>
      {items.map(item => {
        const check = checks.find(entry => entry.key === item.check);
        const other = incoming ? item.from : item.to;
        const reference = other && <a href={"#/legal/documents/" + other.key}>{other.number}</a>;
        const pending = !item.verified && !isVerified(check);
        return <li key={`${item.from.key}-${item.type}-${item.to?.key ?? "missing"}-${item.basis}`}>
          <strong>{item.type}</strong>
          <p>Nguồn {incoming ? reference : doc.number} → Đích {incoming ? doc.number : reference ?? "Chưa rõ"}</p>
          <p>Ngày áp dụng · {formatDate(item.from.effective)}</p>
          <p>Căn cứ · {item.basis}</p>
          <span className={pending ? "legal-warning" : "state-badge"}>
            {pending ? "Chưa xác minh" : "Đã xác minh"}
          </span>
          {pending && check && check.status !== "Dẫn chiếu chưa xác minh" && <p>{check.status}</p>}
          {check && <a className="legal-back" href={"#/legal/review/" + check.key}>Đối chiếu {check.location}</a>}
        </li>;
      })}
    </ul> : <p>Chưa có quan hệ trong mẫu.</p>}
  </div>;
}

export function Relations({ doc }: { doc: LegalDocument }) {
  const [adding, setAdding] = useState(false);
  return <section className="shell-card">
    <div className="page-tools">
      <h3>Quan hệ pháp lý</h3>
      <button className="btn-secondary" onClick={() => setAdding(true)}><Plus />Khai báo quan hệ</button>
    </div>
    <div className="legal-fields">
      <RelationList doc={doc} incoming />
      <RelationList doc={doc} incoming={false} />
    </div>
    {adding && <SampleDialog title="Khai báo quan hệ" action="Ghi quan hệ" onClose={() => setAdding(false)}>
      <p>Chỉ nhập thử. Ngày áp dụng và tác động chưa được xác minh.</p>
      <label>Văn bản nguồn<input className="control" defaultValue={doc.number} /></label>
      <label>Văn bản đích<select className="control">
        <option value="">Chưa xác định</option>
        {documents.filter(item => item !== doc).map(item => <option key={item.key}>{item.number}</option>)}
      </select></label>
      <label>Loại quan hệ<select className="control">
        {Array.from(new Set(relations.map(item => item.type))).map(type => <option key={type}>{type}</option>)}
      </select></label>
      <label>Ngày áp dụng<input className="control" type="date" /></label>
      <label>Căn cứ<textarea className="control" /></label>
    </SampleDialog>}
  </section>;
}
