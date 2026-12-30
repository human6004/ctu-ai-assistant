import { useRef, useState, type SubmitEvent } from "react";
import { ArrowUpRight, Building2 } from "lucide-react";
import { SampleDialog } from "../legal/Controls";
import { active, organizationProposal as original, type ProposalDraft } from "../legal/legal.sample";
import { equipment, generalOffice, units } from "./admin.sample";

export type ProposalProps = { proposal?: ProposalDraft; setProposal: (draft?: ProposalDraft) => void };

function Proposal({ proposal, setProposal }: ProposalProps) {
  const [editing, setEditing] = useState(false);
  const [invalid, setInvalid] = useState<"basis" | "proposed">();
  const toggle = useRef<HTMLButtonElement>(null);
  const draft = proposal ?? original;

  function preview(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const proposed = String(data.get("proposed")).trim();
    const basis = String(data.get("basis")).trim();
    const field = !basis ? "basis" : !proposed || proposed === original.unit ? "proposed" : undefined;
    setInvalid(field);
    if (field) {
      event.currentTarget.querySelector<HTMLElement>('[name="' + field + '"]')?.focus();
      return;
    }
    toggle.current?.focus();
    setProposal({ proposed, basis });
    setEditing(false);
  }

  return <section className="shell-card admin-flow">
    <div className="page-tools">
      <h3>Đề xuất đổi cơ cấu · {original.id}</h3>
      <span className="state-badge">{editing ? "Bản nhập thử" : "Chờ xác minh"}</span>
    </div>
    {editing ? <form id="proposal-form" className="admin-flow" onSubmit={preview} onChange={() => setInvalid(undefined)}>
      <p>Nhập thử đề xuất đổi tên {original.unit}. Chỉ xem trước trên hai màn hình trong tab này.</p>
      <div className="admin-grid">
        <label>Tên đề xuất<input autoFocus className="control" name="proposed" defaultValue={original.proposed}
          aria-invalid={invalid === "proposed"} aria-describedby={invalid === "proposed" ? "proposal-error" : undefined} /></label>
        <label>Căn cứ<textarea className="control" name="basis" rows={2} defaultValue={original.basis}
          aria-invalid={invalid === "basis"} aria-describedby={invalid === "basis" ? "proposal-error" : undefined} /></label>
      </div>
      {invalid && <p role="alert" id="proposal-error" className="admin-error">
        {invalid === "basis" ? "Thiếu căn cứ. Nhập văn bản và điều khoản cần đối chiếu." : "Nhập tên mới khác tên hiện tại."}
      </p>}
    </form> : <div aria-live="polite">
      <strong>{original.unit} → {draft.proposed}</strong>
      <p>Căn cứ · {draft.basis}</p>
      {proposal && <small>Bản nhập thử, chưa gửi. Tải lại để bỏ thay đổi.</small>}
    </div>}
    <div className="action-row">
      {editing && <button className="btn-primary" type="submit" form="proposal-form">Xem trước đề xuất</button>}
      <button ref={toggle} className="btn-secondary" type="button" onClick={() => {
        setInvalid(undefined);
        if (proposal) setProposal();
        else setEditing(!editing);
      }}>{editing ? "Hủy" : proposal ? "Hủy đề xuất mẫu" : "Tạo đề xuất mẫu"}</button>
      {!editing && <a href="#/legal/review/co-cau">Đối chiếu {original.id} tại Pháp chế<ArrowUpRight /></a>}
    </div>
    {!editing && <details>
      <summary>Kết quả xác minh mẫu</summary>
      <p>Chấp nhận mẫu · Pháp chế 01 đối chiếu đủ căn cứ. Cây chỉ thay đổi sau khi kích hoạt Graph Release.</p>
      <p>Bác bỏ mẫu · Pháp chế 01 yêu cầu bổ sung văn bản nguồn. Cơ cấu giữ nguyên.</p>
    </details>}
  </section>;
}

export function Organization(props: ProposalProps) {
  const [date, setDate] = useState("2026-12-10");
  const [editing, setEditing] = useState(false);
  return <>
    <div className="admin-grid">
      <section className="shell-card admin-flow" aria-label="Cơ cấu pháp lý">
        <div className="page-tools">
          <h3>Cơ cấu pháp lý</h3>
          <span className="state-badge">{active[0].id} · Chỉ đọc</span>
        </div>
        <label>Thời điểm<select className="control" value={date} onChange={event => setDate(event.target.value)}>
          <option value="2026-12-10">10/12/2026</option>
          <option value="2025-01-01">01/01/2025</option>
        </select></label>
        <div className="admin-tree" aria-live="polite">
          <strong><Building2 /> Trường đại học mẫu</strong>
          <ul>
            <li>{generalOffice}</li>
            <li>{original.unit}</li>
            <li>{date === "2025-01-01" ? "Tổ thiết bị" : equipment}</li>
          </ul>
        </div>
      </section>
      <section className="shell-card admin-flow">
        <h3>Thông tin vận hành hiện tại</h3>
        <dl>
          <dt>Tên hiển thị</dt><dd>{original.unit}</dd>
          <dt>Liên hệ · Danh bạ mẫu</dt><dd>hoitruong@example.org</dd>
          <dt>Đầu mối gợi ý · Đăng ký hội thảo</dt><dd>{original.unit}</dd>
        </dl>
        <button type="button" className="btn-secondary" onClick={() => setEditing(true)}>Sửa thông tin vận hành</button>
        {editing && <SampleDialog title="Thông tin vận hành" action="Lưu thông tin" onClose={() => setEditing(false)}>
          <label>Tên hiển thị<input className="control" defaultValue={original.unit} /></label>
          <label>Liên hệ<input className="control" defaultValue="hoitruong@example.org" /></label>
          <p>Chủ đề · Đăng ký hội thảo</p>
          <label>Đầu mối gợi ý<select className="control">{units.map(unit => <option key={unit}>{unit}</option>)}</select></label>
          <p>Thông tin gợi ý không thay đổi cơ cấu pháp lý.</p>
        </SampleDialog>}
      </section>
    </div>
    <Proposal {...props} />
  </>;
}
