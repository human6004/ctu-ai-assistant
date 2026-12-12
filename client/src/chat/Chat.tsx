import { useEffect, useRef, useState, type SubmitEvent } from "react";
import {
  ArrowUp, BookOpen, ChevronRight, CircleAlert, LoaderCircle, Menu, MessageCircle,
  PanelLeftClose, PanelLeftOpen, PencilLine, RefreshCw, Sparkles, X,
} from "lucide-react";
import { Account, roles, type AccountProps } from "../account/Account";
import { Stars } from "../app/Stars";
import * as chat from "../transport/chat";
import { ProfileUnavailable, Unauthorized } from "../transport/session";
import "./chat.css";

const stages: Record<chat.Stage, string> = {
  understanding: "Đang tìm hiểu câu hỏi…",
  generating: "Đang soạn câu trả lời…",
  verifying: "Đang kiểm tra câu trả lời…",
};
type Line = Pick<chat.Message, "role" | "text" | "status" | "execution"> & { id: string };
type Issue = { text: string; reload: boolean; blocking?: boolean };

export function Chat(props: AccountProps) {
  const { user, onChange, onExit } = props;
  const [list, setList] = useState<chat.Conversation[]>([]);
  const [active, setActive] = useState<chat.Conversation>();
  const [lines, setLines] = useState<Line[]>([]);
  const [draft, setDraft] = useState("");
  const [progress, setProgress] = useState("");
  const [loading, setLoading] = useState(true);
  const [sending, setSending] = useState(false);
  const [issue, setIssue] = useState<Issue>();
  const [collapsed, setCollapsed] = useState(false);
  const [showDrawer, setShowDrawer] = useState(false);
  const [showAccount, setShowAccount] = useState(false);
  const account = useRef<HTMLDialogElement>(null);
  const drawer = useRef<HTMLDialogElement>(null);
  const input = useRef<HTMLTextAreaElement>(null);
  const transcript = useRef<HTMLDivElement>(null);
  const current = useRef<AbortController | null>(null);
  const retry = useRef<{ question: string; key: string } | null>(null);

  function select(conversation?: chat.Conversation) {
    history.replaceState({ conversation: conversation?.conversation_id ?? null }, "");
    setActive(conversation);
  }

  function begin() {
    current.current?.abort();
    current.current = new AbortController();
    setIssue(undefined);
    return current.current.signal;
  }

  function failure(error: unknown, reload: boolean, blocking = false) {
    if (error instanceof ProfileUnavailable) onChange(error);
    else if (error instanceof Unauthorized) onExit(error.message);
    else setIssue({
      text: error instanceof Error ? error.message : "Không thể kết nối.",
      reload,
      blocking,
    });
  }

  async function open(selected?: chat.Conversation) {
    drawer.current?.close();
    const signal = begin();
    setLoading(true);
    setDraft("");
    setLines([]);
    retry.current = null;
    try {
      if (!selected) {
        const recent = await chat.conversations(user.id, signal);
        if (signal.aborted) return;
        setList(recent);
        const remembered = history.state?.conversation;
        selected = remembered === null ? undefined :
          recent.find(item => item.conversation_id === remembered) ?? recent[0];
      }
      select(selected);
      if (selected) {
        const saved = await chat.messages(user.id, selected.conversation_id, signal);
        if (signal.aborted) return;
        setLines(saved.map(item => ({ ...item, id: item.message_id })));
        if (saved.some(line => line.execution === "running")) {
          setIssue({
            text: "Lượt hỏi đang xử lý. Tải lại hội thoại để xem kết quả.",
            reload: true,
            blocking: false,
          });
        }
      }
    } catch (error) {
      if (!signal.aborted) failure(error, true, true);
    } finally {
      if (!signal.aborted) setLoading(false);
    }
  }

  useEffect(() => {
    void open();
    return () => current.current?.abort();
  }, [user.id]);

  useEffect(() => {
    const log = transcript.current;
    if (log) log.scrollTop = log.scrollHeight;
  }, [lines, progress]);

  useEffect(() => {
    const field = input.current;
    if (!field || typeof CSS === "undefined" || CSS.supports("field-sizing", "content")) return;
    field.style.height = "auto";
    field.style.height = field.scrollHeight + "px";
  }, [draft]);

  function startNew() {
    drawer.current?.close();
    current.current?.abort();
    retry.current = null;
    setIssue(undefined);
    select();
    setLines([]);
    setDraft("");
    input.current?.focus();
  }

  async function submit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    const question = draft.trim();
    if (!question || sending || loading || issue?.blocking) return;
    const signal = begin();
    setSending(true);
    setProgress("Đang gửi câu hỏi…");
    let accepted = false;
    try {
      const conversation = active ?? await chat.createConversation(user.id, signal);
      if (signal.aborted) return;
      select(conversation);
      if (retry.current?.question !== question) retry.current = { question, key: crypto.randomUUID() };
      const { run_id } = await chat.send(user.id, conversation.conversation_id, question, retry.current.key, signal);
      if (signal.aborted) return;
      accepted = true;
      retry.current = null;
      const updated = { ...conversation, title: conversation.title || question.slice(0, 64) };
      setActive(updated);
      setList(previous => [updated, ...previous.filter(c => c.conversation_id !== conversation.conversation_id)]);
      setDraft("");
      setLines(previous => [
        ...previous,
        { id: `${run_id}:user`, role: "user", text: question, status: null, execution: "completed" },
      ]);
      setProgress("Đã gửi câu hỏi. Đang chờ Trợ lý…");
      await chat.follow(user.id, run_id, signal, item => {
        if (item.event === "progress") setProgress(stages[item.stage]);
        if (item.event === "answer.delta") {
          setProgress("");
          setLines(previous => {
            const assistantId = `${run_id}:assistant`;
            const last = previous.at(-1);
            if (last?.id === assistantId) {
              return [...previous.slice(0, -1), { ...last, text: last.text + item.text }];
            }
            return [
              ...previous,
              { id: assistantId, role: "assistant", text: item.text, status: null, execution: "running" },
            ];
          });
        }
        if (item.event === "run.completed") {
          const assistantId = `${run_id}:assistant`;
          setLines(previous => previous.map(line => line.id === assistantId
            ? { ...line, status: item.status, execution: "completed" } : line));
        }
      });
    } catch (error) {
      if (!signal.aborted) failure(error, accepted, false);
    } finally {
      if (!signal.aborted) {
        setProgress("");
        setSending(false);
        input.current?.focus();
      }
    }
  }

  const busy = loading || sending;
  const blocked = Boolean(issue?.blocking);
  const empty = !loading && !lines.length && !blocked;
  const sidebar = <nav aria-label="Hội thoại">
    <div className="chat-brand">
      <img src="/ctu.png" alt="" />
      <div>CTU AI Assistant<small>Đại học Cần Thơ</small></div>
      <button className="icon drawer-close" aria-label="Đóng danh sách" onClick={() => drawer.current?.close()}><X /></button>
    </div>
    <button className="new-chat" disabled={busy} onClick={startNew}><PencilLine />Hội thoại mới</button>
    <h2>Gần đây</h2>
    <div className="recents">
      {!list.length && !loading && <p>Chưa có hội thoại nào.</p>}
      {list.map(item => <button key={item.conversation_id} disabled={busy}
        aria-current={active?.conversation_id === item.conversation_id ? "page" : undefined}
        onClick={() => open(item)}>
        <MessageCircle /><span>{item.title || "Hội thoại trống"}</span>
      </button>)}
    </div>
    <button className="profile" aria-label="Hồ sơ cá nhân" onClick={() => {
      drawer.current?.close();
      setShowAccount(true);
      account.current?.showModal();
    }}>
      <span className="avatar">{user.email[0].toUpperCase()}</span>
      <span className="identity"><span>{user.email}</span><small>{roles[user.role]}</small></span>
      <ChevronRight />
    </button>
  </nav>;

  return <main className="workspace">
    {!collapsed && <aside>{sidebar}</aside>}
    <dialog className="drawer" ref={drawer} aria-label="Danh sách hội thoại" onClose={() => setShowDrawer(false)}
      onClick={e => { if (e.target === e.currentTarget) drawer.current?.close(); }}>
      {showDrawer && sidebar}
    </dialog>
    <dialog className="settings panel" ref={account} aria-label="Tài khoản" onClose={() => setShowAccount(false)}>
      <button className="icon dismiss" onClick={() => account.current?.close()} aria-label="Đóng hồ sơ"><X /></button>
      {showAccount && <Account {...props} />}
    </dialog>
    <section className="conversation">
      <header className="chat-top">
        <button className="icon collapse" aria-label={collapsed ? "Mở thanh bên" : "Thu gọn thanh bên"}
          onClick={() => setCollapsed(!collapsed)}>{collapsed ? <PanelLeftOpen /> : <PanelLeftClose />}</button>
        <button className="icon menu" aria-label="Danh sách hội thoại" onClick={() => {
          setShowDrawer(true);
          drawer.current?.showModal();
        }}><Menu /></button>
        <h1>{active?.title || "Hội thoại mới"}</h1>
        <span className="source"><span />Chưa kết nối nguồn văn bản</span>
        <img className="mobile-ctu" src="/ctu.png" alt="Đại học Cần Thơ" />
      </header>
      <div className={empty ? "chat-body welcome" : "chat-body"}>
        {loading ? <p className="pending" role="status"><LoaderCircle className="spin" />Đang tải hội thoại…</p>
          : empty ? <div className="greeting">
            <Stars />
            <h2>Xin chào Anh/Chị!</h2>
            <p>Trợ lý có thể giúp gì hôm nay?</p>
          </div> : <div className="transcript" ref={transcript} role="log" aria-label="Tin nhắn">
            <div className="measure">
              {lines.map(line => <article className={line.role} key={line.id}>
                {line.role === "assistant" && <div className="author"><Stars />CTU AI Assistant</div>}
                <p>{line.text}</p>
                {line.status === "ABSTAINED" && line.role === "assistant" && <small>Ngoài phạm vi hỗ trợ</small>}
                {line.status === "UNAVAILABLE" && line.role === "assistant" && <small>Nguồn hoặc mô hình chưa sẵn sàng</small>}
                {line.execution === "failed" && <small>Không thể hoàn tất lượt hỏi này.</small>}
              </article>)}
              {progress && <p className="pending" role="status"><LoaderCircle className="spin" />{progress}</p>}
            </div>
          </div>}
        <div className="measure composer">
          {issue && <div role="alert"><CircleAlert /><span>{issue.text}</span>
            {issue.reload && <button onClick={() => open(active)}><RefreshCw />Tải lại hội thoại</button>}
          </div>}
          <form onSubmit={submit}>
            <textarea ref={input} rows={1} aria-label="Câu hỏi" placeholder="Nhập câu hỏi của Anh/Chị…"
              readOnly={busy || blocked} value={draft} maxLength={chat.maxQuestion}
              onChange={e => setDraft(e.target.value)} onKeyDown={e => {
                if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
                  e.preventDefault();
                  e.currentTarget.form?.requestSubmit();
                }
              }} />
            <div className="send-row">
              <span>{draft.length > chat.maxQuestion * .9 ? draft.length + " / " + chat.maxQuestion
                : <span className="hint">Enter để gửi · Shift + Enter để xuống dòng</span>}</span>
              <button className="send" aria-label="Gửi câu hỏi" disabled={busy || !draft.trim() || blocked}>
                {sending ? <LoaderCircle className="spin" /> : <ArrowUp />}
              </button>
            </div>
          </form>
          {empty ? <div className="prompts">
            {["Trợ lý làm được gì?", "Nguồn văn bản đã sẵn sàng chưa?"].map((label, index) =>
              <button key={label} disabled={busy} onClick={() => { setDraft(label); input.current?.focus(); }}>
                {index === 0 ? <Sparkles /> : <BookOpen />}{label}
              </button>)}
          </div> : <p className="disclaimer">Thông tin từ Trợ lý chỉ mang tính tham khảo.</p>}
        </div>
      </div>
    </section>
  </main>;
}
