import { useLayoutEffect, useRef, useState, type SubmitEvent } from "react";
import { X } from "lucide-react";
import { maxNote, submitFeedback, type NewFeedback } from "../transport/feedback";
import type { Citation } from "../transport/chat";

export const reasons: Record<NewFeedback["reason"], string> = {
  inaccurate: "Nội dung không chính xác",
  citation: "Thiếu hoặc sai căn cứ",
  system: "Lỗi hệ thống",
  other: "Góp ý khác",
};

type FeedbackProps = {
  sessionId: string;
  runId: string;
  question: string;
  answer: string;
  citations?: Citation[];
  onClose: () => void;
  onSent: () => void;
};

export function FeedbackDialog({ sessionId, runId, question, answer, citations, onClose, onSent }: FeedbackProps) {
  const ref = useRef<HTMLDialogElement>(null);
  const [pending, setPending] = useState(false);
  const [sent, setSent] = useState(false);
  const [error, setError] = useState("");
  useLayoutEffect(() => {
    const dialog = ref.current!;
    dialog.showModal();
    const resize = new ResizeObserver(() => {
      dialog.querySelector(".preview-content :focus")?.scrollIntoView({ block: "nearest" });
    });
    resize.observe(dialog);
    return () => { resize.disconnect(); dialog.close(); };
  }, []);

  async function submit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    if (pending || sent) return;
    const data = new FormData(event.currentTarget);
    setPending(true);
    setError("");
    try {
      await submitFeedback(sessionId, runId, {
        reason: data.get("reason") as NewFeedback["reason"], note: String(data.get("note")).trim(),
      });
      setSent(true);
      onSent();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Chưa gửi được phản hồi.");
    } finally {
      setPending(false);
    }
  }

  return <dialog ref={ref} className="preview-dialog" aria-label="Báo sai câu trả lời"
    onCancel={event => { event.preventDefault(); if (!pending) onClose(); }}>
    {!sent && <button type="button" className="icon dismiss" aria-label="Đóng" disabled={pending} onClick={onClose}><X /></button>}
    <h2>Báo sai câu trả lời</h2>
    {sent ? <p role="status">Đã gửi phản hồi.</p> :
      <form id="feedback-form" className="preview-content" onSubmit={submit} aria-busy={pending}>
        <p>Người xử lý chỉ được xem câu hỏi, câu trả lời, căn cứ và bản tài liệu của lượt này cùng ghi chú bạn gửi.</p>
        <label>Lý do<select className="control" name="reason" required defaultValue="" disabled={pending}>
          <option value="" disabled>Chọn lý do</option>
          {Object.entries(reasons).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
        </select></label>
        <label>Ghi chú (không bắt buộc)
          <textarea className="control" name="note" rows={3} maxLength={maxNote} disabled={pending}
            placeholder="Vui lòng tránh ghi thông tin riêng tư." />
        </label>
        <details>
          <summary>Xem nội dung gửi kèm</summary>
          <dl>
            <dt>Câu hỏi</dt><dd>{question}</dd>
            <dt>Câu trả lời</dt><dd>{answer}</dd>
            <dt>Căn cứ</dt><dd>{citations?.length
              ? citations.map(item => item.unit_path + " · " + item.document.title + "\n" + item.quote).join("\n\n")
              : "Không có trích dẫn"}</dd>
          </dl>
        </details>
      </form>}
    {error && <p role="alert">{error}</p>}
    <div className="preview-actions">
      <button type="button" className="btn-secondary" disabled={pending} onClick={onClose}>{sent ? "Đóng" : "Hủy"}</button>
      {!sent && <button className="btn-primary" type="submit" form="feedback-form" disabled={pending}>
        {pending ? "Đang gửi…" : "Gửi phản hồi"}
      </button>}
    </div>
  </dialog>;
}
