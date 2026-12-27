import { useEffect, useRef, useState } from "react";
import { Download, MessageCircle, Pencil, PencilLine, Search, Trash2 } from "lucide-react";
import { uiPreview } from "../app/preview";
import { conversationTitle as title } from "../app/user.sample";
import { PreviewDialog } from "../app/PreviewDialog";
import { StateView } from "../app/StateView";
import { SampleCitationLink } from "./AnswerParts";
import {
  conversations, exportConversations, maxConversationTitle, maxHistoryQuery, type Conversation,
} from "../transport/chat";
import { normalizeTitle, titleOf, type ChatController } from "./Chat";

export function ExportHistory({ sessionId, id }: { sessionId: string; id?: string }) {
  const pending = useRef<AbortController | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  useEffect(() => () => pending.current?.abort(), [sessionId, id]);
  const label = id ? "Xuất hội thoại" : "Xuất toàn bộ lịch sử";

  async function download() {
    const request = new AbortController();
    pending.current = request;
    setBusy(true);
    setError("");
    try {
      await exportConversations(sessionId, request.signal, id);
    } catch {
      if (!request.signal.aborted) setError("Không thể tải lịch sử. Hãy thử lại.");
    } finally {
      if (!request.signal.aborted) setBusy(false);
    }
  }

  return <>
    <button className={id ? "icon" : "btn-secondary"} aria-label={label} title={label}
      type="button" disabled={busy} onClick={download}>
      <Download />{!id && (busy ? "Đang tải…" : label)}
    </button>
    {error && <p role="alert">{error}</p>}
  </>;
}

export function HistoryPage({ controller, onChat }: { controller: ChatController; onChat: () => void }) {
  const { list, listError, loading, busy, open, startNew, rename, sessionId } = controller;
  const [query, setQuery] = useState("");
  const [editing, setEditing] = useState<string>();
  const [name, setName] = useState("");
  const [error, setError] = useState<string>();
  const search = useRef<HTMLInputElement>(null);
  const filter = normalizeTitle(query);
  const [results, setResults] = useState<Conversation[]>();
  const [searchError, setSearchError] = useState("");
  const matches = filter ? results ?? [] : list;
  const waitingForList = loading || (busy && !list.length) || (!!filter && !results && !searchError);

  useEffect(() => {
    if (!filter) return;
    const request = new AbortController();
    const timer = setTimeout(async () => {
      try {
        const items = await conversations(sessionId, request.signal, filter);
        if (!request.signal.aborted) setResults(items);
      } catch {
        if (!request.signal.aborted) setSearchError("Không thể tìm hội thoại. Hãy thử lại.");
      }
    }, 250);
    return () => { clearTimeout(timer); request.abort(); };
  }, [filter, sessionId]);

  function changeQuery(text: string) {
    if (normalizeTitle(text) !== filter) {
      setResults(undefined);
      setSearchError("");
      setEditing(undefined);
    }
    setQuery(text);
  }

  function resetSearch() {
    changeQuery("");
    search.current?.focus();
  }

  return (
    <div className="shell-page">
      <div className="shell-stack">
        <div className="page-tools">
          <h2>Hội thoại của tôi</h2>
          <button className="btn-primary" disabled={busy || (!!listError && !list.length)} onClick={() => { onChat(); startNew(); }}>
            <PencilLine />Hội thoại mới
          </button>
        </div>
        <section className="shell-card">
          {list.length > 0 && (
            <div className="input search-input">
              <Search />
              <input ref={search} type="search" aria-label="Tìm theo tiêu đề" placeholder="Tìm theo tiêu đề hội thoại…"
                value={query} disabled={busy} maxLength={maxHistoryQuery} onChange={event => changeQuery(event.target.value)} />
            </div>
          )}
          {waitingForList && <StateView kind="loading" title="Đang tải lịch sử…" />}
          {!waitingForList && listError && (
            <StateView kind="error" title="Không thể tải lịch sử" description={listError}
              actions={<button className="btn-secondary" disabled={busy} onClick={() => void open()}>Thử lại</button>} />
          )}
          {!list.length ? (
            !waitingForList && !listError && <StateView kind="empty" title="Chưa có hội thoại nào." description="Bắt đầu hỏi để xem lại hội thoại tại đây." />
          ) : (
            <div role="status">
              {!waitingForList && !matches.length && (
                <StateView kind={searchError ? "error" : "empty"} title={searchError || "Không tìm thấy hội thoại"}
                  actions={<button className="btn-secondary" onClick={resetSearch}>Bỏ lọc</button>} />
              )}
            </div>
          )}
          {matches.length > 0 && (
            <ul className="result-list">
              {matches.map(item => (
                <li key={item.conversation_id}>
                  {editing === item.conversation_id ? (
                    <form className="history-rename" onSubmit={async event => {
                      event.preventDefault();
                      if (busy || !name.trim()) return;
                      const failure = await rename(editing, name.trim());
                      setError(failure);
                      if (!failure) {
                        setEditing(undefined);
                        changeQuery("");
                      }
                    }}>
                      <input className="control" aria-label="Tên mới" autoFocus required maxLength={maxConversationTitle}
                        disabled={busy} value={name} onChange={event => setName(event.target.value)} />
                      <button className="btn-primary" disabled={busy || !name.trim()}>Lưu tên</button>
                      <button className="btn-secondary" type="button" disabled={busy}
                        onClick={() => setEditing(undefined)}>Hủy</button>
                      {error && <p role="alert">{error}</p>}
                    </form>
                  ) : <>
                    <button className="result-link"
                      onClick={() => { onChat(); void open(item); }}>
                      <MessageCircle />
                      <span>{titleOf(item)}
                        {item.updated_at && <time dateTime={item.updated_at}>{new Date(item.updated_at).toLocaleString("vi-VN", {
                          dateStyle: "short", timeStyle: "short",
                        })}</time>}
                      </span>
                    </button>
                    <button type="button" className="icon" aria-label="Đổi tên hội thoại" title="Đổi tên hội thoại"
                      disabled={busy || loading} onClick={() => {
                        setName(titleOf(item));
                        setError(undefined);
                        setEditing(item.conversation_id);
                      }}><Pencil /></button>
                    <ExportHistory sessionId={sessionId} id={item.conversation_id} />
                  </>}
                </li>
              ))}
            </ul>
          )}
          {!!list.length && <ExportHistory sessionId={sessionId} />}
        </section>
        {uiPreview && <HistoryPreview />}
      </div>
    </div>
  );
}

const actionLabels = { rename: "Đổi tên", export: "Xuất", delete: "Xóa" };

export function HistoryPreview({ account = false }: { account?: boolean }) {
  const [action, setAction] = useState<keyof typeof actionLabels>();
  return (
    <section className="shell-card sample-panel" aria-label="Thao tác mẫu">
      <span className="state-badge">Dữ liệu mẫu</span>
      <h3>{title}</h3>
      <p>Các nút trong phần minh họa này không thay đổi hay xuất lịch sử của bạn.</p>
      <div className="action-row">
        {!account && <button className="btn-secondary" onClick={() => setAction("rename")}><Pencil />{actionLabels.rename}</button>}
        <button className="btn-secondary" onClick={() => setAction("export")}><Download />{actionLabels.export}</button>
        <button className="btn-secondary" onClick={() => setAction("delete")}><Trash2 />{actionLabels.delete}</button>
        {!account && <SampleCitationLink />}
      </div>
      {!account && <ScenarioPreview />}
      {action && (
        <PreviewDialog title={`${actionLabels[action]} hội thoại`} action={actionLabels[action]} onClose={() => setAction(undefined)}>
          <p>Hội thoại mẫu “{title}”. Chưa thể thực hiện thao tác này.</p>
          {action === "rename" && <label>Tên mới<input className="control" defaultValue={title} /></label>}
          {action === "export" && (
            <label>Phạm vi<select className="control"><option>Hội thoại này</option><option>Toàn bộ lịch sử</option></select></label>
          )}
          {action === "delete" && <p>Khi tính năng khả dụng, việc xóa sẽ áp dụng cho tất cả tin nhắn trong hội thoại.</p>}
        </PreviewDialog>
      )}
    </section>
  );
}

function ScenarioPreview() {
  const [mode, setMode] = useState("waiting");
  const [detail, setDetail] = useState("");
  const [preview, setPreview] = useState(false);
  const [contact, setContact] = useState("suggested");
  const scenarios = {
    waiting: "Đang chờ xử lý",
    overload: "Quá tải, chưa thể xử lý",
    offline: "Mất kết nối, chưa rõ kết quả",
    stopped: "Đã dừng",
    clarify: "CLARIFY · Chờ bổ sung",
    expired: "Hết hạn bổ sung, cần đặt câu hỏi mới",
    answered: "ANSWERED · Đã tìm thấy căn cứ",
    partial: "PARTIAL · Chỉ đủ căn cứ cho một phần",
    abstain: "ABSTAINED · Chưa thể kết luận",
    unavailable: "UNAVAILABLE · Không đọc được nguồn",
    conflict: "Căn cứ mâu thuẫn",
    procedure: "Quy trình và hồ sơ",
  };
  return (
    <details>
      <summary className="user-link">Thử tình huống hỏi đáp</summary>
      <section aria-label="Tình huống mẫu" className="shell-stack">
        <strong>Dữ liệu mẫu · Không gửi câu hỏi</strong>
        <label>Tình huống<select className="control" value={mode} onChange={event => {
          setMode(event.target.value);
          setDetail("");
          setContact("suggested");
          setPreview(false);
        }}>
          {Object.entries(scenarios).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
        </select></label>
        <p role="status">{scenarios[mode as keyof typeof scenarios]}</p>
        {mode === "clarify" && <>
          <p>Dữ kiện cần bổ sung · Bạn đăng ký cho ai?</p>
          <div className="action-row">
            {["Bản thân", "Đơn vị khác"].map(choice =>
              <button className="btn-secondary" key={choice} onClick={() => { setDetail(choice); setPreview(false); }}>{choice}</button>)}
          </div>
          <label>Bổ sung riêng<textarea className="control" value={detail} onChange={e => {
            setDetail(e.target.value);
            setPreview(false);
          }} /></label>
          <button className="btn-secondary" disabled={!detail.trim()} onClick={() => setPreview(true)}>Xem trước bổ sung</button>
          {preview && <p>Nội dung bổ sung · {detail}</p>}
        </>}
        {["answered","partial","procedure","conflict"].includes(mode) && <>
          <p>Quy định chung · Đăng ký sử dụng phòng hội thảo tại ngày 15/03/2025.</p>
          <p>Điều kiện riêng · Giả định hỏi thay đơn vị khác. Chưa xác minh quy định chuyển tiếp.</p>
          <p>Có bản sửa đổi sau ngày xét. Trích dẫn giữ nguyên phiên bản ban đầu.</p>
          {mode === "partial" && <p>Vế 1 · Thời điểm đăng ký có căn cứ. Vế 2 · Chưa xác minh hồ sơ.</p>}
          {mode === "procedure" && <>
            <ol><li>Đăng ký sử dụng phòng hội thảo · <SampleCitationLink /></li></ol>
            <p>Hồ sơ chưa đầy đủ. Chưa xác định nguồn và hiệu lực biểu mẫu.</p>
          </>}
          {mode === "conflict" && <p>Chưa thể kết luận. Cần đối chiếu bản gốc và bản sửa đổi với đơn vị phụ trách.</p>}
          {mode !== "procedure" && <SampleCitationLink />}
          <label>Thông tin liên hệ
            <select className="control" value={contact} onChange={e => setContact(e.target.value)}>
              <option value="assigned">Được giao</option>
              <option value="suggested">Gợi ý</option>
              <option value="unknown">Chưa rõ</option>
            </select>
          </label>
          <p>{contact === "unknown" ? "Chưa xác định đơn vị phụ trách." :
            (contact === "assigned" ? "Đơn vị được giao" : "Đầu mối gợi ý") + " · Khoa Kỹ thuật (mẫu)"}</p>
          <small>Khuyến cáo về quyền lợi và nghĩa vụ · Chờ duyệt nội dung F-08.</small>
        </>}
      </section>
    </details>
  );
}
