import { lazy, Suspense, useState } from "react";
import { StateView } from "../app/StateView";
import { ChevronRight, GitBranch, Play } from "lucide-react";
import { Back, Filter, Missing, SampleDialog } from "./Controls";
import { active, releases, type Release } from "./legal.sample";

const ReleaseOperations = lazy(() => import("../admin/ReleaseOperations").catch(() => ({
  default: () => <StateView kind="error" title="Không tải được thao tác vận hành"
    actions={<button type="button" className="btn-secondary" onClick={() => location.reload()}>Thử lại</button>} />,
})));

function Builder({ close }: { close: () => void }) {
  const [result, setResult] = useState("Đang dựng");
  return <SampleDialog title="Chạy Builder mẫu" action="Gửi tác vụ" onClose={close}>
    <p>Chọn kết quả minh họa. Không chạy tác vụ hoặc tạo Graph Release.</p>
    <p role="status"><strong>{result}</strong></p>
    <div className="action-row">
      <button className="btn-secondary" onClick={() => setResult("Thành công mẫu · Kiểm tra đạt, chờ xác nhận nội dung.")}>
        Xem mẫu thành công
      </button>
      <button className="btn-secondary" onClick={() => setResult("Thất bại mẫu · Thiếu văn bản đích.")}>
        Xem mẫu thất bại
      </button>
    </div>
  </SampleDialog>;
}

function difference(items: string[], baseline: string[]) {
  return items.filter(item => !baseline.includes(item)).join(", ");
}

function Comparison({ release }: { release: Release }) {
  const choices = releases.filter(item => item.report && item.id !== release.id);
  const [baseId, setBaseId] = useState<string>(release === active[0] ? choices[0].id : active[0].id);
  const base = choices.find(item => item.id === baseId);
  const current = release.report;
  if (!current || !base?.report) return null;
  const before = base.report;
  const changes = [
    ["Văn bản mới", difference(current.documents, before.documents) || "Không có"],
    ["Phiên bản mới", difference(current.versions, before.versions) || "Không có"],
    ["Tác động mới", difference(current.effects, before.effects) || "Không có"],
    ["Quan hệ bị mất", difference(before.links, current.links) || "Không có"],
    ["Quan hệ mới", difference(current.links, before.links)],
    ["Văn bản chỉ có ở bản mốc", difference(before.documents, current.documents)],
    ["Phiên bản chỉ có ở bản mốc", difference(before.versions, current.versions)],
    ["Tác động chỉ có ở bản mốc", difference(before.effects, current.effects)],
  ];
  return <section className="shell-card legal-flow" aria-label="Chênh lệch">
    <h3>So sánh hai release</h3>
    <div className="legal-fields">
      <label>Bản mốc
        <select className="control" value={baseId} onChange={event => setBaseId(event.target.value)}>
          {choices.map(item => <option key={item.id} value={item.id}>{item.id} · {item.state}</option>)}
        </select>
      </label>
      <div>So với bản mốc, <strong>{release.id}</strong> có các thay đổi sau</div>
    </div>
    <dl className="legal-diff" aria-live="polite">
      {changes.map(([label, value]) => value && <div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}
    </dl>
  </section>;
}

function ReleaseDetail({ release, canOperate }: { release: Release; canOperate: boolean }) {
  const [preview, setPreview] = useState(false);
  const report = release.report;
  return <>
    <Back to="releases" label="Danh sách Graph Release" />
    <section className="shell-card legal-flow">
      <div className="page-tools"><h2>{release.id}</h2><span className="state-badge">{release.state}</span></div>
      <p>Ngày dựng · {release.date} · {release.state === "Writing" ? "Đang dựng" : report ? "Dựng thành công mẫu" : "Dựng thất bại mẫu"}</p>
      <h3>Báo cáo kiểm tra</h3>
      {report ? <>
        <div className="legal-fields">
          <span>Hợp lệ · Đạt</span><span>Toàn vẹn · Đạt</span><span>Nhất quán · Đạt</span>
        </div>
        <p>{report.documents.length} văn bản · {report.versions.length} phiên bản điều khoản · {report.effects.length} tác động</p>
      </> : release.state === "Failed" ? <>
        <p className="legal-notice">Toàn vẹn · Không đạt. {release.reason} Nhất quán · Chưa kiểm.</p>
        <a href="#/legal/review/dich">Đối chiếu lỗi dựng</a>
      </> : <p>Đang dựng, chưa có kết quả đối chiếu.</p>}
    </section>
    <Comparison release={release} />
    <section className="shell-card legal-flow">
      <h3>Điều kiện duyệt</h3>
      {release.state === "Verified" ? <>
        <p>Bản Verified đạt kiểm tra bắt buộc. Xem lại chênh lệch trước khi xác nhận nội dung.</p>
        <button className="btn-primary" onClick={() => setPreview(true)}>Xem trước phê duyệt</button>
        {preview && <SampleDialog title="Phê duyệt nội dung" action="Xác nhận nội dung" onClose={() => setPreview(false)}>
          <strong>{release.id} · Verified → Approved</strong>
          <p>Chỉ minh họa bước xác nhận nội dung. Trạng thái và bản đang phục vụ giữ nguyên.</p>
        </SampleDialog>}
      </> : <p>Không thể duyệt. {release.state === "Failed" ? "Kiểm tra bắt buộc không đạt." : release.reason} Chỉ bản Verified có thể xem trước phê duyệt.</p>}
    </section>
    {canOperate && <Suspense fallback={<StateView kind="loading" title="Đang tải điều kiện vận hành" />}>
      <ReleaseOperations release={release} />
    </Suspense>}
  </>;
}

export function Releases({ selected, canOperate }: { selected?: string; canOperate: boolean }) {
  const [filter, setFilter] = useState("");
  const [building, setBuilding] = useState(false);
  if (selected) {
    const release = releases.find(item => item.id.toLowerCase() === selected);
    return release ? <ReleaseDetail release={release} canOperate={canOperate} /> : <Missing />;
  }
  return <>
    <div className="page-tools">
      <h2>Graph Release</h2>
      <button className="btn-primary" onClick={() => setBuilding(true)}><Play />Chạy Builder mẫu</button>
    </div>
    <section className="shell-card">
      <Filter label="Trạng thái release" options={releases.map(item => item.state)} value={filter} onChange={setFilter} />
      <ul className="legal-list" aria-label="Các Graph Release">
        {releases.filter(item => !filter || item.state === filter).map(item => <li key={item.id}>
          <a href={"#/legal/releases/" + item.id}>
            <GitBranch /><span>{item.id}<small>{item.date}</small></span>
            <span className="state-badge">{item.state}</span><ChevronRight />
          </a>
        </li>)}
      </ul>
    </section>
    {building && <Builder close={() => setBuilding(false)} />}
  </>;
}
