import { useEffect, useState } from "react";
import { ArrowLeft, RefreshCw } from "lucide-react";
import { StateView } from "../app/StateView";
import { formatDate } from "../app/date";
import {
  getFeedback, listFeedback, reviewFeedback, type FeedbackDetail, type FeedbackSummary,
} from "../transport/feedback";
import { CitationCards } from "./AnswerParts";
import { reasons } from "./FeedbackDialog";

const statuses = { new: "Mới", processing: "Đang xử lý", resolved: "Đã xử lý" };
type Status = FeedbackSummary["status"];

export function FeedbackPage({ sessionId }: { sessionId: string }) {
  const [items, setItems] = useState<FeedbackSummary[]>([]);
  const [cursor, setCursor] = useState<string>();
  const [detail, setDetail] = useState<FeedbackDetail>();
  const [pending, setPending] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  async function load(next?: string) {
    setPending(true);
    setError("");
    setNotice("");
    setDetail(undefined);
    try {
      const page = await listFeedback(sessionId, next);
      setItems(previous => next ? [...previous, ...page.data] : page.data);
      setCursor(page.next);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Không tải được phản hồi.");
    } finally {
      setPending(false);
    }
  }

  useEffect(() => { void load(); }, [sessionId]);

  async function open(id: string) {
    setPending(true);
    setError("");
    try {
      setDetail(await getFeedback(sessionId, id));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Không mở được phản hồi.");
    } finally {
      setPending(false);
    }
  }

  async function update(status: Status) {
    if (!detail || status === detail.status) return;
    setPending(true);
    setError("");
    setNotice("");
    try {
      await reviewFeedback(sessionId, detail.feedback_id, status);
      setDetail({ ...detail, status });
      setNotice("Đã lưu trạng thái.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Chưa lưu được trạng thái.");
    } finally {
      setPending(false);
    }
  }

  return <div className="shell-page">
    <div className="shell-stack feedback-page">
      <div className="page-tools">
        <h2>Phản hồi câu trả lời</h2>
        <button type="button" className="btn-secondary" disabled={pending} onClick={() => void load()}>
          {detail ? <><ArrowLeft />Danh sách phản hồi</> : <><RefreshCw />Tải lại</>}
        </button>
      </div>
      {error && <p role="alert">{error}</p>}
      {detail ? <>
        <section className="shell-card">
          <div className="page-tools">
            <h3>{reasons[detail.reason]}</h3>
            <label>Trạng thái
              <select className="control" value={detail.status} disabled={pending} onChange={e => void update(e.target.value as Status)}>
                {Object.entries(statuses).map(([key, label]) => <option value={key} key={key}>{label}</option>)}
              </select>
            </label>
          </div>
          {notice && <p role="status">{notice}</p>}
          <dl>
            <dt>Ghi chú</dt><dd>{detail.note || "Không có ghi chú"}</dd>
            <dt>Câu hỏi</dt><dd>{detail.question}</dd>
            <dt>Câu trả lời</dt><dd>{detail.answer}</dd>
            <dt>Ngày xét</dt><dd>{formatDate(detail.as_of)}</dd>
          </dl>
        </section>
        <section className="shell-card">
          <h3>Đối chiếu căn cứ</h3>
          <p>{detail.release_id ? "Căn cứ theo bản tài liệu tại thời điểm trả lời." : "Lượt này không dùng bản tài liệu đã phát hành."}</p>
          {detail.citations.length
            ? <CitationCards sessionId={sessionId} feedbackId={detail.feedback_id} citations={detail.citations} />
            : <p>Câu trả lời không có trích dẫn.</p>}
        </section>
      </> : <section className="shell-card" aria-busy={pending}>
        {!!items.length && <ul className="result-list">
          {items.map(item => <li key={item.feedback_id}>
            <button className="result-link" type="button" disabled={pending} onClick={() => void open(item.feedback_id)}>
              <span>{reasons[item.reason]}
                <time dateTime={item.created_at}>{new Date(item.created_at).toLocaleString("vi-VN")}</time>
              </span>
            </button>
            <span className="state-badge">{statuses[item.status]}</span>
          </li>)}
        </ul>}
        {pending && <StateView kind="loading" title="Đang tải phản hồi…" />}
        {!items.length && !pending && !error && <StateView kind="empty" title="Chưa có phản hồi." />}
        {cursor && <button className="btn-secondary" type="button" disabled={pending} onClick={() => void load(cursor)}>Xem thêm</button>}
      </section>}
    </div>
  </div>;
}
