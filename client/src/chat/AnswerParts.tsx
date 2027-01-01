import { useState } from "react";
import { readSource, sourceImage } from "../transport/chat";
import { BookOpen } from "lucide-react";
import { formatDate } from "../app/date";
import { Stars } from "../app/Stars";
import { feedbackSource } from "../transport/feedback";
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
    </small>
    {answer.release_changed && <small className="status-partial">
      Tài liệu đã được cập nhật. Căn cứ bên dưới được giữ theo thời điểm trả lời.
    </small>}
  </>;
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
                  ? "Căn cứ · " + sources.map(item => `${item.unit_path} · ${item.document.number || item.document.title}`).join(", ")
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

type SourceProps = { sessionId: string; runId?: string; feedbackId?: string };

function SourceExcerpt({ sessionId, runId, feedbackId, item }: SourceProps & { item: Citation }) {
  const [status, setStatus] = useState<"closed" | "loading" | "open" | "failed">("closed");
  const [zoom, setZoom] = useState(false);
  const [image, setImage] = useState<string | null>(null);
  const [documentPath, setDocumentPath] = useState<string>();
  async function openSource() {
    if (!runId && !feedbackId) return;
    if (status === "open") { setStatus("closed"); setZoom(false); return; }
    setStatus("loading");
    try {
      if (feedbackId) {
        const source = await feedbackSource(sessionId, feedbackId, item.source.fragment_id);
        setImage(source?.image ?? null);
        setDocumentPath(source ? `#/legal/documents/${source.document_id}/${source.revision}` : undefined);
      } else if (runId) {
        const source = await readSource(sessionId, runId, item.source.fragment_id);
        if (source !== item.quote) throw new Error();
        setImage(await sourceImage(sessionId, runId, item.source.fragment_id).catch(() => ""));
      }
      setStatus("open");
    } catch {
      setStatus("failed");
    }
  }
  return (
    <div className="citation-source">
      {status === "open" && image === "" && <p role="alert">Chưa mở được hình ảnh bản gốc. Hãy thử lại.</p>}
      {status === "open" && image && <figure className="source-image">
        <figcaption>Bản gốc · Trang {item.source.page}</figcaption>
        <button type="button" aria-pressed={zoom} onClick={() => setZoom(!zoom)}>
          {zoom ? "Vừa trang" : "Phóng to"}
        </button>
        <div className="source-scroll"><img className={zoom ? "zoom" : ""} src={"data:image/png;base64," + image}
          alt={"Đoạn gốc tại " + item.unit_path} onLoad={e => e.currentTarget.closest("figure")?.scrollIntoView({block:"nearest"})} /></div>
      </figure>}
      <strong>Bản trích đã duyệt · Trang {item.source.page}</strong>
      <blockquote className="citation-quote">{item.quote}</blockquote>
      {status === "open" && image === null && <small>Đã đối chiếu bản trích với tệp nguồn.</small>}
      {(runId || feedbackId) && <button type="button" aria-expanded={status === "open"} disabled={status === "loading"} onClick={openSource}>
        {status === "loading" ? "Đang đối chiếu…" : status === "open" ? "Đóng đoạn nguồn" : "Xem nguồn"}
      </button>}
      {status === "open" && documentPath && <a className="user-link" href={documentPath}>Mở phiên bản tài liệu đã trích</a>}
      {status === "failed" && <p role="alert">Không thể đối chiếu tệp nguồn. Vui lòng thử lại sau.</p>}
    </div>
  );
}

export function CitationCards({
  sessionId,
  runId,
  feedbackId,
  citations,
  asOf,
}: SourceProps & {
  citations: Citation[];
  asOf?: string;
}) {
  if (!citations.length) return null;
  return (
    <details className="citations-block" open={!!feedbackId}>
      <summary className="citations-heading">
        <BookOpen aria-hidden="true" />
        <span>
          {citations.length === 1 ? [citations[0].unit_path, citations[0].document.number || citations[0].document.title].join(" · ") : `Căn cứ (${citations.length})`}
          {asOf ? ` · Ngày xét ${formatDate(asOf)}` : ""}
        </span>
      </summary>
      <ul className="citations-list">
        {citations.map((item, index) => {
          const docLabel = item.document.number || item.document.title;
          const validity = item.version.valid_to
            ? `${formatDate(item.version.valid_from)} – ${formatDate(item.version.valid_to)}`
            : `Từ ${formatDate(item.version.valid_from)}`;
          return (
            <li className="citation-card" key={`${item.claim_id}-${item.version.version_id}-${index}`}>
              <div className="citation-card-head">
                {citations.length > 1 && <strong>{item.unit_path} · {docLabel}</strong>}
                <span className="citation-period">{validity}</span>
              </div>
              {item.document.number && <div className="citation-doc-title">{item.document.title}</div>}
              <div className="citation-issuer">{item.document.issuer}</div>
              <SourceExcerpt key={`${feedbackId ?? runId}-${item.source.fragment_id}`} sessionId={sessionId} runId={runId} feedbackId={feedbackId} item={item} />
              {item.note && <div className="citation-note">{item.note}</div>}
              {item.parent_article && <small>{item.parent_article}</small>}
            </li>
          );
        })}
      </ul>
    </details>
  );
}
