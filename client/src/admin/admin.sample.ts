import { organizationProposal, releases } from "../legal/legal.sample";
import type { Release } from "../legal/legal.sample";

export const rollbackReady = { "GR-04": true, "GR-02": false } satisfies Record<Extract<Release, { state: "Retired" }>["id"], boolean>;

export const releaseEvents = [
  { target: "GR-06", actor: "Quản trị 01", time: "09:00", date: "2026-12-10", action: "Kích hoạt", request_id: "req-gr06-act" },
  { target: "GR-06", actor: "Quản trị 01", time: "08:15", date: "2026-12-10", action: "Phê duyệt", request_id: "req-gr06-ok" },
  { target: "GR-04", actor: "Quản trị 01", time: "10:05", date: "2026-12-04", action: "Kích hoạt", request_id: "req-gr04-act" },
  { target: "GR-04", actor: "Pháp chế 01", time: "09:30", date: "2026-12-04", action: "Phê duyệt", request_id: "req-gr04-ok" },
  { target: "GR-03", actor: "Pháp chế 01", time: "14:30", date: "2026-12-01", action: "Phê duyệt", request_id: "req-gr03-ok" },
  { target: "GR-02", actor: "Quản trị 01", time: "09:10", date: "2026-11-22", action: "Kích hoạt", request_id: "req-gr02-act" },
  { target: "GR-02", actor: "Pháp chế 01", time: "08:30", date: "2026-11-22", action: "Phê duyệt", request_id: "req-gr02-ok" },
] satisfies { target: Release["id"]; actor: string; time: string; date: string; action: "Kích hoạt" | "Phê duyệt"; request_id: string }[];

export const equipment = "Ban thiết bị";
export const generalOffice = "Phòng tổng hợp";
export const units = [organizationProposal.unit, equipment, generalOffice];
export const accounts = [
  { email: "giangvien@example.org", role: "USER", unit: organizationProposal.unit, status: "Đang hoạt động" },
  { email: "phapche@example.org", role: "LEGAL_OFFICER", unit: generalOffice, status: "Đang hoạt động" },
  { email: "tamngung@example.org", role: "USER", unit: equipment, status: "Đã khóa" },
] as const;

export const profiles = [
  { id: "local", label: "Local LLM", endpoint: "http://local.example.invalid/v1" },
  { id: "embedding", label: "Embedding nội bộ", endpoint: "http://embedding.example.invalid/v1" },
  { id: "reranker", label: "Reranker nội bộ", endpoint: "http://reranker.example.invalid/v1" },
  { id: "api", label: "API model · Thử riêng", endpoint: "https://api.example.invalid/v1" },
];

export const jobs = [
  ...releases.flatMap(release => {
    const common = { group: "Builder", id: "B-" + release.id, release: release.id };
    switch (release.state) {
      case "Writing": return [{ ...common, status: "Đang chạy", progress: 64, log: "Đang ghi lô quan hệ lên đích thử." }];
      case "Verified": return [{ ...common, status: "Hoàn thành", progress: 100, log: "Đối chiếu bản dựng đạt." }];
      case "Failed": return [{ ...common, status: "Thất bại", progress: 82, log: release.reason }];
      default: return [];
    }
  }),
  { group: "Embedding", id: "E-08", release: "GR-08", status: "Đang chạy", progress: 48, log: "Đang xử lý lô 12/25." },
  { group: "Embedding", id: "E-07", release: "GR-07", status: "Hoàn thành", progress: 100, log: "Số chiều khớp cấu hình." },
  { group: "Embedding", id: "E-05", release: "GR-05", status: "Thất bại", progress: 12, log: "Dừng xử lý do thiếu đích quan hệ." },
];

export const services = ["API", "PostgreSQL", "Neo4j", "Embedding", "Model server"];
export const unavailable = ["Model server"];

export const audit = [
  { actor: "Quản trị 01", time: "10:10", date: "2026-12-12", action: "Đổi vai trò", target: "TK-03",
    error: "Tài khoản đang khóa. Vai trò giữ nguyên.", request_id: "req-role-12" },
  { actor: "Quản trị 01", time: "09:40", date: "2026-12-12", action: "Khóa tài khoản", target: "TK-03",
    error: "", request_id: "req-lock-12" },
  { actor: "Quản trị 02", time: "14:05", date: "2026-12-11", action: "Cấu hình model", target: "Generator",
    error: "", request_id: "req-config-11" },
  ...releaseEvents.map(event => ({ ...event, error: "" })),
];
