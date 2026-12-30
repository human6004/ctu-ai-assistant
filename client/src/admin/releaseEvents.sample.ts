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
