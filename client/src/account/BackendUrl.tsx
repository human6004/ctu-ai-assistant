import { useState, type FormEvent } from "react";
import { Server } from "lucide-react";
import { backendOrigin } from "../transport/backendOrigin";
import { selectServer, server } from "../transport/android";

export function BackendUrl({ cancel }: { cancel?: () => void }) {
  const [value, setValue] = useState(server);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  async function apply(event: FormEvent) {
    event.preventDefault();
    const origin = backendOrigin(value);
    if (!origin) return setError("Nhập đúng địa chỉ HTTPS, chỉ gồm tên máy và cổng, không kèm đường dẫn hoặc thông tin đăng nhập.");
    setBusy(true);
    try {
      await selectServer(origin);
    } catch (failure) {
      setError(failure instanceof Error && "code" in failure && failure.code === "STORAGE"
        ? "Không lưu được địa chỉ. Kiểm tra dung lượng thiết bị rồi thử lại. Máy chủ chưa đổi."
        : "Không thể kết nối an toàn. Kiểm tra địa chỉ, mạng và chứng chỉ HTTPS. Máy chủ chưa đổi.");
      setBusy(false);
    }
  }
  return <form onSubmit={apply} noValidate className="backend-url-settings">
    <h2>Kết nối máy chủ</h2>
    <p className="intro">Chỉ dùng địa chỉ do đơn vị quản lý cung cấp. Khi đổi máy chủ, ứng dụng sẽ xóa phiên cũ trên máy này.</p>
    <div className="field">
      <label htmlFor="mobile-backend-url">Địa chỉ máy chủ Backend</label>
      <div className="input"><Server />
        <input id="mobile-backend-url" type="url" inputMode="url" autoComplete="off" spellCheck={false}
          placeholder="https://" value={value} disabled={busy} aria-invalid={!!error}
          onChange={event => { setValue(event.target.value); setError(""); }} />
      </div>
    </div>
    {error && <p role="alert">{error}</p>}
    <button className="primary" disabled={busy}>{busy ? "Đang kiểm tra…" : "Áp dụng địa chỉ"}</button>
    {cancel && <button className="secondary" type="button" disabled={busy} onClick={cancel}>Hủy chỉnh sửa</button>}
  </form>;
}
