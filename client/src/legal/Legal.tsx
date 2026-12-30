import { useLayoutEffect, useRef, useState } from "react";
import {
  ArrowUpRight, ChevronRight, ClipboardCheck, Files, FlaskConical, GitBranch,
  LayoutDashboard, MessagesSquare, TriangleAlert,
} from "lucide-react";
import { normalizeHashPath } from "../app/navigation";
import { StateView } from "../app/StateView";
import { Documents } from "./Documents";
import { Missing } from "./Controls";
import { Review } from "./Review";
import { Releases } from "./Releases";
import { Feedback } from "./Feedback";
import { active, documents, pendingChecks, waiting, type ProposalDraft } from "./legal.sample";
import "./legal.css";

const sections = [
  { path: "", label: "Tổng quan", icon: LayoutDashboard },
  { path: "documents", label: "Văn bản", icon: Files },
  { path: "review", label: "Đối chiếu", icon: ClipboardCheck },
  { path: "releases", label: "Graph Release", icon: GitBranch },
  { path: "feedback", label: "Phản hồi", icon: MessagesSquare },
];

function Dashboard({ onChat }: { onChat: () => void }) {
  const [scenario, setScenario] = useState("Có dữ liệu");
  const reset = <button className="btn-primary" onClick={() => setScenario("Có dữ liệu")}>Thử lại</button>;
  return <>
    <div className="page-tools">
      <h2>Tổng quan pháp chế</h2>
      <select className="control" aria-label="Tình huống mẫu" value={scenario}
        onChange={event => setScenario(event.target.value)}>
        {["Có dữ liệu", "Chưa có release", "Đang tải", "Danh sách trống", "Lỗi tải"].map(label =>
          <option key={label}>{label}</option>)}
      </select>
    </div>
    {scenario === "Đang tải" ? <StateView kind="loading" title="Đang tải tổng quan" /> :
      scenario === "Lỗi tải" ? <StateView kind="error" title="Không tải được tổng quan"
        actions={<>{reset}<button className="btn-secondary" onClick={onChat}>Về Hỏi đáp</button></>} /> :
      scenario === "Danh sách trống" ? <StateView kind="empty" title="Chưa có dữ liệu pháp chế" actions={reset} /> :
      scenario === "Chưa có release" ? <StateView kind="empty" title="Chưa có Graph Release"
        description="Chưa có bản dựng để kiểm tra hoặc đưa vào phục vụ." actions={reset} /> :
      <>
        <div className="legal-stats">
          {[
            { path: "documents", count: documents.length, title: "Văn bản", icon: Files },
            { path: "releases/" + active[0].id, count: active.length, title: "Release đang hoạt động", icon: GitBranch },
            { path: "review/pending", count: pendingChecks.length, title: "Cảnh báo", icon: TriangleAlert },
            { path: "feedback/waiting", count: waiting.length, title: "Phản hồi chờ", icon: MessagesSquare },
          ].map(({ path, count, title, icon: Icon }) =>
            <a key={path} href={"#/legal/" + path}>
              <span><Icon /><strong>{count}</strong><ArrowUpRight /></span>{title}
            </a>)}
        </div>
        <div className="legal-columns">
          <section className="shell-card">
            <h3>Cần kiểm tra</h3>
            <ul className="legal-list">
              {pendingChecks.map(check => <li key={check.key}>
                <a href={"#/legal/review/" + check.key}>
                  <span><small>{check.document.number} · {check.location}</small>{check.status}</span>
                  <ChevronRight />
                </a>
              </li>)}
            </ul>
          </section>
          <div className="legal-flow">
            <a className="legal-active" href={"#/legal/releases/" + active[0].id}>
              <GitBranch /><span>Graph Release đang phục vụ<strong>{active[0].id}</strong></span>
              <span>Xem chi tiết <ArrowUpRight /></span>
            </a>
            <section className="shell-card">
              <h3>Phản hồi chờ xử lý</h3>
              <ul className="legal-list">
                {waiting.map(item => <li key={item.id}>
                  <a href={"#/legal/feedback/" + item.id}>
                    <span>{item.id} · {item.group}<small>{item.time}</small></span><ChevronRight />
                  </a>
                </li>)}
              </ul>
            </section>
          </div>
        </div>
      </>}
  </>;
}

export default function Legal({ hash, navigate, proposal, canOperate }: {
  hash: string; navigate: (path: string) => void; proposal?: ProposalDraft; canOperate: boolean;
}) {
  const [, , section = "", key, ...extra] = normalizeHashPath(hash).split("/");
  const invalid = extra.length > 0 || (section === "" && key !== undefined) || !sections.some(item => item.path === section);
  const page = useRef<HTMLDivElement>(null);
  const previous = useRef(hash);
  useLayoutEffect(() => {
    // The app drawer restores its own focus on entry. Within Legal announce the new screen.
    if (previous.current === hash || !page.current) return;
    previous.current = hash;
    page.current.scrollTop = 0;
    const title = page.current.querySelector("h2");
    if (title) {
      title.tabIndex = -1;
      title.focus({ preventScroll: true });
    }
  }, [hash]);
  return <div className="shell-page legal" ref={page}>
    <div className="legal-flow">
      <div className="legal-bar">
        <nav aria-label="Nghiệp vụ pháp chế">
          {sections.map(({ path, label, icon: Icon }) =>
            <a key={path} href={path ? "#/legal/" + path : "#/legal"}
              aria-current={!invalid && section === path ? "page" : undefined}><Icon />{label}</a>)}
        </nav>
        <span className="state-badge"><FlaskConical />Dữ liệu mẫu</span>
      </div>
      {invalid ? <Missing /> :
        section === "documents" ? <Documents selected={key} /> :
        section === "review" ? <Review key={key} selected={key} proposal={proposal} /> :
        section === "releases" ? <Releases key={key} selected={key} canOperate={canOperate} /> :
        section === "feedback" ? <Feedback key={key} selected={key} /> :
        <Dashboard onChat={() => navigate("/chat")} />}
    </div>
  </div>;
}
