import { WorkFields } from "./Settings";
import { profile } from "../app/user.sample";

export function SettingsPreview() {
  return (
    <section className="shell-card sample-panel work-settings">
      <span className="state-badge">Dữ liệu mẫu</span>
      <h3>Thông tin công tác và xưng hô</h3>
      <p>Các mục này chỉ gợi ý ngữ cảnh, không cấp quyền. Bạn có thể nhập thử nhưng chưa thể lưu.</p>
      <label>Đơn vị công tác<input className="control" defaultValue={profile.office} autoComplete="off" /></label>
      <WorkFields position={profile.position} address={profile.formOfAddress} />
      <div className="preview-actions">
        <button className="btn-primary" disabled>Lưu thay đổi</button>
      </div>
    </section>
  );
}
