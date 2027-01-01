import { useState, type SubmitEvent } from "react";
import type { AccountProps } from "../account/Account";
import { accountError, useAccountData } from "../account/Settings";
import { readModels, testModel, type ModelEditWritable, type ModelSettings, type ModelStatus } from "../transport/models";

const titles = {
  chat: "Chatbot hỏi đáp", document: "Phân tích tài liệu", embedding: "Embedding", ocr: "Nhận dạng chữ · Tesseract",
};

function Editor({ account, item, chat, save }: {
  account: AccountProps; item: ModelStatus; chat?: ModelStatus; save: (data: ModelSettings) => void;
}) {
  const { scope, revision, allowed } = item;
  const [url, setUrl] = useState(item.base_url ?? "");
  const [copy, setCopy] = useState(false);
  const [pending, setPending] = useState(false);
  const [checked, setChecked] = useState(false);
  const [error, setError] = useState<Error>();
  const [clearKey, setClearKey] = useState(false);
  const unchanged = item.base_url === url;
  const publicTest = allowed[copy ? chat?.base_url ?? "" : url] === "public-test";

  async function submit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    if (pending) return;
    const apply = checked && event.nativeEvent.submitter?.getAttribute("value") === "apply";
    const data = new FormData(event.currentTarget);
    const field = (key: string) => String(data.get(key) ?? "").trim();
    const body: ModelEditWritable = { scope, revision };
    if (copy && chat) body.copy_chat_revision = chat.revision;
    else if (scope === "ocr") {
      body.language = field("language");
      body.psm = Number(field("psm"));
    } else {
      body.base_url = url;
      body.model_id = field("model");
      body.api_key = clearKey ? "" : field("key") || null;
      if (scope === "embedding") body.dimension = Number(field("dimension"));
      else body.effort = field("effort");
    }
    setPending(true);
    setError(undefined);
    setChecked(false);
    try {
      const next = await testModel(account.user.login_session_id, body, apply);
      if (next) save(next);
      else setChecked(true);
    } catch (error) {
      accountError(account, error, setError);
    } finally {
      setPending(false);
    }
  }

  return <form className="admin-flow" autoComplete="off" onSubmit={submit} inert={pending} aria-busy={pending}
    onInvalid={e => { if (e.target instanceof HTMLElement) e.target.closest("details.model-options")?.setAttribute("open", ""); }}
    onChange={() => { setChecked(false); setError(undefined); }}>
    {scope === "document" && chat?.base_url && <label>
      <input type="checkbox" checked={copy} onChange={e => setCopy(e.target.checked)} /> Sao chép cấu hình và khóa hiện tại của chatbot
      <small>Đích phải được phép nhận tài liệu. Các lần đổi chatbot sau này không thay đổi bản sao.</small>
    </label>}
    {scope === "ocr" ? <div className="admin-grid">
      <label>Ngôn ngữ Tesseract<input name="language" className="control" required defaultValue={item.language} placeholder="vie hoặc vie+eng" /></label>
      <details><summary>Nâng cao</summary>
      <label>Phân vùng trang (PSM)<select name="psm" className="control" defaultValue={item.psm}>
        {[1, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13].map(psm => <option key={psm}>{psm}</option>)}
      </select></label></details>
    </div> : !copy && <>
      <div className="admin-grid">
        <label>Base URL<select className="control" required value={url} onChange={e => { setUrl(e.target.value); setClearKey(false); }}>
          <option value="">Chọn đích đã cấp quyền</option>
          {url && !allowed[url] && <option disabled value={url}>{url} · Chưa cấp quyền</option>}
          {Object.keys(allowed).map(value => <option key={value}>{value}</option>)}
        </select></label>
        <label>Model ID<input className="control" name="model" defaultValue={item.model_id} maxLength={256} required /></label>
      </div>
      <details className="model-options"><summary>Nâng cao</summary>
      <div className="admin-grid">
        {scope === "embedding" ?
          <label>Số chiều · Chuẩn hóa L2<input type="number" name="dimension" className="control" min={1} max={4096} defaultValue={item.dimension ?? ""} required /></label> :
          <label>Mức suy luận<input className="control" name="effort" maxLength={32} defaultValue={item.effort} placeholder="Để trống nếu không hỗ trợ" /></label>}
        <label>API Key<input key={url} type="password" name="key" autoComplete="new-password" className="control"
          disabled={clearKey} maxLength={4096} required={!unchanged && item.has_key && !clearKey}
          placeholder={unchanged && item.has_key ? "Để trống để giữ khóa hiện tại" : "Nhập khóa nếu máy chủ yêu cầu"} /></label>
        {item.has_key && <label className="action-row">
          <input type="checkbox" checked={clearKey} onChange={e => setClearKey(e.target.checked)} /> Không dùng khóa
        </label>}
      </div></details>
      {!Object.keys(allowed).length && <p role="alert">Chưa có đích được cấp quyền. Kiểm tra cấu hình quyền gửi dữ liệu trên máy chủ.</p>}
    </>}
    {scope === "embedding" && <small>Đổi model hoặc số chiều cần dựng, duyệt và áp dụng lại bản tri thức. Dùng ID mới nếu đổi trọng số.</small>}
    {publicTest && <small>Chế độ thử công khai chỉ kiểm tra danh mục model. Quyền gửi dữ liệu vẫn giới hạn theo bản phát hành và danh sách đã duyệt.</small>}
    {error && <p role="alert">{error.message}</p>}
    {checked ? <p role="status" className="probe-ok">{publicTest ? "Đã tìm thấy model trong danh mục." : "Kiểm tra thành công."}</p>
      : !pending && !error && <small>Chưa kiểm tra các thông số này trong lần mở hiện tại.</small>}
    <div className="action-row">
      <button className="btn-secondary" disabled={pending}>{pending ? "Đang kiểm tra…" : scope === "ocr" ? "Kiểm tra Tesseract" : "Kiểm tra kết nối"}</button>
      <button className="btn-primary" value="apply" disabled={pending || !checked}>Áp dụng</button>
    </div>
  </form>;
}

export function Models(account: AccountProps) {
  const [saved, save] = useState<ModelSettings>();
  const { state, value } = useAccountData(account, readModels, undefined);
  const data = saved ?? value;
  const chat = data?.items.find(item => item.scope === "chat");
  const active = data?.active_embedding;
  return <div className="shell-page admin">
    <div className="admin-flow">
      <h2>Cấu hình AI</h2>
      {state}
      {data && !data.enabled && <p className="shell-card">Máy chủ chưa bật chế độ AI. Khởi động với tùy chọn -AI để quản lý model.</p>}
      {saved && <p role="status">Đã áp dụng cho lượt hỏi hoặc tác vụ tiếp theo.</p>}
      {data?.items.map(item => <section key={item.scope} className="shell-card admin-flow">
        <div className="page-tools">
          <h3>{titles[item.scope]}</h3>
          <span className="state-badge">{item.ready ? "Đã cấu hình" : item.base_url ? "Chưa đủ quyền hoặc thông số" : "Chưa cấu hình"}</span>
        </div>
        {item.scope === "ocr" ? <small>Ngôn ngữ {item.language}</small> :
          item.base_url && <small>{item.model_id} · {item.base_url} · {item.has_key ? "Đã có khóa" : "Không dùng khóa"}</small>}
        {item.scope === "embedding" && active && (active.model_id !== item.model_id || active.dimension !== item.dimension || active.normalization !== "l2") &&
          <p role="alert">Bản đang phục vụ dùng {active.model_id} ({active.dimension} chiều, {active.normalization}). Tìm kiếm vector tạm ngừng đến khi cấu hình khớp.</p>}
        <details>
          <summary aria-label={"Kiểm tra và chỉnh sửa " + titles[item.scope]}>Kiểm tra và chỉnh sửa</summary>
          <Editor key={item.revision + "/" + (item.scope === "document" ? chat?.revision : "")}
            account={account} item={item} chat={chat} save={save} />
        </details>
      </section>)}
    </div>
  </div>;
}
