import { useState } from "react";
import { Activity, Cpu, Gauge } from "lucide-react";
import { services, unavailable } from "./admin.sample";

export function Monitoring() {
  const [scenario, setScenario] = useState("Dịch vụ lỗi");
  const missing = scenario === "Thiếu số liệu";
  const failure = scenario === "Dịch vụ lỗi";
  const cpuOnly = scenario === "Không có GPU";
  const unknown = "Chưa có số liệu";
  return <>
    <div className="page-tools">
      <p>Số liệu minh họa · 10:30 ngày 12/12/2026</p>
      <select className="control" aria-label="Tình huống giám sát" value={scenario}
        onChange={event => setScenario(event.target.value)}>
        {["Dịch vụ lỗi", "Đủ số liệu", "Thiếu số liệu", "Không có GPU"].map(label => <option key={label}>{label}</option>)}
      </select>
    </div>
    <div className="admin-grid" aria-live="polite">
      <section className="shell-card admin-flow" aria-label="Sức khỏe dịch vụ">
        <h3><Activity /> Sức khỏe dịch vụ</h3>
        {failure && <p className="admin-error">Model server không phản hồi.</p>}
        <ul className="result-list">
          {services.map(service => {
            const down = failure && unavailable.includes(service);
            return <li key={service}>{service}
              <span className={down ? "admin-error" : "state-badge"}>{down ? "Gặp lỗi" : missing ? unknown : "Hoạt động"}</span>
            </li>;
          })}
          <li>Hàng đợi <strong>{missing ? unknown : "0 lượt"}</strong></li>
        </ul>
      </section>
      <div className="admin-flow">
        <section className="shell-card admin-flow" aria-label="Độ trễ">
          <h3><Gauge /> Độ trễ</h3>
          <small>Tổng thời gian xử lý của các lượt đã hoàn tất</small>
          <dl className="admin-metrics">
            <div><dt>p50</dt><dd>{missing ? unknown : "320 ms"}</dd></div>
            <div><dt>p95</dt><dd>{missing ? unknown : "980 ms"}</dd></div>
          </dl>
        </section>
        <section className="shell-card admin-flow" aria-label="Tài nguyên">
          <h3><Cpu /> Tài nguyên</h3>
          <dl className="admin-metrics">
            <div><dt>GPU</dt><dd>{cpuOnly ? "Không có GPU" : failure || missing ? unknown : "0%"}</dd></div>
            <div><dt>KV cache</dt><dd>{cpuOnly ? "Không áp dụng" : failure || missing ? unknown : "36%"}</dd></div>
          </dl>
        </section>
      </div>
    </div>
  </>;
}
