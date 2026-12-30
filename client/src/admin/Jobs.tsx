import { useState } from "react";
import { Filter } from "../legal/Controls";
import { jobs } from "./admin.sample";

export const jobFilters = [
  { path: "running", status: "Đang chạy" },
  { path: "failed", status: "Thất bại" },
];

export function Jobs({ initial }: { initial?: string }) {
  const [status, setStatus] = useState(initial ?? "");
  const [group, setGroup] = useState("");
  const filtered = jobs.filter(job => (!status || job.status === status) && (!group || job.group === group));
  return <section className="shell-card admin-flow">
    <div className="admin-grid">
      <Filter label="Loại tác vụ" options={jobs.map(item => item.group)} value={group} onChange={setGroup} />
      <Filter label="Trạng thái" options={jobs.map(item => item.status)} value={status} onChange={setStatus} />
    </div>
    <ul className="result-list" aria-label="Tác vụ mẫu">
      {filtered.map(job => <li key={job.id}>
        <div>
          <strong>{job.group} · {job.id}</strong>
          <small>{job.release}</small>
        </div>
        <span className="state-badge" data-status={job.status}>{job.status}</span>
        <div className="admin-progress">
          <progress aria-label={"Tiến độ " + job.id} max={100} value={job.progress} />
          {job.progress}%
        </div>
        <details>
          <summary>Log kỹ thuật</summary>
          <p>{job.log}</p>
          <small>Nguồn đầu vào · [đã che]</small>
        </details>
      </li>)}
    </ul>
  </section>;
}
