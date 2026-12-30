import { useLayoutEffect, useRef, useState } from "react";
import {
  Activity, ArrowLeft, ArrowUpRight, Blocks, Eye, FlaskConical, GitBranch, ListChecks,
  MessagesSquare, Network, ScrollText, UsersRound,
} from "lucide-react";
import { normalizeHashPath } from "../app/navigation";
import { StateView } from "../app/StateView";
import { Accounts } from "./AccountsPreview";
import { Organization, type ProposalProps } from "./Organization";
import { Models } from "./Models";
import { jobs, unavailable } from "./admin.sample";
import { Jobs, jobFilters } from "./Jobs";
import { Monitoring } from "./Monitoring";
import { AuditPreview } from "./AuditPreview";
import "./admin.css";

const tools = [
  { path: "accounts", label: "Quản lý tài khoản", icon: UsersRound, detail: "Cấp và đổi vai trò" },
  { path: "organization", label: "Đơn vị và đầu mối", icon: Network, detail: "Cơ cấu tổ chức và liên hệ" },
  { path: "models", label: "Cấu hình model", icon: Blocks, detail: "Profile theo nhiệm vụ" },
  { path: "audit", label: "Audit Log", icon: ScrollText, detail: "Tra cứu nhật ký thao tác" },
  { path: "jobs", label: "Tác vụ", icon: ListChecks, detail: "Builder và embedding" },
  { path: "monitoring", label: "Giám sát", icon: Activity, detail: "Dịch vụ và tài nguyên" },
];

function Dashboard() {
  return <>
    <div className="admin-pulse">
      <div><h3>Hoạt động hệ thống</h3><span>{unavailable.length} dịch vụ gặp lỗi · {unavailable.join(", ")}</span></div>
      {jobFilters.map(({ path, status }) => <a key={path} href={"#/admin/jobs/" + path}>
        <strong>{jobs.filter(job => job.status === status).length}</strong> {status.toLowerCase()}<ArrowUpRight />
      </a>)}
    </div>
    <div className="admin-tools">
      {tools.map(({ path, label, icon: Icon, detail }) =>
        <a key={path} href={"#/admin/" + path}>
          <Icon /><span>{label}<small>{detail}</small></span><ArrowUpRight />
        </a>)}
    </div>
    <section className="shell-card admin-flow">
      <h3>Phối hợp với Pháp chế</h3>
      <div className="admin-grid">
        <a href="#/legal/releases"><GitBranch />Graph Release<ArrowUpRight /></a>
        <a href="#/legal/feedback/admin"><MessagesSquare />Phản hồi chuyển đến ADMIN<ArrowUpRight /></a>
      </div>
    </section>
  </>;
}

export default function Admin({ hash, enterUserMode, ...proposal }: ProposalProps & {
  hash: string; enterUserMode: () => void;
}) {
  const [, , section = "", ...extra] = normalizeHashPath(hash).split("/");
  const tool = tools.find(item => item.path === section);
  const filter = section === "jobs" ? jobFilters.find(item => item.path === extra[0]) : undefined;
  const invalid = extra.length > (filter ? 1 : 0) || (!!section && !tool);
  const [scenario, setScenario] = useState("Có dữ liệu");
  const page = useRef<HTMLDivElement>(null);
  const title = useRef<HTMLHeadingElement>(null);
  const previous = useRef(hash);
  useLayoutEffect(() => {
    if (previous.current === hash) return;
    previous.current = hash;
    setScenario("Có dữ liệu");
    if (page.current) page.current.scrollTop = 0;
    title.current?.focus({ preventScroll: true });
  }, [hash]);

  const retry = <button type="button" className="btn-secondary" onClick={() => setScenario("Có dữ liệu")}>Thử lại</button>;
  return <div className="shell-page admin" ref={page}>
    <div className="admin-flow">
      <div className="page-tools admin-bar">
        {section || invalid ? <a href="#/admin"><ArrowLeft />Tổng quan quản trị</a> :
          <button type="button" className="btn-secondary" onClick={enterUserMode}><Eye />Chuyển sang chế độ USER</button>}
        <div className="action-row">
          <span className="state-badge"><FlaskConical />Dữ liệu mẫu</span>
          {!invalid && <select className="control" aria-label="Tình huống mẫu" value={scenario}
            onChange={event => setScenario(event.target.value)}>
            {["Có dữ liệu", "Đang tải", "Danh sách trống", "Lỗi tải"].map(label => <option key={label}>{label}</option>)}
          </select>}
        </div>
      </div>
      <h2 tabIndex={-1} ref={title}>{invalid ? "Không tìm thấy công cụ" : tool?.label ?? "Tổng quan quản trị"}</h2>
      {invalid ? <StateView kind="error" title="Đường dẫn không hợp lệ" /> :
        scenario === "Đang tải" ? <StateView kind="loading" title="Đang tải dữ liệu quản trị" /> :
        scenario === "Lỗi tải" ? <StateView kind="error" title="Không tải được dữ liệu quản trị" actions={retry} /> :
        scenario === "Danh sách trống" ? <StateView kind="empty" title="Chưa có dữ liệu quản trị" actions={retry} /> :
        section === "accounts" ? <Accounts /> :
        section === "organization" ? <Organization {...proposal} /> :
        section === "models" ? <Models /> :
        section === "jobs" ? <Jobs key={hash} initial={filter?.status} /> :
        section === "monitoring" ? <Monitoring /> :
        section === "audit" ? <AuditPreview /> :
        <Dashboard />}
    </div>
  </div>;
}
