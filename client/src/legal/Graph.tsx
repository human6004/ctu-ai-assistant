import { formatDate, when } from "../app/date";
import { useEffect, useRef, useState } from "react";
import { ArrowLeft, ArrowRight, Maximize2, Minus, Plus, Search } from "lucide-react";
import type { Edge, Job, knowledge, Neighborhood, Schema, Vertex } from "../transport/knowledge";
import "./graph.css";

const names: Record<string,string> = {
  LegalDocument:"Văn bản", LegalUnit:"Mục văn bản", LegalUnitVersion:"Phiên bản mục",
  SourceFragment:"Đoạn nguồn", SourceFile:"Tệp nguồn", Organization:"Cơ quan", LegalEffect:"Tác động pháp lý",
  Subject:"Đối tượng", Function:"Chức năng", Topic:"Chủ đề", TransitionRule:"Quy định chuyển tiếp",
  Procedure:"Quy trình", ProcedureStep:"Bước thực hiện", ExternalReference:"Tham chiếu ngoài", PrecedenceRule:"Quy tắc ưu tiên",
  ISSUED_BY:"Ban hành bởi", APPLIES_TO:"Áp dụng cho", BELONGS_TO:"Trực thuộc", HAS_FUNCTION:"Có chức năng",
  HAS_TOPIC:"Có chủ đề", HAS_PRECEDENCE_RULE:"Có quy tắc", DELEGATED_BY:"Được ủy quyền", COMPLEMENTS:"Bổ trợ",
  HAS_UNIT:"Gồm", HAS_CHILD:"Chứa mục con", HAS_VERSION:"Có phiên bản", PRODUCES:"Tạo ra", TERMINATES:"Kết thúc",
  SOURCED_FROM:"Trích từ", IN_FILE:"Nằm trong", HAS_STEP:"Gồm bước", RESPONSIBLE_FOR:"Phụ trách", BASED_ON:"Căn cứ",
  CITES:"Dẫn chiếu", GUIDES:"Hướng dẫn", HAS_TRANSITION:"Có chuyển tiếp", CONTINUES:"Tiếp tục", CAUSES:"Gây tác động",
  TARGETS:"Tác động đến", PROMULGATES:"Ban hành kèm", EFFECTIVE_BY:"Có hiệu lực theo",
  AMEND:"Sửa đổi",SUPPLEMENT:"Bổ sung",REPLACE:"Thay thế",REPEAL:"Bãi bỏ",UNIT:"Điều khoản",DOCUMENT:"Toàn văn",manual:"Bản trích đã duyệt",
  number:"Số hiệu", title:"Tên văn bản", issuer:"Cơ quan", issued:"Ngày ban hành", effective_from:"Hiệu lực từ",
  effective_to:"Hết hiệu lực", kind:"Loại", name:"Tên", text:"Nội dung", label:"Vị trí", location:"Vị trí",
  page:"Trang", key:"Mã mục", source_label:"Quan hệ", type:"Loại tác động", scope:"Phạm vi", verification_status:"Kiểm chứng",
  sha256:"Mã kiểm tra tệp", method:"Cách trích", before:"Trước ngày", order:"Thứ tự", version:"Phiên bản", dimension:"Nhóm",
  document_number:"Số hiệu đích",document_title:"Tên văn bản đích",reference_text:"Đoạn dẫn chiếu",status:"Trạng thái",
  rule_id:"Mã quy tắc",strategy:"Cách xử lý",description:"Mô tả",topic:"Chủ đề",
};
const title = (n:Vertex) => n.title || names[n.label];
const technical = new Set(["LegalUnitVersion","SourceFragment","SourceFile"]);
function context(n:Vertex) {
  if(n.label==="LegalUnitVersion" && n.since) return "Bản từ "+formatDate(n.since);
  if(n.label==="SourceFragment" && n.page) return (n.owner?"Nguồn "+n.owner:"Đoạn nguồn")+" · tr. "+n.page;
  return n.owner ? "Mục · "+n.owner : names[n.label];
}
const shorten = (s:string,limit:number) => s.length>limit ? s.slice(0,limit-1)+"…" : s;
const caption = (e:Edge) => e.description || names[e.kind];
type Point = {x:number;y:number};
const centerPoint = {x:400,y:260};
const slots = [[0,-1],[1,-1],[1,0],[1,1],[0,1],[-1,1],[-1,0],[-1,-1]];
const layouts = [[],[4],[6,2],[0,3,5],[7,1,3,5],[0,2,3,5,6],[7,1,2,3,5,6],[0,1,2,3,5,6,7],[0,1,2,3,4,5,6,7]];
function Diagram({center,edges,select}:{center:Vertex;edges:Edge[];select:(v:Vertex)=>void}) {
  const [scale,zoom]=useState(1);
  const [pan,setPan]=useState({x:0,y:0});
  const [moved,move]=useState<Record<number,Point>>({});
  const drag=useRef<{start:Point; origin:Point; index:number; moved:boolean} | null>(null);
  const positions=[centerPoint,...edges.map((_,i)=>{
    const [x,y]=slots[layouts[edges.length][i]];
    return {x:400+295*x,y:260+178*y};
  })].map((p,i)=>moved[i]??p);
  const origin=positions[0];
  return <div className="kg-canvas">
    <div className="kg-zoom">
      <button aria-label="Thu nhỏ" onClick={()=>zoom(Math.max(.6,scale-.2))}><Minus/></button>
      <button aria-label="Vừa khung" onClick={()=>{zoom(1);setPan({x:0,y:0});move({})}}><Maximize2/></button>
      <button aria-label="Phóng to" onClick={()=>zoom(Math.min(2.6,scale+.2))}><Plus/></button>
    </div>
    <svg className="kg-diagram" viewBox="0 0 800 510" aria-label="Đồ thị có hướng" role="group"
      onPointerDown={e=>{
        const index=Number((e.target as Element).closest("[data-node]")?.getAttribute("data-node")??-1);
        drag.current={index,start:{x:e.clientX,y:e.clientY},origin:positions[index]??pan,moved:false};
        e.currentTarget.setPointerCapture(e.pointerId);
      }} onPointerMove={e=>{
        const d=drag.current;
        if(!d||!e.currentTarget.hasPointerCapture(e.pointerId))return;
        const dx=e.clientX-d.start.x,dy=e.clientY-d.start.y;
        if(!d.moved&&Math.hypot(dx,dy)<4)return;
        d.moved=true;
        const ratio=(e.currentTarget.getScreenCTM()?.a??1)*(d.index<0?1:scale);
        const p={x:d.origin.x+dx/ratio,y:d.origin.y+dy/ratio};
        if(d.index<0)setPan(p);else move(old=>({...old,[d.index]:p}));
      }} onPointerUp={()=>{
        const d=drag.current;drag.current=null;
        if(d&&!d.moved&&d.index>0)select(edges[d.index-1].item);
      }} onLostPointerCapture={()=>{drag.current=null}}>
      <g transform={`translate(${400+pan.x} ${260+pan.y}) scale(${scale}) translate(-400 -260)`}>
        {edges.map((edge,i)=>{
          const p=positions[i+1],dx=p.x-origin.x,dy=p.y-origin.y;
          const angle=Math.atan2(dy,dx)*180/Math.PI+(edge.outgoing?0:180);
          const inset=Math.min(.48,1/Math.max(Math.abs(dx)/96,Math.abs(dy)/40));
          const t=edge.outgoing?1-inset:inset;
          return <g key={i}>
            <line x1={origin.x} y1={origin.y} x2={p.x} y2={p.y} stroke="#90a9c5" strokeWidth={1.8}/>
            <path transform={`translate(${origin.x+t*dx} ${origin.y+t*dy}) rotate(${angle})`} d="M-7 -5 L3 0 L-7 5Z" fill="#436e9d"/>
            <text className="kg-verb" x={origin.x+dx/2} y={origin.y+dy/2+(Math.abs(dy)<50?-9:4)}>{shorten(caption(edge),Math.abs(dy)<50 ? 12 : 16)}</text>
          </g>;
        })}
        {[center,...edges.map(e=>e.item)].map((v,i)=>{
          const p=positions[i],name=title(v),short=shorten(name,name===name.toUpperCase()?13:17);
          return <g key={i} data-node={i} data-label={v.label} transform={`translate(${p.x} ${p.y})`}
            role={i?"button":undefined} tabIndex={i?0:undefined} aria-label={name+" · "+context(v)}
            onKeyDown={e=>{if(i&&(e.key==="Enter"||e.key===" ")){e.preventDefault();select(v)}}}>
            <title>{name} · {context(v)} {v.subtitle}</title>
            <rect x="-83" y={name===names[v.label]?-21:-30} width="166" height={name===names[v.label]?42:60} rx="12"/>
            <text y={name===names[v.label]?5:-4}>{short}</text>
            {name!==names[v.label]&&<text y="16" className="kg-type">{shorten(context(v),18)}</text>}
          </g>;
        })}
      </g>
    </svg>
    <small>Kéo để sắp xếp · Chọn nút để mở rộng</small>
  </div>;
}

function Pager({offset,size,more,go}:{offset:number;size:number;more?:boolean;go:(n:number)=>void}) {
  if(!offset&&!more)return null;
  return <div className="kg-tools kg-pager">
    <button disabled={!offset} onClick={()=>go(offset-size)}><ArrowLeft/> Trước</button>
    <span>Trang {1+offset/size}</span>
    <button disabled={!more} onClick={()=>go(offset+size)}>Tiếp <ArrowRight/></button>
  </div>;
}

const size=8;
const empty={q:"",label:"",kind:"",skip:0,simple:true};
type Query = typeof empty & {document:string};
export function Graph({api,jobs,release,document=""}:{
  api:ReturnType<typeof knowledge>; jobs:Job[]; release?:string; document?:string;
}) {
  const [schema,setSchema]=useState<Schema>();
  const [data,setData]=useState<Neighborhood>();
  const [results,setResults]=useState<Pick<Neighborhood,"hits"|"more">>();
  const [error,setError]=useState("");
  const [filters,setFilters]=useState<Query>({...empty,document});
  const [trail,navigate]=useState<string[]>([]);
  const [offset,page]=useState(0);
  const job=release?jobs.find(j=>j.release_id===release):jobs[0];
  const model=release==="schema";
  const focus=trail.at(-1)??(offset?results?.hits[0]?.id:undefined);
  const current=job?.release_id;
  const problem=(e:unknown)=>setError(e instanceof Error?e.message:"Chưa tải được đồ thị.");
  useEffect(()=>{
    const request=new AbortController();
    api.schema(request.signal).then(s=>{if(!request.signal.aborted)setSchema(s)}).catch(e=>{if(!request.signal.aborted)problem(e)});
    return ()=>request.abort();
  },[api]);
  useEffect(()=>{
    if(model||!current)return;
    const request=new AbortController();
    api.graph(current,{...filters,document:filters.document||undefined,focus,offset},request.signal).then(d=>{
      if(request.signal.aborted)return;
      setData(d);
      if(!focus)setResults({hits:d.hits,more:d.more});
    }).catch(e=>{if(!request.signal.aborted)problem(e)});
    return ()=>request.abort();
  },[api,model,current,filters,focus,offset]);
  const reset=()=>{page(0);setData(undefined);setError("")};
  const filter=(value:Partial<Query>)=>{reset();setResults(undefined);navigate([]);setFilters({...filters,skip:0,...value})};
  const select=(v:Vertex)=>{if(v.id!==(model?(focus||"LegalDocument"):data?.center?.id)){reset();navigate([...trail,v.id])}};
  const visible=(label:string)=>model||!filters.simple||!technical.has(label);
  const labels=Object.keys(schema?.nodes??{}).filter(visible);
  const kinds=new Set(schema?.paths.filter(([a,,b])=>visible(a)&&visible(b)).map(([,k])=>k));
  const type=focus||"LegalDocument";
  const sample=(label:string):Vertex=>({label,title:names[label],id:label});
  const paths=schema?.paths.filter(([a,,b])=>a===type||b===type)??[];
  const center=model?sample(type):data?.center;
  const edges=model?paths.slice(offset,offset+size).map(([a,kind,b])=>({item:sample(a===type?b:a),outgoing:a===type,kind})):data?.edges??[];
  const changeMode=(simple:boolean)=>{
    if(simple===filters.simple)return;
    if(simple && (!center||technical.has(center.label)||filters.kind||technical.has(filters.label))) {
      filter({simple,label:"",kind:""});
      return;
    }
    reset();
    setFilters({...filters,simple});
    if(simple){navigate([]);setResults(undefined)}
  };
  const source=data?.source;
  const totals=data?.totals;
  const nodeFields=center&&schema?schema.nodes[center.label].split(" "):[];
  return <section className="shell-card kg-view">
    <div className="kg-tools">
      <div className="kg-switch">
        <a href="#/legal/graph" aria-current={!model?"page":undefined}>Dữ liệu Neo4j</a>
        <a href="#/legal/graph/schema" aria-current={model?"page":undefined}>Lược đồ</a>
      </div>
      {!model&&job&&<div className="kg-tabs" role="group" aria-label="Mức chi tiết">
        {["Đơn giản","Chi tiết"].map((name,i)=><button key={name} aria-pressed={filters.simple===(i===0)}
          onClick={()=>changeMode(i===0)}>{name}</button>)}
      </div>}
      {!model&&job&&<select aria-label="Bản đồ thị" value={current} onChange={e=>location.hash="/legal/graph/"+e.target.value}>
        {jobs.map(j=><option key={j.release_id} value={j.release_id}>{j.state==="Active"?"Đang sử dụng":j.state==="Verified"?"Chờ xác nhận":"Chờ áp dụng"} · {when(j.created_at)}</option>)}
      </select>}
      {model&&schema&&<small>Định nghĩa {schema.version} · {labels.length} loại nút · {schema.links.length} loại quan hệ</small>}
    </div>
    {error&&<p role="alert">{error} <button onClick={()=>location.reload()}>Thử lại</button></p>}
    {!model&&!job?<p>Chưa có đồ thị đã kiểm chứng cho bản này. <a href="#/legal/updates">Xem cập nhật</a> hoặc <a href="#/legal/graph/schema">xem lược đồ</a></p>:
    !schema?!error&&<p role="status">Đang mở lược đồ…</p>:<>
      {model?<div className="kg-tools kg-filters"><select aria-label="Loại nút lược đồ" value={type} onChange={e=>select(sample(e.target.value))}>
        {labels.map(l=><option key={l} value={l}>{names[l]}</option>)}
      </select><small>Các đường nối mô tả quy tắc dựng, không phải dữ liệu đã phát hành.</small></div>:<>
        <form className="kg-tools kg-filters" onSubmit={e=>{e.preventDefault(); filter({q:String(new FormData(e.currentTarget).get("q")).trim()})}}>
          <input type="search" aria-label="Tìm trên đồ thị" placeholder="Số hiệu, tên, nội dung…" name="q" maxLength={160}/>
          <button className="btn-secondary" aria-label="Tìm kiếm"><Search/></button>
          <select aria-label="Lọc văn bản" value={filters.document} onChange={e=>filter({document:e.target.value})}>
            <option value="">Mọi văn bản</option>
            {Object.entries(job?.revisions??{}).map(([key,v])=><option key={key} value={key}>{v.number} · {v.title}</option>)}
          </select>
          <select aria-label="Lọc loại nút" value={filters.label} onChange={e=>filter({label:e.target.value})}>
            <option value="">{filters.q||filters.kind?"Mọi loại nút":"Văn bản"}</option>{labels.filter(l=>l!=="LegalDocument"||filters.q||filters.kind).map(l=><option key={l} value={l}>{names[l]}</option>)}
          </select>
          <select aria-label="Lọc quan hệ" value={filters.kind} onChange={e=>filter({kind:e.target.value})}>
            <option value="">Mọi quan hệ</option>{schema.links.filter(k=>kinds.has(k)).map(k=><option key={k} value={k}>{names[k]}</option>)}
          </select>
        </form>
        {results&&results.hits.length>0&&<div className="kg-tools kg-hits">
          <select aria-label="Kết quả tìm kiếm" value={center?.id??""} onChange={e=>{reset();navigate([e.target.value])}}>
            {!results.hits.some(n=>n.id===center?.id)&&<option disabled value={center?.id}>Đang xem nút liên quan</option>}
            {results.hits.map(n=><option key={n.id} value={n.id}>{context(n)} · {title(n)} {n.label==="LegalUnit"?"":n.subtitle}</option>)}
          </select>
          <Pager offset={filters.skip} size={12} more={results.more} go={skip=>filter({skip})}/>
        </div>}
      </>}
      {trail.length>0&&<button className="kg-back" onClick={()=>{reset();navigate(trail.slice(0,-1))}}><ArrowLeft/> Quay lại nút trước</button>}
      {center?<div className="kg-body">
        <div>
          <Diagram key={center.id+offset} center={center} edges={edges} select={select}/>
          <Pager offset={offset} size={size} more={model?offset+size<paths.length:data?.more_edges} go={n=>{setData(undefined);page(n)}}/>
        </div>
        <section className="kg-inspect" key={center.id}>
          {!model&&<div className="kg-scope">Đang hiển thị · {new Set([center.id,...edges.map(e=>e.item.id)]).size} nút · {edges.length} cạnh</div>}
          <small>{model?"Loại nút":names[center.label]}</small>
          <h3>{title(center)}</h3>
          {model?<p>{nodeFields.map(f=>names[f]).join(" · ")}</p>:<>
            {source&&<a className="kg-source" href={`#/legal/documents/${source.document_id}/${source.revision}/${source.unit}`}>Mở {source.number} · Trang {source.page} <ArrowRight/></a>}
            {filters.simple&&center.label==="LegalUnit"&&<button className="kg-back" onClick={()=>changeMode(false)}>Xem phiên bản và nguồn <ArrowRight/></button>}
            {Object.entries(center.props??{}).map(([k,v])=>v===title(center)||k==="key"||k==="verification_status"?null:<div key={k}><small>{names[k]}</small>{k==="kind"?Object.keys(schema.sections).find(s=>schema.sections[s]===v)??v:["type","scope","method"].includes(k)?names[String(v)]??v:["issued","effective_from","effective_to","before"].includes(k) && typeof v==="string" ? formatDate(v):v}</div>)}
          </>}
          <h4>Liên kết {offset>0?"· Trang "+(offset/size+1):""}</h4>
          {!edges.length&&<small>Không có liên kết phù hợp.</small>}
          {edges.map((e,i)=><button className="kg-near" key={i} onClick={()=>select(e.item)}>
            {e.outgoing?<ArrowRight/>:<ArrowLeft/>}<span>{caption(e)}<small>{title(e.item)}{!model&&" · "+context(e.item)}</small></span></button>)}
          <details><summary>Chi tiết kỹ thuật</summary><code>{center.label} · {nodeFields.join(", ")}</code>
            {edges.map((e,i)=><small key={i}>{e.outgoing?center.label:e.item.label} → {e.kind} → {e.outgoing?e.item.label:center.label}</small>)}
          </details>
        </section>
      </div>:!error&&<p role="status">{data?"Không có nút phù hợp. Hãy đổi từ khóa hoặc bộ lọc.":"Đang đọc đồ thị…"}</p>}
      {!model&&<div className="kg-numbers">{totals&&<>
          <strong>Toàn bản</strong><span><b>{totals.documents}</b> văn bản</span><span><b>{totals.units}</b> mục văn bản</span>
          <span><b>{totals.nodes}</b> nút</span><span><b>{totals.edges}</b> cạnh</span>
          <span><b>{totals.versions}</b> phiên bản mục</span>
          {job?.embedded!=null&&<span title="Tính theo nội dung phân biệt trong cùng cấu hình"><b>{job.embedded+(job.reused??0)}</b> vector phân biệt</span>}
        </>}</div>}
      {model&&<details className="kg-mapping"><summary>Từ dữ liệu chuẩn hóa đến đồ thị</summary>
        <p>AI đề xuất thông tin, vị trí và quan hệ. Hệ thống ghép nguyên văn từ Markdown trước khi duyệt.</p>
        <dl><dt>Thông tin văn bản</dt><dd>Văn bản → Ban hành bởi → Cơ quan</dd>
          <dt>{Object.keys(schema.sections).join(", ")}</dt><dd>Mục văn bản → Có phiên bản → Nội dung và vector tìm kiếm</dd>
          <dt>Nguyên văn, trang và vị trí</dt><dd>Phiên bản mục → Đoạn nguồn → Tệp nguồn</dd>
          <dt>Liên kết đã xác nhận</dt><dd>Dẫn chiếu trực tiếp hoặc tác động có ngày hiệu lực và đích cụ thể</dd></dl>
        <details><summary>JSON Schema của đề xuất AI và bản trích</summary><pre>{JSON.stringify([schema.proposal,schema.content],null,2)}</pre></details>
      </details>}
    </>}
  </section>;
}
