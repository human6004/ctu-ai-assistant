import type { UserProfile } from "../transport/session";
import type { AppChannel } from "./channel";

export type Role = UserProfile["role"];
export type RouteId = "chat" | "history" | "documents" | "account" | "legal" | "admin";
export type NavGroup = "user" | "legal" | "admin";
export const citationPath = "/documents/trich-dan";

export type NavItem = {
  readonly id: RouteId;
  readonly path: string;
  readonly label: string;
  readonly group: NavGroup;
  readonly roles: readonly Role[];
  readonly plannedTicket?: string;
  readonly summary?: string;
};

export type RouteResolution =
  | { readonly kind: "allowed"; readonly item: NavItem }
  | { readonly kind: "denied"; readonly item: NavItem; readonly reason: "role" | "user-mode" | "channel" }
  | { readonly kind: "not-found"; readonly rawPath: string };

const GROUP_LABELS: Record<NavGroup, string> = {
  user: "Người dùng",
  legal: "Nghiệp vụ",
  admin: "Hệ thống",
};

const GROUP_ORDER: readonly NavGroup[] = ["user", "legal", "admin"];

export const NAV_ITEMS: readonly NavItem[] = [
  {
    id: "chat",
    path: "/chat",
    label: "Hỏi đáp",
    group: "user",
    roles: ["USER", "LEGAL_OFFICER", "ADMIN"],
  },
  {
    id: "history",
    path: "/history",
    label: "Lịch sử",
    group: "user",
    roles: ["USER", "LEGAL_OFFICER", "ADMIN"],
  },
  {
    id: "documents",
    path: "/documents",
    label: "Tra cứu văn bản",
    group: "user",
    roles: ["USER", "LEGAL_OFFICER", "ADMIN"],
  },
  {
    id: "account",
    path: "/account",
    label: "Tài khoản",
    group: "user",
    roles: ["USER", "LEGAL_OFFICER", "ADMIN"],
  },
  {
    id: "legal",
    path: "/legal",
    label: "Pháp chế",
    group: "legal",
    roles: ["LEGAL_OFFICER", "ADMIN"],
    plannedTicket: "Ticket 53",
    summary: "Chưa có giao diện. Tổng quan, quản lý văn bản, quan hệ pháp lý, kiểm tra dữ liệu, phản hồi và Graph Release thuộc Ticket 53.",
  },
  {
    id: "admin",
    path: "/admin",
    label: "Quản trị",
    group: "admin",
    roles: ["ADMIN"],
    plannedTicket: "Ticket 54",
    summary: "Chưa có giao diện. Tài khoản, cơ cấu tổ chức, cấu hình mô hình, tác vụ, giám sát và Audit Log thuộc Ticket 54.",
  },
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
  if (channel === "mobile" && item.group !== "user") return false;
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

export function resolveRoute(
  hash: string,
  role: Role,
  viewAsUser: boolean,
  channel: AppChannel = "web",
): RouteResolution {
  const normalized = normalizeHashPath(hash);
  const matched = NAV_ITEMS.find(
    item => normalized === item.path || normalized.startsWith(`${item.path}/`),
  );
  if (!matched) {
    return { kind: "not-found", rawPath: normalized };
  }
  if (!matched.roles.includes(role)) {
    return { kind: "denied", item: matched, reason: "role" };
  }
  if (channel === "mobile" && matched.group !== "user") {
    return { kind: "denied", item: matched, reason: "channel" };
  }
  if (isUserModeActive(role, viewAsUser, channel) && matched.group !== "user") {
    return { kind: "denied", item: matched, reason: "user-mode" };
  }
  return { kind: "allowed", item: matched };
}
