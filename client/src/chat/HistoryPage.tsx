import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { Download, Ellipsis, MessageCircle, Pencil, PencilLine, Search, Trash2 } from "lucide-react";
import { StateView } from "../app/StateView";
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
    <button className={id ? undefined : "btn-secondary"} aria-label={label} title={label}
      type="button" disabled={busy} onClick={download}>
      <Download />{busy ? "Đang tải…" : label}
    </button>
    {error && <p role="alert">{error}</p>}
  </>;
}

export function HistoryPage({ controller, onChat }: { controller: ChatController; onChat: () => void }) {
  const { list, listError, loading, busy, open, startNew, rename, sessionId } = controller;
  const [deleting, setDeleting] = useState<Conversation>();
  const confirmation = useRef<HTMLDialogElement>(null);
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

  useLayoutEffect(() => {
    if (!deleting) return;
    const dialog = confirmation.current!;
    dialog.showModal();
    return () => dialog.close();
  }, [deleting]);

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
  }, [filter, sessionId, list]);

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
      <div className="shell-stack history-page">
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
                      <span><span className="history-title">{titleOf(item)}</span>
                        {item.updated_at && <time dateTime={item.updated_at}>{new Date(item.updated_at).toLocaleString("vi-VN", {
                          dateStyle: "short", timeStyle: "short",
                        })}</time>}
                      </span>
                    </button>
                    <details className="history-options" name="conversation-actions"
                      onKeyDown={e => {
                        if (e.key === "Escape") {
                          e.currentTarget.open = false;
                          e.currentTarget.querySelector("summary")?.focus();
                        }
                      }}>
                      <summary className="icon" aria-label={`Tùy chọn hội thoại · ${titleOf(item)}`}><Ellipsis /></summary>
                      <div>
                        <button type="button" aria-label="Đổi tên hội thoại"
                          disabled={busy || loading} onClick={() => {
                            setName(titleOf(item));
                            setError(undefined);
                            setEditing(item.conversation_id);
                          }}><Pencil />Đổi tên</button>
                        <ExportHistory sessionId={sessionId} id={item.conversation_id} />
                        <button type="button" className="danger" aria-label="Xóa hội thoại"
                          disabled={busy || loading} onClick={() => {
                            setError(undefined);
                            setEditing(undefined);
                            setDeleting(item);
                          }}><Trash2 />Xóa</button>
                      </div>
                    </details>
                  </>}
                </li>
              ))}
            </ul>
          )}
        </section>
        {deleting && <dialog ref={confirmation} className="preview-dialog" aria-label="Xóa hội thoại"
          onCancel={event => { event.preventDefault(); if (!busy) setDeleting(undefined); }}>
          <h2>Xóa hội thoại?</h2>
          <div className="preview-content">
            <strong>{titleOf(deleting)}</strong>
            <p>Thao tác này sẽ xóa vĩnh viễn tin nhắn, dữ liệu để tiếp tục hội thoại, phản hồi và các mục ghi nhớ từ hội thoại này trên tất cả thiết bị.</p>
            {error && <p role="alert">{error}</p>}
          </div>
          <div className="preview-actions">
            <button type="button" className="btn-secondary" disabled={busy} onClick={() => setDeleting(undefined)}>Hủy</button>
            <button type="button" className="btn-primary" disabled={busy} onClick={async () => {
              const failure = await controller.remove(deleting.conversation_id);
              setError(failure);
              if (!failure) {
                setDeleting(undefined);
                changeQuery("");
              }
            }}>Xóa vĩnh viễn</button>
          </div>
        </dialog>}
      </div>
    </div>
  );
}
