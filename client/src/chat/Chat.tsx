import { useEffect, useEffectEvent, useLayoutEffect, useRef, useState, type RefObject, type SubmitEvent } from "react";
import {
  ArrowUp, BookOpen, CalendarDays, CircleAlert, LoaderCircle, MessageCircle,
  PencilLine, RefreshCw, Sparkles, Square, ThumbsDown,
} from "lucide-react";
import type { AccountProps } from "../account/Account";
import { SessionViews } from "../app/sessionViews";
import { Stars } from "../app/Stars";
import { StateView } from "../app/StateView";
import { formatDate } from "../app/date";
import { conversationHint, matchConversation, normalizeHashPath, rememberConversation } from "../app/navigation";
import { AnswerOrigin, AssistantAuthor, CitationCards, ContactGuidance } from "./AnswerParts";
import { statuses } from "../transport/feedback";
import { FeedbackDialog } from "./FeedbackDialog";
import * as chat from "../transport/chat";
import { fingerprint } from "../transport/sessionVault";
import { ProfileUnavailable, storageFor, Unauthorized } from "../transport/session";
import "./chat.css";

const stages: Record<chat.Stage, string> = {
  queued: "Chờ đến lượt",
  understanding: "Tìm hiểu câu hỏi",
  retrieving: "Tìm căn cứ",
  checking_validity: "Kiểm tra hiệu lực",
  generating: "Soạn câu trả lời",
  verifying: "Kiểm tra câu trả lời",
};

const partialReasons: Record<string, string> = {
  conflict: "Một phần câu trả lời chưa nhất quán với căn cứ",
  missing_data: "Văn bản được dẫn chiếu chưa có trong dữ liệu hiện hành",
  unresolved_reference: "Dẫn chiếu chưa xác định được văn bản hoặc điều khoản đích",
};
const abstainReasons: Record<string, string> = {
  out_of_scope: "Ngoài phạm vi hỗ trợ",
  needs_planner: "Câu hỏi nhiều ý định, cần tách riêng",
  conflict: "Chưa thể kết luận vì thông tin chưa nhất quán với căn cứ",
  missing_fact: "Cần làm rõ thêm dữ kiện để xác định quy định áp dụng",
  missing_data: "Thiếu văn bản được dẫn chiếu trong dữ liệu hiện hành",
  unresolved_reference: "Dẫn chiếu chưa xác định được văn bản hoặc điều khoản đích",
};

const factLabels: Record<string, string> = {
  years_of_service: "Thâm niên công tác",
  on_probation: "Tình trạng tập sự",
  degree: "Trình độ / học vị",
  event_date: "Thời điểm nộp hồ sơ / sự kiện",
  organization: "Đơn vị công tác",
  occupation: "Chức danh / nghề nghiệp",
  employment: "Hình thức tuyển dụng",
  condition: "Điều kiện áp dụng",
};

export const normalizeTitle = (text: string) => text.trim().replace(/\s+/gu, " ");
const questionTitle = (question: string) => [...normalizeTitle(question)].slice(0, 64).join("");
export const titleOf = (item: chat.Conversation) => item.title || "Hội thoại trống";

type Line = Pick<chat.Message, "role" | "text" | "status" | "execution" | "run_id">
  & Partial<Pick<
    chat.Message,
    | "question_standalone"
    | "created_at"
    | "release_id"
    | "release_activated_at"
    | "release_changed"
    | "feedback_status"
    | "as_of"
    | "abstain_reason"
    | "claims"
    | "citations"
    | "contact_guidance"
    | "message_kind"
    | "clarification_id"
    | "missing_facts"
    | "clarify_options"
    | "clarify_expires_at"
  >>
  & { id: string };
type Issue = { text: string; reload: boolean; blocking?: boolean };
type FeedbackSelection = { conversationId: string; question: Line; answer: Line };

function lastIndex<T>(items: T[], test: (item: T) => boolean): number {
  for (let i = items.length - 1; i >= 0; i--) {
    if (test(items[i])) return i;
  }
  return -1;
}

function followAnswer(log: HTMLElement) {
  const answer = document.documentElement.dataset.keyboard === "open" ? null
    : log.querySelector(".measure > article.assistant:last-of-type");
  const start = answer && log.scrollTop + answer.getBoundingClientRect().top - log.getBoundingClientRect().top - 12;
  log.scrollTop = Math.max(0, Math.min(log.scrollHeight - log.clientHeight, start ?? Infinity));
  return log.scrollTop;
}

function activeClarification(lines: Line[]): Line | undefined {
  for (let i = lines.length - 1; i >= 0; i--) {
    const line = lines[i];
    if (
      line.role === "assistant" &&
      line.message_kind === "clarify" &&
      line.execution === "waiting_clarification" &&
      line.clarification_id
    ) {
      const answered = lines.some(
        other =>
          other.run_id === line.run_id &&
          other.role === "user" &&
          other.message_kind === "clarification_reply" &&
          other.clarification_id === line.clarification_id,
      );
      if (!answered) return line;
    }
  }
  return undefined;
}

function isConflict(error: unknown) {
  return error instanceof Error && "status" in error && error.status === 409;
}

export type ChatController = {
  sessionId: string;
  address: string;
  list: chat.Conversation[];
  listError?: string;
  listCursor?: string;
  older?: () => Promise<void>;
  paging: boolean;
  active?: chat.Conversation;
  lines: Line[];
  reported: (runId: string) => void;
  pendingClarify?: Line;
  draft: string;
  setDraft: (value: string) => void;
  progress: string;
  loading: boolean;
  sending: boolean;
  observedId?: string;
  unsent: boolean;
  stop?: () => Promise<void>;
  cancelWaiting?: () => Promise<void>;
  busy: boolean;
  blocked: boolean;
  empty: boolean;
  issue?: Issue;
  inputRef: RefObject<HTMLTextAreaElement | null>;
  transcriptRef: RefObject<HTMLDivElement | null>;
  open: (selected?: chat.Conversation, reconcile?: boolean) => Promise<void>;
  remove: (id: string) => Promise<string | undefined>;
  rename: (id: string, title: string) => Promise<string | undefined>;
  startNew: () => void;
  submit: (event: SubmitEvent<HTMLFormElement>) => Promise<void>;
};

export function useChat(
  { user, onChange, onExit }: AccountProps,
  view: "chat" | "history" | null,
  onSelectDone?: (focusTarget?: HTMLElement | null) => void,
): ChatController {
  const [list, setList] = useState<chat.Conversation[]>([]);
  const [listCursor, setListCursor] = useState<string>();
  const [messageCursor, setMessageCursor] = useState<string>();
  const [paging, setPaging] = useState(false);
  const olderRead = useRef<AbortController | null>(null);
  const [listError, setListError] = useState<string>();
  const [active, setActive] = useState<chat.Conversation>();
  const [lines, setLines] = useState<Line[]>([]);
  const [questionDraft, setDraft] = useState("");
  const [reply, setReply] = useState<{ key: string; text: string }>();
  const [progress, setProgress] = useState("");
  const [loading, setLoading] = useState(!!view);
  const [refreshing, setRefreshing] = useState(false);
  const listRead = useRef<AbortController | null>(null);
  const [stopping, setStopping] = useState<string>();
  const [sending, setSending] = useState(false);
  const [issue, setIssue] = useState<Issue>();
  const inputRef = useRef<HTMLTextAreaElement>(null);
  const transcriptRef = useRef<HTMLDivElement>(null);
  // Reading another conversation cancels only the previous read.
  const operation = useRef<{
    controller: AbortController;
    creationKey?: string;
    conversationId?: string;
    runId?: string;
    phase: "creating" | "known" | "sending" | "accepted" | "running" | "completed" | "unconfirmed" | "disconnected";
  } | null>(null);
  const [observed, setObserved] = useState<{
    runId: string; conversationId: string; controller: AbortController;
  }>();
  const observer = useRef<AbortController | null>(null);
  const revision = useRef(0);
  const target = useRef<string | null>(null);
  const known = useRef(new Map<string, chat.Conversation>());
  const [editing, setEditing] = useState(false);
  const pendingEdit = useRef(false);
  const busy = loading || sending || !!observed || editing;
  const [vault] = useState(() => storageFor(user.login_session_id));
  // Destination → request key → digest. A digest is never a credential or a receipt.
  const uncertain = useRef(new Map<string, Map<string, string>>());
  // History entries outside the current view cannot be edited until Forward/Back.
  const unsent = useRef(new Set<string>());
  // Opaque hashes of random keys let a history entry detect partial eviction after F5.
  const markers = useRef(new Map<string, string>());
  const expected = useRef(new Map<string, Set<string>>());
  const pendingViews = useRef(new Set<string>());
  const inheritedPending = useRef(new Set<string>());
  const unavailable = useRef(new Set<string>());
  // A receipt can arrive before the history read succeeds. Retain the exact IDs until terminal.
  const receipts = useRef(new Map<string, Set<string>>());

  function savedPending() {
    return history.state?.pendingScope === vault.scope ? history.state.pendingSend : undefined;
  }

  function expectedReceipts(id: string, ref?: string) {
    const pending = expected.current.get(id) ?? new Set<string>();
    expected.current.set(id, pending);
    if (ref && !pendingViews.current.has(ref) && currentViewRef() === ref && conversationViews.get(ref) === id) {
      const saved: unknown = savedPending();
      if (Array.isArray(saved)) for (const marker of saved) pending.add(marker);
      pendingViews.current.add(ref);
    }
    return pending;
  }

  function pendingState(id: string, ref?: string) {
    const pending = expectedReceipts(id, ref);
    return pending.size ? [...pending] : undefined;
  }

  // Keep local receipts if another tab has already reconciled its own view.
  async function recoverPending(id: string, signal: AbortSignal) {
    const ref = currentViewRef();
    const pending = expectedReceipts(id, ref);
    const {records, damaged, confirmed} = await vault.pending(id, ref);
    if (signal.aborted) return;
    unavailable.current.delete(id);
    for (const marker of confirmed) pending.delete(marker);
    const requests = uncertain.current.get(id) ?? new Map<string, string>();
    for (const [key, {digest, marker}] of records) {
      requests.set(key, digest);
      markers.current.set(key, marker);
    }
    if (requests.size) uncertain.current.set(id, requests);
    const available = new Set(Array.from(requests.keys(), key => markers.current.get(key)));
    if (damaged || [...pending].some(marker => !available.has(marker))) inheritedPending.current.add(id);
    else inheritedPending.current.delete(id);
    return !inheritedPending.current.has(id);
  }

  async function prepareSend(id: string, digest: string, ref: string, signal: AbortSignal) {
    return vault.withReceipts(id, async () => {
      if (!await recoverPending(id, signal)) throw new Error();
      const requests = uncertain.current.get(id);
      const retry = requests && [...requests].find(([, value]) => value === digest)?.[0];
      const key = retry ?? crypto.randomUUID();
      const marker = await vault.prepare({id, key, digest}, ref);
      markers.current.set(key, marker);
      expectedReceipts(id, ref).add(marker);
      return {key, retry};
    }, signal);
  }

  function rememberRun(id: string, runId: string) {
    const ids = receipts.current.get(id) ?? new Set<string>();
    ids.add(runId);
    receipts.current.set(id, ids);
  }

  function unconfirmed(id: string) {
    return unavailable.current.has(id) || uncertain.current.has(id) || inheritedPending.current.has(id) ||
      (target.current === id && savedPending());
  }

  function readError(id: string, text: string) {
    return unconfirmed(id) ? "Chưa xác nhận giao dịch. " + text : text;
  }

  function confirm(id: string, key: string, ref = currentViewRef()) {
    const requests = uncertain.current.get(id);
    requests?.delete(key);
    const hidden = !!ref && ref !== currentViewRef() && markers.current.has(key);
    void vault.retire(id, key, ref, hidden).catch(() => undefined);
    if (!requests?.size) uncertain.current.delete(id);
    const marker = markers.current.get(key);
    if (marker) expected.current.get(id)?.delete(marker);
    markers.current.delete(key);
    if (target.current === id && savedPending()) {
      history.replaceState({ ...history.state, pendingScope: vault.scope, pendingSend: pendingState(id, currentViewRef()) }, "");
    }
  }
  const current = useRef<AbortController | null>(null);
  const [conversationViews] = useState(() => new SessionViews((id): id is string =>
    typeof id === "string" && /^[0-9a-f-]{36}$/i.test(id), vault.id, vault, vault.views("chat")));
  const chatInitialized = useRef(false);
  const lastReadView = useRef<string | undefined>(undefined);
  const pendingView = useRef<string | undefined>(undefined);
  const drafts = useRef(new Map<string, string>());
  const scrollPositions = useRef(new Map<string, number>());
  const pinnedToBottom = useRef(true);
  const lastScrollTop = useRef(0);

  function editDraft(value: string) {
    if (replyKey) {
      setReply({ key: replyKey, text: value });
      return;
    }
    const id = active?.conversation_id;
    if (id && value) drafts.current.set(id, value);
    else if (id) drafts.current.delete(id);
    setDraft(value);
  }

  function currentViewRef() {
    return history.state?.creationKey ?? history.state?.chatView;
  }

  function restoreConversationId() {
    const id = conversationViews.get(currentViewRef());
    return id && known.current.has(id) ? id : conversationHint();
  }

  function unresolved() {
    pendingView.current = undefined;
    revision.current++;
    setActive(undefined);
    target.current = null;
    showMessages([]);
    setProgress("");
    setDraft("");
    setIssue({text: "Chưa thể xác định hội thoại. Chưa xác nhận yêu cầu tạo. Hãy thử đọc lại hoặc chọn từ Lịch sử.", reload:true, blocking:true});
  }

  function select(conversation?: chat.Conversation, push = false) {
    pendingView.current = undefined;
    const id = conversation?.conversation_id;
    const ref = currentViewRef();
    let chatView = ref;
    if (id && conversationViews.get(ref) !== id) {
      chatView = conversationViews.save(id);
      void conversationViews.flush(chatView);
    }
    const chatMatch = history.state?.chatView === chatView ? history.state?.chatMatch : undefined;
    const pendingSend = id && pendingState(id, chatView);
    const mode = history.state?.viewAsUser ? {viewAsUser: true} : {};
    const state = id ? { ...mode, chatView, chatMatch, ...(pendingSend && { pendingScope: vault.scope, pendingSend }) }
      : { ...mode, conversation: null };
    if (push && restoreConversationId() !== (id ?? null)) {
      history.pushState(state, "");
    } else {
      history.replaceState(state, "");
    }
    if (id && !chatMatch) void rememberConversation(chatView, id);
    if (conversation) known.current.set(conversation.conversation_id, conversation);
    target.current = id ?? null;
    setActive(conversation);
  }

  function stopWatching() {
    observer.current?.abort();
    observer.current = null;
    setObserved(undefined);
  }

  function runningQuestion(id: string, rows: chat.Message[]) {
    const ids = receipts.current.get(id);
    if (ids) {
      for (const row of rows) {
        if (row.execution !== "running") ids.delete(row.run_id);
      }
      if (!ids.size) receipts.current.delete(id);
    }
    const ambiguous = unconfirmed(id);
    return rows.find(row => row.execution === "running" && row.role === "user"
      && (row.message_kind ?? "question") === "question"
      && (!ambiguous || ids?.has(row.run_id))
      && !rows.some(other =>
        other.run_id === row.run_id && other.role === "assistant" && (other.message_kind ?? "answer") === "answer"));
  }

  function showMessages(rows: chat.Message[], next?: string) {
    olderRead.current?.abort();
    setPaging(false);
    setMessageCursor(next);
    setLines(rows.map(row => ({ ...row, id: row.message_id })));
  }

  useEffect(() => {
    setPaging(false);
    return () => olderRead.current?.abort();
  }, [view, active?.conversation_id, loading]);

  async function loadOlder() {
    if (!active || !messageCursor || paging) return;
    const request = new AbortController();
    olderRead.current = request;
    setPaging(true);
    try {
      const {data,next} = await chat.messages(user.login_session_id, active.conversation_id, request.signal, messageCursor);
      if (request.signal.aborted || target.current !== active.conversation_id) return;
      pinnedToBottom.current = false;
      setLines(current => [...data.map(row => ({...row,id:row.message_id})), ...current]);
      setMessageCursor(next);
    } catch (error) {
      if (request.signal.aborted) return;
      const text = handleChatError(error);
      if (text) setIssue({text, reload:true});
    } finally {
      if (!request.signal.aborted) setPaging(false);
    }
  }

  async function readResult(conversationId: string, runId: string, signal: AbortSignal, visible: () => boolean) {
    const {data:rows, next} = await chat.messages(user.login_session_id, conversationId, signal);
    if (!visible()) return;
    showMessages(rows, next);
    if (!rows.some(row => row.run_id === runId && row.execution !== "running")) {
      setIssue({ text: readError(conversationId, "Không thể nối lại luồng. Hãy tải lại hội thoại."), reload: true });
      return;
    }
    return rows;
  }

  async function watchSaved(conversationId: string, question: chat.Message) {
    const controller = new AbortController();
    observer.current = controller;
    const { signal } = controller;
    const visible = () => !signal.aborted && observer.current === controller && target.current === conversationId;
    const runId = question.run_id;
    setObserved({ runId, conversationId, controller });
    setProgress("Đang kiểm tra lượt hỏi…");
    try {
      const run = await chat.getRun(user.login_session_id, runId, signal);
      if (!visible()) return;
      if (run.execution === "running") {
        setProgress(run.queued ? "Đang chờ đến lượt…" : "Lượt hỏi đang xử lý…");
        await chat.follow(
          user.login_session_id,
          runId,
          signal,
          event => {
            if (visible() && event.event === "progress") setProgress("Đang " + stages[event.stage].toLowerCase() + "…");
          },
          run.last_event_id ?? 0,
        );
      }
      if (!visible()) return;
      const rows = await readResult(conversationId, runId, signal, visible);
      const next = rows && runningQuestion(conversationId, rows);
      if (next && visible()) void watchSaved(conversationId, next);
    } catch (error) {
      if (!visible()) return;
      const text = handleChatError(error);
      if (text) setIssue({ text: readError(conversationId, text), reload: true });
    } finally {
      if (visible()) {
        setObserved(undefined);
        setProgress("");
      }
    }
  }

  function begin() {
    current.current?.abort();
    current.current = new AbortController();
    return current.current.signal;
  }

  function handleChatError(error: unknown) {
    if (error instanceof ProfileUnavailable) onChange(error);
    else if (error instanceof Unauthorized) onExit(error.message);
    else return error instanceof Error ? error.message : "Không thể kết nối.";
  }

  function forget(id: string) {
    known.current.delete(id);
    setList(previous => previous.filter(item => item.conversation_id !== id));
    drafts.current.delete(id);
    scrollPositions.current.delete(id);
    receipts.current.delete(id);
    if (target.current === id) {
      stopWatching();
      target.current = null;
      setActive(undefined);
      showMessages([]);
      setDraft("");
      setReply(undefined);
      setIssue(undefined);
      setProgress("");
    }
  }

  async function editConversation(id: string, title?: string) {
    // Keep the write lock when History unmounts during navigation.
    if (pendingEdit.current) return "Đang cập nhật hội thoại.";
    pendingEdit.current = true;
    setEditing(true);
    try {
      if (title === undefined) {
        await chat.deleteConversation(user.login_session_id, id);
        if (pendingEdit.current) forget(id);
        return;
      }
      const item = await chat.renameConversation(user.login_session_id, id, title);
      if (!pendingEdit.current) return;
      known.current.set(id, item);
      setActive(previous => previous?.conversation_id === id ? item : previous);
      setList(previous => [item, ...previous.filter(other => other.conversation_id !== id)]);
    } catch (error) {
      if (pendingEdit.current) return handleChatError(error);
    } finally {
      pendingEdit.current = false;
      setEditing(false);
    }
  }

  async function refreshList(signal: AbortSignal, blockChat = false) {
    // Supersede only by a newer list read, not by a pending POST or a receipt lookup.
    if (listRead.current?.signal !== signal) listRead.current?.abort();
    try {
      const {data:recent, next} = await chat.conversations(user.login_session_id, signal);
      if (signal.aborted) return;
      setListCursor(next);
      setListError(undefined);
      // The first question may have committed since this list was requested.
      const items = recent.map(item => {
        const knownItem = known.current.get(item.conversation_id);
        return !item.title && knownItem?.title ? knownItem : item;
      });
      for (const item of items) known.current.set(item.conversation_id, item);
      // Preserve pages loaded in History when a tab refresh returns the same first page.
      setList(previous => previous.length === items.length && items.every((item, i) =>
        item.conversation_id === previous[i].conversation_id &&
        item.updated_at === previous[i].updated_at && item.title === previous[i].title
      ) ? previous : items);
      setActive(previous => items.find(item => item.conversation_id === previous?.conversation_id) ?? previous);
      return {items, next};
    } catch (error) {
      if (signal.aborted) return;
      const text = handleChatError(error);
      if (!text) return;
      setListError(text);
      if (blockChat) setIssue({ text, reload: true, blocking: true });
    }
  }

  // A slow recent-list read must not block the notice or a manual retry of the same POST.
  function refreshRecents() {
    listRead.current?.abort();
    const controller = new AbortController();
    listRead.current = controller;
    setRefreshing(true);
    void refreshList(controller.signal).finally(() => {
      if (listRead.current !== controller) return;
      listRead.current = null;
      setRefreshing(false);
    });
  }

  async function open(selected?: chat.Conversation, check = false) {
    const listOnly = !selected && view === "history";
    const switching = !!selected && view === "chat" && !issue?.blocking;
    onSelectDone?.();
    const signal = begin();
    setLoading(true);
    if (!listOnly) {
      stopWatching();
      revision.current++;
      chatInitialized.current = true;
      lastReadView.current = currentViewRef();
      setIssue(undefined);
      if (!check || !selected) {
        setDraft("");
        showMessages([]);
      }
      setProgress("");
    }
    try {
      const ref = currentViewRef();
      const destination = selected?.conversation_id;
      const pendingId = destination ?? history.state?.creationKey;
      if (!listOnly && pendingId && pendingId !== operation.current?.conversationId &&
          pendingId !== operation.current?.creationKey) {
        await recoverPending(pendingId, signal).catch(() => unavailable.current.add(pendingId));
        if (signal.aborted || ref !== currentViewRef()) return;
      }
      const requests = uncertain.current.get(pendingId);
      if (check && requests) {
        for (const key of requests.keys()) {
          let result;
          try {
            result = await chat.reconcile(user.login_session_id, key, signal, destination);
          } catch (error) {
            if (signal.aborted || error instanceof Unauthorized || error instanceof ProfileUnavailable) throw error;
            // A lost lookup must not prevent reading another receipt for this conversation.
            continue;
          }
          if (signal.aborted || ref !== currentViewRef() || normalizeHashPath(location.hash) !== "/chat") return;
          if (result.status !== "recorded") continue;
          if (destination) {
            if (result.conversation_id !== destination || !result.run_id) continue;
            rememberRun(destination, result.run_id);
          } else {
            unsent.current.add(result.conversation_id);
            selected = { conversation_id: result.conversation_id, updated_at: "" };
            known.current.set(result.conversation_id, selected);
            conversationViews.bind(ref, result.conversation_id);
            if (!await conversationViews.flush(ref)) {
              setIssue({text: "Chưa thể lưu liên kết hội thoại. Hãy thử đọc lại.", reload: true, blocking: true});
              return;
            }
            if (signal.aborted || ref !== currentViewRef()) return;
            setList(items => items.some(item => item.conversation_id === result.conversation_id)
              ? items : [selected!, ...items]);
          }
          confirm(pendingId, key);
        }
        if (requests.size && !receipts.current.has(pendingId)) {
          setIssue({ text: "Chưa xác nhận giao dịch. Hãy thử đọc lại.", reload: true, blocking: !destination });
          return;
        }
      }
      if (!selected) {
        if (!listOnly) setActive(undefined);
        const pending = history.state?.creationKey;
        const ref = currentViewRef();
        const needsReceipt = pending || savedPending();
        if (!listOnly && ref && (needsReceipt || !history.state?.chatMatch)
          && !operation.current && !conversationViews.get(ref)) {
          const recovered = await conversationViews.restore(ref);
          if (signal.aborted || currentViewRef() !== ref) return;
          if (pending && !recovered) {
            unresolved();
            await refreshList(signal);
            return;
          }
          // SessionViews only restores a binding with a verified session key.
          if (recovered && !known.current.has(recovered)) {
            known.current.set(recovered, { conversation_id: recovered, updated_at: "" });
          }
        }
        let remembered = restoreConversationId();
        const needsMatch = !listOnly && !remembered && ref && !pending && history.state?.chatMatch;
        if (needsMatch && known.current.size) {
          remembered = await matchConversation(ref, known.current.keys());
          if (signal.aborted || currentViewRef() !== ref) return;
        }
        if (listOnly || !remembered || !known.current.has(remembered)) {
          const recent = await refreshList(signal, !listOnly);
          if (signal.aborted || (!recent && !needsMatch)) return;
          if (needsMatch) {
            remembered = recent && await matchConversation(ref, recent.items.map(item => item.conversation_id));
            if (!remembered) {
              // A valid same-session destination can fall outside the most recent page.
              remembered = await conversationViews.restore(ref);
              if (remembered && !signal.aborted && currentViewRef() === ref) {
                // A failed list read stays blocking unless a send receipt needs reconciliation.
                if (!recent) {
                  const pending = await vault.pending(remembered, ref).catch(() => undefined);
                  if (signal.aborted || currentViewRef() !== ref || !pending?.records.size) return;
                }
                known.current.set(remembered, {conversation_id: remembered, updated_at: ""});
                setIssue(undefined);
              } else if (!recent) return;
            }
            if (signal.aborted || currentViewRef() !== ref) return;
          }
        }
        if (listOnly || normalizeHashPath(window.location.hash) !== "/chat") {
          // A delayed list response must not replace another page's history state.
          if (!listOnly) chatInitialized.current = false;
          if (!active && issue?.blocking) setIssue(undefined);
          return;
        }
        selected = remembered ? known.current.get(remembered) : undefined;
        if (selected && ref) conversationViews.bind(ref, selected.conversation_id);
        if (!selected && (remembered || history.state?.creationKey || history.state?.chatView)) {
          setIssue({text: "Chưa thể xác định hội thoại. Hãy thử đọc lại.", reload:true, blocking:true});
          return;
        }
      }
      if (selected && selected.conversation_id !== pendingId &&
          selected.conversation_id !== operation.current?.conversationId) {
        const id = selected.conversation_id;
        await recoverPending(id, signal).catch(() => unavailable.current.add(id));
        if (signal.aborted || ref !== currentViewRef()) return;
      }
      select(selected, switching);
      if (selected) {
        const recoveredRuns = receipts.current.get(selected.conversation_id);
        if (!check || recoveredRuns?.size) setDraft(drafts.current.get(selected.conversation_id) ?? "");
        const {data:saved, next} = await chat.messages(user.login_session_id, selected.conversation_id, signal);
        if (signal.aborted) return;
        if (!next && !selected.title && saved[0]?.role === "user") {
          const item = {...selected, title: questionTitle(saved[0].text)};
          known.current.set(item.conversation_id, item);
          setActive(item);
          setList(previous => [item, ...previous.filter(c => c.conversation_id !== item.conversation_id)]);
        }
        showMessages(saved, next);
        if (operation.current?.conversationId === selected.conversation_id) return;
        if (unconfirmed(selected.conversation_id)) {
          setIssue({text: "Chưa xác nhận lượt gửi. Chỉ tải lại bản lưu.", reload: true});
          if (!recoveredRuns?.size) return;
        }
        const pending = runningQuestion(selected.conversation_id, saved);
        if (pending) {
          void watchSaved(selected.conversation_id, pending);
        } else if (unconfirmed(selected.conversation_id)) {
          return;
        } else if (recoveredRuns && [...recoveredRuns].some(id => !saved.some(line => line.run_id === id))) {
          setIssue({text:"Đã nhận câu hỏi. Lượt này nằm ngoài phần lịch sử đã tải.",reload:true});
        } else if (saved.some(line => line.execution === "running")) {
          setIssue({
            text: "Lượt hỏi đang xử lý. Tải lại hội thoại để xem kết quả.",
            reload: true,
            blocking: false,
          });
        }
      }
    } catch (error) {
      if (signal.aborted) return;
      if (selected && error instanceof Error && "status" in error && error.status === 404) {
        forget(selected.conversation_id);
        select();
        setIssue({ text: "Hội thoại không còn tồn tại.", reload: false });
        return;
      }
      const text = handleChatError(error);
      if (text) {
        const pending = selected?.conversation_id ?? history.state?.creationKey;
        setIssue({ text: readError(pending, text),
          reload: true, blocking: !selected || !uncertain.current.has(pending) });
      }
    } finally {
      if (!signal.aborted) {
        current.current = null;
        setLoading(false);
      }
    }
  }

  useEffect(() => {
    // Read after an in-flight write settles, including a direct visit to History.
    if (editing || (view === "history" && (sending || listError))) return;
    if (view && !chatInitialized.current) void open();
    else if (view === "history") refreshRecents();
  }, [view, user.login_session_id, sending, editing]);

  // A selection outside the first page still needs a visibility check for deletion.
  const syncMessages = useEffectEvent((rows: chat.Message[], next?: string) => {
    const start = next && rows.length ? lines.findIndex(line => line.id === rows[0].message_id) : -1;
    if (start <= 0) return showMessages(rows, next);
    setLines([...lines.slice(0, start), ...rows.map(row => ({...row, id:row.message_id}))]);
  });

  useEffect(() => {
    if (!view || busy || issue) return;
    const id = active?.conversation_id;
    const controller = new AbortController();
    const { signal } = controller;
    async function sync() {
      if (document.hidden || signal.aborted || operation.current || pendingEdit.current) return;
      const recent = await refreshList(signal);
      if (!recent || signal.aborted || !id || target.current !== id) return;
      const item = recent.items.find(row => row.conversation_id === id);
      if (!item && !recent.next) {
        forget(id);
        if (view === "chat") select();
      } else if (view === "chat" && (!item || item.updated_at !== active?.updated_at) && !unconfirmed(id)) {
        try {
          const {data:rows, next} = await chat.messages(user.login_session_id, id, signal);
          if (signal.aborted || operation.current || target.current !== id) return;
          syncMessages(rows, next);
          const pending = runningQuestion(id, rows);
          if (pending) void watchSaved(id, pending);
        } catch (error) {
          if (signal.aborted || target.current !== id) return;
          if (error instanceof Error && "status" in error && error.status === 404) {
            forget(id);
            select();
            return;
          }
          const text = handleChatError(error);
          if (text) setIssue({ text, reload: true });
        }
      }
    }
    document.addEventListener("visibilitychange", sync);
    return () => {
      controller.abort();
      document.removeEventListener("visibilitychange", sync);
    };
  }, [view, busy, active?.conversation_id, issue, user.login_session_id]);

  useEffect(() => {
    if (view !== "chat" || editing) return;
    function restore(event?: PopStateEvent) {
      if (normalizeHashPath(window.location.hash) !== "/chat") return;
      // Returning by menu creates a fresh Chat entry. Other routes never carry this link.
      if (pendingView.current && history.state?.conversation === undefined && !history.state?.chatView) {
        history.replaceState({ ...history.state, creationKey: pendingView.current, conversation: null }, "");
      }
      const id = restoreConversationId();
      if (id === undefined) {
        if (history.state?.chatView) {
          if (event && !active && !loading && !issue && !listError && !known.current.size) {
            // A new account with a verified empty list stays on a fresh chat.
            select();
            setIssue({ text: "Chưa thể xác định hội thoại. Đang ở cuộc trò chuyện mới.", reload: true });
          } else if (event || !issue?.blocking || lastReadView.current !== currentViewRef()) {
            // A blocked entry must not prevent restoration through another route.
            void open();
          }
        } else if (active) select(active);
      } else if (id === null) {
        const pending = history.state?.creationKey;
        if (pending && pending === operation.current?.creationKey) {
          if (target.current !== null) {
            current.current?.abort();
            target.current = null;
            setActive(undefined);
            showMessages([]);
            setDraft("");
            setLoading(false);
            setIssue(undefined);
            setProgress("Đang tạo hội thoại…");
          }
        } else if (pending) {
          if (event || !issue?.blocking || lastReadView.current !== pending) void open();
        } else if (active || (event && issue?.blocking)) startNew();
      } else if (id === active?.conversation_id) {
        if (history.state?.creationKey) select(active);
      } else {
        const owned = known.current.get(id);
        if (owned) void open(owned);
        else if (active || loading || target.current) {
          // An older entry may belong to another login. Never substitute
          // the open conversation, even when the current list loaded.
          current.current?.abort();
          setLoading(false);
          unresolved();
        } else if (!issue) {
          setIssue({ text: "Chưa thể xác định hội thoại. Đang ở cuộc trò chuyện mới.", reload: true });
        }
      }
    }
    // The initial read may have started in the previous effect, before
    // React renders loading=true. A popstate still interrupts it immediately.
    if (!loading && (!current.current || current.current.signal.aborted)) restore();
    window.addEventListener("popstate", restore);
    return () => window.removeEventListener("popstate", restore);
  }, [view, loading, sending, editing, active, list, listError, issue]);

  useEffect(() => () => {
    current.current?.abort();
    listRead.current?.abort();
    listRead.current = null;
    operation.current?.controller.abort();
    observer.current?.abort();
    operation.current = null;
    known.current.clear();
    pendingEdit.current = false;
    uncertain.current.clear();
    unsent.current.clear();
    markers.current.clear();
    expected.current.clear();
    pendingViews.current.clear();
    unavailable.current.clear();
    inheritedPending.current.clear();
    receipts.current.clear();
    drafts.current.clear();
    scrollPositions.current.clear();
    pinnedToBottom.current = true;
    conversationViews.invalidate();
  }, [user.login_session_id]);

  const pendingClarify = activeClarification(lines);
  const replyKey = pendingClarify && `${pendingClarify.run_id}:${pendingClarify.clarification_id}`;
  const draft = replyKey ? (reply?.key === replyKey ? reply.text : "") : questionDraft;
  const blocked = Boolean(issue?.blocking);
  const empty = !active && !busy && !lines.length && !blocked;

  useLayoutEffect(() => {
    const log = transcriptRef.current;
    if (view !== "chat" || !log) return;
    const currentId = active?.conversation_id;
    const follow = () => { lastScrollTop.current = followAnswer(log); };

    // Only a reader who scrolled away from the bottom needs a saved offset.
    const saved = currentId ? scrollPositions.current.get(currentId) : undefined;
    pinnedToBottom.current = saved === undefined;
    if (saved === undefined) follow();
    else {
      log.scrollTop = saved;
      lastScrollTop.current = log.scrollTop;
    }

    const onScroll = () => {
      const target = Math.max(0, log.scrollHeight - log.clientHeight);
      const previous = lastScrollTop.current;
      lastScrollTop.current = log.scrollTop;
      if (target - log.scrollTop <= 24) {
        pinnedToBottom.current = true;
      } else if (Math.abs(log.scrollTop - previous) > 1) {
        pinnedToBottom.current = false;
      }
      if (!currentId) return;
      if (pinnedToBottom.current) scrollPositions.current.delete(currentId);
      else scrollPositions.current.set(currentId, log.scrollTop);
    };
    log.addEventListener("scroll", onScroll, { passive: true });
    const observer = typeof ResizeObserver === "undefined" ? undefined : new ResizeObserver(() => {
      if (pinnedToBottom.current) follow();
    });
    observer?.observe(log);
    return () => {
      log.removeEventListener("scroll", onScroll);
      observer?.disconnect();
    };
  }, [view, loading, blocked, empty, active?.conversation_id]);

  useLayoutEffect(() => {
    const log = transcriptRef.current;
    if (!log || !pinnedToBottom.current) return;
    lastScrollTop.current = followAnswer(log);
  }, [lines, progress]);

  useEffect(() => {
    const field = inputRef.current;
    if (!field || typeof CSS === "undefined" || CSS.supports("field-sizing", "content")) return;
    field.style.height = "auto";
    field.style.height = field.scrollHeight + "px";
  }, [draft]);

  function startNew() {
    stopWatching();
    revision.current++;
    chatInitialized.current = true;
    onSelectDone?.(inputRef.current);
    current.current?.abort();
    setLoading(false);
    setProgress("");
    setIssue(undefined);
    select(undefined, view === "chat" && !!active);
    showMessages([]);
    setDraft("");
    inputRef.current?.focus();
  }

  function applyStreamEvent(
    runId: string,
    liveReleaseRef: { current: string | null | undefined },
    item: chat.StreamEvent,
  ) {
    if (item.event === "run.started") {
      liveReleaseRef.current = item.release_id ?? null;
    }
    if (item.event === "run.cancelled") {
      setLines(previous => previous.map(line => line.run_id === runId
        ? { ...line, execution: "cancelled", clarify_expires_at: null } : line));
    }
    if (item.event === "progress") {
      setProgress(`Đang ${stages[item.stage].toLowerCase()}…`);
    }
    if (item.event === "clarify") {
      setProgress("");
      setLines(previous => [
        ...previous,
        {
          id: `${runId}:clarify:${item.clarification_id}`,
          run_id: runId,
          role: "assistant",
          message_kind: "clarify",
          clarification_id: item.clarification_id,
          text: item.question,
          missing_facts: item.missing_facts,
          clarify_options: item.options ?? [],
          clarify_expires_at: item.expires_at,
          status: "CLARIFY",
          abstain_reason: "missing_fact",
          execution: "waiting_clarification",
          release_id: liveReleaseRef.current,
        },
      ]);
    }
    if (item.event === "answer.delta") {
      setProgress("");
      setLines(previous => {
        const assistantId = `${runId}:assistant`;
        const last = previous.at(-1);
        if (last?.id === assistantId) {
          return [...previous.slice(0, -1), { ...last, text: last.text + item.text }];
        }
        return [
          ...previous,
          {
            id: assistantId,
            run_id: runId,
            role: "assistant",
            message_kind: "answer",
            text: item.text,
            status: null,
            execution: "running",
            release_id: liveReleaseRef.current,
          },
        ];
      });
    }
    if (item.event === "citations") {
      setLines(previous => {
        const targetIndex = lastIndex(previous, line => line.run_id === runId && line.role === "assistant");
        if (targetIndex < 0) return previous;
        return previous.map((line, index) => index === targetIndex
          ? { ...line, as_of: item.as_of, citations: [...(line.citations ?? []), ...item.citations] } : line);
      });
    }
    if (item.event === "run.completed") {
      if (item.status === "CLARIFY") {
        setLines(previous => {
          const targetIndex = lastIndex(
            previous,
            line => line.run_id === runId && line.role === "assistant" && line.message_kind === "clarify",
          );
          return previous.map((line, index) => {
            if (line.run_id !== runId) return line;
            if (index === targetIndex) {
              return {
                ...line,
                status: "CLARIFY",
                abstain_reason: item.abstain_reason,
                execution: "waiting_clarification",
                release_id: line.release_id ?? liveReleaseRef.current,
              };
            }
            return { ...line, execution: "waiting_clarification" };
          });
        });
      } else {
        const assistantId = `${runId}:assistant`;
        setLines(previous => previous.map(line => {
          if (line.run_id !== runId) return line;
          if (line.id === assistantId) {
            return {
              ...line,
              status: item.status,
              abstain_reason: item.abstain_reason,
              contact_guidance: item.contact_guidance,
              execution: "completed",
              release_id: line.release_id ?? liveReleaseRef.current,
            };
          }
          return { ...line, execution: "completed", clarify_expires_at: null };
        }));
      }
    }
  }

  async function refreshConflict(destination: string, signal: AbortSignal, visible: () => boolean, text: string) {
    if (!visible()) return;
    try {
      const {data:rows, next} = await chat.messages(user.login_session_id, destination, signal);
      if (!visible()) return;
      showMessages(rows, next);
      const running = runningQuestion(destination, rows);
      if (running) void watchSaved(destination, running);
    } catch (error) {
      if (!visible() || !handleChatError(error)) return;
    }
    setIssue({ text, reload: true });
  }

  async function submit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    const question = draft.trim();
    if (!question || busy || issue?.blocking) return;
    if (pendingClarify && active && pendingClarify.clarification_id) {
      const destination = active.conversation_id;
      const runId = pendingClarify.run_id;
      const clarifyId = pendingClarify.clarification_id;
      const op: NonNullable<typeof operation.current> = {
        controller: new AbortController(),
        conversationId: destination,
        runId,
        phase: "sending",
      };
      if (operation.current) return;
      operation.current = op;
      const startRevision = revision.current;
      const { signal } = op.controller;
      const visible = () => operation.current === op && startRevision === revision.current && !signal.aborted &&
        target.current === destination;
      setIssue(undefined);
      setSending(true);
      pinnedToBottom.current = true;
      setProgress("Đang gửi dữ kiện bổ sung…");
      let accepted = false;
      try {
        const resumed = await chat.clarify(user.login_session_id, runId, clarifyId, question, signal);
        if (signal.aborted) return;
        accepted = true;
        op.phase = "accepted";
        setReply(undefined);
        scrollPositions.current.delete(destination);
        if (visible()) {
          setLines(previous => [
            ...previous.map(line => line.run_id === runId
              ? { ...line, execution: "running" as const, clarify_expires_at: null } : line),
            {
              id: `${runId}:reply:${clarifyId}`,
              run_id: runId,
              role: "user",
              message_kind: "clarification_reply",
              clarification_id: clarifyId,
              text: question,
              status: null,
              execution: "running",
            },
          ]);
          setProgress("Đã gửi dữ kiện bổ sung. Đang tiếp tục lượt…");
        }
        const liveReleaseRef = { current: pendingClarify.release_id ?? undefined };
        const next = await chat.follow(
          user.login_session_id,
          runId,
          signal,
          item => {
            if (operation.current !== op || op.runId !== runId || signal.aborted) return;
            op.phase = item.event === "run.completed" ? "completed" : "running";
            if (!visible()) return;
            applyStreamEvent(runId, liveReleaseRef, item);
          },
          resumed.last_event_id,
        );
        if (next === "history" && visible()) await readResult(destination, runId, signal, visible);
      } catch (error) {
        if (signal.aborted) return;
        const text = handleChatError(error);
        if (!text) return;
        op.phase = accepted ? "disconnected" : "unconfirmed";
        if (!accepted && isConflict(error)) {
          setReply(undefined);
          await refreshConflict(destination, signal, visible, text);
          return;
        }
        if (visible()) setIssue({ text, reload: true });
      } finally {
        if (operation.current === op) {
          if (visible()) {
            setProgress("");
            inputRef.current?.focus();
          }
          operation.current = null;
          setSending(false);
          if (startRevision !== revision.current && target.current === destination
            && normalizeHashPath(location.hash) === "/chat") {
            const item = known.current.get(destination);
            if (item) void open(item);
          }
        }
      }
      return;
    }
    const op: NonNullable<typeof operation.current> = {
      controller: new AbortController(),
      creationKey: active ? undefined : crypto.randomUUID(),
      phase: active ? "known" : "creating",
    };
    if (operation.current) return;
    operation.current = op;
    const startRevision = revision.current;
    const { signal } = op.controller;
    let destination = active?.conversation_id;
    const visible = () => operation.current === op && startRevision === revision.current && !signal.aborted &&
      target.current === (destination ?? null);
    setIssue(undefined);
    setSending(true);
    if (destination) {
      // A submitted question belongs to the send operation, never a fresh draft.
      drafts.current.delete(destination);
      scrollPositions.current.delete(destination);
    }
    pinnedToBottom.current = true;
    setProgress(op.phase === "creating" ? "Đang tạo hội thoại…" : "Đang gửi câu hỏi…");
    const { creationKey } = op;
    const submissionRef = creationKey ?? currentViewRef();
    let requestKey: string = crypto.randomUUID();
    let digest = "";
    let preparing = true;
    try {
      if (creationKey) {
        pendingView.current = creationKey;
        history.replaceState({ ...(history.state?.viewAsUser && {viewAsUser:true}), creationKey, conversation: null }, "");
        await vault.prepare({ id: creationKey, key: requestKey, digest });
        if (signal.aborted) return;
        preparing = false;
      }

      const conversation = active ?? await chat.createConversation(user.login_session_id, requestKey, signal);
      if (signal.aborted) return;
      destination = conversation.conversation_id;
      op.conversationId = destination;
      op.phase = "known";
      preparing = true;
      known.current.set(destination, conversation);
      if (creationKey) {
        // Both the original Chat entry and a return by menu can refer to this creation.
        conversationViews.bind(creationKey, destination);

        if (history.state?.creationKey === creationKey && normalizeHashPath(location.hash) === "/chat") {
          select(conversation);
        }
        if (!await conversationViews.flush(creationKey)) throw new Error();
        void vault.retire(creationKey, requestKey).catch(() => undefined);
      }
      digest = await fingerprint(question);
      const {key, retry: retryKey} = await prepareSend(destination, digest, submissionRef, signal);
      requestKey = key;
      if (signal.aborted) return;
      preparing = false;
      unsent.current.delete(destination);
      op.phase = "sending";
      if (target.current === destination && normalizeHashPath(location.hash) === "/chat") {
        history.replaceState({...history.state, pendingScope: vault.scope, pendingSend: pendingState(destination, currentViewRef())}, "");
      }
      if (target.current === destination) setProgress("Đang gửi câu hỏi…");
      const { run_id } = await chat.send(user.login_session_id, conversation.conversation_id, question, requestKey, signal);
      if (signal.aborted) return;
      op.runId = run_id;
      if (listRead.current) refreshRecents();
      confirm(destination, requestKey, submissionRef);
      if (unconfirmed(destination)) rememberRun(destination, run_id);
      if (visible() && unconfirmed(destination)) {
        setIssue({ text: "Chưa xác nhận lượt gửi trước. Hãy thử đọc lại.", reload: true });
      }
      op.phase = "accepted";
      // The 202 carries only run_id. Show the acceptance time until the next history read.
      const updated = {
        ...conversation,
        title: conversation.title || questionTitle(question),
        updated_at: new Date().toISOString(),
      };
      known.current.set(destination, updated);
      if (visible()) setActive(updated);
      setList(previous => [updated, ...previous.filter(c => c.conversation_id !== conversation.conversation_id)]);
      if (visible()) setDraft("");
      if (retryKey) {
        if (!visible()) return;
        // This receipt may belong to an older turn. Restore server order and follow only live runs.
        rememberRun(destination, run_id);
        operation.current = null;
        setSending(false);
        await open(updated);
        return;
      }
      if (visible()) setLines(previous => [
        ...previous.filter(line => line.run_id !== run_id),
        {
          id: `${run_id}:user`,
          run_id,
          role: "user",
          message_kind: "question",
          text: question,
          status: null,
          execution: "completed",
        },
      ]);
      if (target.current === destination) setProgress("Đã gửi câu hỏi. Đang chờ Trợ lý…");
      const liveReleaseRef: { current: string | null | undefined } = { current: undefined };
      const next = await chat.follow(user.login_session_id, run_id, signal, item => {
        if (operation.current !== op || op.runId !== run_id || signal.aborted) return;
        op.phase = item.event === "run.completed" ? "completed" : "running";
        if (!visible()) return;
        applyStreamEvent(run_id, liveReleaseRef, item);
      });
      if (next === "history" && visible()) await readResult(destination, run_id, signal, visible);
    } catch (error) {
      if (signal.aborted) return;
      if (preparing && !(error instanceof Unauthorized || error instanceof ProfileUnavailable)) {
        if (!destination && creationKey) {
          pendingView.current = undefined;
          if (history.state?.creationKey === creationKey) select();
        }
        if (destination) {
          if (creationKey) {
            unsent.current.add(destination);
            refreshRecents();
          }
          drafts.current.set(destination, question);
        }
        if (visible()) {
          setDraft(question);
          const missing = !!destination && inheritedPending.current.has(destination);
          setIssue(missing
            ? {text: "Chưa gửi. Chưa xác nhận giao dịch trước. Kiểm tra kết nối và đọc lại lịch sử trước khi gửi.", reload:true}
            : {text: "Chưa gửi câu hỏi. Không lưu được thông tin đối soát. Hãy kiểm tra kết nối và quyền lưu dữ liệu, rồi nhấn Gửi để thử lại.", reload:false});
        }
        return;
      }
      const text = handleChatError(error);
      if (!text) return;
      const accepted = !!op.runId;
      if (!accepted && destination && op.phase === "sending" && isConflict(error)) {
        // The server rejected this POST. A missing receipt cannot resolve a waiting turn.
        confirm(destination, requestKey, submissionRef);
        drafts.current.set(destination, question);
        if (visible()) setDraft(question);
        await refreshConflict(destination, signal, visible, text);
        return;
      }
      op.phase = accepted ? "disconnected" : "unconfirmed";
      const pending = destination ?? creationKey;
      if (!accepted && pending) {
        const requests = uncertain.current.get(pending) ?? new Map<string, string>();
        requests.set(requestKey, digest);
        uncertain.current.set(pending, requests);
      }
      if (!active && !accepted && destination) refreshRecents();
      if (visible()) {
        if (!destination) unresolved();
        else setIssue({ text: accepted ? readError(destination, text) : text + " Chưa xác nhận lượt gửi.", reload: true });
      }
    } finally {
      if (operation.current === op) {
        if (visible()) {
          setProgress("");
          inputRef.current?.focus();
        }
        operation.current = null;
        setSending(false);
        if (op.conversationId && startRevision !== revision.current && target.current === op.conversationId
          && normalizeHashPath(location.hash) === "/chat") {
          const item = known.current.get(op.conversationId);
          if (item) void open(item);
        }
      }
    }
  }

  const run = observed ?? operation.current;
  const stop = run?.runId && run.conversationId === active?.conversation_id && !stopping
    ? async () => {
      const id = run.runId!;
      setStopping(id);
      try {
        const result = await chat.cancel(user.login_session_id, id, run.controller.signal);
        if (result.execution === "running" || run.controller.signal.aborted ||
            target.current !== run.conversationId ||
            (operation.current !== run && observer.current !== run.controller)) return;
        // A suspended SSE reader may never see the terminal frame. REST already won.
        run.controller.abort();
        if (operation.current === run) {
          operation.current = null;
          setSending(false);
        }
        if (run.conversationId) void open(known.current.get(run.conversationId));
      } catch (error) {
        if (run.controller.signal.aborted || target.current !== run.conversationId) return;
        const text = handleChatError(error);
        if (text && run.conversationId) setIssue({ text: readError(run.conversationId, text), reload: true });
      } finally {
        setStopping(undefined);
      }
    } : undefined;

  const cancelWaiting = pendingClarify && active && !busy && !stopping
    ? async () => {
      const id = pendingClarify.run_id;
      const conversationId = active.conversation_id;
      setStopping(id);
      const controller = new AbortController();
      try {
        await chat.cancel(user.login_session_id, id, controller.signal, pendingClarify.clarification_id ?? undefined);
        setReply(previous => previous?.key === replyKey ? undefined : previous);
        if (target.current !== conversationId) return;
        void open(known.current.get(conversationId) ?? active);
      } catch (error) {
        if (target.current !== conversationId) return;
        const text = handleChatError(error);
        if (text && isConflict(error)) {
          setReply(previous => previous?.key === replyKey ? undefined : previous);
          await refreshConflict(conversationId, controller.signal, () => target.current === conversationId, text);
          return;
        }
        if (text) setIssue({ text: readError(conversationId, text), reload: true });
      } finally {
        setStopping(undefined);
      }
    } : undefined;

  return {
    sessionId: user.login_session_id,
    reported: runId => setLines(rows => rows.map(row => row.run_id === runId && row.role === "assistant" && row.message_kind !== "clarify"
      ? { ...row, feedback_status: "new" } : row)),
    address: user.form_of_address === "Trung tính" ? "" : user.form_of_address,
    stop,
    cancelWaiting,
    observedId: observed?.runId,
    unsent: !!active && unsent.current.has(active.conversation_id),
    list,
    listCursor,
    older: messageCursor ? loadOlder : undefined,
    paging,
    listError,
    active,
    lines,
    pendingClarify,
    draft,
    setDraft: editDraft,
    progress,
    loading: loading || (view === "history" && refreshing),
    sending: sending || !!observed,
    busy,
    blocked,
    empty,
    issue,
    inputRef,
    transcriptRef,
    open,
    rename: editConversation,
    remove: id => editConversation(id),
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
  const { list, listError, active, busy, open, startNew } = controller;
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
            {!list.length && !active && !busy && !listError && <p>Chưa có hội thoại nào.</p>}
            {list.map(item => (
              <button
                type="button"
                key={item.conversation_id}
                aria-current={active?.conversation_id === item.conversation_id ? "true" : undefined}
                onClick={() => void open(item)}
              >
                <MessageCircle />
                <span>{titleOf(item)}</span>
              </button>
            ))}
          </div>
        </>
      )}
    </div>
  );
}

export function ChatMain({ controller }: { controller: ChatController }) {
  const [feedback, setFeedback] = useState<FeedbackSelection>();
  const composingRef = useRef(false);
  const pressedDuringComposition = useRef(false);
  const {
    active,
    lines,
    pendingClarify,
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

  useEffect(() => { setFeedback(undefined); }, [active?.conversation_id, loading]);

  const last = new Map<Line["run_id"], number>();
  const pairs = new Map<string, Line[]>();
  lines.forEach((line,index) => {
    last.set(line.run_id, index);
    if (!line.run_id || line.message_kind === "clarify" || line.message_kind === "clarification_reply") return;
    const pair = pairs.get(line.run_id) ?? [];
    pair.push(line);
    pairs.set(line.run_id, pair);
  });

  return (
    <div className="chat-shell">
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
                <button type="button" className="btn-secondary" onClick={() => void open(active, true)}>
                  <RefreshCw />Tải lại hội thoại
                </button>
              )}
            />
          </div>
        ) : empty ? (
          <div className="greeting">
            <Stars />
            <h2>Xin chào{controller.address && " " + controller.address}!</h2>
            <p>Trợ lý có thể giúp gì hôm nay?</p>
          </div>
        ) : (
          <div className="transcript" ref={transcriptRef} role="log" aria-label="Tin nhắn">
            <div className="measure">
              {controller.older && <button className="btn-secondary" disabled={busy || controller.paging}
                onClick={controller.older}>{controller.paging ? "Đang tải…" : "Tải tin nhắn cũ hơn"}</button>}
              {controller.unsent && <p>Hội thoại đã tạo. Tab này chưa gửi câu hỏi đầu tiên.</p>}
              {active && !controller.unsent && !lines.length && !busy && <p>Hội thoại đã tạo, chưa có tin nhắn được xác nhận.</p>}
              {lines.map((line, index) => {
                const isLastOfRun = last.get(line.run_id) === index;
                const isActiveClarify = pendingClarify?.id === line.id;
                const pair = line.run_id ? pairs.get(line.run_id) : undefined;
                const question = line.role === "assistant" && pair?.length === 2 && pair[0].role === "user" && pair[1] === line ? pair[0] : undefined;
                return (
                <article className={line.role} key={line.id}>
                  {line.role === "assistant" && <AssistantAuthor />}
                  {line.role === "assistant" && line.created_at && <AnswerOrigin answer={line} />}
                  <p>{line.text}</p>
                  {line.role === "assistant" && line.message_kind === "clarify" && isActiveClarify && !!line.clarify_options?.length && (
                    <div className="clarify-options" role="group" aria-label="Gợi ý bổ sung dữ kiện">
                      {line.clarify_options.map(option => (
                        <button
                          type="button"
                          key={option}
                          disabled={busy}
                          onClick={() => {
                            setDraft(option);
                            inputRef.current?.focus();
                          }}
                        >
                          {option}
                        </button>
                      ))}
                    </div>
                  )}
                  {line.role === "assistant" && line.contact_guidance && (
                    <ContactGuidance guidance={line.contact_guidance} citations={line.citations} />
                  )}
                  {line.role === "assistant" && !!line.citations?.length && (
                    <CitationCards sessionId={controller.sessionId} runId={line.run_id} citations={line.citations} asOf={line.as_of} />
                  )}
                  {controller.observedId === line.run_id && line.execution === "running" && isLastOfRun &&
                    <small>Đang theo dõi lượt này.</small>}
                  {line.role === "assistant" && line.message_kind === "clarify" && isActiveClarify && (
                    <small className="status-note status-clarify">
                      Đang chờ bổ sung dữ kiện
                      {!!line.missing_facts?.length && ` · ${line.missing_facts.map(k => factLabels[k] ?? k).join(", ")}`}
                    </small>
                  )}
                  {line.role === "assistant" && line.message_kind === "clarify" && !isActiveClarify && line.execution === "completed" && (
                    <small className="status-note">Đã bổ sung dữ kiện</small>
                  )}
                  {line.status === "PARTIAL" && line.role === "assistant" && (
                    <small className="status-note status-partial">
                      Trả lời một phần · {partialReasons[line.abstain_reason ?? ""] ?? "Còn nội dung chưa đủ căn cứ để kết luận"}
                    </small>
                  )}
                  {line.status === "ABSTAINED" && line.role === "assistant" && (
                    <small className="status-note">
                      {abstainReasons[line.abstain_reason ?? ""] ?? "Chưa đủ căn cứ để kết luận"}
                    </small>
                  )}
                  {line.status === "UNAVAILABLE" && line.role === "assistant" && (
                    <small className="status-note status-unavailable">
                      {line.abstain_reason === "source_unavailable"
                        ? "Nguồn hoặc mô hình chưa sẵn sàng · Nguồn văn bản không khả dụng"
                        : "Nguồn hoặc mô hình chưa sẵn sàng"}
                    </small>
                  )}
                  {isLastOfRun && line.execution === "expired" && (
                    <small className="status-note">Hết hạn bổ sung dữ kiện. Hãy đặt câu hỏi mới.</small>
                  )}
                  {isLastOfRun && line.execution === "cancelled" && <small>Đã dừng lượt hỏi.</small>}
                  {isLastOfRun && line.execution === "interrupted" && <small>Lượt hỏi bị gián đoạn khi hệ thống khởi động lại.</small>}
                  {isLastOfRun && line.execution === "failed" && <small>Không thể hoàn tất lượt hỏi này.</small>}
                  {line.role === "assistant" && (line.message_kind ?? "answer") === "answer" && line.execution === "completed" && (
                    <div className="answer-actions">
                      {line.as_of && !line.citations?.length && (
                        <details>
                          <summary aria-label="Xem ngày xét" title={`Ngày xét ${formatDate(line.as_of)}`}><CalendarDays /></summary>
                          <div>Ngày xét <time dateTime={line.as_of}>{formatDate(line.as_of)}</time></div>
                        </details>
                      )}
                      {line.feedback_status && <span className="report-state" data-status={line.feedback_status}>
                        Phản hồi gần nhất · {line.feedback_status === "new" ? "Đã gửi" : statuses[line.feedback_status]}
                      </span>}
                      {active && question ? (
                        <button type="button" onClick={() => setFeedback({ conversationId: active.conversation_id, question, answer: line })}>
                          <ThumbsDown />Báo sai
                        </button>
                      ) : <small>Thiếu cặp hỏi đáp trong phần đã tải. Chưa thể phản hồi.</small>}
                    </div>
                  )}
                </article>
              ); })}
              {progress && <p className="pending" role="status"><LoaderCircle className="spin" />{progress}</p>}
            </div>
          </div>
        )}
        {feedback && !loading && feedback.conversationId === active?.conversation_id && (
          <FeedbackDialog
            sessionId={controller.sessionId} runId={feedback.answer.run_id}
            question={feedback.question.text} answer={feedback.answer.text}
            citations={feedback.answer.citations} onSent={() => controller.reported(feedback.answer.run_id)} onClose={() => setFeedback(undefined)}
          />
        )}
        <div className="measure composer">
          {issue && !issue.blocking && (
            <div role="alert">
              <CircleAlert />
              <span>{issue.text}</span>
              {issue.reload && (
                <button type="button" onClick={() => void open(active, true)}>
                  <RefreshCw />Tải lại hội thoại
                </button>
              )}
            </div>
          )}
          {pendingClarify && !sending && (
            <div className="clarify-banner" role="status">
              <div className="clarify-banner-text">
                <strong>Đang bổ sung dữ kiện cho lượt chờ</strong>
                {!!pendingClarify.missing_facts?.length && (
                  <span> · {pendingClarify.missing_facts.map(k => factLabels[k] ?? k).join(", ")}</span>
                )}
              </div>
              {controller.cancelWaiting && (
                <button type="button" className="clarify-cancel" onClick={() => void controller.cancelWaiting?.()}>
                  Dừng lượt chờ
                </button>
              )}
            </div>
          )}
          <form onSubmit={event => {
            if (composingRef.current) event.preventDefault();
            else void submit(event);
          }}>
            <textarea
              ref={inputRef}
              rows={1}
              aria-label="Câu hỏi"
              placeholder={pendingClarify
                ? "Nhập dữ kiện bổ sung cho Trợ lý…"
                : "Nhập câu hỏi…"}
              readOnly={busy || blocked}
              value={draft}
              maxLength={chat.maxQuestion}
              onChange={e => setDraft(e.target.value)}
              onCompositionStart={() => { composingRef.current = true; }}
              onCompositionEnd={() => { composingRef.current = false; }}
              onBlur={() => { composingRef.current = false; }}
              onKeyDown={e => {
                if (
                  e.key === "Enter" &&
                  !e.shiftKey &&
                  !e.nativeEvent.isComposing &&
                  !composingRef.current &&
                  e.keyCode !== 229
                ) {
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
              {sending ? (
                <button type="button" className="send" aria-label="Dừng" disabled={!controller.stop} onClick={controller.stop}>
                  <Square />
                </button>
              ) : (
                <button
                  className="send"
                  aria-label={pendingClarify ? "Gửi dữ kiện bổ sung" : "Gửi câu hỏi"}
                  disabled={busy || !draft.trim() || blocked}
                  // A tap can blur the textarea before the click submits the form.
                  onPointerDown={() => { pressedDuringComposition.current = composingRef.current; }}
                  onClick={event => {
                    if (event.detail && pressedDuringComposition.current) event.preventDefault();
                  }}
                >
                  <ArrowUp />
                </button>
              )}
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
