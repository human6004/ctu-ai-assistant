import { isApk } from "./android";
import * as api from "./generated";
import { ConversationSearchSchema, QuestionSchema, RenameConversationSchema } from "./generated/schemas.gen";
import { authorizedChat as authorized, requestError, storageFor } from "./session";

export type {
  Citation,
  Claim,
  ClarificationReply,
  Clarify,
  Conversation,
  Message,
  Resumed,
  Stage,
  StreamEvent,
} from "./generated";
export const maxQuestion = QuestionSchema.properties.question.maxLength;
export const maxHistoryQuery = ConversationSearchSchema.properties.query.maxLength;
export const maxConversationTitle = RenameConversationSchema.properties.title.maxLength;

// Keep the verified retry inside the session lock, but bound the wait for other tabs.
function retrySignal(signal: AbortSignal, retry: boolean) {
  return retry ? AbortSignal.any([signal, AbortSignal.timeout(10_000)]) : signal;
}

async function readPages<T>(
  load: (cursor?: string) => Promise<{ data: T[]; response: Response }>,
) {
  const pages: T[][] = [];
  let cursor: string | undefined;
  do {
    const { data, response } = await load(cursor);
    pages.push(data);
    cursor = response.headers.get("X-Next-Cursor") ?? undefined;
  } while (cursor);
  return pages;
}

export async function conversations(owner: string, signal: AbortSignal, query = "") {
  const pages = await readPages(cursor => authorized(owner, (auth, retry) => {
    const options = { auth, signal: retrySignal(signal, retry), throwOnError: true } as const;
    return query
      ? api.searchConversations({ ...options, body: { query, cursor } })
      : api.listConversations({ ...options, query: { cursor } });
  }));
  return pages.flat();
}

export function sourceImage(owner: string, run_id: string, fragment_id: string) {
  return authorized(owner, async auth => (await api.sourceImage({
    auth, path: { run_id, fragment_id }, signal: AbortSignal.timeout(30000), throwOnError: true,
  })).data);
}

export function readSource(owner: string, run_id: string, fragment_id: string) {
  return authorized(owner, async auth => {
    const { data } = await api.readSource({
      auth, path: { run_id, fragment_id }, signal: AbortSignal.timeout(10_000), throwOnError: true,
    });
    storageFor(owner);
    return data;
  });
}

export function deleteConversation(owner: string, conversation_id: string) {
  return authorized(owner, auth => api.deleteConversation({
    auth, path: { conversation_id }, signal: AbortSignal.timeout(15_000), throwOnError: true,
  }));
}

export function renameConversation(owner: string, conversation_id: string, title: string) {
  return authorized(owner, async auth => (await api.renameConversation({
    auth, path: { conversation_id }, body: { title }, signal: AbortSignal.timeout(10_000), throwOnError: true,
  })).data);
}

export async function exportConversations(owner: string, signal: AbortSignal, conversation_id?: string) {
  const { data } = await authorized(owner, (auth, retry) => api.exportConversations({
    auth, query: { conversation_id }, signal: retrySignal(signal, retry), throwOnError: true,
  }));
  signal.throwIfAborted();
  storageFor(owner); // A response may arrive after logout or a change of account.
  const link = document.createElement("a");
  link.download = conversation_id ? "hoi-thoai.json" : "lich-su-hoi-thoai.json";
  link.href = URL.createObjectURL(new Blob([JSON.stringify(data)], { type: "application/json" }));
  link.click();
  URL.revokeObjectURL(link.href);
}

export function createConversation(owner: string, key: string, signal: AbortSignal) {
  return authorized(owner, async (auth, retry) =>
    (await api.createConversation({ auth, signal: retrySignal(signal, retry), headers: { "idempotency-key": key }, body: {}, throwOnError: true })).data
  );
}

export async function messages(owner: string, conversation_id: string, signal: AbortSignal) {
  const pages = await readPages(cursor => authorized(owner, (auth, retry) => api.listMessages({
    auth, signal: retrySignal(signal, retry), path: { conversation_id }, query: { cursor }, throwOnError: true,
  })));
  // API returns the newest page first, but messages within a page are chronological.
  return pages.reverse().flat();
}

export function send(owner: string, conversation_id: string, question: string, key: string, signal: AbortSignal) {
  return authorized(owner, async (auth, retry) => (await api.sendMessage({
    auth, signal: retrySignal(signal, retry), path: { conversation_id }, headers: { "idempotency-key": key },
    body: { question }, throwOnError: true,
  })).data);
}

export function clarify(
  owner: string,
  run_id: string,
  clarification_id: string,
  answer: string,
  signal: AbortSignal,
) {
  return authorized(owner, async (auth, retry) => (await api.submitClarification({
    auth,
    signal: retrySignal(signal, retry),
    path: { run_id },
    body: { clarification_id, answer },
    throwOnError: true,
  })).data);
}

export function getRun(owner: string, run_id: string, signal: AbortSignal) {
  return authorized(owner, async (auth, retry) => (await api.getRun({
    auth, signal: retrySignal(signal, retry), path: {run_id}, throwOnError:true,
  })).data);
}

export async function follow(
  owner: string,
  run_id: string,
  signal: AbortSignal,
  receive: (event: api.StreamEvent) => void,
  initialCursor = 0,
) {
  let cursor = initialCursor;
  for (let attempt = 0; attempt < 2; attempt++) {
    let failure: unknown;
    let expired = false;
    let id = 0;
    const { stream } = await api.runEvents({
      path: { run_id }, signal, sseMaxRetryAttempts: 1,
      headers: cursor ? { "last-event-id": String(cursor) } : {},
      onSseEvent: frame => { id = Number(frame.id); },
      fetch: request => authorized(owner, async (auth, retry) => {
        const headers = new Headers((request as Request).headers);
        headers.set("Authorization", "Bearer " + auth);
        // Limit the handshake inside the rotation lock, never the live stream.
        const controller = new AbortController();
        const timer = retry ? setTimeout(() => controller.abort(), 10_000) : undefined;
        try {
          const response = await fetch(request, { headers,
            ...(isApk && { redirect: "error", credentials: "omit" }), signal: AbortSignal.any([signal, controller.signal]) });
          expired = response.status === 410;
          if (!response.ok) throw requestError(await response.json().catch(() => undefined), response);
          return response;
        } finally {
          clearTimeout(timer);
        }
      }),
      onSseError: error => { failure = error; },
    });
    for await (const event of stream) {
      if (signal.aborted) return;
      if (event.event === "heartbeat") continue;
      if (!Number.isSafeInteger(id) || id < 1 || id > cursor + 1) return "history";
      if (id <= cursor) continue;
      if (event.event === "error") throw new Error(event.detail);
      receive(event);
      cursor = id;
      if (event.event === "run.completed" || event.event === "run.cancelled") return;
    }
    if (signal.aborted) return;
    if (expired) return "history";
    if (failure instanceof Error && !(failure instanceof TypeError)) throw failure;
    if (cursor === initialCursor) break;
    if ((await getRun(owner, run_id, signal)).execution !== "running") return "history";
  }
  throw new Error("Mất kết nối khi nhận câu trả lời. Hãy tải lại hội thoại để xem kết quả đã lưu.");
}

export function reconcile(owner: string, key: string, signal: AbortSignal, conversationId?: string) {
  return authorized(owner, async (auth, retry) => (await api.reconcileRequest({
    auth, signal: retrySignal(signal, retry), throwOnError: true,
    headers: {
      "idempotency-key": key,
      "x-operation": conversationId ? "send_message" : "create_conversation",
      ...(conversationId && { "x-conversation-id": conversationId }),
    },
  })).data);
}

export function cancel(owner: string, run_id: string, signal: AbortSignal, clarification_id?: string) {
  return authorized(owner, async (auth, retry) => (await api.cancelRun({
    query: { clarification_id },
    auth, signal: retrySignal(signal, retry), path: {run_id}, throwOnError:true,
  })).data);
}
