import { when } from "../app/date";
import { useState } from "react";
import { Trash2 } from "lucide-react";
import { eraseMemory, memories } from "../transport/accounts";
import type { AccountProps } from "./Account";
import { accountError, useAccountData } from "./Settings";

const labels = {
  role: "Vai trò công tác", unit: "Đơn vị", presentation: "Cách trình bày", topic: "Chủ đề hoặc văn bản",
};

export function MemorySettings(props: AccountProps) {
  const [revision, reload] = useState(0);
  const { value, state } = useAccountData(props, memories, revision);
  const items = value?.items ?? [];
  const [selected, select] = useState<string[]>([]);
  const [all, selectAll] = useState(false);
  const [confirming, confirm] = useState(false);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<Error>();
  const sid = props.user.login_session_id;

  async function remove() {
    if (pending || !selected.length) return;
    setPending(true);
    setError(undefined);
    try {
      if (all) await eraseMemory(sid);
      else for (const id of selected) await eraseMemory(sid, id);
    } catch (failure) {
      accountError(props, failure, setError);
    } finally {
      select([]);
      selectAll(false);
      confirm(false);
      setPending(false);
      reload(revision + 1);
    }
  }

  return <section className="shell-card memory-settings" aria-labelledby="memory-title" aria-busy={pending}>
    <h3 id="memory-title">Bộ nhớ dài hạn</h3>
    <p className="intro">{value?.automatic === "on" ? "Tự ghi nhớ đang bật. " : value?.automatic === "off" ? "Tự ghi nhớ đang tắt. " : ""}
      Bạn có thể xem và xóa mục đã lưu. Xóa mục ghi nhớ vẫn giữ lịch sử hội thoại.</p>
    {state ?? <>
      {!items.length && <p>Chưa có mục ghi nhớ.</p>}
      {items.map(({ id, key, value, updated_at }) => (
        <label key={id}>
          <input type="checkbox" checked={selected.includes(id)} disabled={confirming}
            onChange={event => {
              selectAll(false);
              select(event.target.checked ? [...selected, id] : selected.filter(item => item !== id));
            }} />
          <span><strong>{labels[key]}</strong> · {value}
            <small>Cập nhật <time dateTime={updated_at}>{when(updated_at)}</time></small>
          </span>
        </label>
      ))}
      <div className="preview-actions">
        <button className="btn-secondary" disabled={confirming || !items.length} onClick={() => {
          select(all ? [] : items.map(item => item.id));
          selectAll(!all);
        }}>{all ? "Bỏ chọn tất cả" : "Chọn tất cả"}</button>
        <button className="btn-primary" disabled={confirming || !selected.length} onClick={() => confirm(true)}>
          <Trash2 />{selected.length ? "Xóa " + selected.length + " mục" : "Xóa mục đã chọn"}
        </button>
      </div>
      {confirming && <>
        <p role="alert">{all ? "Xóa toàn bộ bộ nhớ dài hạn của tài khoản?" : "Xóa các mục đã chọn?"} Không thể hoàn tác.</p>
        <div className="preview-actions">
          <button className="btn-secondary" disabled={pending} onClick={() => confirm(false)}>Hủy</button>
          <button className="btn-primary" disabled={pending} onClick={remove}>Xác nhận xóa</button>
        </div>
      </>}
    </>}
    {error && <p role="alert">{error.message}</p>}
  </section>;
}
