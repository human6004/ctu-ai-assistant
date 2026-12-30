import { useRef, useState } from "react";
import { ChevronRight } from "lucide-react";
import { Back, Missing, SampleDialog } from "./Controls";
import { checks, isVerified, pendingChecks, type ProposalDraft } from "./legal.sample";

function Decision({ check }: { check: typeof checks[number] }) {
  const [basis, setBasis] = useState("");
  const [reason, setReason] = useState("");
  const [decision, setDecision] = useState<"Chấp nhận" | "Bác bỏ">();
  const input = useRef<HTMLTextAreaElement>(null);
  function cancel() {
    setDecision(undefined);
    setBasis("");
    setReason("");
    input.current?.focus();
  }
  return <section className="shell-card legal-flow">
    <h3>Xem xét đề xuất</h3>
    {check.blocked && <p className="legal-notice">{check.blocked}</p>}
    <div className="legal-fields">
      <label>Căn cứ bổ sung<textarea ref={input} className="control" value={basis}
        onChange={event => setBasis(event.target.value)} /></label>
      <label>Lý do bác bỏ<textarea className="control" value={reason} onChange={event => setReason(event.target.value)} /></label>
    </div>
    <p>Nhập căn cứ để xem trước chấp nhận hoặc nêu lý do để xem trước bác bỏ. Chỉ áp dụng cho mục này.</p>
    <div className="action-row">
      <button className="btn-primary" disabled={!!check.blocked || !basis.trim()}
        onClick={() => setDecision("Chấp nhận")}>Xem trước chấp nhận</button>
      <button className="btn-secondary" disabled={!reason.trim()}
        onClick={() => setDecision("Bác bỏ")}>Xem trước bác bỏ</button>
      <button className="btn-secondary" onClick={cancel}>Hủy nhập</button>
    </div>
    {decision && <SampleDialog title={decision + " đề xuất"} action="Xác nhận" onClose={cancel}>
      <strong>{check.document.number} · {check.location}</strong>
      <p>{decision === "Chấp nhận" ? basis : reason}</p>
      <p>Không ghi kết quả, thay đổi cơ cấu hoặc phê duyệt Graph Release.</p>
    </SampleDialog>}
  </section>;
}

export function Review({ selected, proposal }: { selected?: string; proposal?: ProposalDraft }) {
  if (!selected || selected === "pending") {
    const items = selected ? pendingChecks : checks;
    return <>
      <div className="page-tools">
        <h2>Đối chiếu và xác minh</h2>
        <a href={selected ? "#/legal/review" : "#/legal/review/pending"}>
          {selected ? "Xem tất cả" : "Chỉ xem cảnh báo"}
        </a>
      </div>
      <section className="shell-card">
        <ul className="legal-list" aria-label="Mục đối chiếu">
          {items.map(check => <li key={check.key}>
            <a href={"#/legal/review/" + check.key}>
              <span>{check.document.number} · {check.location}<small>{check.document.title}</small></span>
              <span className="state-badge">{check.status}</span><ChevronRight />
            </a>
          </li>)}
        </ul>
      </section>
    </>;
  }

  const check = checks.find(item => item.key === selected);
  if (!check) return <Missing />;
  const org = check.organization;
  const doc = check.document;
  return <>
    <Back to="review" label="Danh sách đối chiếu" />
    <section className="shell-card legal-flow">
      <h2>{check.status}</h2>
      <a href={"#/legal/documents/" + doc.key}>{doc.number} · {doc.title}</a>
      <div className="legal-fields">
        <div>
          <h3>Nguyên văn nguồn</h3>
          <p>{org?.basis ?? check.location} · {doc.file || "Thiếu tệp"}</p>
          <blockquote>{check.source ?? "Thiếu nguyên văn nguồn."}</blockquote>
        </div>
        <div>
          <h3>{check.key === "lech" ? "Nội dung trên hệ thống" : "Nội dung đề xuất"}</h3>
          {org && proposal ? <>
            <p>Đổi tên thành {proposal.proposed}.</p>
            <p>Căn cứ nhập thử · {proposal.basis}</p>
          </> : check.proposal.map(line => <p key={line}>{line}</p>)}
        </div>
      </div>
      {org && <div>
        <h3>Lịch sử đề xuất {org.id}</h3>
        <p>Đơn vị · {org.unit}</p>
        {org.history.map(entry => <p key={entry}>{entry}</p>)}
      </div>}
    </section>
    {!isVerified(check) && <Decision check={check} />}
  </>;
}
