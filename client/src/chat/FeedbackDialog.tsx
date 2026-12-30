import { useState } from "react";
import { PreviewDialog } from "../app/PreviewDialog";
import { formatDate } from "../app/date";

type FeedbackProps = {
  question: string;
  answer: string;
  standalone?: string | null;
  release?: string | null;
  asOf?: string;
  citation?: string;
  onClose: () => void;
};

export function FeedbackDialog({ question, answer, standalone, release, asOf, citation, onClose }: FeedbackProps) {
  const [result, setResult] = useState("");
  return (
    <PreviewDialog title="Phản hồi câu trả lời" action="Gửi phản hồi" onClose={onClose}>
      <p>Chỉ lượt được chọn sẽ được gửi cho LEGAL_OFFICER hoặc ADMIN xem xét.
        Tính năng gửi chưa khả dụng. Nội dung dưới đây chỉ hiển thị trên thiết bị này.</p>
      <dl>
        <dt>Câu hỏi gốc</dt><dd>{question}</dd>
        <dt>Câu hỏi viết lại</dt><dd>{standalone || "Chưa có"}</dd>
        <dt>Câu trả lời</dt><dd>{answer}</dd>
        <dt>Căn cứ</dt><dd>{citation ?? "Chưa có"}</dd>
        <dt>Mã bản phát hành</dt><dd>{release ?? "Chưa có"}</dd>
        {asOf && <><dt>Ngày xét</dt><dd>{formatDate(asOf)}</dd></>}
      </dl>
      <label>Loại phản hồi<select className="control" defaultValue="Sai">
        {["Đúng", "Sai", "Thiếu căn cứ", "Góp ý"].map(label => <option key={label}>{label}</option>)}
      </select></label>
      <label>Ghi chú<textarea className="control" rows={3} placeholder="Nêu điểm chưa chính xác hoặc thiếu căn cứ…" /></label>
      <details open>
        <summary>Dữ liệu mẫu · Kết quả tìm lại</summary>
        <label>Tìm lại căn cứ<select className="control" value={result} onChange={e => setResult(e.target.value)}>
          <option value="">Chọn tình huống</option>
          <option value="found">Đủ căn cứ</option>
          <option value="missing">Thiếu căn cứ</option>
          <option value="error">Lỗi nguồn</option>
        </select></label>
        <p role="status">{result === "found" ? "Đã tìm đủ căn cứ mẫu" : result === "missing"
          ? "Chưa đủ căn cứ" : result === "error" ? "Không đọc được nguồn" : ""}</p>
      </details>
    </PreviewDialog>
  );
}
