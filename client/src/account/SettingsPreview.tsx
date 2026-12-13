import { useState } from "react";
import { Trash2 } from "lucide-react";
import { memories, profile } from "../app/user.sample";

export function SettingsPreview() {
  const [selected, setSelected] = useState<string[]>([]);
  const all = selected.length === memories.length;

  return (
    <>
      <section className="shell-card sample-panel work-settings">
        <span className="state-badge">Dữ liệu mẫu</span>
        <h3>Thông tin công tác và xưng hô</h3>
        <p>Các mục này chỉ gợi ý ngữ cảnh, không cấp quyền. Bạn có thể nhập thử nhưng chưa thể lưu.</p>
        <label>Đơn vị công tác<input className="control" defaultValue={profile.office} autoComplete="off" /></label>
        <label>Chức danh<input className="control" defaultValue={profile.position} autoComplete="off" /></label>
        <label>Cách xưng hô
          <select className="control" defaultValue={profile.formOfAddress}>
            <option>Anh/Chị</option><option>Thầy/Cô</option><option>Trung tính</option>
          </select>
        </label>
        <div className="preview-actions">
          <button className="btn-primary" disabled>Lưu thay đổi</button>
        </div>
      </section>
      <section className="shell-card sample-panel memory-settings" aria-labelledby="memory-title">
        <div className="page-tools">
          <h3 id="memory-title">Bộ nhớ dài hạn</h3>
          <span className="state-badge">Dữ liệu mẫu</span>
        </div>
        <p>Bộ nhớ giúp cá nhân hóa câu trả lời. Bạn có thể chọn thử từng mục hoặc tất cả, chưa thể xóa thật.</p>
        {memories.map(({ id, text }) => (
          <label key={id}>
            <input type="checkbox" checked={selected.includes(id)}
              onChange={event => setSelected(event.target.checked ? [...selected, id] : selected.filter(value => value !== id))} />
            {text}
          </label>
        ))}
        <div className="preview-actions">
          <button className="btn-secondary" onClick={() => setSelected(all ? [] : memories.map(item => item.id))}>
            {all ? "Bỏ chọn tất cả" : "Chọn tất cả"}
          </button>
          <button className="btn-primary" disabled>
            <Trash2 />{selected.length ? `Xóa ${selected.length} mục` : "Xóa mục đã chọn"}
          </button>
        </div>
      </section>
    </>
  );
}
