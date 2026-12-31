import { useEffect, useMemo, useState } from "react";
import { ArrowLeft, ArrowRight, ChevronRight, FileText, Search, Upload } from "lucide-react";
import { knowledge, type Content, type Edition, type Job, type Library, type Link } from "../transport/knowledge";
import { StateView } from "../app/StateView";
import "./knowledge.css";

const when = (time: string) => new Date(time).toLocaleString("vi-VN");
const fields = { number: "Số hiệu", issuer: "Cơ quan ban hành", title: "Tên văn bản", issued: "Ngày ban hành", effective_from: "Hiệu lực từ", effective_to: "Hết hiệu lực" };
const states = { Draft: "Đang kiểm tra", Validated: "Đang chuẩn bị", Planned: "Đang chuẩn bị", Writing: "Đang cập nhật", Readback: "Đang đối chiếu", Verified: "Chờ xác nhận", Approved: "Chờ áp dụng", Active: "Đang sử dụng", Retired: "Bản trước", Failed: "Không thể chuẩn bị" };
const working = (j: Job) => ["Draft", "Validated", "Planned", "Writing", "Readback"].includes(j.state);
const docPath = (id: string) => "#/legal/documents/" + id;

export function Knowledge({ sid, path, admin }: {sid: string; path: string; admin: boolean}) {
  const api = useMemo(() => knowledge(sid), [sid]);
  const [, , , id, rev] = path.split("/");
  const [library, setLibrary] = useState<Library>();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [query, setQuery] = useState("");
  const [doc, setDoc] = useState<Edition>();
  const [previous, setPrevious] = useState<Edition>();
  const [draft, setDraft] = useState<Content>();
  const [index, setIndex] = useState(0);
  const [image, setImage] = useState<{page: number; data: string}>();
  const [zoom, setZoom] = useState(false);
  const [checked, setChecked] = useState(false);
  const [comparison, setComparison] = useState<{revision: string; before: Content; after: Content}>();
  const [filter, setFilter] = useState("");
  const unit = draft?.units[index];
  const page = unit?.page;
  const jobs = library?.jobs ?? [];
  const pending = jobs.some(working);
  const docs = library?.documents ?? [];
  const backup = jobs.find(j => j.state === "Retired" && j.available);
  const historical = doc && doc.revision !== doc.history[0].revision;
  const dirty = !!doc && doc.content !== draft;
  const fail = (e: unknown) => setError(e instanceof Error ? e.message : "Không thể thực hiện. Hãy thử lại.");

  useEffect(() => {
    let live = true;
    const refresh = () => api.library().then(data => { if (live) setLibrary(data); }).catch(e => { if (live) fail(e); });
    void refresh();
    const timer = pending ? window.setInterval(refresh, 3500) : undefined;
    return () => { live = false; clearInterval(timer); };
  }, [api, pending]);

  useEffect(() => {
    if (!id) return;
    let live = true;
    api.document(id, rev).then(data => {
      if (live) { setDoc(data); setDraft(data.content); }
    }).catch(e => { if (live) fail(e); });
    return () => { live = false; };
  }, [api, id, rev]);

  useEffect(() => {
    if (!doc) return;
    let live = true;
    const prior = doc.history.find(item => item.sequence < doc.sequence);
    if (prior) api.document(doc.id, prior.revision).then(data => {
      if (live) setPrevious(data);
    }).catch(e => { if (live) fail(e); });
    return () => { live = false; };
  }, [api, doc]);

  useEffect(() => {
    if (!page || !id) return;
    let live = true;
    api.page(id, page).then(data => { if (live) setImage({ page, data }); })
      .catch(e => { if (live) fail(e); });
    return () => { live = false; };
  }, [api, id, page]);

  async function run(action: () => Promise<unknown>) {
    setBusy(true);
    setError("");
    try { await action(); if (!id) setLibrary(await api.library()); }
    catch (e) { fail(e); if (!id) void api.library().then(setLibrary).catch(fail); }
    finally { setBusy(false); }
  }

  function confirmBackup() {
    return !backup || window.confirm("Bản ngày " + when(backup.created_at) +
      " sẽ cần thêm thời gian để khôi phục vì hệ thống phải tạo lại từ bản đã lưu. Tiếp tục?");
  }

  async function prepare(restore?: string) {
    await api.prepare({ restore, replace_backup: backup?.release_id });
    if (id) location.hash = "/legal";
  }

  function changes(before: Content, after: Content) {
    const links = (c: Content) => c.relations?.map(l => [c.units[l.source].location, l.label,
      docs.find(d => d.id === l.target)?.number].join(" · ")).join(", ");
    const pairs = (Object.keys(fields) as (keyof typeof fields)[]).map(k => [fields[k],before[k],after[k]]);
    pairs.push(["Liên kết",links(before),links(after)]);
    after.units.forEach((u,i) => {
      const prior = before.units[i];
      if (prior.location !== u.location) pairs.push(["Tên mục", prior.location, u.location]);
      pairs.push([u.location + " · Trang " + u.page, prior.text, u.text]);
    });
    return <div className="kg-changes">{pairs.filter(([,a,b]) => a!==b).map(([title,a,b],i) =>
      <div key={i}><strong>{title}</strong><p><del>{a || "Chưa có"}</del></p><p><ins>{b || "Để trống"}</ins></p></div>)}</div>;
  }

  function editor(data: Edition, content: Content, selected: Content["units"][number]) {
    const [x,y,r,b] = data.boxes[index];
    const links = content.relations ?? [];
    const old = previous?.sequence === data.sequence-1 ? previous.content : undefined;
    const update = (changes: Partial<Content>) => { setDraft({ ...content, ...changes }); setChecked(false); };
    const change = (changes: Partial<typeof selected>) => update({units: content.units.map((u,i) => i === index ? {...u,...changes} : u)});
    const others = docs.filter(d => d.id !== id);
    const store = (next: Edition) => {
      if (rev && rev !== next.revision) history.replaceState(history.state, "", docPath(data.id));
      setDoc(next);
      setDraft(next.content);
      setChecked(false);
    };
    return <>
      <div className="kg-tools">
        <a href="#/legal" onClick={e => { if (dirty && !window.confirm("Bỏ thay đổi chưa lưu?")) e.preventDefault(); }}><ArrowLeft/> Danh sách tài liệu</a>
        <select aria-label="Lịch sử chỉnh sửa" value={data.revision} onChange={e => {
          if (!dirty || window.confirm("Bỏ thay đổi chưa lưu để mở bản khác?")) location.hash = docPath(data.id) + "/" + e.target.value;
        }}>{data.history.map(h => <option value={h.revision} key={h.revision}>Bản {h.sequence} · {when(h.created_at)} {h.reviewed_at ? "· Đã duyệt" : ""}</option>)}</select>
      </div>
      {historical && <div className="kg-tools"><strong>Đang xem bản {data.sequence}</strong>
        <button className="btn-secondary" disabled={busy} onClick={() => {
          if (window.confirm("Tạo bản nháp từ nội dung này? Các bản đã lưu vẫn được giữ.")) void run(async () => {
            await api.edit(data.id, {revision:data.history[0].revision, content});
            location.hash = docPath(data.id);
          });
        }}>Khôi phục thành bản nháp</button></div>}
      {old && <details><summary>Đối chiếu với bản {previous?.sequence}</summary>{changes(old,content)}</details>}
      <div className="kg-columns">
        <section className="shell-card kg-page">
          <div className="kg-tools"><h3>Bản gốc · Trang {page}</h3><button className="btn-secondary" onClick={() => setZoom(!zoom)}>{zoom ? "Vừa trang" : "Phóng to"}</button></div>
          <div className="kg-scroll">
            {image && image.page === page ? <div className={zoom ? "kg-paper zoom" : "kg-paper"}>
              <img src={"data:image/png;base64," + image.data} alt={"Trang gốc " + page} />
              <svg aria-hidden="true" viewBox="0 0 100 100" preserveAspectRatio="none">
                <rect x={x*100} y={y*100} width={(r-x)*100} height={(b-y)*100} />
              </svg>
            </div> : "Đang mở trang…"}
          </div>
        </section>
        <section className="shell-card kg-edit">
          <div className="kg-tools">
            <button className="btn-secondary" aria-label="Mục trước" disabled={!index} onClick={() => setIndex(index-1)}><ArrowLeft/></button>
            <select aria-label="Chọn mục" value={index} onChange={e => setIndex(Number(e.target.value))}>
              {content.units.map((u,i) => <option value={i} key={i}>{i+1}. {u.location} · tr. {u.page}</option>)}
            </select>
            <button className="btn-secondary" aria-label="Mục tiếp" disabled={index+1 === content.units.length} onClick={() => setIndex(index+1)}><ArrowRight/></button>
          </div>
          <fieldset disabled={historical || busy}>
            <label>Tên mục<input value={selected.location} onChange={e => change({location:e.target.value})}/></label>
            <label>Nội dung trích xuất<textarea aria-label="Nội dung trích xuất" rows={7} value={selected.text} onChange={e => change({text:e.target.value})}/></label>
            {old && old.units[index].text !== selected.text && <details open><summary>Nội dung bản trước</summary><p>{old.units[index].text}</p></details>}
            <h3>Thông tin văn bản</h3>
            <div className="kg-fields">{(Object.keys(fields) as (keyof typeof fields)[]).map(k => {
              const date = k === "issued" || k.startsWith("effective");
              return <label key={k}>{fields[k]}<input type={date ? "date" : "text"} value={content[k] ?? ""} onChange={e => update({[k]:date && !e.target.value ? null : e.target.value})}/>
                {old && old[k] && old[k] !== content[k] && <small>Trước đây · {old[k]}</small>}</label>;
            })}</div>
            <details open={links.length > 0}><summary>Văn bản liên quan ({links.length})</summary>
            {links.map((link,i) => {
              const modify = (patch: Partial<Link>) => update({relations:links.map((l,n) => i===n ? {...l,...patch} : l)});
              return <div key={i} className="kg-link">
                <select aria-label="Mục dẫn nguồn" value={link.source} onChange={e => modify({source:Number(e.target.value)})}>{content.units.map((u,n) => <option key={n} value={n}>{u.location} · tr. {u.page}</option>)}</select>
                <select aria-label="Quan hệ" value={link.label} onChange={e => modify({label:e.target.value as Link["label"]})}>{["Dẫn chiếu","Căn cứ","Sửa đổi","Thay thế","Ban hành kèm theo"].map(l => <option key={l}>{l}</option>)}</select>
                <select aria-label="Văn bản đích" value={link.target} onChange={e => modify({target:e.target.value})}>{others.map(d => <option key={d.id} value={d.id}>{d.number} · {d.title || "Chưa đặt tên"}</option>)}</select>
                <button className="btn-secondary" onClick={() => update({relations: links.filter((_,n) => i!==n)})}>Bỏ liên kết</button>
              </div>;
            })}
            {others.length ? <button className="btn-secondary" onClick={() => update({relations:[...links,{label:"Dẫn chiếu",source:index,target:others[0].id}]})}>Thêm liên kết từ mục này</button> : <small>Chưa có văn bản khác trong kho.</small>}
            {links.some(l => l.label === "Thay thế") && <p>Thay thế toàn bộ văn bản được chọn kể từ ngày văn bản này có hiệu lực. Chỉ duyệt khi đã kiểm tra đúng phạm vi và ngày áp dụng.</p>}
            {links.some(l => l.label === "Ban hành kèm theo") && <p>Chọn văn bản kèm theo có ngày hiệu lực riêng đã được đối chiếu.</p>}
            {links.some(l => l.label === "Sửa đổi") && <p role="alert">Phần sửa đổi điều khoản chỉ lưu được dưới dạng nháp.</p>}
            </details>
            {!historical && <>
              {(!data.approved || dirty) && <label className="kg-check"><input type="checkbox" checked={checked} onChange={e => setChecked(e.target.checked)}/>Tôi đã đối chiếu với bản gốc và xác nhận có thể chia sẻ nội dung này với mọi tài khoản.</label>}
              <div className="kg-tools">
                <button className="btn-secondary" disabled={!dirty} onClick={() => void run(async () => store(await api.edit(data.id,{revision:data.revision,content})))}>Lưu nháp</button>
                {data.approved && !dirty ? <strong>Đã duyệt</strong> :
                  <button className="btn-primary" disabled={!checked || pending || !library || image?.page !== page || links.some(l => l.label === "Sửa đổi")} onClick={() => {
                    if (!confirmBackup()) return;
                    void run(async () => {
                      const saved = dirty ? await api.edit(data.id,{revision:data.revision,content}) : data;
                      store(saved);
                      store(await api.approve(data.id,saved.revision));
                      await prepare();
                    });
                  }}>Duyệt và chuẩn bị cập nhật</button>}
              </div>
              {pending && <small>Đang chuẩn bị bản cập nhật khác. Bạn có thể lưu nháp và quay lại sau.</small>}
            </>}
          </fieldset>
        </section>
      </div>
    </>;
  }

  const status = (d: Library["documents"][number]) => d.published === d.revision ? "Đã phát hành" : d.reviewed_at ? "Đã duyệt" : "Cần kiểm tra";
  const filtered = docs.filter(d => (!filter || status(d) === filter) && [d.title,d.number,d.issuer].join(" ").toLowerCase().includes(query.toLowerCase().trim()));
  return <div className="shell-page kg"><div className="shell-stack">
    {error && (library ? <p role="alert">{error}</p> :
      <section className="shell-card"><StateView kind="error" title="Chưa mở được kho tài liệu" description={error}
        actions={<button className="btn-secondary" onClick={() => {location.hash="/chat";}}>Về Hỏi đáp</button>} /></section>)}
    {busy && <span role="status">Đang xử lý…</span>}
    {(!library || (id && !doc)) && !error && <span role="status">Đang tải tài liệu…</span>}
    {id && doc && draft && unit && editor(doc,draft,unit)}
    {library && !id && <section className="shell-card">
      <div className="kg-tools"><h2>Tài liệu ({docs.length})</h2>
        {jobs.length > 0 && <button className="btn-secondary" onClick={() => document.getElementById("updates")?.scrollIntoView()}>
          {pending ? "Đang chuẩn bị…" : jobs.some(j => j.available && ["Verified","Approved"].includes(j.state)) ? "Xem bản chờ áp dụng" : "Lịch sử cập nhật"}
        </button>}
        <label className="btn-primary kg-upload"><Upload/>Tải tài liệu<input type="file" aria-label="Tải tài liệu" accept="application/pdf" disabled={busy} onChange={e => {
          const file = e.target.files?.[0]; e.target.value="";
          if (file) void run(async () => { const result = await api.upload(file); location.hash = docPath(result.id); });
        }}/></label>
      </div>
      <small>PDF có lớp chữ · Tối đa 10 MB, 100 trang</small>
      <div className="kg-tools kg-search"><Search/><input type="search" aria-label="Tìm tài liệu" placeholder="Tên, số hiệu hoặc cơ quan ban hành" value={query} onChange={e => setQuery(e.target.value)}/>
        <select aria-label="Lọc trạng thái" value={filter} onChange={e => setFilter(e.target.value)}><option value="">Mọi trạng thái</option>{["Cần kiểm tra","Đã duyệt","Đã phát hành"].map(s => <option key={s}>{s}</option>)}</select>
      </div>
      {!filtered.length && <p>{docs.length ? "Không có tài liệu phù hợp." : "Kho đang trống. Tải một văn bản để bắt đầu đối chiếu."}</p>}
      {filtered.map(d => <a className="kg-row" href={docPath(d.id)} key={d.id}><FileText/><span><strong>{d.title || "Văn bản chưa đặt tên"}</strong>
        <small>{d.number} · Bản {d.sequence} · {when(d.created_at)}{d.published && !d.reviewed_at && " · Có bản đang sử dụng"}</small></span><b>{status(d)}</b><ChevronRight/></a>)}
    </section>}
    {library && !id && docs.length > 0 && <>
      <div className="kg-tools"><h2 id="updates">Cập nhật và khôi phục</h2>
        {!pending && (jobs[0]?.state === "Failed" || docs.some(d => d.reviewed_at && d.published !== d.revision)) &&
          <button className="btn-secondary" disabled={busy} onClick={() => {if (confirmBackup()) void run(() => prepare());}}>Chuẩn bị lại từ bản đã duyệt</button>}
      </div>
      {!jobs.length && <small>Chỉ nội dung đã duyệt và được áp dụng mới dùng cho câu trả lời.</small>}
      {jobs.map(j => {
        const prior = jobs.find(other => other.release_id === j.base)?.revisions ?? {};
        const entries = Object.entries(j.revisions ?? {});
        const unchanged = entries.filter(([key,v]) => prior[key]?.id === v.id);
        return <details className="shell-card kg-job" key={j.release_id} open={working(j) || (j.available && ["Verified","Approved"].includes(j.state))}>
        <summary><strong>{!j.available && ["Verified","Approved"].includes(j.state) ? "Đã thay bằng bản khác" : states[j.state]}</strong> · {when(j.created_at)}</summary>
        {working(j) && <p role="status">Đang kiểm tra nội dung. Bạn có thể rời trang và quay lại sau.</p>}
        {j.errors?.length ? <p role="alert">Không thể hoàn tất. Kiểm tra nguồn, ngày hiệu lực, liên kết và kết nối dịch vụ trước khi thử lại.</p> : null}
        {entries.map(([key,v]) => {
          const base = prior[key];
          if (base?.id === v.id) return null;
          const comparing = comparison?.revision === v.id;
          return <div key={key}>
            <a className="kg-row" href={docPath(key)+"/"+v.id}><FileText/><span>{v.number} · {v.title}
              <small>Bản {v.sequence} · {!base ? "Thêm mới" : "Đã chỉnh sửa"}</small></span><ChevronRight/></a>
            {base && <button className="btn-secondary" disabled={busy} onClick={() => {
              if (comparing) setComparison(undefined);
              else void run(async () => {
                const before = await api.document(key,base.id);
                const after = await api.document(key,v.id);
                setComparison({revision:v.id,before:before.content,after:after.content});
              });
            }}>{comparing ? "Đóng đối chiếu" : "Xem thay đổi"}</button>}
            {comparing && changes(comparison.before,comparison.after)}
          </div>;
        })}
        {unchanged.length > 0 && <details><summary>Giữ nguyên {unchanged.length} văn bản</summary>
          {unchanged.map(([key,v]) => <a className="kg-row" key={key} href={docPath(key)+"/"+v.id}>
            <FileText/><span>{v.number} · {v.title}<small>Bản {v.sequence}</small></span><ChevronRight/></a>)}
        </details>}
        {Object.entries(prior).map(([key,v]) =>
            !j.revisions?.[key] && <p className="kg-warning" key={key}>Không còn trong bản này · {v.number} · {v.title}</p>)}
        {j.available && (j.state==="Verified" || (admin && j.state==="Approved")) &&
          <button className="btn-primary" disabled={busy} onClick={() => {
            if (!window.confirm(admin ? "Áp dụng các thay đổi này cho câu hỏi mới?" : "Xác nhận các thay đổi để quản trị viên áp dụng?")) return;
            void run(async () => {
              if (j.state==="Verified") await api.release(j.release_id,"approveRelease");
              if (admin) await api.release(j.release_id,"activateRelease");
            });
          }}>{admin ? "Áp dụng cập nhật" : "Xác nhận thay đổi"}</button>}
        {admin && j.state==="Retired" && <button className="btn-secondary" disabled={busy || pending} onClick={() => {
          if (!j.available) { if (confirmBackup()) void run(() => prepare(j.release_id)); }
          else if (window.confirm("Quay lại bản ngày " + when(j.created_at) + " cho các câu hỏi mới?")) void run(() => api.release(j.release_id,"rollbackRelease"));
        }}>{j.available ? "Khôi phục ngay" : "Chuẩn bị khôi phục"}</button>}
      </details>;
      })}
    </>}
  </div></div>;
}
