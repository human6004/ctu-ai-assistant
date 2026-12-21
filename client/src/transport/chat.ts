import * as api from "./generated";
import { QuestionSchema } from "./generated/schemas.gen";
import { authorizedChat as authorized, requestError } from "./session";

export type { Conversation, Message, Stage, StreamEvent } from "./generated";
export const maxQuestion = QuestionSchema.properties.question.maxLength;

// Keep the verified retry inside the session lock, but bound the wait for other tabs.
function postSignal(signal: AbortSignal, retry: boolean) {
  return retry ? AbortSignal.any([signal, AbortSignal.timeout(10_000)]) : signal;
}

export function conversations(owner: string, signal: AbortSignal) {
  return authorized(owner, async auth =>
    (await api.listConversations({ auth, signal, throwOnError: true })).data
  );
}

export function createConversation(owner: string, key: string, signal: AbortSignal) {
  return authorized(owner, async (auth, retry) =>
    (await api.createConversation({ auth, signal: postSignal(signal, retry), headers: { "idempotency-key": key }, body: {}, throwOnError: true })).data
  );
}

export function messages(owner: string, conversation_id: string, signal: AbortSignal) {
  return authorized(owner, async auth =>
    (await api.listMessages({ auth, signal, path: { conversation_id }, throwOnError: true })).data
  );
}

export function send(owner: string, conversation_id: string, question: string, key: string, signal: AbortSignal) {
  return authorized(owner, async (auth, retry) => (await api.sendMessage({
    auth, signal: postSignal(signal, retry), path: { conversation_id }, headers: { "idempotency-key": key },
    body: { question }, throwOnError: true,
  })).data);
}

export function getRun(owner: string, run_id: string, signal: AbortSignal) {
  return authorized(owner, async auth => (await api.getRun({
    auth, signal, path: {run_id}, throwOnError:true,
  })).data);
}

export async function follow(owner: string, run_id: string, signal: AbortSignal,
  receive: (event: api.StreamEvent) => void) {
  let cursor = 0;
  for (let attempt = 0; attempt < 2; attempt++) {
    let failure: unknown;
    let expired = false;
    let id = 0;
    const { stream } = await api.runEvents({
      path: { run_id }, signal, sseMaxRetryAttempts: 1,
      headers: cursor ? {"last-event-id":String(cursor)} : {},
      onSseEvent: frame => { id = Number(frame.id); },
      fetch: request => authorized(owner, async auth => {
        const headers = new Headers((request as Request).headers);
        headers.set("Authorization", "Bearer " + auth);
        const response = await fetch(request, { headers });
        expired = response.status === 410;
        if (!response.ok) throw requestError(await response.json().catch(() => undefined), response);
        return response;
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
    if (!cursor) break;
    if ((await getRun(owner,run_id,signal)).execution !== "running") return "history";
  }
  throw new Error("Mất kết nối khi nhận câu trả lời. Hãy tải lại hội thoại để xem kết quả đã lưu.");
}

export function reconcile(owner: string, key: string, signal: AbortSignal, conversationId?: string) {
  return authorized(owner, async auth => (await api.reconcileRequest({
    auth, signal, throwOnError: true,
    headers: {
      "idempotency-key": key,
      "x-operation": conversationId ? "send_message" : "create_conversation",
      ...(conversationId && { "x-conversation-id": conversationId }),
    },
  })).data);
}

export function cancel(owner: string, run_id: string, signal: AbortSignal) {
  return authorized(owner, async (auth, retry) => (await api.cancelRun({
    auth, signal: postSignal(signal, retry), path: {run_id}, throwOnError:true,
  })).data);
}
