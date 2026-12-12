import * as api from "./generated";
import { QuestionSchema } from "./generated/schemas.gen";
import { authorized, requestError } from "./session";

export type { Conversation, Message, Stage, StreamEvent } from "./generated";
export const maxQuestion = QuestionSchema.properties.question.maxLength;

export function conversations(owner: string, signal: AbortSignal) {
  return authorized(owner, async auth =>
    (await api.listConversations({ auth, signal, throwOnError: true })).data
  );
}

export function createConversation(owner: string, signal: AbortSignal) {
  return authorized(owner, async auth =>
    (await api.createConversation({ auth, signal, body: {}, throwOnError: true })).data
  );
}

export function messages(owner: string, conversation_id: string, signal: AbortSignal) {
  return authorized(owner, async auth =>
    (await api.listMessages({ auth, signal, path: { conversation_id }, throwOnError: true })).data
  );
}

export function send(owner: string, conversation_id: string, question: string, key: string, signal: AbortSignal) {
  return authorized(owner, async auth => (await api.sendMessage({
    auth, signal, path: { conversation_id }, headers: { "idempotency-key": key },
    body: { question }, throwOnError: true,
  })).data);
}

export async function follow(owner: string, run_id: string, signal: AbortSignal,
  receive: (event: api.StreamEvent) => void) {
  let failure: unknown;
  const { stream } = await api.runEvents({
    path: { run_id }, signal, sseMaxRetryAttempts: 1,
    // Only the handshake can need a token refresh. Release the tab lock before reading SSE.
    fetch: request => authorized(owner, async auth => {
      const headers = new Headers((request as Request).headers);
      headers.set("Authorization", "Bearer " + auth);
      const response = await fetch(request, { headers });
      if (!response.ok) throw requestError(await response.json().catch(() => undefined), response);
      return response;
    }),
    onSseError: error => { failure = error; },
  });
  for await (const event of stream) {
    if (signal.aborted) return;
    if (event.event === "error") throw new Error(event.detail);
    receive(event);
    if (event.event === "run.completed") return;
  }
  if (failure instanceof Error && !(failure instanceof TypeError)) throw failure;
  throw new Error("Mất kết nối khi nhận câu trả lời. Hãy tải lại hội thoại để xem kết quả đã lưu.");
}
