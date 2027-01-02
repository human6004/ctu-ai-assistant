import { useEffect, useId, useLayoutEffect, useRef, useState } from "react";
import { ChevronRight, FileText, Folder, EllipsisVertical, ChevronsDownUp, Plus, Search, ListFilter, X } from "lucide-react";
import { when } from "../app/date";
import { StateView } from "../app/StateView";
import { knowledge, type Content, type Details, type DocumentRow, type Dossier, type Library, type Organization, type Reference, type Summary } from "../transport/knowledge";

type Props = {lib:Library; api:ReturnType<typeof knowledge>; run:(action:()=>Promise<unknown>)=>Promise<void>; busy:boolean};
const progress = { queued: "Đang chờ", reading: "Đang đọc tài liệu", suggesting: "AI đang phân tích", failed: "Cần xử lý" };
const kinds={legal:"Văn bản gốc",procedure:"Quy trình",form:"Biểu mẫu",consolidated:"Bản hợp nhất",reference:"Tham khảo",bundle:"Bộ tài liệu"};
export const labels=["Căn cứ","Dẫn chiếu","Sửa đổi","Bổ sung","Thay thế","Bãi bỏ","Bãi bỏ một phần","Ban hành kèm theo","Hết hiệu lực","Hướng dẫn thi hành"];
// Survey terminology is preserved. Only an editor can propose a supported graph link.
const reviewAs:Record<string,string>={"Hợp nhất":"Dẫn chiếu","Biểu mẫu sử dụng":"Dẫn chiếu","Văn bản gốc của biểu mẫu":"Dẫn chiếu","Ban hành quy trình":"Ban hành kèm theo","Dẫn chiếu điều khoản":"Dẫn chiếu"};
const fold=(s:string)=>s.normalize("NFD").replace(/\p{M}/gu,"").toLowerCase().replaceAll("đ","d").trim();
const split=(s:string)=>s.split("\n").map(t=>t.trim()).filter(Boolean);
const href=(key:string)=>"#/legal/dossiers/"+key;
function entries(lib:Library){
  const rows=new Map((lib.dossiers??[]).map(d=>[d.id,d]));
  for(const d of lib.documents) if(!rows.has(d.id))rows.set(d.id,{university_wide:d.university_wide,id:d.id,title:d.title||d.filename||"Chưa đặt tên",number:d.number,issuer:d.issuer,issued:d.issued??"",kind:d.kind,issued_by:d.issued_by,applies:d.applies??[],pending:false});
  return rows;
}

function choices(orgs:Organization[],omit="",current?:string|null){
  return <><option value="">Chưa chọn</option>{orgs.filter(o=>o.code!==omit&&(o.active!==false||o.code===current)).sort((a,b)=>a.name.localeCompare(b.name,"vi")).map(o=><option key={o.code} value={o.code}>{o.name}{!o.active?" · Đã dừng":!o.reviewed?" · Chưa kiểm tra":""}</option>)}</>;
}

function Applies({orgs,value,change,wide,toggle}:{wide?:boolean;toggle:(wide:boolean)=>void;orgs:Organization[];value:string[];change:(codes:string[])=>void}){
  return <div className="kg-scope"><label className="kg-check"><input type="checkbox" checked={!!wide} onChange={e=>toggle(e.target.checked)}/>Áp dụng toàn đại học</label>{!wide&&<label>Đơn vị áp dụng<select value="" onChange={e=>{if(e.target.value)change([...value,e.target.value])}}>{choices(orgs.filter(o=>!value.includes(o.code)))}</select></label>}
    {value.map(code=><button type="button" key={code} onClick={()=>change(value.filter(x=>x!==code))}>{orgs.find(o=>o.code===code)?.name||code} ×</button>)}</div>
}

function OrganizationForm({unit,orgs,save}:{unit:Organization;orgs:Organization[];save:(unit:Organization)=>void}){
  const [form,set]=useState(unit);
  return <form className="kg-edit kg-unit" onSubmit={e=>{e.preventDefault();save(form)}}>
    <label>Mã ổn định<input required disabled={!!unit.version} pattern="[A-Za-z0-9._\-]+" value={form.code} onChange={e=>set({...form,code:e.target.value})}/></label>
    <label>Tên đơn vị<input required value={form.name} onChange={e=>set({...form,name:e.target.value,reviewed:false})}/></label>
    <label>Đơn vị cha<select value={form.parent??""} onChange={e=>set({...form,parent:e.target.value||null,group:"",reviewed:false})}>{choices(orgs,form.code,form.parent)}</select></label>
    <label>Nhóm hiển thị<input list="kg-groups" value={form.group??""} onChange={e=>set({...form,group:e.target.value})}/></label>
    <datalist id="kg-groups">{[...new Set(orgs.map(o=>o.group).filter(Boolean))].map(g=><option key={g}>{g}</option>)}</datalist>
    <label>Tên cũ, mỗi dòng một tên<textarea defaultValue={form.aliases?.join("\n")} onChange={e=>set({...form,aliases:split(e.target.value),reviewed:false})}/></label>
    <label className="kg-check"><input type="checkbox" checked={!!form.active} onChange={e=>set({...form,active:e.target.checked,successor:null})}/>Đang hoạt động</label>
    {!form.active&&<label>Sáp nhập vào<select value={form.successor??""} onChange={e=>set({...form,successor:e.target.value||null})}>{choices(orgs,form.code,form.successor)}</select></label>}
    <label className="kg-check"><input type="checkbox" checked={!!form.reviewed} onChange={e=>set({...form,reviewed:e.target.checked})}/>Đã xác minh tên và cơ cấu</label>
    <button className="btn-primary">Lưu đơn vị</button>
  </form>
}

function Menu({name,children}:{name:string;children:React.ReactNode}){
  const id=useId();
  const trigger=useRef<HTMLButtonElement>(null);
  const listener=useRef<AbortController|null>(null);
  useEffect(()=>()=>listener.current?.abort(),[]);
  return <><button ref={trigger} className="kg-icon" aria-label={"Thao tác · "+name} popoverTarget={id}><EllipsisVertical/></button>
  <div className="kg-menu" id={id} popover="auto" onToggle={e=>{
    const popup=e.currentTarget;
    const position=()=>{
      const anchor=trigger.current?.getBoundingClientRect();
      if(!anchor)return;
      popup.style.left=Math.max(8,anchor.right-popup.offsetWidth)+"px";
      popup.style.top=Math.max(8,anchor.bottom+popup.offsetHeight+8>innerHeight?anchor.top-popup.offsetHeight-3:anchor.bottom+3)+"px";
    };
    listener.current?.abort();
    if(popup.matches(":popover-open")){
      position();
      const controller=new AbortController();
      window.addEventListener("resize",position,{signal:controller.signal});
      window.addEventListener("scroll",()=>popup.hidePopover(),{capture:true,signal:controller.signal});
      listener.current=controller;
    }
  }} onClick={e=>e.currentTarget.hidePopover()}>{children}</div></>
}

function Dialog({title,close,children}:{title:string;close:()=>void;children:React.ReactNode}){
  const ref=useRef<HTMLDialogElement>(null);
  useLayoutEffect(()=>{ref.current?.showModal()},[]);
  return <dialog ref={ref} aria-label={title} onCancel={close} className="kg-dialog kg-edit">
    <div className="kg-tools"><h3>{title}</h3><button className="kg-icon" aria-label="Đóng" onClick={close}><X/></button></div>{children}
  </dialog>
}

type Action={mode:"add"|"replace"|"move"|"history"|"withdraw"|"discard";row?:Summary;doc?:DocumentRow}
  |{mode:"unit"|"remove";unit:Organization};
const initial={code:"",open:[] as string[],find:"",query:"",filter:"",kind:"",role:"owner",retired:false,limit:40};
type Upload=(files:File[],auto:boolean,owner?:string,dossier?:string)=>Promise<void>;

export function Catalog({lib,api,admin,run,busy,status,sid,upload,uploading}:Props&{
  admin:boolean;sid:string;status:(d:DocumentRow)=>string;upload:Upload;uploading:string
}){
  const key="knowledge-view-"+sid;
  const [view,set]=useState<typeof initial>(()=>JSON.parse(sessionStorage.getItem(key)??"null")??initial);
  const [filters,showFilters]=useState(false),[action,act]=useState<Action>(),[blank,setBlank]=useState(false);
  const [fileLabel,setFileLabel]=useState("");
  const [picked,pick]=useState<Summary[]>([]);
  const treeRef=useRef<HTMLDivElement>(null),listRef=useRef<HTMLDivElement>(null);
  const {open,find,query,filter,kind,role,retired,limit}=view;
  const orgs=(lib.organizations??[]).filter(o=>retired||o.active!==false);
  const byCode=new Map(lib.organizations?.map(o=>[o.code,o]));
  const org=orgs.find(o=>o.code===view.code),code=org?.code??"";
  const patch=(next:Partial<typeof initial>)=>{if(Object.keys(next).some(k=>k!=="open"&&k!=="limit"))pick([]);set(v=>({...v,...next}))};
  useEffect(()=>{sessionStorage.setItem(key,JSON.stringify(view))},[key,view]);
  useLayoutEffect(()=>{
    if(treeRef.current)treeRef.current.scrollTop=Number(sessionStorage.getItem(key+"-tree"));
    if(listRef.current)listRef.current.scrollTop=Number(sessionStorage.getItem(key+"-docs"));
  },[key]);
  function select(code:string){
    patch({code,limit:40});
    listRef.current?.scrollTo(0,0);
  }
  const docs=new Map(lib.documents.map(d=>[d.id,d]));
  const rows=entries(lib);
  const counts=new Map<string,number>();
  const today=new Date().toLocaleDateString("sv-SE");
  const list=[...rows.values()].map(r=>{
    const doc=docs.get(r.id);
    if(r.owner&&!r.withdrawn)counts.set(r.owner,(counts.get(r.owner)??0)+1);
    const state=r.withdrawn?"Ngừng sử dụng":doc?status(doc):"Chưa có tệp";
    const due=!!r.pending||!r.review||r.review<=today||!!doc&&!doc.reviewed_at;
    const scope=r.university_wide||r.applies?.length?r:doc;
    return {r,doc,state,due,scope}
  }).filter(({r,doc,state,due,scope})=>
    (!code||(role==="issued"?(r.issued_by||doc?.issued_by)===code:role==="scope"?scope?.university_wide||scope?.applies?.includes(code):r.owner===code))&&
    (r.withdrawn?filter===state:!filter||(filter==="review"?due:state===filter))&&(!kind||r.kind===kind)&&
    fold([r.external,r.number,r.title,r.issuer,doc?.title,doc?.number,doc?.filename].join(" ")).includes(fold(query)))
    .sort((a,b)=>(b.doc?.created_at??"").localeCompare(a.doc?.created_at??""));
  const visible=new Set<string>(),needle=fold(find);
  for(const o of orgs){
    if(needle&&!fold([o.name,o.code,...o.aliases??[]].join(" ")).includes(needle))continue;
    let at:Organization|undefined=o;
    while(at&&!visible.has(at.code)){visible.add(at.code);at=byCode.get(at.parent??"")}
  }
  const children=new Map<string,Organization[]>();
  for(const o of orgs)if(visible.has(o.code)){
    const parent=o.parent??"";
    if(!children.has(parent))children.set(parent,[]);
    children.get(parent)!.push(o);
  }
  function branch(path:string,name:string,items:Organization[],unit?:Organization):React.ReactNode{
    const expanded=items.length>0&&(!!needle||open.includes(path));
    const toggle=()=>patch({open:expanded?open.filter(k=>k!==path&&!k.startsWith(path+"/")):[...open,path]});
    return <div key={path}>
      <div className="kg-branch" data-selected={unit?.code===code}>
        {items.length?<button className="kg-icon" aria-expanded={expanded} aria-label={(expanded?"Thu gọn ":"Mở ")+name} disabled={!!needle} onClick={toggle}><ChevronRight/></button>:<i/>}
        {unit?<><button className="kg-name" title={name} aria-pressed={code===unit.code} onClick={()=>select(unit.code)}>{name}{!unit.active&&" (đã dừng)"}</button>
          <span title="Số tài liệu quản lý">{counts.get(unit.code)??0}</span>
          {admin&&<Menu name={name}>
            {unit.active&&<button onClick={()=>act({mode:"unit",unit:{code:"",name:"",parent:unit.code,active:true}})}>Thêm đơn vị con</button>}
            <button onClick={()=>act({mode:"unit",unit})}>Chỉnh sửa và xác minh</button>
            <button onClick={()=>act({mode:"unit",unit:{...unit,active:!unit.active,successor:null}})}>{unit.active?"Ngừng hoạt động":"Hoạt động lại"}</button>
            <button className="kg-danger" onClick={()=>act({mode:"remove",unit})}>Xóa đơn vị</button>
          </Menu>}</>:<button className="kg-group" disabled={!!needle} onClick={toggle}><Folder/>{name}</button>}
      </div>
      {expanded&&<div className="kg-children">{unit?tree(items,path):items.map(o=>node(o,path))}</div>}
    </div>
  }
  function node(o:Organization,path:string):React.ReactNode{
    return branch(path+"/"+o.code,o.name,children.get(o.code)??[],o)
  }
  function tree(items:Organization[],path:string):React.ReactNode{
    const groups=new Map<string,Organization[]>();
    for(const item of items){
      const group=item.parent?item.group?.trim()||"":"";
      if(!groups.has(group))groups.set(group,[]);
      groups.get(group)!.push(item);
    }
    return [...groups].sort(([a],[b])=>a.localeCompare(b,"vi")).map(([name,units])=>name?branch(path+"/@"+encodeURIComponent(name),name,units):units.map(o=>node(o,path)))
  }
  const close=()=>{act(undefined);setBlank(false);setFileLabel("")};
  const submit=(fn:()=>Promise<unknown>)=>{close();void run(fn)};
  const row=action&&"row" in action?action.row:undefined;
  const doc=action&&"doc" in action?action.doc:undefined;
  async function withdraw(r:Summary){
    const h=(await api.dossier(r.id,AbortSignal.timeout(15000))).history[0];
    if((h?.version??0)!==(r.version??0))throw Error("Hồ sơ đã thay đổi. Hãy tải lại.");
    const base=h?{...h.data,version:h.version,external:h.external}:{title:r.title,kind:r.kind,number:r.number,issuer:r.issuer,issued:r.issued,issued_by:r.issued_by,applies:r.applies,university_wide:r.university_wide};
    await api.save({...base,id:r.id,withdrawn:!r.withdrawn})
  }
  const scoped=role!=="owner"&&org,filtered=filter||kind||scoped||retired;
  return <section className="shell-card kg-catalog">
    <aside>
      <div className="kg-bar"><h3>Đơn vị</h3>
        <button className="kg-icon" title="Thu gọn tất cả" aria-label="Thu gọn tất cả" onClick={()=>patch({open:[],find:""})}><ChevronsDownUp/></button>
        {admin&&<button className="kg-icon" title="Thêm đơn vị" aria-label="Thêm đơn vị" onClick={()=>act({mode:"unit",unit:{name:"",code:"",active:true,parent:code||null}})}><Plus/></button>}
      </div>
      <label className="kg-find"><Search/><input type="search" aria-label="Tìm đơn vị" placeholder="Tìm đơn vị, tên cũ" value={find} onChange={e=>patch({find:e.target.value})}/></label>
      <div className="kg-tree" ref={treeRef} onScroll={e=>sessionStorage.setItem(key+"-tree",String(e.currentTarget.scrollTop))}>
        <button className="kg-all" aria-pressed={!code} onClick={()=>select("")}>Tất cả đơn vị</button>
        {tree(children.get("")??[],"")}
        {!visible.size&&<small>{find?"Không tìm thấy đơn vị.":"Chưa có đơn vị."}</small>}
      </div>
    </aside>
    <div className="kg-list">
      <div className="kg-bar"><h3 title={org?.name}>{org?.name??"Tất cả tài liệu"}</h3><span>{list.length}</span>
        <button className="btn-primary" disabled={busy} onClick={()=>act({mode:"add"})}><Plus/>Thêm tài liệu</button>
      </div>
      <div className="kg-bar"><label className="kg-find"><Search/><input type="search" aria-label="Tìm tài liệu" placeholder="Tìm theo tên, số hiệu, cơ quan ban hành" value={query} onChange={e=>patch({query:e.target.value,limit:40})}/></label>
        <button className="btn-secondary" aria-expanded={filters} onClick={()=>showFilters(!filters)}><ListFilter/>Bộ lọc{filtered?" •":""}</button></div>
      {filters&&<div className="kg-options">
        <select aria-label="Vai trò đơn vị" disabled={!org} value={role} onChange={e=>patch({role:e.target.value})}><option value="owner">Đơn vị quản lý</option><option value="scope">Áp dụng tại đây</option><option value="issued">Đơn vị ban hành</option></select>
        <select aria-label="Lọc loại" value={kind} onChange={e=>patch({kind:e.target.value})}><option value="">Mọi loại</option>{Object.entries(kinds).map(([k,v])=><option key={k} value={k}>{v}</option>)}</select>
        <select aria-label="Lọc trạng thái" value={filter} onChange={e=>patch({filter:e.target.value})}><option value="">Mọi trạng thái hiện hành</option><option value="review">Cần rà soát</option>{["Chưa có tệp","Chờ phân tích","Cần kiểm tra","Còn mục tạm giữ","Chờ dựng đồ thị","Chờ xác nhận","Chờ áp dụng","Cần dựng lại","Đã phát hành","Ngừng sử dụng"].map(s=><option key={s}>{s}</option>)}</select>
        <label className="kg-check"><input type="checkbox" checked={retired} onChange={e=>patch({retired:e.target.checked,code:org?.active?code:""})}/>Hiện đơn vị đã dừng</label>
        <button onClick={()=>patch({filter:"",role:"owner",query:"",kind:"",retired:false})}>Xóa bộ lọc</button>
      </div>}
      {picked.length>0&&<div className="kg-bar kg-pick"><strong>Đã chọn {picked.length}{picked.length>=300&&" (tối đa)"}</strong>
        <button className="btn-secondary" disabled={busy} onClick={()=>act({mode:"move"})}>Chuyển đơn vị</button>
        <button className="kg-icon" aria-label="Bỏ chọn" onClick={()=>pick([])}><X/></button>
      </div>}
      <div className="kg-results" ref={listRef} onScroll={e=>sessionStorage.setItem(key+"-docs",String(e.currentTarget.scrollTop))}>
        {uploading&&<p role="status">{uploading}</p>}
        {lib.imports.map(f=><div className="kg-row" key={f.id}><span>{f.name}<small>{f.note}</small></span><b>{progress[f.state]}</b>
          {f.state==="failed"&&<button className="btn-secondary" disabled={busy} onClick={()=>void run(()=>api.retry(f.id))}>Thử lại</button>}
          <button className="btn-secondary" disabled={busy} onClick={()=>{if(window.confirm("Dừng xử lý và bỏ tệp chưa nhập? Các bản đã lưu vẫn được giữ."))void run(()=>api.cancel(f.id))}}>Hủy xử lý</button></div>)}
        {!list.length&&<StateView compact kind="empty" title={rows.size?"Không có tài liệu phù hợp.":"Kho đang trống. Thêm tài liệu để bắt đầu."}/>}
        {list.slice(0,limit).map(({r,doc,state,scope})=>{
          const link=doc?"#/legal/documents/"+r.id:href(r.id);
          const title=doc?.title||r.title;
          const option=(mode:"move"|"replace"|"withdraw"|"discard"|"history")=>act({mode,row:r,doc});
          return <div className="kg-row" key={r.id}>
            <input type="checkbox" aria-label={"Chọn · "+title} disabled={busy||picked.length>=300&&!picked.some(x=>x.id===r.id)} checked={picked.some(x=>x.id===r.id)} onChange={e=>pick(e.target.checked?[...picked,r]:picked.filter(x=>x.id!==r.id))}/>
            <a href={link}><FileText/><span><strong title={title}>{title}</strong>
              <small>{[doc?.number||r.number,r.kind&&kinds[r.kind],byCode.get(r.owner??"")?.name||"Chưa giao đơn vị",scope?.university_wide&&"Toàn đại học",doc?.published&&doc.published!==doc.revision&&"Bản cũ đang sử dụng"].filter(Boolean).join(" · ")}</small></span></a>
            <b data-state={state}>{state}</b>
            <Menu name={title}>{doc&&<a href={link}>Xem và biên tập</a>}<a href={href(r.id)}>Chỉnh sửa hồ sơ</a>
              <button onClick={()=>option("replace")}>{doc?"Thay tệp gốc":"Bổ sung tệp gốc"}</button>
              <button onClick={()=>option("move")}>Chuyển đơn vị quản lý</button>
              <button onClick={()=>option("history")}>Xem lịch sử</button>
              <button onClick={()=>option("withdraw")}>{r.withdrawn?"Sử dụng lại":"Ngừng sử dụng"}</button>
              {!doc?.pinned&&<button className="kg-danger" onClick={()=>option("discard")}>Xóa bản nháp</button>}
            </Menu></div>
        })}
        {list.length>limit&&<button className="btn-secondary" onClick={()=>patch({limit:limit+40})}>Xem thêm tài liệu</button>}
      </div>
    </div>
    {action?.mode==="unit"&&<Dialog title={action.unit.version?"Chỉnh sửa đơn vị":"Thêm đơn vị"} close={close}>
      <OrganizationForm orgs={orgs} unit={action.unit} save={unit=>submit(async()=>{await api.organize(unit);if(!unit.active&&code===unit.code)select("")})}/></Dialog>}
    {(action?.mode==="add"||action?.mode==="replace"||action?.mode==="move")&&<Dialog close={close} title={action.mode==="move"?"Chuyển đơn vị quản lý":row?doc?"Thay tệp gốc":"Bổ sung tệp gốc":"Thêm tài liệu"}>
      <form className="kg-unit" onSubmit={e=>{
        e.preventDefault();
        const data=new FormData(e.currentTarget);
        const owner=String(data.get("owner")||"");
        if(action.mode==="move")submit(async()=>{
          const selected=row?[row]:picked;
          const versions=Object.fromEntries(selected.map(item=>[item.id,item.version??0]));
          const failed=new Set(await api.move({owner:owner||null,versions}));
          pick([]);
          if(failed.size){
            const names=(skipped:boolean)=>selected.filter(item=>failed.has(item.id)===skipped)
              .map(item=>docs.get(item.id)?.title||item.title).join(" · ");
            throw Error("Đã chuyển "+(selected.length-failed.size)+"/"+selected.length+" · "+(names(false)||"Không có")+
              "\nChưa chuyển do hồ sơ đã thay đổi hoặc bị xóa · "+names(true)+". Kiểm tra lại trước khi chọn lại.");
          }
        });
        else if(blank)submit(async()=>{location.hash=href(await api.save({title:String(data.get("title")),owner:owner||null}))});
        else submit(()=>upload(data.getAll("file") as File[],data.get("auto")==="auto",owner||undefined,row?.id));
      }}>
        {row?<p>{row.title}</p>:action.mode==="move"?<p>Chuyển {picked.length} tài liệu. Phạm vi áp dụng giữ nguyên.</p>:<div className="kg-tabs"><button type="button" aria-pressed={!blank} onClick={()=>setBlank(false)}>Tải tệp</button><button type="button" aria-pressed={blank} onClick={()=>{setBlank(true);setFileLabel("")}}>Tạo hồ sơ</button></div>}
        {action.mode!=="replace"&&<label>Đơn vị quản lý<select name="owner" defaultValue={row?row.owner??"":org?.active?code:""}>{choices(orgs)}</select></label>}
        {blank?<label>Tên hồ sơ<input name="title" required maxLength={500}/></label>:action.mode!=="move"&&<>
          <label className="kg-upload kg-picker">
            <span>{row?"Chọn tệp mới":"Chọn tệp"}</span>
            <output>{fileLabel||"Chưa chọn tệp"}</output>
            <input name="file" required type="file" aria-label="Tải tài liệu" multiple={!row}
              accept={row?".pdf,.docx,.png,.jpg,.jpeg,.json":".pdf,.docx,.png,.jpg,.jpeg,.md,.json"}
              onChange={e=>{
                const files=e.target.files;
                setFileLabel(files&&files.length>1?files.length+" tệp đã chọn":files?.[0]?.name??"")
              }}/>
          </label>
          <small>PDF, DOCX, PNG, JPEG · 20 MB, 100 trang mỗi tệp. Gói JSON tối đa 32 MB.{!row&&" Có thể gửi kèm Markdown cùng tên."}{doc&&" Bản mới cần được duyệt lại. Lịch sử vẫn được giữ."}</small>
          <label>Xử lý sau khi tải<select name="auto" aria-label="Cách nhập tài liệu"><option value="review">Kiểm tra nội dung trước</option><option value="auto">Tự động phân tích bằng AI</option></select></label>
        </>}
        <button className="btn-primary">{blank?"Lưu và mở hồ sơ":action.mode==="move"?"Lưu thay đổi":"Tải lên"}</button>
      </form>
    </Dialog>}
    {action?.mode==="history"&&row&&<Dialog close={close} title="Lịch sử tài liệu"><History api={api} row={row} doc={doc}/></Dialog>}
    {(action?.mode==="discard"||action?.mode==="remove"||action?.mode==="withdraw")&&<Dialog close={close} title={action.mode==="remove"?"Xóa đơn vị?":action.mode==="discard"?"Xóa bản nháp?":row?.withdrawn?"Sử dụng lại?":"Ngừng sử dụng?"}>
      <p>{"unit" in action?action.unit.name:row?.title}</p>
      <p>{action.mode==="withdraw"?"Thay đổi áp dụng cho lần dựng tiếp theo. Lịch sử vẫn được giữ.":"Thao tác này xóa dữ liệu và lịch sử liên quan, không thể hoàn tác."}</p>
      <div className="kg-tools"><button className="btn-secondary" onClick={close}>Quay lại</button>
        <button className={action.mode==="withdraw"?"btn-primary":"btn-primary kg-delete"} onClick={()=>submit(async()=>{
          if(action.mode==="remove"){await api.remove(action.unit);if(code===action.unit.code)select("")}
          else if(row&&action.mode==="discard")await api.discard(row.id,row.version??0,doc?.revision);
          else if(row)await withdraw(row)
        })}>{action.mode==="withdraw"?"Xác nhận":"Xóa"}</button>
      </div></Dialog>}
  </section>
}

function History({api,row,doc}:{api:Props["api"];row:Summary;doc?:DocumentRow}){
  const {data,error}=useDetail(api,row.id);
  const [versions,set]=useState<import("../transport/knowledge").Edition["history"]>([]),[problem,fail]=useState("");
  useEffect(()=>{
    if(!doc)return;
    const req=new AbortController();
    api.document(row.id,undefined,req.signal).then(d=>set(d.history)).catch(e=>{if(!req.signal.aborted)fail(e.message)});
    return ()=>req.abort()
  },[api,doc,row.id]);
  return <>{(problem||error)&&<p role="alert">{problem||error}</p>}
    {versions.map(v=><a key={v.revision} className="kg-row" href={"#/legal/documents/"+row.id+"/"+v.revision}>Bản {v.sequence} · {when(v.created_at)} {v.reviewed_at&&"· Đã duyệt"}</a>)}
    <a className="kg-row" href={href(row.id)}>Hồ sơ và nguồn · {data?.history.length??0} lần lưu</a></>
}

function useDetail(api:Props["api"],id:string){
  const [data,set]=useState<Details>(),[error,fail]=useState("");
  useEffect(()=>{
    const req=new AbortController();
    api.dossier(id,req.signal).then(d=>{if(!req.signal.aborted)set(d)}).catch(e=>{if(!req.signal.aborted)fail(e.message)});
    return ()=>req.abort()
  },[api,id]);
  return {data,error}
}

function Related({lib,data}:{lib:Library;data:Details}){
  const rows=entries(lib);
  const inbound=new Set(data.incoming.map(x=>x.id));
  const indirect=data.impact??[];
  const affected=new Set(indirect.map(x=>x.id));
  const names=(ids:Set<string>)=>{
    const codes=new Set([...ids].flatMap(id=>{const d=rows.get(id);return [d?.owner,d?.issued_by,...d?.applies??[]]}));
    const units=lib.organizations.filter(x=>codes.has(x.code));
    return units.length>0&&<p>Đơn vị liên quan · {units.map(x=>x.name).join(", ")}</p>
  };
  return <>{indirect.length>0&&<details className="kg-related"><summary>Rà soát tác động · {affected.size} hồ sơ khác · {indirect.length} liên kết đến văn bản bị thay đổi</summary>
    <small>Gồm cả quan hệ chờ đối chiếu. Kiểm tra chuyển tiếp và điều khoản liên quan trước khi kết luận.</small>
    {names(affected)}
    {[...affected].map(id=><div className="kg-ref" key={id}><a target="_blank" rel="noreferrer" href={href(id)}>{rows.get(id)?.title}</a>
      <small>{indirect.filter(x=>x.id===id).map(({link})=>[link.label,rows.get(link.target??"")?.number,link.location].filter(Boolean).join(" · ")).join("\n")}</small></div>)}
  </details>}
  <details className="kg-related"><summary>Ảnh hưởng · {inbound.size} hồ sơ dẫn đến · {data.incoming.length} liên kết</summary>
    <small>Rà soát từng căn cứ, biểu mẫu và điều khoản chuyển tiếp. Hiệu lực của các hồ sơ này không tự thay đổi.</small>
    {names(inbound)}
    {data.incoming.map(({id,link},i)=>{
      const r=rows.get(id);
      return <div className="kg-ref" key={i}><a target="_blank" rel="noreferrer" href={href(id)}>{r?.number} {r?.title}</a>
        <small>{r?.kind&&kinds[r.kind]} · {link.label} · {link.location} · {link.checked?"Đã đối chiếu":"Chờ kiểm tra"}{link.evidence&&"\n"+link.evidence}</small>
        {link.url&&<a href={link.url} target="_blank" rel="noreferrer">Mở bằng chứng</a>}</div>
    })}
  </details></>
}

function ReferenceForm({link,rows,change,remove}:{link:Reference;rows:Map<string,Summary>;change:(l:Reference)=>void;remove:()=>void}){
  const [initiallyOpen]=useState(!link.target&&!link.number);
  const [query,setQuery]=useState(link.number||rows.get(link.target??"")?.number||"");
  const targets=[...rows.values()].filter(r=>fold([r.external,r.number,r.title,r.issuer,r.issued].join(" ")).includes(fold(query)));
  const target=rows.get(link.target??"");
  const patch=(p:Partial<Reference>)=>change({...link,checked:false,...p});
  return <details className="kg-ref" open={initiallyOpen}><summary>{link.checked?"Đã đối chiếu":"Chờ kiểm tra"} · {link.label} · {target?.number||link.number||"Chưa có đích"} {target?.title}</summary>
    {target&&<a href={href(target.id)} target="_blank" rel="noreferrer">Mở hồ sơ đích ↗</a>}
    <div className="kg-fields">
      <label>Quan hệ<input list="ref-labels" required value={link.label} onChange={e=>patch({label:e.target.value})}/></label>
      <label>Điều khoản, trang<input value={link.location??""} onChange={e=>patch({location:e.target.value})}/></label>
      <label>Số hiệu chờ đối chiếu<input value={link.number??""} onChange={e=>{setQuery(e.target.value);patch({number:e.target.value,target:null})}}/></label>
      <label>Tìm theo tên, số hiệu, mã nguồn<input type="search" value={query} onChange={e=>setQuery(e.target.value)}/></label>
      <label className="kg-wide">Đích · {targets.length} kết quả{targets.length>40?" · Hiện 40, nhập thêm để thu hẹp":""}
        <select value={link.target??""} onChange={e=>patch({target:e.target.value||null})}><option value="">Chưa xác định</option>
          {[...new Set([...(target?[target]:[]),...targets.slice(0,40)])].map(r=><option key={r.id} value={r.id}>{[r.number,r.kind&&kinds[r.kind],r.issued,r.issuer,r.title].filter(Boolean).join(" · ")}</option>)}
        </select></label>
      <label className="kg-wide">Đoạn làm căn cứ<textarea value={link.evidence??""} onChange={e=>patch({evidence:e.target.value})}/></label>
      <label className="kg-wide">URL bằng chứng<input type="url" value={link.url??""} onChange={e=>patch({url:e.target.value||null})}/></label>
    </div>
    <div className="kg-tools">{link.url&&/^https?:\/\//i.test(link.url)&&<a href={link.url} target="_blank" rel="noreferrer">Mở nguồn ↗</a>}
    <label className="kg-check"><input type="checkbox" checked={!!link.checked} disabled={!target||!(link.evidence||link.url)} onChange={e=>patch({checked:e.target.checked})}/>Đã đối chiếu hồ sơ</label>
    <button type="button" className="btn-secondary" onClick={remove}>Bỏ liên kết</button></div>
  </details>
}

export function DossierPage({lib,api,id,busy,run}:Props&{id:string}){
  const {data,error}=useDetail(api,id);
  const [draft,set]=useState<Dossier>();
  const rows=entries(lib),doc=lib.documents.find(d=>d.id===id),orgs=lib.organizations;
  rows.delete(id);
  if(error)return <p role="alert">{error}</p>;
  if(!data)return <p>Đang mở hồ sơ…</p>;
  const latest=data?.history[0];
  const d:Dossier=draft??(latest?{...latest.data,external:latest.external,id,version:latest.version}:{id:doc?.id,title:doc?.title||doc?.filename||"",number:doc?.number||"",issuer:doc?.issuer||"",issued:doc?.issued??"",kind:doc?.kind,issued_by:doc?.issued_by,university_wide:doc?.university_wide,applies:doc?.applies??[]});
  const patch=(p:Partial<Dossier>)=>set({...d,...p});
  const links=d.links??[];
  const repeated=(d.hashes?.length??0)!==new Set(d.hashes).size;
  return <section className="shell-card kg-edit kg-dossier">
    <div className="kg-tools"><a href="#/legal">← Tài liệu</a>{doc&&<a href={"#/legal/documents/"+id}>Biên tập bản {doc.sequence} ↗</a>}
      <label className="kg-upload btn-secondary">{doc?"Cập nhật bản gốc":"Bổ sung tệp gốc"}<input aria-label="Bổ sung tệp gốc" disabled={busy||!!draft} type="file" accept=".pdf,.png,.jpg,.jpeg,.docx,.json" onChange={e=>{const file=e.target.files?.[0];if(file)void run(async()=>{await api.upload(file,undefined,false,id);location.hash="/legal"})}}/></label></div>
    <h2>{d.title}</h2>
    <small>{[d.external,latest&&"Bản "+latest.version,doc?"Đã có tệp":"Chưa có tệp",d.withdrawn&&"Ngừng sử dụng"].filter(Boolean).join(" · ")} · Hồ sơ dùng để rà soát. Chỉ bản trích đã duyệt mới được dựng đồ thị.</small>
    {data&&<Related lib={lib} data={data}/>}
    <form onSubmit={e=>{e.preventDefault();void run(async()=>{await api.save(d);location.reload()})}}>
      <fieldset disabled={busy}>
        <label>Tên hồ sơ<input required maxLength={500} value={d.title} onChange={e=>patch({title:e.target.value})}/></label>
        <div className="kg-fields">
          <label>Số hiệu<input value={d.number??""} onChange={e=>patch({number:e.target.value})}/></label>
          <label>Loại hồ sơ<select value={d.kind??"legal"} onChange={e=>patch({kind:e.target.value as Dossier["kind"]})}>{Object.entries(kinds).map(([k,v])=><option value={k} key={k}>{v}</option>)}</select></label>
          <label>Ngày hoặc năm ban hành<input value={d.issued??""} onChange={e=>patch({issued:e.target.value})}/></label>
          <label>Cơ quan ban hành<input value={d.issuer??""} onChange={e=>patch({issuer:e.target.value})}/></label>
          <label>Đơn vị ban hành<select value={d.issued_by??""} onChange={e=>patch({issued_by:e.target.value||null})}>{choices(orgs,"",d.issued_by)}</select></label>
          <label>Phụ trách cập nhật<select value={d.owner??""} onChange={e=>patch({owner:e.target.value||null})}>{choices(orgs,"",d.owner)}</select></label>
          <Applies orgs={orgs} wide={d.university_wide} toggle={university_wide=>patch({university_wide,applies:[]})} value={d.applies??[]} change={applies=>patch({applies})}/>
          <label>Đối tượng áp dụng<input value={d.audience??""} onChange={e=>patch({audience:e.target.value})}/></label>
        </div>
        <details><summary>Nguồn công bố · {d.urls?.length??0} URL {repeated&&" · Có tệp trùng mã băm"}</summary>
          <small>{d.sources?.join("\n")}</small>
          {d.urls?.map((url,i)=>/^https?:\/\//i.test(url)&&<a className="kg-source" key={i} href={url} target="_blank" rel="noreferrer">{url}</a>)}
          <label>URL thu thập, mỗi dòng một địa chỉ<textarea rows={4} defaultValue={d.urls?.join("\n")} onChange={e=>patch({urls:split(e.target.value)})}/></label>
        </details>
        <div><h3>Liên kết từ hồ sơ ({links.length})</h3><small>Đối chiếu số hiệu, loại, ngày, cơ quan và nội dung. Liên kết pháp lý cần được xác nhận riêng ở bản trích.</small>
          <datalist id="ref-labels">{[...labels,"Hợp nhất","Chuyển tiếp","Ban hành quy trình","Biểu mẫu sử dụng","Văn bản gốc của biểu mẫu"].map(l=><option key={l}>{l}</option>)}</datalist>
          {links.map((link,i)=><ReferenceForm key={link.external||i} link={link} rows={rows} change={next=>patch({links:links.map((l,n)=>i===n?next:l)})} remove={()=>patch({links:links.filter((_,n)=>n!==i)})}/>)}
          <button className="btn-secondary" type="button" onClick={()=>patch({links:[...links,{label:"Dẫn chiếu"}]})}>Thêm liên kết</button>
        </div>
        <label>Ghi chú rà soát<textarea value={d.note??""} rows={4} onChange={e=>patch({note:e.target.value})}/></label>
        <div className="kg-tools"><label>Rà soát lại vào<input type="date" value={d.review??""} onChange={e=>patch({review:e.target.value||null})}/></label>
          <label className="kg-check"><input type="checkbox" checked={!!d.withdrawn} onChange={e=>patch({withdrawn:e.target.checked})}/>Ngừng sử dụng từ lần dựng tiếp theo</label>
          <button className="btn-primary">Lưu hồ sơ</button></div>
      </fieldset>
    </form>
    {data&&data.history.length>1&&<details><summary>Lịch sử hồ sơ</summary>{data.history.map(h=><div className="kg-ref" key={h.version}><strong>Bản {h.version} · {when(h.saved)} · {h.data.title}</strong><small>{h.data.note}{"\n"}{h.data.urls?.join("\n")}</small>
      <button className="btn-secondary" onClick={()=>void run(async()=>{await api.save({...d,...h.data});location.reload()})}>Khôi phục thành bản mới</button></div>)}</details>}
  </section>
}

export function Scope({lib,api,id,content,update,index}:Pick<Props,"lib"|"api">&{id:string;content:Content;update:(c:Partial<Content>)=>void;index:number}){
  const {data,error}=useDetail(api,id);
  const info=data?.history[0]?.data,orgs=lib.organizations??[],rows=entries(lib);
  const hints=orgs.filter(o=>[o.name,...o.aliases??[]].some(name=>fold(content.scope_hint??"").includes(fold(name))));
  const add=(label:string,target:string,source:number,n?:number)=>update({relations:[...content.relations??[],{source,target,label:label as NonNullable<Content["relations"]>[number]["label"]}],pending:content.pending?.filter((_,i)=>i!==n)});
  return <>
    <details><summary>Phạm vi và đối tượng · {content.university_wide?"Toàn đại học":(content.applies?.length??0)+" đơn vị"}</summary>
      <small>Áp dụng cho các mục được duyệt. Không tự mở rộng xuống cấp dưới.</small>
      {(content.scope_hint||content.audience_hint)&&<p>Gợi ý từ nguồn · {[content.scope_hint,content.audience_hint].filter(Boolean).join(" · ")}{hints.length>0&&"\nĐơn vị có thể khớp · "+hints.map(o=>o.name).join(", ")}</p>}
      {info&&<button type="button" className="btn-secondary" onClick={()=>update({title:content.title||info.title,issuer:content.issuer||info.issuer,number:content.number||info.number,applies:info.applies,university_wide:info.university_wide,issued_by:info.issued_by??"",classification:info.kind})}>Lấy thông tin từ hồ sơ để kiểm tra</button>}
      <label>Loại hồ sơ<select value={content.classification??"legal"} onChange={e=>update({classification:e.target.value as Content["classification"]})}>{Object.entries(kinds).map(([k,v])=><option key={k} value={k}>{v}</option>)}</select></label>
      <label>Đơn vị ban hành<select value={content.issued_by??""} onChange={e=>update({issued_by:e.target.value})}>{choices(orgs,"",content.issued_by)}</select></label>
      <Applies orgs={orgs} wide={content.university_wide} toggle={university_wide=>update({university_wide,applies:[]})} value={content.applies??[]} change={applies=>update({applies})}/>
      <label>Đối tượng theo nghề nghiệp, mỗi dòng một nhóm<textarea key={id} defaultValue={content.subjects?.join("\n")} onChange={e=>update({subjects:split(e.target.value)})}/></label>
      <label>Mục làm căn cứ<select value={content.scope_source??0} onChange={e=>update({scope_source:Number(e.target.value)})}>{content.units.map((u,i)=><option value={i} key={i}>{u.location} · trang {u.page}</option>)}</select></label>
    </details>
    {error&&<p role="alert">{error}</p>}
    {data&&<Related data={data} lib={lib}/>}
    {!!info?.links?.length&&<details><summary>Liên kết hồ sơ ({info.links.length})</summary>{info.links.map((l,i)=>{
      const r=rows.get(l.target??"");
      const label=reviewAs[l.label]??l.label;
      return <div className="kg-ref" key={i}>{r?<a href={href(r.id)} target="_blank" rel="noreferrer">{r.number} · {r.title}</a>:l.number}
        <small>{l.label} · {l.location} · {l.evidence}</small>
        {l.url&&<a href={l.url} target="_blank" rel="noreferrer">Mở nguồn ↗</a>}
        {r&&l.checked&&labels.includes(label)&&lib.documents.some(d=>d.id===r.id&&d.accepted)&&<button className="btn-secondary" onClick={()=>add(label,r.id,index)}>Đối chiếu từ mục này · {label}</button>}</div>
    })}</details>}
    {content.pending?.map((l,n)=>{
      const candidates=lib.documents.filter(d=>d.id!==id&&d.accepted&&d.number===l.number);
      return <div key={n} className="kg-ref"><strong>Chờ đối chiếu · {l.number}</strong><small>{content.units[l.source]?.location} → {l.label} {l.location} · {candidates.length} bản đã duyệt cùng số</small>
        {candidates.map(d=><button className="btn-secondary" key={d.id} onClick={()=>add(l.label,d.id,l.source,n)}>{d.issuer} · {d.title}</button>)}
        <button className="btn-secondary" onClick={()=>update({pending:content.pending?.filter((_,i)=>i!==n)})}>Bỏ gợi ý</button></div>
    })}
  </>
}
