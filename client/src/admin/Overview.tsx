import { useState } from "react";
import { ArrowUpRight, CheckCircle2, CircleAlert, Files, MessagesSquare, RefreshCw, Users } from "lucide-react";
import type { AccountProps } from "../account/Account";
import { useAccountData } from "../account/Settings";
import { readOverview } from "../transport/audit";

export function Overview(account: AccountProps) {
  const [generation, refresh] = useState(0);
  const { value, state } = useAccountData(account, readOverview, generation);
  if (!value) return <div className="shell-page">{state}</div>;
  const { users, documents, questions, pending, feedback, worker, active, model, failed_imports, failed_build } = value;
  const items: string[][] = [];
  if (pending) items.push(["#/legal", pending + " tài liệu chờ xử lý"]);
  if (feedback) items.push(["#/feedback", feedback + " phản hồi chưa giải quyết"]);
  if (failed_imports) items.unshift(["#/legal", failed_imports + " tài liệu nhập không thành công"]);
  if (failed_build) items.unshift(["#/legal/updates", "Lần dựng kho tri thức gần nhất bị lỗi"]);
  const services = [
    ["Cơ sở dữ liệu", "Đã kết nối", true],
    ["Xử lý tài liệu", worker ? "Đang chạy" : "Chưa kết nối", worker],
    ["Kho tri thức", active ? "Đã phát hành" : "Chưa có bản phát hành", active],
    ["Cấu hình hỏi đáp", model || "Chưa cấu hình", !!model],
  ] as const;
  return <div className="shell-page admin overview">
    <div className="admin-flow">
      <div className="page-tools">
        <h2>Hoạt động hệ thống</h2>
        <button className="btn-secondary" onClick={() => refresh(generation + 1)}><RefreshCw />Làm mới</button>
      </div>
      <div className="admin-grid">
        {([[Users, "Tài khoản", users], [Files, "Tài liệu", documents], [MessagesSquare, "Lượt hỏi", questions]] as const)
          .map(([Icon, label, count]) => <section key={label} className="shell-card">
            <h3><Icon />{label}</h3><strong>{count.toLocaleString("vi-VN")}</strong>
          </section>)}
      </div>
      <div className="admin-grid">
        <section className="shell-card">
          <h3>Cần xử lý</h3>
          {!items.length && <p>Không còn việc đang chờ.</p>}
          {items.map(([href, label]) => <a key={label} href={href}>{label}<ArrowUpRight /></a>)}
        </section>
        <section className="shell-card">
          <h3>Trạng thái hệ thống</h3>
          <ul className="result-list">{services.map(([label, description, ok]) =>
            <li key={label}>{label}<span data-ready={ok}>{ok ? <CheckCircle2 /> : <CircleAlert />}{description}</span></li>)}</ul>
          <a href="#/admin/models">Kiểm tra kết nối AI<ArrowUpRight /></a>
        </section>
      </div>
    </div>
  </div>;
}
