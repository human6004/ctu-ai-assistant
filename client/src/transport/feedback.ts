import * as api from "./generated";
import { NewFeedbackSchema } from "./generated/schemas.gen";
import { authorized, authorizedRead, authorizedChat } from "./session";

export type { FeedbackDetail, FeedbackSummary, NewFeedback } from "./generated";
export const statuses = { new: "Mới", processing: "Đang xử lý", resolved: "Đã xử lý" };
export const maxNote = NewFeedbackSchema.properties.note.maxLength;

export function submitFeedback(sessionId: string, run_id: string, body: api.NewFeedback) {
  return authorizedChat(sessionId, auth => api.submitFeedback({
    auth, path: { run_id }, body, signal: AbortSignal.timeout(10_000), throwOnError: true,
  }));
}

export async function listFeedback(sessionId: string, cursor?: string) {
  const { data, response } = await authorizedRead(sessionId, auth => api.listFeedback({
    auth, query: { cursor }, signal: AbortSignal.timeout(10_000), throwOnError: true,
  }));
  return { data, next: response.headers.get("X-Next-Cursor") ?? undefined };
}

export function getFeedback(sessionId: string, feedback_id: string) {
  return authorizedRead(sessionId, async auth => (await api.getFeedback({
    auth, path: { feedback_id }, signal: AbortSignal.timeout(10_000), throwOnError: true,
  })).data);
}

export function feedbackSource(sessionId: string, feedback_id: string, fragment_id: string) {
  return authorizedRead(sessionId, async auth => (await api.feedbackSource({
    auth, path: { feedback_id, fragment_id }, signal: AbortSignal.timeout(30_000), throwOnError: true,
  })).data);
}

export function reviewFeedback(sessionId: string, feedback_id: string, status: api.FeedbackUpdate["status"]) {
  return authorized(sessionId, auth => api.reviewFeedback({
    auth, path: { feedback_id }, body: { status }, signal: AbortSignal.timeout(10_000), throwOnError: true,
  }));
}
