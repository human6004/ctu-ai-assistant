import { useLayoutEffect, useRef, type ReactNode } from "react";
import { X } from "lucide-react";

export function PreviewDialog({ title, action, children, onClose }: {
  title: string;
  action: string;
  children: ReactNode;
  onClose: () => void;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useLayoutEffect(() => { ref.current?.showModal(); }, []);

  return (
    <dialog ref={ref} className="preview-dialog" aria-label={title} onClose={onClose}>
      <button className="icon dismiss" aria-label="Đóng" onClick={() => ref.current?.close()}><X /></button>
      <span className="state-badge">Xem trước</span>
      <h2>{title}</h2>
      <div className="preview-content">{children}</div>
      <div className="preview-actions">
        <button className="btn-secondary" onClick={() => ref.current?.close()}>Hủy</button>
        <button className="btn-primary" disabled>{action}</button>
      </div>
    </dialog>
  );
}
