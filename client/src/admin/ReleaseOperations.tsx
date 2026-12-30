import { useState } from "react";
import { formatDate } from "../app/date";
import { SampleDialog } from "../legal/Controls";
import { active, type Release } from "../legal/legal.sample";
import { releaseEvents, rollbackReady } from "./releaseEvents.sample";

function conditions(release: Release) {
  switch (release.state) {
    case "Approved": return { action: "Kích hoạt", text: "Giả sử đích thứ hai đã sẵn sàng và khớp bản dựng được phê duyệt." };
    case "Retired": return rollbackReady[release.id] ?
      { action: "Rollback", text: "Giả sử đích thứ hai vẫn giữ nguyên bản trước và sẵn sàng phục vụ lại." } :
      { text: "Không thể rollback nhanh vì đích cũ đã bị ghi đè. Cần dựng và xác minh lại từ snapshot." };
    case "Active": return { text: "Bản này đang phục vụ, không thể kích hoạt lại." };
    case "Verified": return { text: "Chưa phê duyệt nội dung. Chỉ có thể kích hoạt bản Approved." };
    case "Writing": return { text: "Đang dựng. Chưa kiểm tra và phê duyệt nội dung." };
    case "Failed": return { text: "Dựng thất bại. Cần xử lý lỗi trước khi đưa vào phục vụ." };
  }
}

export default function ReleaseOperations({ release }: { release: Release }) {
  const [preview, setPreview] = useState(false);
  const { text, action } = conditions(release);
  return <section className="shell-card legal-flow" aria-label="Vận hành Graph Release">
    <h3>Điều kiện vận hành · ADMIN</h3>
    <dl className="legal-facts">
      {["Phê duyệt", "Kích hoạt"].map(step => {
        const event = releaseEvents.find(item => item.target === release.id && item.action === step);
        return <div key={step}><dt>{step}</dt>
          <dd>{event ? `${event.actor} · ${event.time} · ${formatDate(event.date)}` : "Chưa thực hiện"}</dd>
        </div>;
      })}
    </dl>
    {action && <p><strong>Tình huống mẫu độc lập</strong> · Xét riêng từng thao tác khi đích thứ hai không chạy Builder.</p>}
    <p className={action ? undefined : "legal-notice"}>{text}</p>
    {action && <div className="action-row">
      <button type="button" className="btn-primary" onClick={() => setPreview(true)}>Xem trước {action.toLowerCase()}</button>
      {preview && <SampleDialog title={action + " Graph Release"} action={action} onClose={() => setPreview(false)}>
        <strong>{release.id} · {release.state} → Active</strong>
        <p>{text}</p>
        <p>Bản đang phục vụ vẫn là {active[0].id}. Không chuyển đích hoặc thay đổi lượt đang chạy.</p>
      </SampleDialog>}
    </div>}
  </section>;
}
