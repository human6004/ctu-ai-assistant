import { useEffect, useState } from "react";
import { FlaskConical, Server } from "lucide-react";
import { profiles } from "./admin.sample";

const tasks = ["Router", "Planner", "Generator", "Judge", "Embedding", "Reranker"];

function validEndpoint(value: string) {
  if (!/^https?:\/\/[^/\s]+/i.test(value) || /[\s?#\\@]/.test(value)) return false;
  return URL.canParse(value);
}

function Assignment({ task }: { task: string }) {
  const local = profiles.find(item => item.id === task.toLowerCase()) ?? profiles[0];
  const [profile, setProfile] = useState(local);
  const [endpoint, setEndpoint] = useState(local.endpoint);
  const [scenario, setScenario] = useState("Thành công");
  const [checking, setChecking] = useState(false);
  const [result, setResult] = useState("");
  const valid = validEndpoint(endpoint);

  useEffect(() => {
    if (!checking) return;
    const timer = setTimeout(() => {
      setChecking(false);
      setResult(scenario === "Thành công" ? "Thành công mẫu · Phản hồi hợp lệ." : "Thất bại mẫu · Không nhận được phản hồi.");
    }, 900);
    return () => clearTimeout(timer);
  }, [checking, scenario]);

  function resetCheck() {
    setChecking(false);
    setResult("");
  }

  function choose(next: typeof local) {
    resetCheck();
    setProfile(next);
    setEndpoint(next.endpoint);
    setScenario("Thành công");
  }

  return <>
    <label>Profile model
      <select className="control" value={profile.id} onChange={event =>
        choose(profiles.find(item => item.id === event.target.value)!)}>
        {profiles.filter(item => item === local || item.id === "api").map(item =>
          <option key={item.id} value={item.id}>{item.label}</option>)}
      </select>
    </label>
    {profile.id === "api" && <p className="admin-note">API model chỉ dành cho bộ thử riêng được phép gửi ra ngoài, kể cả yêu cầu kiểm tra. Không dùng dữ liệu đang phục vụ.</p>}
    <label>Endpoint mẫu
      <input type="url" className="control" autoComplete="off" spellCheck={false}
        aria-invalid={!valid} aria-describedby="endpoint-hint" value={endpoint}
        onChange={event => { resetCheck(); setEndpoint(event.target.value); }} />
    </label>
    <small id="endpoint-hint">Chỉ nhập URL minh họa. Không nhập thông tin xác thực.</small>
    {!valid && <p className="admin-error" role="alert">Endpoint cần URL HTTP hoặc HTTPS hợp lệ, không kèm thông tin đăng nhập, tham số hay đoạn neo.</p>}
    <label>Kịch bản<select className="control" value={scenario}
      onChange={event => { resetCheck(); setScenario(event.target.value); }}>
      <option>Thành công</option><option>Thất bại</option>
    </select></label>
    <div>
      <strong role="status" className={!result ? "admin-neutral" : scenario === "Thất bại" ? "admin-error" : undefined}>
        {checking ? "Đang kiểm tra mẫu…" : result || "Chưa kiểm tra"}
      </strong>
      <small>Không gọi endpoint hoặc lưu cấu hình.</small>
    </div>
    <div className="action-row">
      <button type="button" className="btn-primary" disabled={checking || !valid}
        onClick={() => { setResult(""); setChecking(true); }}><FlaskConical />Mô phỏng kiểm tra</button>
      <button type="button" className="btn-secondary" onClick={() => choose(local)}>Hủy chỉnh sửa</button>
    </div>
  </>;
}

export function Models() {
  const [task, setTask] = useState("Generator");
  return <div className="admin-grid">
    <section className="shell-card admin-flow">
      <h3>Gán profile theo nhiệm vụ</h3>
      <label>Nhiệm vụ<select className="control" value={task} onChange={event => setTask(event.target.value)}>
        {tasks.map(name => <option key={name}>{name}</option>)}
      </select></label>
      <Assignment key={task} task={task} />
    </section>
    <section className="shell-card admin-flow">
      <h3>Danh sách profile</h3>
      <p>Local LLM là chế độ chính. Nếu có lỗi, hệ thống không tự chuyển sang Cloud API.</p>
      <ul className="result-list">{profiles.map(item => <li key={item.id}>
        <div><strong>{item.label}</strong><small>{item.endpoint}</small></div><Server />
      </li>)}</ul>
      <p className="admin-note">Theo ADR-0001, chỉ thử API model trên bộ thử riêng được phép gửi ra ngoài. Các profile đều là ví dụ.</p>
    </section>
  </div>;
}
