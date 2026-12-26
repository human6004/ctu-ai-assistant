import { isApk } from "./android";
import * as api from "./generated";
import { QuestionSchema } from "./generated/schemas.gen";
import { authorizedChat as authorized, requestError } from "./session";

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

// Keep the verified retry inside the session lock, but bound the wait for other tabs.
function retrySignal(signal: AbortSignal, retry: boolean) {
  return retry ? AbortSignal.any([signal, AbortSignal.timeout(10_000)]) : signal;
}

export function conversations(owner: string, signal: AbortSignal) {
  return authorized(owner, async (auth, retry) =>
    (await api.listConversations({ auth, signal: retrySignal(signal, retry), throwOnError: true })).data
  );
}

export function createConversation(owner: string, key: string, signal: AbortSignal) {
  return authorized(owner, async (auth, retry) =>
    (await api.createConversation({ auth, signal: retrySignal(signal, retry), headers: { "idempotency-key": key }, body: {}, throwOnError: true })).data
  );
}

export function messages(owner: string, conversation_id: string, signal: AbortSignal) {
  return authorized(owner, async (auth, retry) =>
    (await api.listMessages({ auth, signal: retrySignal(signal, retry), path: { conversation_id }, throwOnError: true })).data
  );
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
