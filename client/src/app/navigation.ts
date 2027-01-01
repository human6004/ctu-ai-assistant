import type { UserProfile } from "../transport/session";
import type { AppChannel } from "./channel";

export type Role = UserProfile["role"];
export type RouteId = "chat" | "history" | "overview" | "models" | "feedback" | "account" | "legal" | "admin" | "audit";
export type NavGroup = "user" | "admin";

export type NavItem = {
  readonly id: RouteId;
  readonly path: string;
  readonly label: string;
  readonly group: NavGroup;
  readonly roles: readonly Role[];
};

export type RouteResolution =
  | { readonly kind: "allowed"; readonly item: NavItem }
  | { readonly kind: "denied"; readonly item: NavItem; readonly reason: "role" | "user-mode" | "channel" }
  | { readonly kind: "not-found"; readonly rawPath: string };

const GROUP_LABELS: Record<NavGroup, string> = {
  user: "Người dùng",
  admin: "Quản trị",
};

const GROUP_ORDER: readonly NavGroup[] = ["user", "admin"];

const personal = ["USER", "LEGAL_OFFICER", "ADMIN"] as const;
const editors = ["LEGAL_OFFICER", "ADMIN"] as const;

export const NAV_ITEMS: readonly NavItem[] = [
  { id: "chat", path: "/chat", label: "Hỏi đáp", group: "user", roles: personal },
  { id: "history", path: "/history", label: "Lịch sử", group: "user", roles: personal },
  { id: "account", path: "/account", label: "Tài khoản", group: "user", roles: personal },
  { id: "overview", path: "/admin/overview", label: "Tổng quan", group: "admin", roles: ["ADMIN"] },
  { id: "legal", path: "/legal", label: "Quản lý tri thức", group: "admin", roles: editors },
  { id: "models", path: "/admin/models", label: "Quản lý AI", group: "admin", roles: ["ADMIN"] },
  { id: "feedback", path: "/feedback", label: "Quản lý phản hồi", group: "admin", roles: editors },
  { id: "admin", path: "/admin", label: "Quản lý tài khoản", group: "admin", roles: ["ADMIN"] },
  { id: "audit", path: "/admin/audit", label: "Nhật ký hoạt động", group: "admin", roles: ["ADMIN"] },
];

export function isUserModeActive(role: Role, viewAsUser: boolean, channel: AppChannel = "web"): boolean {
  return channel === "web" && role === "ADMIN" && viewAsUser;
}

export function canAccessRoute(
  item: NavItem,
  role: Role,
  viewAsUser: boolean,
  channel: AppChannel = "web",
): boolean {
  if (!item.roles.includes(role)) return false;
  if (channel === "mobile" && role !== "USER") return false;
  if (isUserModeActive(role, viewAsUser, channel) && item.group !== "user") return false;
  return true;
}

export function visibleNavItems(
  role: Role,
  viewAsUser: boolean,
  channel: AppChannel = "web",
): NavItem[] {
  return NAV_ITEMS.filter(item => canAccessRoute(item, role, viewAsUser, channel));
}

export function groupedNavItems(
  role: Role,
  viewAsUser: boolean,
  channel: AppChannel = "web",
): Array<{
  group: NavGroup;
  label: string;
  items: NavItem[];
}> {
  const visible = visibleNavItems(role, viewAsUser, channel);
  return GROUP_ORDER
    .map(group => ({
      group,
      label: GROUP_LABELS[group],
      items: visible.filter(item => item.group === group),
    }))
    .filter(section => section.items.length > 0);
}

export function normalizeHashPath(hash: string): string {
  const stripped = hash.trim().replace(/^#/, "").split("?")[0]?.trim() ?? "";
  if (!stripped || stripped === "/") return "/chat";
  const withLeading = stripped.startsWith("/") ? stripped : `/${stripped}`;
  const cleaned = withLeading.replace(/\/+$/, "").toLowerCase();
  return cleaned || "/chat";
}

// Only legacy entries can carry an ID. Never use it to address a request.
let candidate: { ref: string; id: string } | undefined;

// A second reload can interrupt verification. This per-entry digest only
// matches IDs from the current owner's list. It cannot address a GET.
async function fingerprint(ref: string, id: string) {
  const bytes = new TextEncoder().encode(ref + ":" + id);
  const digest = await crypto.subtle.digest("SHA-256", bytes);
  return btoa(String.fromCharCode(...new Uint8Array(digest)));
}

export async function rememberConversation(ref: string, id: string) {
  const chatMatch = await fingerprint(ref, id);
  if (history.state?.chatView === ref && normalizeHashPath(location.hash) === "/chat") {
    history.replaceState({ ...history.state, chatMatch }, "");
  }
}

export async function matchConversation(ref: string, ids: Iterable<string>) {
  const expected = history.state?.chatMatch;
  if (!expected) return;
  const matches = await Promise.all(Array.from(ids, async id =>
    await fingerprint(ref, id) === expected ? id : undefined));
  return matches.find(Boolean);
}

export function visitHistoryEntry(signedOut: boolean, event?: PopStateEvent) {
  candidate = undefined;
  if (!history.state) return;
  const state = { ...history.state };
  // replaceState alone does not change the snapshot delivered to later listeners.
  if (typeof event?.state?.conversation === "string") delete event.state.conversation;
  if (signedOut) {
    history.replaceState(null, "");
    return;
  }
  delete state.documentResults;
  delete state.completedCreation;
  if (normalizeHashPath(location.hash) !== "/chat") {
    delete state.conversation;
    delete state.chatView;
    delete state.chatMatch;
    delete state.creationKey;
  } else if (typeof state.conversation === "string") {
    state.chatView ??= crypto.randomUUID();
    candidate = { ref: state.chatView, id: state.conversation };
    delete state.conversation;
    void rememberConversation(candidate.ref, candidate.id);
  }
  history.replaceState(state, "");
}

export function conversationHint(): string | null | undefined {
  if (candidate && history.state?.chatView === candidate.ref) return candidate.id;
  return history.state?.conversation === null ? null : undefined;
}

export function resolveRoute(
  hash: string,
  role: Role,
  viewAsUser: boolean,
  channel: AppChannel = "web",
): RouteResolution {
  const normalized = normalizeHashPath(hash);
  const matched = NAV_ITEMS.find(item => normalized === item.path)
    ?? NAV_ITEMS.find(item => item.id === "legal" && normalized.startsWith(`${item.path}/`));
  if (!matched) {
    return { kind: "not-found", rawPath: normalized };
  }
  if (!matched.roles.includes(role)) {
    return { kind: "denied", item: matched, reason: "role" };
  }
  if (channel === "mobile" && role !== "USER") {
    return { kind: "denied", item: matched, reason: "channel" };
  }
  if (isUserModeActive(role, viewAsUser, channel) && matched.group !== "user") {
    return { kind: "denied", item: matched, reason: "user-mode" };
  }
  return { kind: "allowed", item: matched };
}
