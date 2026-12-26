import { BookOpen } from "lucide-react";
import { formatDate } from "../app/date";
import { Stars } from "../app/Stars";
import { citationPath } from "../app/navigation";
import type { Citation } from "../transport/chat";

export function AssistantAuthor() {
  return <div className="author"><Stars />CTU AI Assistant</div>;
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

export function CitationCards({
  citations,
  asOf,
  releaseId,
}: {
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
              <blockquote className="citation-quote">{item.quote}</blockquote>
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
