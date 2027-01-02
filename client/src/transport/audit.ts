import * as api from "./generated";
import { authorizedRead } from "./session";

export type { AuditEvent, AuditSearch } from "./generated";

// As with chat, a slow read must not block logout or cookie rotation in another tab.
export function searchAudit(sid: string, body: api.AuditSearch) {
  return authorizedRead(sid, async auth => (await api.searchAudit({
    auth, body, signal: AbortSignal.timeout(15000), throwOnError: true,
  })).data);
}

export function auditDetail(sid: string, request_id: string) {
  return authorizedRead(sid, async auth => (await api.getAuditEvent({
    auth, path: { request_id }, signal: AbortSignal.timeout(15000), throwOnError: true,
  })).data);
}

export function readOverview(sid: string) {
  return authorizedRead(sid, async auth => (await api.getOverview({
    auth, signal: AbortSignal.timeout(15000), throwOnError: true,
  })).data);
}
