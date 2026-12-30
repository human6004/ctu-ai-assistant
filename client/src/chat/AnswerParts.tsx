import { useState } from "react";
import { readSource } from "../transport/chat";
import { BookOpen } from "lucide-react";
import { formatDate } from "../app/date";
import { Stars } from "../app/Stars";
import { citationPath } from "../app/navigation";
import type { Citation, Message } from "../transport/chat";

export function AssistantAuthor() {
  return <div className="author"><Stars />CTU AI Assistant</div>;
}

const localDate = new Intl.DateTimeFormat("vi-VN", {
  timeZone: "Asia/Ho_Chi_Minh", day: "2-digit", month: "2-digit", year: "numeric",
});
const localTime = new Intl.DateTimeFormat("vi-VN", {
  timeZone: "Asia/Ho_Chi_Minh", hour: "2-digit", minute: "2-digit",
});

export function AnswerOrigin({ answer }: { answer: Partial<Message> }) {
  if (!answer.created_at) return null;
  const sent = new Date(answer.created_at);
  return <>
    <small>
      Trả lời lúc <time dateTime={answer.created_at}>{localTime.format(sent)} ngày {localDate.format(sent)}</time>
      {answer.status && ` · ${answer.status}`}
      {answer.release_id && <><br />Graph Release · {answer.release_id}</>}
      {answer.release_activated_at && ` · Dữ liệu ngày ${localDate.format(new Date(answer.release_activated_at))}`}
    </small>
    {answer.release_changed && <small className="status-partial">
      Hệ thống đang dùng phiên bản khác. Dữ liệu của câu trả lời này có thể đã thay đổi.
    </small>}
  </>;
}

export function SampleCitationLink({ navigate }: { navigate?: (path: string) => void }) {
  return (
    <a className="user-link" href={`#${citationPath}`} onClick={event => {
      if (!navigate || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      navigate(citationPath);
    }}>Xem trích dẫn mẫu</a>
  );
}

export function ContactGuidance({ guidance, citations = [] }: {
  guidance: NonNullable<Message["contact_guidance"]>;
  citations?: Citation[];
}) {
  const assigned = guidance.kind === "assigned";
  if (guidance.kind === "unknown") {
    return (
      <section className="citations-block" aria-label="Hướng dẫn liên hệ">
        Chưa xác định được đơn vị phụ trách.
      </section>
    );
  }
  return (
    <section className="citations-block" aria-label="Hướng dẫn liên hệ">
      <div className="citations-heading">
        {assigned ? "Đơn vị được giao theo văn bản" : "Đầu mối gợi ý theo chủ đề"}
      </div>
      <ul className="citations-list">
        {guidance.units.map(unit => {
          const sources = citations.filter(item => unit.claim_ids.includes(item.claim_id));
          if (assigned && !sources.length) return null;
          return (
            <li className="citation-card" key={unit.org_id}>
              <strong>{unit.name}</strong>
              <div className="citation-issuer">
                {assigned
                  ? "Căn cứ · " + sources.map(item => `${item.unit_path} · ${item.document.number || item.document.doc_id}`).join(", ")
                  : "Chưa có căn cứ xác nhận đơn vị này phụ trách."}
              </div>
              {unit.phone && <div>Điện thoại · {unit.phone}</div>}
              {unit.email && <div>Email · {unit.email}</div>}
              {unit.address && <div>Địa chỉ · {unit.address}</div>}
            </li>
          );
        })}
      </ul>
    </section>
  );
}

function SourceExcerpt({ sessionId, runId, item }: { sessionId: string; runId?: string; item: Citation }) {
  const [status, setStatus] = useState<"closed" | "loading" | "open" | "failed">("closed");
  async function openSource() {
    if (!runId) return;
    if (status === "open") { setStatus("closed"); return; }
    setStatus("loading");
    try {
      const source = await readSource(sessionId, runId, item.source.fragment_id);
      setStatus(source === item.quote ? "open" : "failed");
    } catch {
      setStatus("failed");
    }
  }
  return (
    <div className="citation-source">
      {status === "open" && <strong>Đã đối chiếu tệp nguồn · Trang {item.source.page} của bản trích</strong>}
      <blockquote className="citation-quote">{item.quote}</blockquote>
      {runId && <button type="button" aria-expanded={status === "open"} disabled={status === "loading"} onClick={openSource}>
        {status === "loading" ? "Đang đối chiếu…" : status === "open" ? "Đóng đoạn nguồn" : "Mở đoạn nguồn"}
      </button>}
      {status === "failed" && <p role="alert">Không thể đối chiếu tệp nguồn. Vui lòng thử lại sau.</p>}
    </div>
  );
}

export function CitationCards({
  sessionId,
  runId,
  citations,
  asOf,
  releaseId,
}: {
  sessionId: string;
  runId?: string;
  citations: Citation[];
  asOf?: string;
  releaseId?: string | null;
}) {
  if (!citations.length) return null;
  return (
    <section className="citations-block" aria-label="Căn cứ trích dẫn">
      <div className="citations-heading">
        <BookOpen aria-hidden="true" />
        <span>
          Căn cứ đã kiểm chứng ({citations.length})
          {asOf ? ` · Ngày xét ${formatDate(asOf)}` : ""}
        </span>
      </div>
      <ul className="citations-list">
        {citations.map((item, index) => {
          const docLabel = item.document.number || item.document.doc_id;
          const validity = item.version.valid_to
            ? `${formatDate(item.version.valid_from)} – ${formatDate(item.version.valid_to)}`
            : `Từ ${formatDate(item.version.valid_from)}`;
          return (
            <li className="citation-card" key={`${item.claim_id}-${item.version.version_id}-${index}`}>
              <div className="citation-card-head">
                <strong>{item.unit_path} · {docLabel}</strong>
                <span className="citation-period">{validity}</span>
              </div>
              <div className="citation-doc-title">{item.document.title}</div>
              <div className="citation-issuer">{item.document.issuer}</div>
              <SourceExcerpt key={`${runId}-${item.source.fragment_id}`} sessionId={sessionId} runId={runId} item={item} />
              {item.note && <div className="citation-note">{item.note}</div>}
              <details className="citation-details">
                <summary>Đối chiếu nguồn và phiên bản</summary>
                <dl>
                  <div><dt>Nhận định</dt><dd>{item.claim_id}</dd></div>
                  <div><dt>Mã văn bản</dt><dd>{item.document.doc_id}</dd></div>
                  {item.chapter && <div><dt>Chương</dt><dd>{item.chapter}</dd></div>}
                  {item.parent_article && <div><dt>Điều cha</dt><dd>{item.parent_article}</dd></div>}
                  <div><dt>Đơn vị pháp luật</dt><dd>{item.unit_id}</dd></div>
                  <div><dt>Phiên bản</dt><dd>{item.version.version_id}</dd></div>
                  {releaseId && <div><dt>Graph Release</dt><dd>{releaseId}</dd></div>}
                  <div>
                    <dt>Vị trí nguồn</dt>
                    <dd>
                      Trang {item.source.page}, offset {item.source.offset}–{item.source.offset + item.source.length}
                      {" · "}{item.source.fragment_id}
                    </dd>
                  </div>
                  <div><dt>Tham chiếu</dt><dd>{item.source_ref}</dd></div>
                </dl>
              </details>
            </li>
          );
        })}
      </ul>
    </section>
  );
}
