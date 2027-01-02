import { formatDate, when, writtenDate } from "../app/date";
import { useEffect, useMemo, useState } from "react";
import { ArrowLeft, ArrowRight, ChevronRight, FileText, Network, RefreshCw, Search, Upload } from "lucide-react";
import { knowledge, type Content, type Edition, type Job, type Library, type Link } from "../transport/knowledge";
import { StateView } from "../app/StateView";
import { Graph } from "./Graph";
import "./knowledge.css";

const fields = { category: "Loại văn bản", number: "Số hiệu", issuer: "Cơ quan ban hành", title: "Tên văn bản", issued: "Ngày ban hành", effective_from: "Hiệu lực từ", effective_to: "Hết hiệu lực" };
const fieldKeys = Object.keys(fields) as (keyof typeof fields)[];
const required = fieldKeys.filter(k => k !== "effective_to" && k !== "category");

function unitLabel(u: Content["units"][number], i: number) {
  const excerpt = u.text.replace(/\s+/g, " ").trim();
  return `${i + 1}. ${u.location} · tr. ${u.page}${u.held ? " · Tạm giữ" : ""} — ${excerpt.slice(0, 52)}${excerpt.length > 52 ? "…" : ""}`;
}

const states = { Draft: "Đang kiểm tra", Validated: "Đang tạo nút và quan hệ", Planned: "Đang xử lý vector", Writing: "Đang ghi Neo4j", Readback: "Đang kiểm chứng", Verified: "Chờ xác nhận", Approved: "Chờ áp dụng", Active: "Đang sử dụng", Retired: "Bản trước", Failed: "Dựng không thành công" };
const building = ["Draft", "Validated", "Planned", "Writing", "Readback"];
const working = (j: Job) => building.includes(j.state);
const docPath = (id: string) => "#/legal/documents/" + id;

const partial = (l: Link) => ["Sửa đổi","Bổ sung","Bãi bỏ một phần"].includes(l.label);
const progress = { queued: "Đang chờ", reading: "Đang đọc tài liệu", suggesting: "AI đang phân tích", failed: "Cần xử lý" };

const steps = ["Kiểm tra dữ liệu","Tạo nút và quan hệ","Embedding","Ghi Neo4j","Kiểm chứng"];
const issues:Record<string,string> = {
  embedding_unavailable:"Không gọi được model embedding. Kiểm tra kết nối và tên model trong Quản lý AI.",
  invalid_vector:"Vector không hợp lệ. Kiểm tra số chiều và cấu hình embedding.",
  profile_mismatch:"Cấu hình embedding đã đổi. Dựng lại với cấu hình hiện tại.",
  input_changed:"Dữ liệu nguồn đã thay đổi. Kiểm tra lại bản duyệt và tệp gốc.",
  not_writable:"Đích dự phòng đang bận hoặc không sẵn sàng. Kiểm tra hai dịch vụ Neo4j.",
  wrong_database:"Đích Neo4j khác bản đã đăng ký. Kiểm tra volume trước khi thử lại.",
  write_failed:"Không hoàn tất ghi dữ liệu. Kiểm tra dịch vụ và dung lượng đĩa.",
  verification_failed:"Không đọc lại được bản vừa dựng. Kiểm tra kết nối và chỉ mục Neo4j.",
  missing_or_pending_content:"Thiếu nội dung hoặc liên kết chưa rõ. Đối chiếu lại điều khoản, đích và ngày hiệu lực.",
};
function BuildStatus({job:j}:{job:Job}) {
  const failed=j.state==="Failed";
  const index=failed ? ["checking","planning","embedding","writing","verification"].indexOf(j.failed_step||"checking") :
    working(j)?building.indexOf(j.state):steps.length;
  return <>
    <ol className="kg-steps" aria-label="Tiến trình dựng">
      {steps.map((step,i)=><li key={step} aria-current={index===i?"step":undefined} data-phase={index>i?"done":index===i?failed?"failed":"now":""}>
        <span>{index>i?"✓":i+1}</span>{step}</li>)}
    </ol>
    {working(j)&&<small role="status">{j.progress==="queued"?"Đang chờ worker nhận việc":states[j.state]} · Có thể rời trang và quay lại.</small>}
    {j.nodes!=null&&<div className="kg-numbers">{(working(j)||failed)&&<span>Theo kế hoạch dựng</span>}<span><b>{j.nodes}</b> nút</span><span><b>{j.edges}</b> cạnh</span>
      {j.embedded!=null&&<><span><b>{j.embedded}</b> vector mới</span><span><b>{j.reused}</b> tái sử dụng</span></>}
    </div>}
    {failed&&<div className="kg-warning" role="alert"><strong>{steps[index]} chưa hoàn tất</strong>
      {j.errors?.map((e,i)=><div key={i}>{e.record!=null?"Bản ghi "+e.record+" · ":""}{issues[e.code]||"Đối chiếu bản trích, nguồn và quan hệ trước khi dựng lại."} <code>{e.code}</code></div>)}
    </div>}
  </>;
}

function markdownPages(doc: Edition) {
  const pages: string[][] = [];
  for (const block of doc.blocks) (pages[block.page-1] ??= []).push(block.markdown);
  return Array.from(pages, parts => parts?.join("\n\n") ?? "");
}

function download(name: string, text: string, type: string) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([text], {type}));
  a.download = name;
  a.click();
  URL.revokeObjectURL(a.href);
}

async function uploadFile(source: File, md?: File) {
  if (!/\.json$/i.test(source.name) && source.size > 20_000_000) throw new Error("Tệp gốc vượt quá 20 MB.");
  if (!md) return source;
  if (md.size > 1_600_000) throw new Error("Tệp Markdown vượt quá 1,6 MB.");
  const data = await source.arrayBuffer();
  const sha256 = Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",data)), b => b.toString(16).padStart(2,"0")).join("");
  const encoded = await new Promise<string>((resolve,reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result).split(",")[1]);
    reader.onerror = reject;
    reader.readAsDataURL(source);
  });
  const markdown = new TextDecoder("utf-8",{fatal:true}).decode(await md.arrayBuffer());
  return new File([JSON.stringify({source:encoded,sha256,markdown})],source.name);
}

function TargetUnit({ api, link, revision, modify }: {
  api: ReturnType<typeof knowledge>; link: Link; revision?: string | null; modify: (patch:Partial<Link>) => void;
}) {
  const [target,setTarget] = useState<Edition>();
  const [failed,setFailed] = useState(false);
  useEffect(() => {
    if (!revision) return;
    const request=new AbortController();
    setFailed(false);
    api.document(link.target,revision,request.signal)
      .then(d => {if (!request.signal.aborted) setTarget(d);})
      .catch(() => {if (!request.signal.aborted) setFailed(true);});
    return () => request.abort();
  }, [api,link.target,revision]);
  if (!revision) return <p>Hãy duyệt văn bản gốc trước.</p>;
  if (!target || target.revision !== revision) return <p>{failed ? "Không mở được văn bản gốc." : "Đang mở văn bản gốc…"}</p>;
  const selected=link.target_unit == null ? undefined : target.content.units[link.target_unit];
  return <>
    <label>Điều khoản bị tác động<select value={link.target_unit ?? ""} onChange={e => modify({target_unit:e.target.value==="" ? null : Number(e.target.value),target_revision:revision})}>
      <option value="">Chọn mục trong bản đã duyệt</option>
      {target.content.units.map((u,n) => <option key={n} value={n} disabled={!!u.held}>{unitLabel(u,n)}</option>)}
    </select></label>
    {selected && <><p>{selected.text}</p>
      {link.label!=="Bãi bỏ một phần" && <label className="kg-check"><input type="checkbox" checked={!!link.replaces_text} onChange={e=>modify({replaces_text:e.target.checked})}/>Mục nguồn ghi đầy đủ nội dung mới. Nếu bỏ chọn, giữ hai căn cứ riêng và không tự ghép.</label>}
      <label className="kg-check"><input type="checkbox" checked={!!link.confirmed && link.target_revision===revision}
        onChange={e => modify({target_revision:revision,confirmed:e.target.checked})}/>Đã đối chiếu nội dung và phạm vi thay đổi</label></>}
  </>;
}

export function Knowledge({ sid, path, admin }: {sid: string; path: string; admin: boolean}) {
  const api = useMemo(() => knowledge(sid), [sid]);
  const [, , tab, key, rev, unitKey] = path.split("/");
  const id = tab==="documents" ? key : undefined;
  const updates = tab==="updates", graph = tab==="graph";
  const listing = !id && !updates && !graph;
  const [library, setLibrary] = useState<Library>();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [query, setQuery] = useState("");
  const [doc, setDoc] = useState<Edition>();
  const [previous, setPrevious] = useState<Edition>();
  const [draft, setDraft] = useState<Content>();
  const [index, setIndex] = useState(Number(unitKey)||0);
  const [image, setImage] = useState<{page: number; data: string}>();
  const [auto, setAuto] = useState(false);
  const [mode,setMode] = useState<"edit"|"preview"|"review">("edit");
  const [preview,setPreview] = useState("");
  const [edited,setEdited] = useState<string[]>();
  const [cursor,setCursor] = useState(0);
  const [zoom, setZoom] = useState(false);
  const [checked, setChecked] = useState(false);
  const [comparison, setComparison] = useState<{base: string; revision: string; before: Content; after: Content}>();
  const [filter, setFilter] = useState("");
  const unit = draft?.units[index];
  const page = unit?.page;
  const jobs = library?.jobs ?? [];
  const active = jobs.find(j => j.state === "Active");
  const pending = jobs.some(working);
  const imports=library?.imports ?? [];

  const [uploading,setUploading]=useState("");
  const docs = library?.documents ?? [];
  const staged = jobs.filter(j => j.available && ["Verified","Approved"].includes(j.state));
  const rebuild = !staged.some(j => !j.incompatible) &&
    jobs.some(j => j.incompatible && (j.state === "Active" || staged.includes(j)));
  const backup = jobs.find(j => j.state === "Retired" && j.available);
  const available = active ? [active,...staged] : staged;
  const outdated = (j:Job) => !j.restoring && docs.some(d=>{
    const revision=j.revisions?.[d.id];
    return revision && (d.markdown_edit??0)>revision.sequence;
  });
  const stageLabel = staged.some(j=>j.incompatible || outdated(j)) ? "Cần dựng lại" :
    staged[0]?.state==="Verified" ? "Chờ xác nhận" : "Chờ áp dụng";
  const waiting = docs.filter(d=>d.accepted && d.accepted!==d.published &&
    !staged.some(j=>!j.incompatible && j.revisions?.[d.id]?.id===d.accepted));
  const stale = docs.filter(d=>d.accepted_sequence && (d.markdown_edit??0)>d.accepted_sequence);
  const graphUrl = (j:Job,docId="")=>"#/legal/graph/"+j.release_id+(docId?"/"+docId:"");
  const historical = doc && doc.revision !== doc.history[0].revision;
  const dirty = !!doc && (doc.content !== draft || !!edited);
  const analyzing = doc && !historical && ["queued","reading","suggesting"].includes(doc.state);
  const fail = (e: unknown) => setError(e instanceof Error ? e.message : "Không thể thực hiện. Hãy thử lại.");

  const pausePolling = busy && !id;
  useEffect(() => {
    if (pausePolling) return;
    const request = new AbortController();
    const {signal} = request;
    let timer: number;
    let running = false;
    let last: Library | undefined;
    async function refresh(poll = false) {
      if (running) return;
      running = true;
      clearTimeout(timer);
      try {
        if (poll && last) {
          const state = await api.progress(signal);
          if (last.jobs.every(j=>!working(j) || state.jobs[j.release_id]===j.state) &&
              last.imports.every(f=>f.state==="failed" || state.imports[f.id]===f.state)) return;
        }
        last = await api.library(signal);
        if (!signal.aborted) setLibrary(last);
      } catch (e) { if (!signal.aborted) fail(e); }
      finally {
        running = false;
        if (!signal.aborted && !id && (last?.jobs.some(working) || last?.imports.some(f=>f.state!=="failed")))
          timer = window.setTimeout(()=>refresh(true),3500);
      }
    }
    const focus = () => void refresh();
    focus();
    if (!id) window.addEventListener("focus",focus);
    return () => { request.abort(); clearTimeout(timer); window.removeEventListener("focus",focus); };
  }, [api, id, pausePolling]);

  useEffect(() => {
    if (!id) return;
    const request = new AbortController();
    api.document(id, rev, request.signal).then(data => {
      if (request.signal.aborted) return;
      setDoc(data);
      setDraft(data.content);
      if(!data.content.units[Number(unitKey)]) setIndex(0);
      setMode(data.stale ? "edit" : "review");
    }).catch(e => { if (!request.signal.aborted) fail(e); });
    return () => request.abort();
  }, [api, id, rev, unitKey]);

  useEffect(() => {
    if (!analyzing || !id) return;
    const request = new AbortController();
    const {signal} = request;
    let timer: number;
    async function check(key:string) {
      try {
        if (!(await api.progress(signal)).imports[key]) {
          const next = await api.document(key,undefined,signal);
          if (signal.aborted) return;
          setDoc(next);
          setDraft(next.content);
          setMode(next.stale ? "edit" : "review");
          setIndex(0);
          if (["ready","failed"].includes(next.state)) return;
        }
      } catch (e) { if (!signal.aborted) fail(e); }
      if (!signal.aborted) timer=window.setTimeout(()=>check(key),2500);
    }
    timer=window.setTimeout(()=>check(id),2500);
    return () => { request.abort(); clearTimeout(timer); };
  },[api,id,analyzing]);

  useEffect(() => {
    if (!page || !id) return;
    const request = new AbortController();
    api.page(id,page,request.signal).then(data => { if (!request.signal.aborted) setImage({page,data}); })
      .catch(e => { if (!request.signal.aborted) fail(e); });
    return () => request.abort();
  }, [api, id, page]);

  const [expanded, setExpanded] = useState<string[]>([]);
  const [snapshots, setSnapshots] = useState<Record<string,NonNullable<Job["revisions"]>>>({});
  const baselineFor = (j:Job) => j.state==="Retired" || working(j) || j.state==="Failed" || staged.includes(j)
    ? active : jobs.find(other=>other.release_id===j.base);
  const needed = new Set<string>();
  for (const j of jobs) {
    if (!expanded.includes(j.release_id) && !working(j) && !staged.includes(j) && !(j===jobs[0] && j.state==="Failed")) continue;
    for (const job of [j,baselineFor(j)]) {
      if (job && !job.revisions && !snapshots[job.release_id]) needed.add(job.release_id);
    }
  }
  const missingSnapshots = [...needed].join(",");
  useEffect(() => {
    if (!updates || !missingSnapshots) return;
    const request=new AbortController();
    Promise.all(missingSnapshots.split(",").map(async key=>[key,await api.revisions(key,request.signal)] as const))
      .then(rows=>{if (!request.signal.aborted) setSnapshots(old=>({...old,...Object.fromEntries(rows)}));})
      .catch(e=>{if (!request.signal.aborted) fail(e);});
    return ()=>request.abort();
  },[api,updates,missingSnapshots]);

  async function run(action: () => Promise<unknown>) {
    setBusy(true);
    setError("");
    try { await action(); }
    catch (e) { fail(e); }
    finally { setBusy(false); }
  }

  function confirmBackup() {
    return !backup || window.confirm("Bản ngày " + when(backup.created_at) +
      " sẽ cần thêm thời gian để khôi phục vì hệ thống phải tạo lại từ bản đã lưu. Tiếp tục?");
  }

  const prepare = (restore?: string) => api.prepare({ restore, replace_backup: backup?.release_id });

  function changes(before: Content, after: Content) {
    const links = (c: Content) => c.relations?.map(l => [c.units[l.source].location, l.label, l.target_unit!=null ? "Mục "+(l.target_unit+1) : "", l.replaces_text ? "Thay nội dung" : "",
      docs.find(d => d.id === l.target)?.number].join(" · ")).join(", ");
    const pairs = fieldKeys.map(k => [fields[k],before[k],after[k]]);
    pairs.push(["Liên kết",links(before),links(after)]);
    for (let i=0;i<Math.max(before.units.length,after.units.length);i++) {
      const prior=before.units[i], u=after.units[i];
      if (!!prior?.held!==!!u?.held) pairs.push([u?.location ?? prior.location,prior?.held?"Tạm giữ":"Cho phép dùng",u?.held?"Tạm giữ":"Cho phép dùng"]);
      if (prior?.location !== u?.location) pairs.push(["Tên mục",prior?.location,u?.location]);
      pairs.push([(u ?? prior).location + " · Trang " + (u ?? prior).page,prior?.text,u?.text]);
    }
    return <div className="kg-changes">{pairs.filter(([,a,b]) => a!==b).map(([title,a,b],i) =>
      <div key={i}><strong>{title}</strong><p><del>{a || "Chưa có"}</del></p><p><ins>{b || "Để trống"}</ins></p></div>)}</div>;
  }

  function editor(data: Edition, content: Content, selected: Content["units"][number]) {
    const original = markdownPages(data);
    const pages = edited ?? original;
    const current = selected.page - 1;
    const markdown = pages[current];
    const review = mode === "review";
    const missing: (keyof typeof fields)[] = required.filter(k => !content[k]?.trim());
    const invalidEnd = !!(content.effective_to && content.effective_from && content.effective_to <= content.effective_from);
    const locked = busy || !!analyzing || !!historical;
    const region = data.blocks.filter(b=>b.page===page)[cursor]?.bounds;
    const [x,y,r,b] = review ? data.boxes[index] : edited || !region ? [0,0,1,1] : region;
    const go = (n: number) => {
      const selectPage = () => {
        setIndex(content.units.findIndex(u => u.page === n));
        setCursor(0);
      };
      if (mode!=="preview") selectPage();
      else void run(async()=>{ setPreview(await api.preview(pages[n-1])); selectPage(); });
    };
    const links = content.relations ?? [];
    const prior = data.history.find(item=>item.sequence<data.sequence);
    const old = previous && previous.revision===prior?.revision ? previous.content : undefined;
    const update = (changes: Partial<Content>) => { setDraft({ ...content, ...changes }); setChecked(false); };
    const change = (changes: Partial<typeof selected>) => update({relations:links.map(l=>l.source===index ? {...l,confirmed:false}:l),units: content.units.map((u,i) => i === index ? {...u,...changes} : u)});
    const others = docs.filter(d => d.id !== id && d.accepted);
    const unconfirmed = links.some(l => !content.units[l.source].held && (!others.some(d=>d.id===l.target) || !l.confirmed || (partial(l) && (l.target_unit==null || !l.target_revision || l.target_revision!==others.find(d=>d.id===l.target)?.accepted))));
    const approve = async () => {
      const saved = dirty ? await api.edit(data.id,{revision:data.revision,content}) : data;
      store(saved);
      store(await api.approve(data.id,saved.revision));
    };
    const store = (next: Edition) => {
      if (rev && rev !== next.revision) history.replaceState(history.state, "", docPath(data.id));
      setDoc(next);
      setDraft(next.content);
      setEdited(undefined);
      setIndex(Math.max(0,next.content.units.findIndex(u=>u.page===page)));
      setCursor(0);
      if (next.stale) setMode("edit");
      setChecked(false);
    };
    const save = async (analyze=false) => {
      const body = edited || analyze ? {revision:data.revision,pages,analyze} : {revision:data.revision,content};
      store(await api.edit(data.id,body));
    };
    const built=available.find(j=>j.revisions?.[data.id]?.id===data.revision);
    return <>
      <div className="kg-tools">
        <a href="#/legal" onClick={e => { if (dirty && !window.confirm("Bỏ thay đổi chưa lưu?")) e.preventDefault(); }}><ArrowLeft/> Danh sách tài liệu</a>
        <details className="kg-package">
          <summary>Nhập và xuất bản trích</summary>
          <div className="kg-tools">
        <button className="btn-secondary" disabled={busy || dirty || data.stale} onClick={() => void run(async () => {
          const pack=await api.export(data.id,data.revision);
          download("ban-trich-"+data.sequence+".json",JSON.stringify(pack),"application/json");
        })}>Xuất bản trích kèm tệp gốc</button>
        {!historical && <label className="btn-secondary kg-upload">Nhập lại bản trích<input type="file" aria-label="Nhập lại bản trích" accept=".json" disabled={busy || dirty || data.stale}
          onChange={e=>{
            const file=e.target.files?.[0]; e.target.value="";
            if (file) void run(async()=>{
              await api.upload(file,data.revision);
              store(await api.document(data.id));
            });
          }}/></label>}
          </div>
        </details>
        <select disabled={busy || !!analyzing} aria-label="Lịch sử chỉnh sửa" value={data.revision} onChange={e => {
          if (!dirty || window.confirm("Bỏ thay đổi chưa lưu để mở bản khác?")) location.hash = docPath(data.id) + "/" + e.target.value;
        }}>{data.history.map(h => <option value={h.revision} key={h.revision}>Bản {h.sequence} · {when(h.created_at)} {h.reviewed_at ? "· Đã duyệt" : ""}</option>)}</select>
      </div>
      <div className="kg-tools kg-next">
        <strong>{analyzing ? "Đang phân tích" : data.stale ? "Kiểm tra Markdown" : data.approved ? built?.state==="Active"?"Chatbot đang sử dụng":built?"Đã dựng · "+stageLabel:historical?"Bản đã duyệt trước đây":"Đã duyệt · Chờ dựng đồ thị" : "Đối chiếu cấu trúc và quan hệ"}</strong>
        {review && !historical && (!data.approved || dirty) && <button className="btn-secondary" onClick={()=>{
          document.getElementById(missing.length ? "field-"+missing[0] : "review-confirm")?.focus();
        }}>{missing.length ? "Bổ sung thông tin" : "Đến bước xác nhận"} <ArrowRight/></button>}
        {!dirty && built && <a href={graphUrl(built,data.id)}>Xem trên đồ thị <ArrowRight/></a>}
        {!dirty && data.approved && !built && !historical && <a href="#/legal/updates">Xem bản cập nhật <ArrowRight/></a>}
        {!review&&!analyzing&&<small>{edited||data.stale?"Phân tích bằng AI để tạo cấu trúc mới.":"Sửa Markdown sẽ cần phân tích lại."}</small>}
      </div>
      {historical && <div className="kg-tools"><strong>Đang xem bản {data.sequence}</strong>
        <button className="btn-secondary" disabled={busy} onClick={() => {
          if (window.confirm("Tạo bản nháp từ nội dung này? Các bản đã lưu vẫn được giữ.")) void run(async () => {
            await api.edit(data.id, {revision:data.history[0].revision, restore:data.revision});
            location.hash = docPath(data.id);
          });
        }}>Khôi phục thành bản nháp</button></div>}
      {review && !data.approved && (missing.length > 0 || invalidEnd || unconfirmed || data.note) &&
        <div className="kg-warning" role="status">
          {data.note && <div>{data.note}</div>}
          {!!missing.length && <>Cần điền {missing.map(k => <button key={k} onClick={() => document.getElementById("field-"+k)?.focus()}>{fields[k]}</button>)}</>}
          {invalidEnd && <div>Ngày hết hiệu lực phải sau ngày bắt đầu.</div>}
          {unconfirmed && <div>Kiểm tra đích và xác nhận phạm vi trong “Văn bản liên quan”.</div>}
        </div>}
      <div className="kg-columns">
        <section className="shell-card kg-page">
          <div className="kg-tools"><h3>{data.method==="docx" ? "Bản đọc từ Word" : "Bản gốc"}</h3>
            <select disabled={busy} aria-label="Chọn trang" value={page} onChange={e=>go(Number(e.target.value))}>
              {pages.map((p,i)=><option key={i} disabled={!p} value={i+1}>Trang {i+1} / {pages.length}</option>)}
            </select>
            <button className="btn-secondary" onClick={() => setZoom(!zoom)}>{zoom ? "Vừa trang" : "Phóng to"}</button></div>
          <div className="kg-scroll">
            {image && image.page === page ? <div className={zoom ? "kg-paper zoom" : "kg-paper"}>
              <img src={"data:image/png;base64," + image.data} alt={"Trang gốc " + page} />
              {(r-x<1 || b-y<1) && <svg aria-hidden="true" viewBox="0 0 100 100" preserveAspectRatio="none">
                <rect x={x*100} y={y*100} width={(r-x)*100} height={(b-y)*100} />
              </svg>}
            </div> : "Đang mở trang…"}
          </div>
        </section>
        <section className="shell-card kg-edit">
          <div className="kg-tabs">
            <button aria-pressed={mode==="edit"} disabled={busy} onClick={()=>setMode("edit")}>Markdown</button>
            <button aria-pressed={mode==="preview"} disabled={busy} onClick={()=>void run(async()=>{
              setPreview(await api.preview(markdown)); setMode("preview");
            })}>Xem trước</button>
            <button aria-pressed={review} disabled={busy || data.stale || !!edited} onClick={()=>setMode("review")}>Kiểm duyệt</button>
          </div>
          {!review ? <>
            {mode==="edit" ? <textarea key={page} aria-label="Markdown" className="kg-markdown" spellCheck={false}
              readOnly={locked || data.content!==draft} value={markdown}
              onSelect={e=>setCursor(markdown.slice(0,e.currentTarget.selectionStart).split("\n\n").length-1)}
              onClick={e=>setCursor(markdown.slice(0,e.currentTarget.selectionStart).split("\n\n").length-1)}
              onChange={e=>{
                const next = pages.map((s,i)=>i===current ? e.target.value : s);
                setEdited(next.every((s,i)=>s===original[i]) ? undefined : next);
                setChecked(false);
              }}/> : <div className="kg-preview" dangerouslySetInnerHTML={{__html:preview}}/>}
            <small role="status" className={edited || data.state==="failed" ? "kg-warning" : ""}>
              {analyzing ? "AI đang phân tích nội dung đã lưu. Bạn có thể quay lại sau." :
              data.state==="failed" ? data.note :
              data.content!==draft ? "Lưu thông tin ở mục Kiểm duyệt trước khi sửa nội dung." :
              edited ? "Chưa lưu. Cần phân tích lại trước khi duyệt." :
              data.stale && data.sequence>1 ? "Đã lưu nội dung. Chọn Phân tích bằng AI để kiểm duyệt." :
              "Cách đoạn bằng một dòng trống. Kiểm tra lại trang nếu tách hoặc gộp đoạn."}
            </small>
            <div className="kg-tools">
              <button className="btn-secondary" onClick={()=>download((docs.find(d=>d.id===id)?.filename?.replace(/\.[^.]+$/,"") || "tai-lieu")+".md",pages.join("\n\n<!-- page -->\n\n"),"text/markdown;charset=utf-8")}>Tải Markdown</button>
              {!historical && <>
                <button className="btn-secondary" disabled={locked || !dirty} onClick={()=>void run(()=>save())}>Lưu nháp</button>
                <button className="btn-primary" disabled={locked || data.content!==draft} onClick={()=>{
                  if (data.stale || window.confirm("Phân tích lại và tạo nháp mới? Thông tin và liên kết cũ vẫn còn trong lịch sử.")) void run(()=>save(true));
                }}>{data.stale ? "Phân tích bằng AI" : "Phân tích lại"}</button>
              </>}
            </div>
          </> : <>
          <div className="kg-tools">
            <button className="btn-secondary" aria-label="Mục trước" disabled={!index} onClick={() => setIndex(index-1)}><ArrowLeft/></button>
            <select aria-label="Chọn mục" value={index} onChange={e => setIndex(Number(e.target.value))}>
              {content.units.map((u,i) => <option value={i} key={i}>{unitLabel(u,i)}</option>)}
            </select>
            <button className="btn-secondary" aria-label="Mục tiếp" disabled={index+1 === content.units.length} onClick={() => setIndex(index+1)}><ArrowRight/></button>
          </div>
          <details className="kg-structure"><summary>Cấu trúc · {content.units.length} mục · {links.length} liên kết</summary>
            {content.units.map((u,i)=><button key={i} aria-pressed={index===i} onClick={()=>setIndex(i)}>
              {unitLabel(u,i)}
            </button>)}
            <details><summary>{dirty?"JSON bản đang sửa":"JSON bản trích đã lưu"}</summary>
              <pre>{JSON.stringify(content,null,2)}</pre>
            </details>
          </details>
          <fieldset disabled={historical || busy}>
            <label className="kg-check"><input type="checkbox" checked={!!selected.held} onChange={e=>change({held:e.target.checked})}/>Tạm giữ mục này, mục con và các liên kết</label>
            <label>Tên mục<input value={selected.location} onChange={e => change({location:e.target.value})}/></label>
            <p className="kg-quote">{selected.text}</p>
            <h3>Thông tin văn bản</h3>
            <div className="kg-fields">{fieldKeys.map(k => {
              const date = k === "issued" || k.startsWith("effective");
              return <label key={k}>{fields[k]}<span className={date ? "kg-date" : undefined}><input id={"field-"+k} aria-invalid={missing.includes(k) || (k === "effective_to" && invalidEnd)}
                type={date ? "date" : "text"} value={content[k] ?? ""} onChange={e => update({[k]:date && !e.target.value ? null : e.target.value, ...(k.startsWith("effective") ? {relations:links.map(l=>({...l,confirmed:false}))} : {})})}/>
                {date && <span aria-hidden="true">{content[k] ? formatDate(content[k]) : "ngày/tháng/năm"}</span>}</span>
                {old && old[k] && old[k] !== content[k] && <small>Trước đây · {date ? formatDate(old[k]) : old[k]}</small>}</label>;
            })}</div>
            <details open={links.length > 0}><summary>Văn bản liên quan ({links.length})</summary>
            {links.map((link,i) => {
              const modify = (patch: Partial<Link>) => update({relations:links.map((l,n) => i===n ? {...l,confirmed:false,...patch} : l)});
              return <div key={i} className="kg-link">
                <select aria-label="Mục dẫn nguồn" value={link.source} onChange={e => modify({source:Number(e.target.value)})}>{content.units.map((u,n) => <option key={n} value={n}>{unitLabel(u,n)}</option>)}</select>
                <select aria-label="Quan hệ" value={link.label} onChange={e => modify({label:e.target.value as Link["label"],target_unit:null,target_revision:null,replaces_text:false})}>{["Dẫn chiếu","Căn cứ","Sửa đổi","Bổ sung","Thay thế","Bãi bỏ","Bãi bỏ một phần","Ban hành kèm theo"].map(l => <option key={l}>{l}</option>)}</select>
                <select aria-label="Văn bản đích" value={link.target} onChange={e => modify({target:e.target.value,target_unit:null,target_revision:null,replaces_text:false})}>{!others.some(d=>d.id===link.target) && <option value={link.target} disabled>Chọn lại văn bản đích</option>}{others.map(d => <option key={d.id} value={d.id}>{d.number} · {d.title || "Chưa đặt tên"}</option>)}</select>
                {partial(link) ? <TargetUnit key={link.target} api={api} link={link} revision={others.find(d=>d.id===link.target)?.accepted} modify={modify}/> :
                  <label className="kg-check"><input type="checkbox" checked={!!link.confirmed} onChange={e=>modify({confirmed:e.target.checked})}/>Xác nhận liên kết và phạm vi áp dụng</label>}
                <button className="btn-secondary" onClick={() => update({relations: links.filter((_,n) => i!==n)})}>Bỏ liên kết</button>
              </div>;
            })}
            {others.length ? <button className="btn-secondary" onClick={() => update({relations:[...links,{label:"Dẫn chiếu",source:index,target:others[0].id}]})}>Thêm liên kết từ mục này</button> : <small>Chưa có văn bản khác đã duyệt để liên kết.</small>}
            {links.some(l => l.label === "Thay thế") && <p>Thay thế toàn bộ văn bản được chọn kể từ ngày văn bản này có hiệu lực. Chỉ duyệt khi đã kiểm tra đúng phạm vi và ngày áp dụng.</p>}
            {links.some(l => l.label === "Ban hành kèm theo") && <p>Chọn văn bản kèm theo có ngày hiệu lực riêng đã được đối chiếu.</p>}

            </details>
            {!historical && <>
              {(!data.approved || dirty) && <>
                <small>{content.issued && "Ban hành "+writtenDate(content.issued)}
                  {content.effective_from && " · Hiệu lực từ "+writtenDate(content.effective_from)}
                  {content.effective_to && " · Hết hiệu lực "+writtenDate(content.effective_to)}</small>
                <label className="kg-check"><input id="review-confirm" type="checkbox" checked={checked} onChange={e => setChecked(e.target.checked)}/>Tôi đã đối chiếu với bản gốc và xác nhận có thể chia sẻ nội dung này với mọi tài khoản.</label></>}
              <div className="kg-tools">
                {dirty && <button className="btn-secondary" onClick={() => void run(()=>save())}>Lưu nháp</button>}
                {data.approved && !dirty ? <strong>Đã duyệt</strong> :
                <button className="btn-primary" disabled={!checked || !library || image?.page!==page || unconfirmed || !!missing.length || invalidEnd}
                  onClick={() => void run(async () => {await approve(); location.hash="/legal";})}>Duyệt và về danh sách</button>}
              </div>
              {pending && <small>Đang chuẩn bị bản cập nhật khác. Bạn có thể lưu nháp và quay lại sau.</small>}
            </>}
          </fieldset>
          </>}
        </section>
      </div>
      {prior && <details key={prior.revision} onToggle={e=>{
        if (e.currentTarget.open && !old) void run(async()=>setPrevious(await api.document(data.id,prior.revision)));
      }}><summary>Đối chiếu với bản {prior.sequence}</summary>{old ? changes(old,content) : "Đang tải bản trước…"}</details>}
    </>;
  }

  const status = (d: Library["documents"][number]) => d.stale ? "Chờ phân tích" : d.published === d.revision ? "Đã phát hành" :
    staged.some(j=>j.revisions?.[d.id]?.id===d.revision)?stageLabel:d.reviewed_at?"Chờ dựng đồ thị":d.held?"Còn mục tạm giữ":"Cần kiểm tra";
  const filtered = docs.filter(d => (!filter || status(d) === filter) && [d.title,d.number,d.issuer,d.filename].join(" ").toLowerCase().includes(query.toLowerCase().trim())).sort((a,b)=>Number(!!a.reviewed_at && !a.held)-Number(!!b.reviewed_at && !b.held) || b.created_at.localeCompare(a.created_at));
  return <div className="shell-page kg"><div className="shell-stack">
    {library && <nav className="kg-nav" aria-label="Quản lý tri thức" onClick={e=>{if(dirty && !window.confirm("Bỏ thay đổi chưa lưu?"))e.preventDefault()}}>
      <a aria-current={listing||id?"page":undefined} href="#/legal"><FileText/>Tài liệu</a>
      <a aria-current={graph?"page":undefined} href="#/legal/graph"><Network/>Đồ thị tri thức</a>
      <a aria-current={updates?"page":undefined} href="#/legal/updates"><RefreshCw/>Cập nhật tri thức
        {(waiting.length>0 || pending || staged.length>0) && <em>{pending?"Đang dựng":staged.length?stageLabel:waiting.length}</em>}</a>
    </nav>}
    {library && graph && <Graph key={key??available[0]?.release_id} api={api} jobs={available} release={key} document={rev}/>}
    {error && (library ? <p role="alert">{error}</p> :
      <section className="shell-card"><StateView kind="error" title="Chưa mở được kho tài liệu" description={error}
        actions={<button className="btn-secondary" onClick={() => {location.hash="/chat";}}>Về Hỏi đáp</button>} /></section>)}
    {busy && <span role="status">Đang xử lý…</span>}
    {(!library || (id && !doc)) && !error && <span role="status">Đang tải tài liệu…</span>}
    {id && doc && draft && unit && editor(doc,draft,unit)}
    {library && listing && <section className="shell-card">
      <div className="kg-tools"><h2>Tài liệu ({docs.length})</h2>

        <select aria-label="Cách nhập tài liệu" disabled={busy} value={auto?"auto":"review"} onChange={e=>setAuto(e.target.value==="auto")}>
          <option value="review">Kiểm tra nội dung trước</option><option value="auto">Tự động phân tích bằng AI</option>
        </select>
        <label className="btn-primary kg-upload"><Upload/>Tải tài liệu<input type="file" aria-label="Tải tài liệu" multiple accept=".pdf,.docx,.png,.jpg,.jpeg,.md,.json" disabled={busy} onChange={e => {
          const files = Array.from(e.target.files ?? []); e.target.value="";
          if (files.length) void run(async () => {
            const errors:string[]=[];
            const stem = (file: File) => file.name.replace(/\.[^.]+$/,"").toLowerCase();
            const originals = files.filter(f=>!(/\.md$/i.test(f.name)));
            const sidecars = files.filter(f=>/\.md$/i.test(f.name));
            const sources = originals.filter(f=>!/\.json$/i.test(f.name));
            const ambiguous = new Set<string>();
            for (const md of sidecars) {
              if (sources.filter(f=>stem(f)===stem(md)).length!==1 || sidecars.filter(f=>stem(f)===stem(md)).length!==1) {
                errors.push(md.name+" · Chọn đúng một bản gốc cùng tên với tệp Markdown.");
                ambiguous.add(stem(md));
              }
            }
            for (const [n,file] of originals.entries()) {
              if (ambiguous.has(stem(file))) continue;
              const md = sources.includes(file) ? sidecars.find(f=>stem(f)===stem(file)) : undefined;
              setUploading("Đang gửi "+(n+1)+"/"+originals.length+" · "+file.name);
              try {await api.upload(await uploadFile(file,md),undefined,auto);}
              catch(err) {errors.push(file.name+" · "+(err instanceof Error ? err.message : "Không gửi được tệp."));}
            }
            setUploading("");
            setError(errors.join("\n"));
          });
        }}/></label>
      </div>
      <small>PDF, DOCX, PNG, JPEG hoặc bản trích kèm nguồn · Tối đa 20 MB và 100 trang mỗi bản gốc, 32 MB cho gói JSON. Chọn thêm tệp .md cùng tên để bỏ qua nhận dạng chữ.</small>
      {uploading && <p role="status">{uploading}</p>}
      {imports.length>0 && <h3 className="kg-queue">Hàng đợi nhập liệu ({imports.length})</h3>}
      {imports.map(f=><div className="kg-row" key={f.id}><FileText/><span>{f.name}<small>{f.note}</small></span>
        <b>{progress[f.state]}</b>{f.state==="failed" && <button className="btn-secondary" disabled={busy} onClick={()=>void run(()=>api.retry(f.id))}>Thử lại</button>}</div>)}
      <div className="kg-tools kg-search"><Search/><input type="search" aria-label="Tìm tài liệu" placeholder="Tên, số hiệu hoặc cơ quan ban hành" value={query} onChange={e => setQuery(e.target.value)}/>
        <select aria-label="Lọc trạng thái" value={filter} onChange={e => setFilter(e.target.value)}><option value="">Mọi trạng thái</option>{["Chờ phân tích","Cần kiểm tra","Còn mục tạm giữ","Chờ dựng đồ thị","Chờ xác nhận","Chờ áp dụng","Cần dựng lại","Đã phát hành"].map(s => <option key={s}>{s}</option>)}</select>
      </div>
      {!filtered.length && !imports.length && <StateView kind="empty" compact title={docs.length ? "Không có tài liệu phù hợp." : "Kho đang trống. Tải một văn bản để bắt đầu đối chiếu."} />}
      {filtered.map(d => <a className="kg-row" href={docPath(d.id)} key={d.id}><FileText/><span><strong>{d.title || d.filename || "Văn bản chưa đặt tên"}</strong>
        <small>{d.filename && d.title ? d.filename+" · " : ""}{d.number && d.number+" · "}Bản {d.sequence} · {when(d.created_at)}{d.held && " · Có mục tạm giữ"}{d.published && d.published!==d.revision && " · Bản cũ đang sử dụng"}</small></span><b data-state={status(d)}>{status(d)}</b><ChevronRight/></a>)}
    </section>}
    {library && updates && <>
      <section className="shell-card">
        <div className="kg-tools">
          <h2>{pending?"Đang dựng đồ thị":stale.length?"Cần duyệt lại tài liệu":waiting.length ? waiting.length+" tài liệu chờ dựng":staged.length?stageLabel==="Cần dựng lại"?stageLabel:"Bản dựng đã sẵn sàng":"Cập nhật tri thức"}</h2>
          {!pending && !stale.length && (rebuild || jobs[0]?.state==="Failed" || waiting.length>0) &&
            <button className="btn-primary" disabled={busy} onClick={() => {if (confirmBackup()) void run(() => prepare());}}>Dựng đồ thị</button>}
        </div>
        <p>{active ? <>Chatbot đang dùng bản <strong>{when(active.created_at)}</strong>. <a href={graphUrl(active)}>Xem đồ thị đang dùng</a></> : "Chưa có bản đang sử dụng."}</p>
        {stale.length>0&&<div className="kg-warning">Markdown đã đổi. Duyệt lại trước khi dựng · {stale.map(d=><a key={d.id} href={docPath(d.id)}>{d.number||d.filename} </a>)}</div>}
        {!stale.length&&!waiting.length&&!pending&&!staged.length&&!rebuild&&<small>Chưa có thay đổi mới. <a href="#/legal">Kiểm tra tài liệu</a></small>}
        {!pending&&waiting.map(d=><a className="kg-row" href={docPath(d.id)+"/"+d.accepted} key={d.id}><FileText/>
          <span>{d.number||d.filename} · {d.title}{d.revision!==d.accepted&&<small>Dùng bản đã duyệt trước nháp hiện tại</small>}</span>
          <b>{d.published?"Đã chỉnh sửa":"Thêm mới"}</b><ChevronRight/></a>)}
        {waiting.length>0&&!pending&&<small>Dựng trên bản dự phòng. Chatbot chỉ đổi bản khi quản trị viên áp dụng.</small>}
      </section>
      {jobs.map(j => {
        const restore = j.state === "Retired";
        const obsolete = staged.includes(j) && outdated(j);
        const baseline = baselineFor(j);
        const revisions = j.revisions ?? snapshots[j.release_id];
        const prior = baseline?.revisions ?? (baseline && snapshots[baseline.release_id]);
        const ready = revisions && (!baseline || prior);
        const entries = Object.entries(ready ? revisions : {});
        const added = entries.filter(([key]) => !prior?.[key]).length;
        const removed = Object.entries(ready ? prior ?? {} : {}).filter(([key]) => !revisions?.[key]);
        const unchanged = entries.filter(([key,v]) => prior?.[key]?.id === v.id);
        const difference = `Thêm ${added} · Sửa ${entries.length - added - unchanged.length} · Bỏ ${removed.length}`;
        return <details className="shell-card kg-job" key={j.release_id} onToggle={event=>{
          const open=event.currentTarget.open;
          setExpanded(ids=>open ? [...ids,j.release_id] : ids.filter(id=>id!==j.release_id));
        }} open={working(j) || (j===jobs[0] && j.state==="Failed") || (j.available && ["Verified","Approved"].includes(j.state))}>
        <summary><strong>{staged.includes(j) ? stageLabel : !j.available && ["Verified","Approved"].includes(j.state) ? "Đã thay bằng bản khác" : states[j.state]}</strong> · {when(j.created_at)}{ready && <span> · {restore ? "Nếu khôi phục" : j.state==="Failed"?"So với bản đang dùng":"Thay đổi"} · {difference}</span>}</summary>
        {!obsolete && !j.incompatible && !admin && j.available && j.state==="Approved" && <p>Đã xác nhận. Quản trị viên sẽ áp dụng bản này.</p>}
        {!obsolete && !j.incompatible && j.available && j.state==="Verified" && <p>Đối chiếu các thay đổi trước khi {admin ? "áp dụng cho câu hỏi mới" : "chuyển quản trị viên áp dụng"}.</p>}
        <BuildStatus job={j}/>
        {!ready && !error && <small>Đang tải thay đổi…</small>}
        {staged.includes(j) && <a className="kg-source" href={graphUrl(j)}><Network/> Xem đồ thị vừa dựng</a>}
        {entries.map(([key,v]) => {
          const base = prior?.[key];
          if (base?.id === v.id) return null;
          const comparing = comparison?.revision === v.id && comparison.base === base?.id;
          return <div key={key}>
            <a className="kg-row" href={docPath(key)+"/"+v.id}><FileText/><span>{v.number} · {v.title}
              <small>Bản {v.sequence} · {!base ? "Thêm mới" : "Đã chỉnh sửa"}</small></span><ChevronRight/></a>
            {base && <button className="btn-secondary" disabled={busy} onClick={() => {
              if (comparing) setComparison(undefined);
              else void run(async () => {
                const [before,after] = await Promise.all([api.document(key,base.id),api.document(key,v.id)]);
                setComparison({base:base.id,revision:v.id,before:before.content,after:after.content});
              });
            }}>{comparing ? "Đóng đối chiếu" : "Xem thay đổi"}</button>}
            {comparing && changes(comparison.before,comparison.after)}
          </div>;
        })}
        {unchanged.length > 0 && <details><summary>Giữ nguyên {unchanged.length} văn bản</summary>
          {unchanged.map(([key,v]) => <a className="kg-row" key={key} href={docPath(key)+"/"+v.id}>
            <FileText/><span>{v.number} · {v.title}<small>Bản {v.sequence}</small></span><ChevronRight/></a>)}
        </details>}
        {removed.map(([key,v]) =>
            <p className="kg-warning" key={key}>Không còn trong bản này · {v.number} · {v.title}</p>)}
        {j.incompatible && (j.state==="Active" || staged.includes(j)) &&
          <p className="kg-warning">Cấu hình tìm kiếm đã thay đổi. Cần dựng lại bản cập nhật để tìm theo nghĩa.</p>}
        {obsolete && !stale.length && <p className="kg-warning">Markdown đã thay đổi sau bản này. Dựng lại đồ thị từ nội dung mới.</p>}
        {j.available && !obsolete && !j.incompatible && (j.state==="Verified" || (admin && j.state==="Approved")) &&
          <button className="btn-primary" disabled={busy || !ready} onClick={() => {
            if (!window.confirm(difference + "\n" + (admin ? "Áp dụng các thay đổi này cho câu hỏi mới?" : "Xác nhận các thay đổi để quản trị viên áp dụng?"))) return;
            void run(async () => {
              if (j.state==="Verified") await api.release(j.release_id,"approveRelease");
              if (admin) await api.release(j.release_id,"activateRelease");
            });
          }}>{admin ? "Áp dụng cập nhật" : "Xác nhận thay đổi"}</button>}
        {admin && j.state==="Retired" && <button className="btn-secondary" disabled={busy || pending || !ready} onClick={() => {
          if (!j.available) { if (confirmBackup()) void run(() => prepare(j.release_id)); }
          else if (window.confirm(difference + "\nQuay lại bản ngày " + when(j.created_at) + " cho các câu hỏi mới?")) void run(() => api.release(j.release_id,"rollbackRelease"));
        }}>{j.available ? "Khôi phục ngay" : "Chuẩn bị khôi phục"}</button>}
      </details>;
      })}
    </>}
  </div></div>;
}
