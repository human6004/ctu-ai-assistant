import { useRef, useState } from "react";
import { RotateCcw, Server } from "lucide-react";

const SAMPLE_URL = "https://assistant.ctu.example";

type ConnectionSample = "disconnected" | "error";

export function validateBackendUrl(raw: string): string | undefined {
  const value = raw.trim();
  if (!value) return "Địa chỉ máy chủ không được để trống.";
  try {
    const parsed = new URL(value);
    if (!/^https:\/\//i.test(value) || !parsed.hostname || parsed.username || parsed.password) {
      return "Địa chỉ không hợp lệ. Chỉ chấp nhận URL bắt đầu bằng https:// và không chứa thông tin đăng nhập.";
    }
    return undefined;
  } catch {
    return "Địa chỉ không hợp lệ. Nhập URL đầy đủ dạng https://ten-mien.";
  }
}

export function BackendUrlPreview() {
  const [url, setUrl] = useState(SAMPLE_URL);
  const [status, setStatus] = useState<ConnectionSample>("disconnected");
  const inputRef = useRef<HTMLInputElement>(null);
  const error = validateBackendUrl(url);

  function cancelEdit() {
    setUrl(SAMPLE_URL);
    setStatus("disconnected");
    inputRef.current?.focus();
  }

  return (
    <section className="shell-card sample-panel backend-url-settings" aria-labelledby="backend-url-title">
      <div className="page-tools">
        <h3 id="backend-url-title"><Server /> Địa chỉ máy chủ Backend</h3>
        <span className="state-badge">Dữ liệu mẫu · Đề xuất vị trí</span>
      </div>
      <p>
        Minh họa vị trí cấu hình địa chỉ máy chủ cho kênh Mobile (FR-US-07). Cơ chế cấu hình
        chính thức, kiểm tra kết nối và lưu phiên native thuộc Ticket 30. Biểu mẫu không gọi
        endpoint người dùng nhập và không đổi Backend thật.
      </p>
      <label htmlFor="mobile-backend-url">
        Địa chỉ máy chủ mẫu
        <input
          ref={inputRef}
          id="mobile-backend-url"
          className="control"
          type="url"
          inputMode="url"
          autoComplete="off"
          spellCheck={false}
          value={url}
          aria-invalid={Boolean(error)}
          aria-describedby={error ? "backend-url-error" : "backend-url-status"}
          onChange={event => setUrl(event.currentTarget.value)}
        />
      </label>
      {error && (
        <p id="backend-url-error" role="alert">{error}</p>
      )}
      <label htmlFor="mobile-backend-state">
        Trạng thái kết nối mẫu
        <select
          id="mobile-backend-state"
          className="control"
          value={status}
          onChange={event => setStatus(event.currentTarget.value as ConnectionSample)}
        >
          <option value="disconnected">Chưa kết nối</option>
          <option value="error">Lỗi kết nối mẫu</option>
        </select>
      </label>
      <p id="backend-url-status" role="status">
        {error
          ? "Chưa thể kiểm tra khi địa chỉ không hợp lệ."
          : status === "error"
            ? "Không kết nối được tới máy chủ mẫu. Đích thật không thay đổi."
            : "Chưa kết nối tới địa chỉ mẫu. Ứng dụng vẫn dùng máy chủ hiện tại."}
      </p>
      <div className="preview-actions">
        <button type="button" className="btn-secondary" onClick={cancelEdit}>
          <RotateCcw />Hủy chỉnh sửa
        </button>
        <button
          type="button"
          className="btn-primary"
          disabled
          title="Cấu hình địa chỉ Backend thật thuộc Ticket 30"
        >
          Áp dụng địa chỉ
        </button>
      </div>
    </section>
  );
}
