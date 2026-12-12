import { useEffect, useRef, useState, type RefObject, type SubmitEvent } from "react";
import {
  ArrowUp, BookOpen, CircleAlert, LoaderCircle, MessageCircle,
  PencilLine, RefreshCw, Sparkles,
} from "lucide-react";
import type { AccountProps } from "../account/Account";
import { Stars } from "../app/Stars";
import { StateView } from "../app/StateView";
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

export type ChatController = {
  list: chat.Conversation[];
  active?: chat.Conversation;
  lines: Line[];
  draft: string;
  setDraft: (value: string) => void;
  progress: string;
  loading: boolean;
  sending: boolean;
  busy: boolean;
  blocked: boolean;
  empty: boolean;
  issue?: Issue;
  inputRef: RefObject<HTMLTextAreaElement | null>;
  transcriptRef: RefObject<HTMLDivElement | null>;
  open: (selected?: chat.Conversation) => Promise<void>;
  startNew: () => void;
  submit: (event: SubmitEvent<HTMLFormElement>) => Promise<void>;
};

export function useChat(
  { user, onChange, onExit }: AccountProps,
  enabled: boolean,
  onSelectDone?: (focusTarget?: HTMLElement | null) => void,
): ChatController {
  const [list, setList] = useState<chat.Conversation[]>([]);
  const [active, setActive] = useState<chat.Conversation>();
  const [lines, setLines] = useState<Line[]>([]);
  const [draft, setDraft] = useState("");
  const [progress, setProgress] = useState("");
  const [loading, setLoading] = useState(enabled);
  const [sending, setSending] = useState(false);
  const [issue, setIssue] = useState<Issue>();
  const inputRef = useRef<HTMLTextAreaElement>(null);
  const transcriptRef = useRef<HTMLDivElement>(null);
  const current = useRef<AbortController | null>(null);
  const retry = useRef<{ question: string; key: string } | null>(null);
  const initialized = useRef(false);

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
    onSelectDone?.();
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
    if (!enabled || initialized.current) return;
    initialized.current = true;
    void open();
  }, [enabled, user.id]);

  useEffect(() => () => current.current?.abort(), [user.id]);

  useEffect(() => {
    const log = transcriptRef.current;
    if (log) log.scrollTop = log.scrollHeight;
  }, [lines, progress]);

  useEffect(() => {
    const field = inputRef.current;
    if (!field || typeof CSS === "undefined" || CSS.supports("field-sizing", "content")) return;
    field.style.height = "auto";
    field.style.height = field.scrollHeight + "px";
  }, [draft]);

  function startNew() {
    onSelectDone?.(inputRef.current);
    current.current?.abort();
    retry.current = null;
    setIssue(undefined);
    select();
    setLines([]);
    setDraft("");
    inputRef.current?.focus();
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
        inputRef.current?.focus();
      }
    }
  }

  const busy = loading || sending;
  const blocked = Boolean(issue?.blocking);
  const empty = !loading && !lines.length && !blocked;

  return {
    list,
    active,
    lines,
    draft,
    setDraft,
    progress,
    loading,
    sending,
    busy,
    blocked,
    empty,
    issue,
    inputRef,
    transcriptRef,
    open,
    startNew,
    submit,
  };
}

export function ChatRecents({
  controller,
  collapsed,
}: {
  controller: ChatController;
  collapsed: boolean;
}) {
  const { list, active, loading, busy, open, startNew } = controller;
  return (
    <div className={collapsed ? "chat-recents-wrap compact" : "chat-recents-wrap"}>
      <button
        type="button"
        className="new-chat"
        disabled={busy}
        onClick={startNew}
        aria-label={collapsed ? "Hội thoại mới" : undefined}
        title={collapsed ? "Hội thoại mới" : undefined}
      >
        <PencilLine />
        {!collapsed && <span>Hội thoại mới</span>}
      </button>
      {!collapsed && (
        <>
          <p className="nav-group-label">Gần đây</p>
          <div className="recents">
            {!list.length && !loading && <p>Chưa có hội thoại nào.</p>}
            {list.map(item => (
              <button
                type="button"
                key={item.conversation_id}
                disabled={busy}
                aria-current={active?.conversation_id === item.conversation_id ? "true" : undefined}
                onClick={() => void open(item)}
              >
                <MessageCircle />
                <span>{item.title || "Hội thoại trống"}</span>
              </button>
            ))}
          </div>
        </>
      )}
    </div>
  );
}

export function ChatMain({ controller }: { controller: ChatController }) {
  const {
    active,
    lines,
    draft,
    setDraft,
    progress,
    loading,
    sending,
    busy,
    blocked,
    empty,
    issue,
    inputRef,
    transcriptRef,
    open,
    submit,
  } = controller;

  return (
    <div className="chat-shell">
      <div className="chat-source-mobile">
        <span className="source"><span />Chưa kết nối nguồn văn bản</span>
      </div>
      <div className={empty ? "chat-body welcome" : "chat-body"}>
        {loading ? (
          <div className="chat-state-slot">
            <StateView kind="loading" title="Đang tải hội thoại…" compact />
          </div>
        ) : blocked && issue ? (
          <div className="chat-state-slot">
            <StateView
              kind="error"
              title="Không thể tải hội thoại"
              description={issue.text}
              compact
              actions={issue.reload && (
                <button type="button" className="btn-secondary" onClick={() => void open(active)}>
                  <RefreshCw />Tải lại hội thoại
                </button>
              )}
            />
          </div>
        ) : empty ? (
          <div className="greeting">
            <Stars />
            <h2>Xin chào Anh/Chị!</h2>
            <p>Trợ lý có thể giúp gì hôm nay?</p>
          </div>
        ) : (
          <div className="transcript" ref={transcriptRef} role="log" aria-label="Tin nhắn">
            <div className="measure">
              {lines.map(line => (
                <article className={line.role} key={line.id}>
                  {line.role === "assistant" && <div className="author"><Stars />CTU AI Assistant</div>}
                  <p>{line.text}</p>
                  {line.status === "ABSTAINED" && line.role === "assistant" && <small>Ngoài phạm vi hỗ trợ</small>}
                  {line.status === "UNAVAILABLE" && line.role === "assistant" && <small>Nguồn hoặc mô hình chưa sẵn sàng</small>}
                  {line.execution === "failed" && <small>Không thể hoàn tất lượt hỏi này.</small>}
                </article>
              ))}
              {progress && <p className="pending" role="status"><LoaderCircle className="spin" />{progress}</p>}
            </div>
          </div>
        )}
        <div className="measure composer">
          {issue && !issue.blocking && (
            <div role="alert">
              <CircleAlert />
              <span>{issue.text}</span>
              {issue.reload && (
                <button type="button" onClick={() => void open(active)}>
                  <RefreshCw />Tải lại hội thoại
                </button>
              )}
            </div>
          )}
          <form onSubmit={submit}>
            <textarea
              ref={inputRef}
              rows={1}
              aria-label="Câu hỏi"
              placeholder="Nhập câu hỏi của Anh/Chị…"
              readOnly={busy || blocked}
              value={draft}
              maxLength={chat.maxQuestion}
              onChange={e => setDraft(e.target.value)}
              onKeyDown={e => {
                if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
                  e.preventDefault();
                  e.currentTarget.form?.requestSubmit();
                }
              }}
            />
            <div className="send-row">
              <span>
                {draft.length > chat.maxQuestion * 0.9
                  ? `${draft.length} / ${chat.maxQuestion}`
                  : <span className="hint">Enter để gửi · Shift + Enter để xuống dòng</span>}
              </span>
              <button className="send" aria-label="Gửi câu hỏi" disabled={busy || !draft.trim() || blocked}>
                {sending ? <LoaderCircle className="spin" /> : <ArrowUp />}
              </button>
            </div>
          </form>
          {empty ? (
            <div className="prompts">
              {["Trợ lý làm được gì?", "Nguồn văn bản đã sẵn sàng chưa?"].map((label, index) => (
                <button
                  type="button"
                  key={label}
                  disabled={busy}
                  onClick={() => {
                    setDraft(label);
                    inputRef.current?.focus();
                  }}
                >
                  {index === 0 ? <Sparkles /> : <BookOpen />}
                  {label}
                </button>
              ))}
            </div>
          ) : (
            <p className="disclaimer">Thông tin từ Trợ lý chỉ mang tính tham khảo.</p>
          )}
        </div>
      </div>
    </div>
  );
}
