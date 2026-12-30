import { useState } from "react";
import { ChevronRight } from "lucide-react";
import { StateView } from "../app/StateView";
import { Back, Filter, Missing, SampleDialog } from "./Controls";
import { feedback, feedbackGroups } from "./legal.sample";

const teams = ["Pháp chế", "ADMIN"];

function FeedbackDetail({ item }: { item: typeof feedback[number] }) {
  const { shared } = item;
  const [group, setGroup] = useState(item.group);
  const [team, setTeam] = useState(item.team);
  const [note, setNote] = useState("");
  const [preview, setPreview] = useState(false);
  function cancel() {
    setPreview(false);
    setGroup(item.group);
    setTeam(item.team);
    setNote("");
  }
  return <>
    <Back to="feedback" label="Hàng đợi phản hồi" />
    <div className="page-tools"><h2>Phản hồi {item.id}</h2><span className="state-badge">{item.status}</span></div>
    <div className="legal-columns">
      <section className="shell-card" aria-label="Lượt được chia sẻ">
        <h3>Lượt được chia sẻ</h3>
        <dl>
          <dt>Câu hỏi gốc</dt><dd>{shared.original}</dd>
          <dt>Câu hỏi viết lại</dt><dd>{shared.rewritten}</dd>
          <dt>Câu trả lời</dt><dd>{shared.answer}</dd>
          <dt>Căn cứ</dt><dd>{shared.citation}</dd>
          <dt>release_id</dt><dd>{shared.release_id}</dd>
          <dt>Ghi chú</dt><dd>{shared.note}</dd>
        </dl>
      </section>
      <section className="shell-card legal-flow">
        <h3>Lịch sử xử lý</h3>
        <div>
          <strong>{item.owner} · {item.team}</strong>
          <p>{item.time} · Nhận phản hồi.</p>
          {item.history.map(entry => <p key={entry}>{entry}</p>)}
        </div>
        <label>Phân loại<select className="control" value={group} onChange={event => setGroup(event.target.value)}>
          {feedbackGroups.map(value => <option key={value}>{value}</option>)}
        </select></label>
        <label>Ghi chú xử lý<textarea className="control" value={note} onChange={event => setNote(event.target.value)} /></label>
        <label>Chuyển đến<select className="control" value={team} onChange={event => setTeam(event.target.value)}>
          {teams.map(value => <option key={value}>{value}</option>)}
        </select></label>
        <div className="action-row">
          <button className="btn-primary" onClick={() => setPreview(true)}>Xem trước chuyển đầu mối</button>
          <button className="btn-secondary" onClick={cancel}>Hủy nhập</button>
        </div>
      </section>
    </div>
    {preview && <SampleDialog title="Chuyển đầu mối" action="Chuyển phản hồi" onClose={cancel}>
      <strong>{item.id} · {group}</strong>
      <p>{item.team === team ? "Giữ tại " + team : item.team + " → " + team}</p>
      <p>{note || "Chưa có ghi chú xử lý."}</p>
      <p>Bản xem trước không lưu hoặc gửi thông tin.</p>
    </SampleDialog>}
  </>;
}

export function Feedback({ selected }: { selected?: string }) {
  const [status, setStatus] = useState(selected === "waiting" ? "Chờ xử lý" : "");
  const [team, setTeam] = useState(selected === "admin" ? "ADMIN" : "");
  const [group, setGroup] = useState("");
  if (selected && selected !== "waiting" && selected !== "admin") {
    const item = feedback.find(entry => entry.id.toLowerCase() === selected);
    return item ? <FeedbackDetail item={item} /> : <Missing />;
  }
  const items = feedback.filter(item =>
    (!team || item.team === team) && (!status || item.status === status) && (!group || item.group === group));
  return <>
    <h2>Hàng đợi phản hồi</h2>
    <section className="shell-card">
      <div className="legal-fields">
        <Filter label="Trạng thái xử lý" value={status} options={feedback.map(item => item.status)} onChange={setStatus} />
        <Filter label="Nhóm lỗi" value={group} options={feedbackGroups} onChange={setGroup} />
        <Filter label="Đầu mối" value={team} options={teams} onChange={setTeam} />
      </div>
      {items.length ? <ul className="legal-list" aria-label="Hàng đợi phản hồi">
        {items.map(item => <li key={item.id}>
          <a href={"#/legal/feedback/" + item.id}>
            <span>{item.id} · {item.group}<small>{item.time} · {item.owner}</small></span>
            <span className="state-badge">{item.status}</span><ChevronRight />
          </a>
        </li>)}
      </ul> : <StateView kind="empty" title="Không có phản hồi phù hợp" actions={
        <button className="btn-secondary" onClick={() => { setTeam(""); setGroup(""); setStatus(""); }}>Bỏ lọc</button>
      } />}
    </section>
  </>;
}
