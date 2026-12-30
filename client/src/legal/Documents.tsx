import { useState } from "react";
import { ChevronRight, FilePlus2, Pencil } from "lucide-react";
import { formatDate } from "../app/date";
import { StateView } from "../app/StateView";
import { Back, Filter, Missing, SampleDialog } from "./Controls";
import { Versions, Relations } from "./Relations";
import { documents, type LegalDocument } from "./legal.sample";

function Metadata({ doc, close }: { doc?: LegalDocument; close: () => void }) {
  return <SampleDialog title={doc ? "Sửa metadata" : "Khai báo văn bản"} action="Lưu khai báo" onClose={close}>
    <p>Trường minh họa, chưa chốt danh sách metadata. Không đọc tệp.</p>
    <label>Tệp minh họa
      <select className="control" defaultValue={doc?.file ?? ""}>
        <option value="">Chưa chọn tệp</option>
        <option>de-nghi-mau.pdf</option>
        {documents.filter(item => item.file).map(item => <option key={item.file}>{item.file}</option>)}
      </select>
    </label>
    <label>Số hiệu<input className="control" defaultValue={doc?.number} /></label>
    <label htmlFor="legal-title">Trích yếu</label>
    <textarea id="legal-title" className="control" defaultValue={doc?.title} />
    <label>Cơ quan ban hành<input className="control" defaultValue={doc?.issuer} /></label>
    <label>Ngày ban hành<input type="date" className="control" defaultValue={doc?.issued} /></label>
    <label>Ngày có hiệu lực<input type="date" className="control" defaultValue={doc?.effective} /></label>
    <label>Ngày hết hiệu lực<input type="date" className="control" /></label>
    <label>Loại văn bản<input className="control" /></label>
    <label>Người ký<input className="control" /></label>
    <label>Lĩnh vực<input className="control" /></label>
    <label>Phạm vi áp dụng<input className="control" /></label>
    <label>Tình trạng hiệu lực<input className="control" /></label>
  </SampleDialog>;
}

function FileDetail({ doc }: { doc: LegalDocument }) {
  const [editing, setEditing] = useState(false);
  return <>
    <Back to="documents" label="Danh sách văn bản" />
    <section className="shell-card legal-flow">
      <div className="page-tools">
        <span>{doc.number} · <span className="state-badge">{doc.status}</span></span>
        <button className="btn-secondary" onClick={() => setEditing(true)}><Pencil />Sửa metadata</button>
      </div>
      <h2>{doc.title}</h2>
      {doc.status === "Đã sửa, chưa phát hành" &&
        <p className="legal-notice"><strong>Đang phục vụ</strong> · Quy chế phòng hội thảo. Trích yếu mới ở trên chỉ có trong bản khai báo.</p>}
      <dl className="legal-facts">
        <div><dt>Cơ quan ban hành</dt><dd>{doc.issuer}</dd></div>
        <div><dt>Ngày ban hành</dt><dd>{formatDate(doc.issued)}</dd></div>
        <div><dt>Ngày có hiệu lực</dt><dd>{formatDate(doc.effective)}</dd></div>
        <div><dt>Tệp minh họa</dt><dd>{doc.file || "Thiếu tệp gốc"}</dd></div>
      </dl>
      <details><summary>Lịch sử khai báo</summary>
        {doc.history.map(entry => <p key={entry}>{entry}</p>)}
      </details>
    </section>
    <Versions doc={doc} />
    <Relations doc={doc} />
    {editing && <Metadata doc={doc} close={() => setEditing(false)} />}
  </>;
}

export function Documents({ selected }: { selected?: string }) {
  const [query, setQuery] = useState("");
  const [status, setStatus] = useState("");
  const [creating, setCreating] = useState(false);
  if (selected) {
    const doc = documents.find(item => item.key === selected);
    return doc ? <FileDetail key={selected} doc={doc} /> : <Missing />;
  }
  const results = documents.filter(doc => (!status || doc.status === status) &&
    [doc.number, doc.title, doc.issuer].some(value => value.toLowerCase().includes(query.toLowerCase().trim())));
  return <>
    <div className="page-tools">
      <h2>Quản lý văn bản</h2>
      <button className="btn-primary" onClick={() => setCreating(true)}><FilePlus2 />Khai báo văn bản</button>
    </div>
    <section className="shell-card">
      <div className="legal-fields">
        <label>Tìm văn bản<input type="search" className="control" placeholder="Số hiệu, trích yếu, cơ quan"
          value={query} onChange={event => setQuery(event.target.value)} /></label>
        <Filter label="Trạng thái văn bản" value={status} options={documents.map(doc => doc.status)} onChange={setStatus} />
      </div>
      {results.length ? <ul className="legal-list" aria-label="Hồ sơ văn bản">
        {results.map(doc => <li key={doc.key}>
          <a href={"#/legal/documents/" + doc.key}>
            <span><small>{doc.number} · {formatDate(doc.issued)}</small>{doc.title}</span>
            <span className="state-badge">{doc.status}</span><ChevronRight />
          </a>
        </li>)}
      </ul> : <StateView kind="empty" title="Không có văn bản phù hợp"
        actions={<button className="btn-secondary" onClick={() => { setQuery(""); setStatus(""); }}>Bỏ lọc</button>} />}
    </section>
    {creating && <Metadata close={() => setCreating(false)} />}
  </>;
}
