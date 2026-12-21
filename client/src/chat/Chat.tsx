import { useEffect, useLayoutEffect, useRef, useState, type RefObject, type SubmitEvent } from "react";
import {
  Activity, ArrowUp, BookOpen, CalendarDays, CircleAlert, LoaderCircle, MessageCircle,
  PencilLine, RefreshCw, Sparkles, Square, ThumbsDown,
} from "lucide-react";
import type { AccountProps } from "../account/Account";
import { SessionViews } from "../app/sessionViews";
import { Stars } from "../app/Stars";
import { StateView } from "../app/StateView";
import { uiPreview } from "../app/preview";
import { formatDate } from "../app/date";
import { conversationHint, matchConversation, normalizeHashPath, rememberConversation } from "../app/navigation";
import { AssistantAuthor, SampleCitationLink } from "./AnswerParts";
import { FeedbackDialog } from "./FeedbackDialog";
import * as chat from "../transport/chat";
import { ProfileUnavailable, Unauthorized } from "../transport/session";
import "./chat.css";

const stages: Record<chat.Stage, string> = {
  queued: "Chờ đến lượt",
  understanding: "Tìm hiểu câu hỏi",
  generating: "Soạn câu trả lời",
  verifying: "Kiểm tra câu trả lời",
};

export const normalizeTitle = (text: string) => text.trim().replace(/\s+/gu, " ");
const questionTitle = (question: string) => [...normalizeTitle(question)].slice(0, 64).join("");
export const titleOf = (item: chat.Conversation) => item.title || "Hội thoại trống";

type Line = Pick<chat.Message, "role" | "text" | "status" | "execution" | "run_id">
  & Partial<Pick<chat.Message, "question_standalone" | "release_id" | "as_of">>
  & { id: string; steps?: chat.Stage[] };
type Issue = { text: string; reload: boolean; blocking?: boolean };
type FeedbackSelection = { conversationId: string; question: Line; answer: Line };

export type ChatController = {
  list: chat.Conversation[];
  listError?: string;
  active?: chat.Conversation;
  lines: Line[];
  draft: string;
  setDraft: (value: string) => void;
  progress: string;
  loading: boolean;
  sending: boolean;
  observedId?: string;
  unsent: boolean;
  stop?: () => Promise<void>;
  busy: boolean;
  blocked: boolean;
  empty: boolean;
  issue?: Issue;
  inputRef: RefObject<HTMLTextAreaElement | null>;
  transcriptRef: RefObject<HTMLDivElement | null>;
  open: (selected?: chat.Conversation, reconcile?: boolean) => Promise<void>;
  startNew: () => void;
  submit: (event: SubmitEvent<HTMLFormElement>) => Promise<void>;
};

export function useChat(
  { user, onChange, onExit }: AccountProps,
  view: "chat" | "history" | null,
  onSelectDone?: (focusTarget?: HTMLElement | null) => void,
): ChatController {
  const [list, setList] = useState<chat.Conversation[]>([]);
  const [listError, setListError] = useState<string>();
  const [active, setActive] = useState<chat.Conversation>();
  const [lines, setLines] = useState<Line[]>([]);
  const [draft, setDraft] = useState("");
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
  // Keep each unconfirmed payload and its independent key only for this signed-in mount.
  const uncertain = useRef(new Map<string, Map<string, string>>());
  // History entries outside the current view cannot be edited until Forward/Back.
  const unsent = useRef(new Set<string>());
  const inheritedPending = useRef(new Set<string>());
  const pendingViews = useRef(new Set<string>());
  // A receipt can arrive before the history read succeeds. Retain the exact IDs until terminal.
  const receipts = useRef(new Map<string, Set<string>>());

  function rememberRun(id: string, runId: string) {
    const ids = receipts.current.get(id) ?? new Set<string>();
    ids.add(runId);
    receipts.current.set(id, ids);
  }

  function unconfirmed(id: string) {
    return uncertain.current.has(id) || inheritedPending.current.has(id) ||
      (target.current === id && history.state?.pendingSend);
  }

  function readError(id: string, text: string) {
    return unconfirmed(id) ? "Chưa xác nhận giao dịch. " + text : text;
  }

  function confirm(id: string, payload: string) {
    const requests = uncertain.current.get(id);
    requests?.delete(payload);
    if (!requests?.size) uncertain.current.delete(id);
    if (!requests?.size && target.current === id && history.state?.pendingSend
      && pendingViews.current.has(currentViewRef())) {
      history.replaceState({ ...history.state, pendingSend: undefined }, "");
    }
  }
  const current = useRef<AbortController | null>(null);
  const [conversationViews] = useState(() => new SessionViews((id): id is string =>
    typeof id === "string" && /^[0-9a-f-]{36}$/i.test(id)));
  const chatInitialized = useRef(false);
  const lastReadView = useRef<string | undefined>(undefined);
  const pendingView = useRef<string | undefined>(undefined);
  const drafts = useRef(new Map<string, string>());
  const scrollPositions = useRef(new Map<string, number>());
  const pinnedToBottom = useRef(true);
  const lastScrollTop = useRef(0);

  function editDraft(value: string) {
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
    setLines([]);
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
    const sendingHere = operation.current?.phase === "sending" && operation.current.conversationId === id;
    if (id && ref === chatView && history.state?.pendingSend && !pendingViews.current.has(ref)) {
      inheritedPending.current.add(id);
    }
    const inherited = id && inheritedPending.current.has(id);
    const pendingSend = id && (inherited || uncertain.current.has(id) || sendingHere);
    if (pendingSend && !inherited) pendingViews.current.add(chatView);
    const state = id ? { chatView, chatMatch, ...(pendingSend && { pendingSend: true }) }
      : { conversation: null };
    if (push && restoreConversationId() !== (id ?? null)) {
      history.pushState(state, "");
    } else {
      history.replaceState(state, "");
    }
    if (id && !chatMatch) void rememberConversation(chatView, id);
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
      && (!ambiguous || ids?.has(row.run_id))
      && !rows.some(other => other.run_id === row.run_id && other.role === "assistant"));
  }

  async function readResult(conversationId: string, runId: string, signal: AbortSignal, visible: () => boolean) {
    const rows = await chat.messages(user.id, conversationId, signal);
    if (!visible()) return;
    setLines(rows.map(row => ({ ...row, id: row.message_id })));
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
      const run = await chat.getRun(user.id, runId, signal);
      if (!visible()) return;
      if (run.execution === "running") {
        setProgress(run.queued ? "Đang chờ đến lượt…" : "Lượt hỏi đang xử lý…");
        await chat.follow(user.id, runId, signal, event => {
          if (visible() && event.event === "progress") setProgress("Đang " + stages[event.stage].toLowerCase() + "…");
        });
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

  async function refreshList(signal: AbortSignal, blockChat = false) {
    // Supersede only by a newer list read, not by a pending POST or a receipt lookup.
    if (listRead.current?.signal !== signal) listRead.current?.abort();
    try {
      const recent = await chat.conversations(user.id, signal);
      if (signal.aborted) return;
      setListError(undefined);
      // The first question may have committed since this list was requested.
      const items = recent.map(item => {
        const knownItem = known.current.get(item.conversation_id);
        return !item.title && knownItem?.title ? knownItem : item;
      });
      for (const item of items) known.current.set(item.conversation_id, item);
      setList(items);
      return items;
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
        setLines([]);
      }
      setProgress("");
    }
    try {
      const ref = currentViewRef();
      const destination = selected?.conversation_id;
      const pendingId = destination ?? history.state?.creationKey;
      const requests = uncertain.current.get(pendingId);
      if (check && requests) {
        for (const [payload, key] of requests) {
          let result;
          try {
            result = await chat.reconcile(user.id, key, signal, destination);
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
            setList(items => items.some(item => item.conversation_id === result.conversation_id)
              ? items : [selected!, ...items]);
          }
          confirm(pendingId, payload);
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
        if (!listOnly && ref && !operation.current && !conversationViews.get(ref)) {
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
          if (!recent || signal.aborted) return;
          if (needsMatch) {
            remembered = await matchConversation(ref, recent.map(item => item.conversation_id));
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
      select(selected, switching);
      if (selected) {
        const recoveredRuns = receipts.current.get(selected.conversation_id);
        if (!check || recoveredRuns?.size) setDraft(drafts.current.get(selected.conversation_id) ?? "");
        const saved = await chat.messages(user.id, selected.conversation_id, signal);
        if (signal.aborted) return;
        if (!selected.title && saved[0]?.role === "user") {
          const item = {...selected, title: questionTitle(saved[0].text)};
          known.current.set(item.conversation_id, item);
          setActive(item);
          setList(previous => [item, ...previous.filter(c => c.conversation_id !== item.conversation_id)]);
        }
        setLines(saved.map(item => ({ ...item, id: item.message_id })));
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
    if (view && !chatInitialized.current) void open();
  }, [view, user.id]);

  useEffect(() => {
    if (view !== "chat") return;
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
            setLines([]);
            setDraft("");
            setLoading(false);
            setIssue(undefined);
            setProgress("Đang tạo hội thoại…");
          }
        } else if (pending) {
          if (!issue?.blocking) {
            current.current?.abort();
            setLoading(false);
            unresolved();
          }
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
  }, [view, loading, sending, active, list, listError, issue]);

  useEffect(() => () => {
    current.current?.abort();
    listRead.current?.abort();
    listRead.current = null;
    operation.current?.controller.abort();
    observer.current?.abort();
    operation.current = null;
    known.current.clear();
    uncertain.current.clear();
    unsent.current.clear();
    pendingViews.current.clear();
    inheritedPending.current.clear();
    receipts.current.clear();
    drafts.current.clear();
    scrollPositions.current.clear();
    pinnedToBottom.current = true;
    conversationViews.invalidate();
  }, [user.id]);

  const busy = loading || sending || !!observed;
  const blocked = Boolean(issue?.blocking);
  const empty = !active && !busy && !lines.length && !blocked;

  useLayoutEffect(() => {
    const log = transcriptRef.current;
    if (view !== "chat" || !log) return;
    const currentId = active?.conversation_id;
    const snapToBottom = () => {
      const target = Math.max(0, log.scrollHeight - log.clientHeight);
      log.scrollTop = target;
      lastScrollTop.current = log.scrollTop;
    };

    // Only a reader who scrolled away from the bottom needs a saved offset.
    const saved = currentId ? scrollPositions.current.get(currentId) : undefined;
    pinnedToBottom.current = saved === undefined;
    if (saved === undefined) snapToBottom();
    else {
      log.scrollTop = saved;
      lastScrollTop.current = log.scrollTop;
    }

    const onScroll = () => {
      const target = Math.max(0, log.scrollHeight - log.clientHeight);
      const movedUp = log.scrollTop < lastScrollTop.current - 1;
      lastScrollTop.current = log.scrollTop;
      if (target - log.scrollTop <= 24) {
        pinnedToBottom.current = true;
      } else if (movedUp) {
        pinnedToBottom.current = false;
      }
      if (!currentId) return;
      if (pinnedToBottom.current) scrollPositions.current.delete(currentId);
      else scrollPositions.current.set(currentId, log.scrollTop);
    };
    log.addEventListener("scroll", onScroll, { passive: true });
    const observer = typeof ResizeObserver === "undefined" ? undefined : new ResizeObserver(() => {
      if (pinnedToBottom.current) snapToBottom();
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
    log.scrollTop = Math.max(0, log.scrollHeight - log.clientHeight);
    lastScrollTop.current = log.scrollTop;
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
    setLines([]);
    setDraft("");
    inputRef.current?.focus();
  }

  async function submit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    const question = draft.trim();
    if (!question || busy || issue?.blocking) return;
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
    let requestKey: string = crypto.randomUUID();
    try {
      if (creationKey) {
        pendingView.current = creationKey;
        history.replaceState({ creationKey, conversation: null }, "");
      }

      const conversation = active ?? await chat.createConversation(user.id, requestKey, signal);
      if (signal.aborted) return;
      destination = conversation.conversation_id;
      op.conversationId = destination;
      op.phase = "known";
      known.current.set(destination, conversation);
      if (creationKey) {
        // Both the original Chat entry and a return by menu can refer to this creation.
        conversationViews.bind(creationKey, destination);
        void conversationViews.flush(creationKey);
        if (history.state?.creationKey === creationKey && normalizeHashPath(location.hash) === "/chat") {
          select(conversation);
        }
      }
      unsent.current.delete(destination);
      const retryKey = uncertain.current.get(destination)?.get(question);
      requestKey = retryKey ?? crypto.randomUUID();
      op.phase = "sending";
      if (target.current === destination && normalizeHashPath(location.hash) === "/chat") {
        if (!history.state?.pendingSend) pendingViews.current.add(currentViewRef());
        history.replaceState({...history.state, pendingSend: true}, "");
      }
      if (target.current === destination) setProgress("Đang gửi câu hỏi…");
      const { run_id } = await chat.send(user.id, conversation.conversation_id, question, requestKey, signal);
      if (signal.aborted) return;
      op.runId = run_id;
      if (listRead.current) refreshRecents();
      confirm(destination, question);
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
        { id: `${run_id}:user`, run_id, role: "user", text: question, status: null, execution: "completed" },
      ]);
      if (target.current === destination) setProgress("Đã gửi câu hỏi. Đang chờ Trợ lý…");
      const steps: chat.Stage[] = [];
      const next = await chat.follow(user.id, run_id, signal, item => {
        if (operation.current !== op || op.runId !== run_id || signal.aborted) return;
        op.phase = item.event === "run.completed" ? "completed" : "running";
        if (!visible()) return;
        if (item.event === "run.cancelled") {
          setLines(previous => previous.map(line => line.run_id === run_id
            ? {...line, execution:"cancelled"} : line));
        }
        if (item.event === "progress") {
          steps.push(item.stage);
          setProgress(`Đang ${stages[item.stage].toLowerCase()}…`);
        }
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
              { id: assistantId, run_id, role: "assistant", text: item.text, status: null, execution: "running" },
            ];
          });
        }
        if (item.event === "run.completed") {
          const assistantId = `${run_id}:assistant`;
          setLines(previous => previous.map(line => line.id === assistantId
            ? { ...line, status: item.status, execution: "completed", steps } : line));
        }
      });
      if (next === "history" && visible()) await readResult(destination, run_id, signal, visible);
    } catch (error) {
      if (signal.aborted) return;
      const text = handleChatError(error);
      if (!text) return;
      const accepted = !!op.runId;
      op.phase = accepted ? "disconnected" : "unconfirmed";
      const pending = destination ?? creationKey;
      if (!accepted && pending) {
        const requests = uncertain.current.get(pending) ?? new Map<string, string>();
        requests.set(destination ? question : "", requestKey);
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
        const result = await chat.cancel(user.id, id, run.controller.signal);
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

  return {
    stop,
    observedId: observed?.runId,
    unsent: !!active && unsent.current.has(active.conversation_id),
    list,
    listError,
    active,
    lines,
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

  function pairedQuestion(answer: Line) {
    if (!answer.run_id) return;
    const pair = lines.filter(line => line.run_id === answer.run_id);
    if (pair.length === 2 && pair[0].role === "user" && pair[1] === answer) return pair[0];
  }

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
                <button type="button" className="btn-secondary" onClick={() => void open(active, true)}>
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
              {controller.unsent && <p>Hội thoại đã tạo. Tab này chưa gửi câu hỏi đầu tiên.</p>}
              {active && !controller.unsent && !lines.length && !busy && <p>Hội thoại đã tạo, chưa có tin nhắn được xác nhận.</p>}
              {lines.map(line => {
                const question = line.role === "assistant" ? pairedQuestion(line) : undefined;
                return (
                <article className={line.role} key={line.id}>
                  {line.role === "assistant" && <AssistantAuthor />}
                  <p>{line.text}</p>
                  {controller.observedId === line.run_id && line.execution === "running" &&
                    <small>Đang theo dõi lượt này.</small>}
                  {line.status === "ABSTAINED" && line.role === "assistant" && <small>Ngoài phạm vi hỗ trợ</small>}
                  {line.status === "UNAVAILABLE" && line.role === "assistant" && <small>Nguồn hoặc mô hình chưa sẵn sàng</small>}
                  {line.execution === "cancelled" && <small>Đã dừng lượt hỏi.</small>}
                  {line.execution === "interrupted" && <small>Lượt hỏi bị gián đoạn khi hệ thống khởi động lại.</small>}
                  {line.execution === "failed" && <small>Không thể hoàn tất lượt hỏi này.</small>}
                  {line.role === "assistant" && line.execution === "completed" && (
                    <div className="answer-actions">
                      {!!line.steps?.length && (
                        <details>
                          <summary aria-label="Xem tiến trình" title="Xem tiến trình"><Activity /></summary>
                          <ol>{line.steps.map((step, index) => <li key={index}>{stages[step]}</li>)}</ol>
                        </details>
                      )}
                      {line.as_of && (
                        <details>
                          <summary aria-label="Xem ngày xét" title={`Ngày xét ${formatDate(line.as_of)}`}><CalendarDays /></summary>
                          <div>Ngày xét <time dateTime={line.as_of}>{formatDate(line.as_of)}</time></div>
                        </details>
                      )}
                      {uiPreview && (active && question ? (
                        <button type="button" onClick={() => setFeedback({ conversationId: active.conversation_id, question, answer: line })}>
                          <ThumbsDown />Báo sai
                        </button>
                      ) : <small>Thiếu cặp hỏi đáp trong phần đã tải. Chưa thể phản hồi.</small>)}
                    </div>
                  )}
                </article>
              ); })}
              {progress && <p className="pending" role="status"><LoaderCircle className="spin" />{progress}</p>}
            </div>
          </div>
        )}
        {uiPreview && feedback && !loading && feedback.conversationId === active?.conversation_id && (
          <FeedbackDialog
            question={feedback.question.text}
            answer={feedback.answer.text} standalone={feedback.answer.question_standalone}
            release={feedback.answer.release_id} asOf={feedback.answer.as_of} onClose={() => setFeedback(undefined)}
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
          <form onSubmit={event => {
            if (composingRef.current) event.preventDefault();
            else void submit(event);
          }}>
            <textarea
              ref={inputRef}
              rows={1}
              aria-label="Câu hỏi"
              placeholder="Nhập câu hỏi của Anh/Chị…"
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
                <button className="send" aria-label="Gửi câu hỏi" disabled={busy || !draft.trim() || blocked}
                  // A tap can blur the textarea before the click submits the form.
                  onPointerDown={() => { pressedDuringComposition.current = composingRef.current; }}
                  onClick={event => {
                    if (event.detail && pressedDuringComposition.current) event.preventDefault();
                  }}>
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
              {uiPreview && <SampleCitationLink />}
            </div>
          ) : (
            <p className="disclaimer">Thông tin từ Trợ lý chỉ mang tính tham khảo.</p>
          )}
        </div>
      </div>
    </div>
  );
}
