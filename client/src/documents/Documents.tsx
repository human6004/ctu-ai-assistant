import { SessionViews } from "../app/sessionViews";
import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { ArrowLeft, ChevronRight, Download, FileText, Info, RotateCcw, ThumbsDown } from "lucide-react";
import { AssistantAuthor, SampleCitationLink } from "../chat/AnswerParts";
import { FeedbackDialog } from "../chat/FeedbackDialog";
import { citationPath, normalizeHashPath } from "../app/navigation";
import { formatDate, isCalendarDate, today } from "../app/date";
import { uiPreview } from "../app/preview";
import { StateView } from "../app/StateView";
import "./documents.css";

type SampleDocument = {
  id: string;
  published: boolean;
  title: string;
  number: string;
  issuer: string;
  issued: string;
  unit: string;
  file?: string;
  example?: {
    question: string;
    standalone: string;
    answer: string;
    asOf: string;
    version: number;
    release: string;
  };
  field: string;
  effective: string;
  expiredFrom?: string;
  versions: { from: string; quote: string; amendment?: string }[];
};

const initialFilters = { keyword: "", field: "", status: "", number: "", date: today(), detailDate: "" };
export function createDocumentViews() {
  return new SessionViews((value): value is typeof initialFilters =>
    !!value && typeof value === "object" && Object.keys(initialFilters).every(k => typeof Reflect.get(value, k) === "string"));
}
type DocumentViews = ReturnType<typeof createDocumentViews>;
type DocumentRoute = { views: DocumentViews; hash: string; navigate: (path: string, replace?: boolean) => void };

const statusLabels = {
  effective: "Có hiệu lực",
  future: "Chưa có hiệu lực",
  expired: "Hết hiệu lực",
};

function validity(doc: SampleDocument, date: string): keyof typeof statusLabels {
  if (date < doc.effective) return "future";
  if (doc.expiredFrom && date >= doc.expiredFrom) return "expired";
  return "effective";
}

function DateField({ value, onChange }: { value: string; onChange: (value: string) => void }) {
  const invalid = !isCalendarDate(value);
  return (
    <div>
      <label>Ngày xét hiệu lực
        <input className="control" type="date" min="0001-01-01" max="9999-12-31" required
          value={invalid ? "" : value} aria-invalid={invalid} aria-describedby={invalid ? "date-error" : undefined}
          onChange={event => onChange(event.currentTarget.value)} />
      </label>
      {invalid && <p id="date-error" role="alert">Ngày xét không hợp lệ. Chọn một ngày để kiểm tra hiệu lực.</p>}
    </div>
  );
}

function versionAt(doc: SampleDocument, date: string) {
  return doc.versions.filter(item => item.from <= date).at(-1) ?? doc.versions[0];
}

function includes(text: string, query: string) {
  return text.toLocaleLowerCase("vi").includes(query.trim().toLocaleLowerCase("vi"));
}

export function Documents(route: DocumentRoute) {
  const [documents, setDocuments] = useState<SampleDocument[] | null>();
  const [attempt, setAttempt] = useState(0);
  const pageRef = useRef<HTMLDivElement>(null);
  const scrollByPath = useRef(new Map<string, number>());
  const currentPath = normalizeHashPath(route.hash);
  useEffect(() => {
    const controller = new AbortController();
    async function load() {
      if (!uiPreview) return;
      const { signal } = controller;
      try {
        const { default: url } = await uiPreview.documents();
        const response = await fetch(url, { signal });
        if (!response.ok) throw new Error("Không thể tải văn bản mẫu.");
        const items: SampleDocument[] = await response.json();
        if (!signal.aborted) setDocuments(items.filter(doc => doc.published === true));
      } catch {
        if (!signal.aborted) setDocuments(null);
      }
    }
    void load();
    return () => controller.abort();
  }, [attempt]);

  useLayoutEffect(() => {
    const page = pageRef.current;
    if (!page) return;
    const isDetail = currentPath !== "/documents" && currentPath !== citationPath;
    page.scrollTop = isDetail ? 0 : (scrollByPath.current.get(currentPath) ?? 0);
  }, [currentPath, Boolean(documents?.length)]);

  function retry() {
    setDocuments(undefined);
    setAttempt(attempt + 1);
  }

  return (
    <div
      className="shell-page"
      ref={pageRef}
      onScroll={() => {
        if (pageRef.current) scrollByPath.current.set(currentPath, pageRef.current.scrollTop);
      }}
    >
      <div className="shell-stack">
        <div className="sample-notice">
          <Info /><span><strong>Dữ liệu mẫu</strong> · Nội dung minh họa, chưa kết nối nguồn văn bản thật.
            Không dùng làm căn cứ pháp lý.</span>
        </div>
        {documents?.length ? <DocumentBrowser documents={documents} {...route} /> : (
          <section className="shell-card">
            {documents === undefined ? <StateView kind="loading" title="Đang tải văn bản…" /> :
              documents === null ? (
                <StateView kind="error" title="Không thể tải văn bản" description="Chưa đọc được nguồn dữ liệu mẫu."
                  actions={<button type="button" className="btn-secondary" onClick={retry}>Thử lại</button>} />
              ) : (
                <StateView kind="empty" title="Chưa có văn bản đã phát hành"
                  actions={<button type="button" className="btn-secondary" onClick={retry}>Tải lại</button>} />
              )}
          </section>
        )}
      </div>
    </div>
  );
}

function DocumentBrowser({ documents, views, hash, navigate }: DocumentRoute & { documents: SampleDocument[] }) {
  const read = () => views.get(history.state?.documentView);
  const [filters, setFilters] = useState(() => read() ?? initialFilters);
  const search = useRef<HTMLInputElement>(null);
  const path = normalizeHashPath(hash);
  const id = path.split("/")[2];
  const params = new URLSearchParams(hash.split("?")[1]);
  const legacyDate = params.get("date");
  const invalidDate = legacyDate !== null && !isCalendarDate(legacyDate);
  const date = id && read() ? filters.detailDate : invalidDate ? "" : filters.date;

  // Legacy query fields do not prove ownership. Only preserve the citation origin.
  useEffect(() => {
    if (["date", "number", "keyword", "field", "status"].some(key => params.has(key))) {
      const origin = params.get("from") === "citation" ? "?from=citation" : "";
      // Keep an empty date for validation after hashchange, never the raw value.
      if (invalidDate) saveResults({ ...initialFilters, date: id ? today() : "", detailDate: "" });
      history.replaceState(history.state, "", "#" + path + origin);
    }
  }, [hash]);
  const number = filters.number;
  const selected = documents.find(doc => doc.id === id);
  const exampleDoc = documents.find(doc => doc.example);

  useEffect(() => {
    const restore = () => setFilters(read() ?? initialFilters);
    window.addEventListener("popstate", restore);
    return () => window.removeEventListener("popstate", restore);
  }, [views]);

  function saveResults(next: typeof initialFilters) {
    const documentView = views.save(next);
    void views.flush(documentView);
    history.replaceState({ ...history.state, documentView }, "");
    setFilters(next);
  }

  if (history.state?.documentView && !read()) {
    const ref = history.state.documentView;
    return <StateView kind="error" title="Chưa thể khôi phục bộ lọc"
      description="Không có khóa phiên hợp lệ. Có thể bắt đầu tra cứu mới."
      actions={<><button className="btn-secondary" onClick={async () => {
        const restored = await views.restore(ref);
        if (restored && history.state?.documentView === ref) setFilters(restored);
      }}>Thử đọc lại</button><button className="btn-secondary" onClick={() => {
        saveResults({...initialFilters, date: today()});
        navigate("/documents", true);
      }}>Tra cứu mới</button></>} />;
  }

  function openResult(path: string) {
    navigate(path);
    saveResults({...filters, detailDate: ""});
  }

  function open(doc: SampleDocument, at: string) {
    navigate("/documents/" + encodeURIComponent(doc.id));
    saveResults({...filters, detailDate: at});
  }

  function returnToResults() {
    navigate("/documents");
    saveResults({...filters, detailDate: ""});
  }

  function changeDate(value: string) {
    saveResults(id ? {...filters, detailDate: value} : {...filters, date: value});
  }

  function changeNumber(value: string) {
    saveResults({...filters, number: value});
  }

  if (id) {
    const fromExample = params.get("from") === "citation";
    return (
      <>
        <div>
          <button type="button" className="btn-secondary" onClick={fromExample ? () => navigate(citationPath) : returnToResults}>
            <ArrowLeft />{fromExample ? "Quay lại trích dẫn" : "Quay lại kết quả"}
          </button>
        </div>
        {path === citationPath && exampleDoc?.example ? (
          <CitationPreview doc={exampleDoc} example={exampleDoc.example} navigate={path => {
            navigate(path);
            saveResults({...filters, detailDate: exampleDoc.example!.asOf});
          }} />
        ) : selected ? (
          <DocumentDetail doc={selected} documents={documents} open={open} at={date} onChange={changeDate} />
        ) : <StateView kind="error" title="Không tìm thấy văn bản đã phát hành" />}
      </>
    );
  }

  function field(key: keyof typeof filters) {
    return {
      className: "control",
      value: filters[key],
      onChange: (event: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) =>
        saveResults({ ...filters, [key]: event.target.value }),
    };
  }

  const validDate = isCalendarDate(date);
  const matches = validDate ? documents.filter(doc =>
    (!filters.field || doc.field === filters.field) &&
    (!filters.status || validity(doc, date) === filters.status) &&
    includes(doc.number, number) &&
    (includes(doc.title, filters.keyword) || includes(versionAt(doc, date).quote, filters.keyword))
  ) : [];

  return (
    <>
      <section className="shell-card">
        <div className="page-tools">
          <h2>Văn bản đã phát hành</h2>
          <div>
            {exampleDoc && <SampleCitationLink navigate={openResult} />}
            <button className="btn-secondary" onClick={() => {
              saveResults(initialFilters);
              navigate("/documents", true);
              search.current?.focus();
            }}><RotateCcw />Bỏ lọc</button>
          </div>
        </div>
        <div className="document-filters">
          <label>Từ khóa<input ref={search} type="search" placeholder="Tìm trong tên hoặc nội dung văn bản…" {...field("keyword")} /></label>
          <label>Số hiệu văn bản<input className="control" placeholder="Nhập số hiệu" value={number}
            onChange={event => changeNumber(event.target.value)} /></label>
          <label>Lĩnh vực<select {...field("field")}>
            <option value="">Tất cả lĩnh vực</option>
            {Array.from(new Set(documents.map(doc => doc.field))).map(name => <option key={name}>{name}</option>)}
          </select></label>
          <label>Tình trạng hiệu lực<select {...field("status")}>
            <option value="">Tất cả tình trạng</option>
            {Object.entries(statusLabels).map(([code, label]) => <option key={code} value={code}>{label}</option>)}
          </select></label>
          <DateField value={date} onChange={changeDate} />
        </div>
      </section>
      {validDate && <section className="shell-card">
        <div role="status">
          {!matches.length ? <StateView kind="empty" title="Không tìm thấy văn bản"
            description="Thử từ khóa khác hoặc bỏ lọc để xem toàn bộ văn bản mẫu." /> : (
            <p className="result-count">{matches.length} văn bản · Xét tại ngày {formatDate(date)}</p>
          )}
        </div>
        {matches.length > 0 && (
          <ul className="result-list">
            {matches.map(doc => (
              <li key={doc.id}>
                <button className="result-link" onClick={() => open(doc, date)}>
                  <FileText /><span>{doc.title}<small>{doc.number} · {doc.field}</small></span>
                </button>
                <span className="state-badge">{statusLabels[validity(doc, date)]}</span>
              </li>
            ))}
          </ul>
        )}
      </section>}
    </>
  );
}

function CitationPreview({ doc, example, navigate }: {
  doc: SampleDocument;
  example: NonNullable<SampleDocument["example"]>;
  navigate: DocumentRoute["navigate"];
}) {
  const [feedback, setFeedback] = useState(false);
  const { quote } = doc.versions[example.version - 1];
  const label = `${doc.unit} · ${doc.number} · Phiên bản ${example.version}`;
  return (
    <section className="shell-card citation-preview">
      <h2>Hội thoại minh họa</h2>
      <div className="user"><p>{example.question}</p></div>
      <AssistantAuthor />
      <p>{example.answer}</p>
      <h3>Căn cứ tại ngày {formatDate(example.asOf)}</h3>
      <button type="button" className="citation-link" onClick={() => navigate("/documents/" + encodeURIComponent(doc.id) + "?from=citation")}>
        <strong>{label}</strong>
        <span>{doc.title}</span>
        <q>{quote}</q>
        <span>Xem chi tiết căn cứ <ChevronRight /></span>
      </button>
      {doc.versions.length > example.version && (
        <p className="result-count">Điều khoản đã có phiên bản mới hơn. Trích dẫn giữ theo ngày xét ban đầu.</p>
      )}
      <div className="action-row">
        <button className="btn-secondary" onClick={() => setFeedback(true)}><ThumbsDown />Báo câu trả lời sai</button>
      </div>
      {feedback && <FeedbackDialog {...example} citation={`${label}\n${quote}`} onClose={() => setFeedback(false)} />}
    </section>
  );
}

type DetailProps = {
  doc: SampleDocument;
  documents: SampleDocument[];
  at: string;
  open: (doc: SampleDocument, date: string) => void;
};

function DocumentDetail({ onChange, ...props }: DetailProps & { onChange: (date: string) => void }) {
  const { doc, at } = props;
  return (
    <article className="shell-card document-detail">
      <div className="page-tools">
        <div>
          <p className="result-count">{doc.number} · {doc.field}</p>
          <h2>{doc.title}</h2>
        </div>
        <DateField value={at} onChange={onChange} />
      </div>
      {isCalendarDate(at) && <VersionDetail {...props} />}
    </article>
  );
}

function VersionDetail({ doc, documents, at, open }: DetailProps) {
  const status = validity(doc, at);
  const version = versionAt(doc, at);
  const amendment = documents.find(item => doc.versions.some(v => v.amendment === item.id));
  const source = version.amendment ? amendment : doc;
  return (
    <>
      <dl className="doc-meta">
        <div><dt>Cơ quan ban hành</dt><dd>{doc.issuer}</dd></div>
        <div><dt>Ngày ban hành</dt><dd>{formatDate(doc.issued)}</dd></div>
        <div><dt>Ngày có hiệu lực</dt><dd>{formatDate(doc.effective)}</dd></div>
        {doc.expiredFrom && <div><dt>Hết hiệu lực từ</dt><dd>{formatDate(doc.expiredFrom)}</dd></div>}
      </dl>
      <p className="state-badge" aria-live="polite">{statusLabels[status]} tại ngày {formatDate(at)}</p>
      <h3>{doc.unit}</h3>
      <p className="result-count">
        Phiên bản {doc.versions.indexOf(version) + 1} · Từ {formatDate(version.from)}
        {status !== "effective" && " · Chỉ để đối chiếu"}
      </p>
      <blockquote>{version.quote}</blockquote>
      {amendment && (
        <>
          <h3>Văn bản sửa đổi</h3>
          <button className="result-link" onClick={() => open(amendment, at)}>
            <FileText /><span>{amendment.number} · {amendment.title}
              <small>Hiệu lực từ {formatDate(amendment.effective)}</small>
            </span><ChevronRight />
          </button>
        </>
      )}
      <h3>Tệp nguồn</h3>
      {source?.file ? <SourceFile doc={source} /> : <p>Chưa có tệp gốc để đối chiếu nguyên văn.</p>}
    </>
  );
}

function SourceFile({ doc }: { doc: SampleDocument }) {
  const text = [
    "DỮ LIỆU MẪU – KHÔNG DÙNG LÀM CĂN CỨ PHÁP LÝ",
    doc.issuer, doc.number, doc.title, `Ngày ban hành ${formatDate(doc.issued)}`,
    doc.unit, doc.versions[0].quote,
  ].join("\n");
  return (
    <a className="file-link" download={doc.file} href={`data:text/plain;charset=utf-8,${encodeURIComponent(text)}`}>
      <Download />Tải tệp minh họa · {doc.file}
    </a>
  );
}
