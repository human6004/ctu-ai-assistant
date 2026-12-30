import { useLayoutEffect, useRef, type ReactNode } from "react";
import { X } from "lucide-react";

export function PreviewDialog({ title, action, children, onClose }: {
  title: string;
  action: string;
  children: ReactNode;
  onClose: () => void;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useLayoutEffect(() => {
    const dialog = ref.current!;
    dialog.showModal();
    const observer = new ResizeObserver(() => {
      const field = dialog.querySelector(".preview-content :focus");
      field?.scrollIntoView({ block: "nearest" });
    });
    observer.observe(dialog);
    return () => observer.disconnect();
  }, []);

  return (
    <dialog ref={ref} className="preview-dialog" aria-label={title} onClose={onClose}>
      <button type="button" className="icon dismiss" aria-label="Đóng" onClick={() => ref.current?.close()}><X /></button>
      <span className="state-badge">Xem trước</span>
      <h2>{title}</h2>
      <div className="preview-content">{children}</div>
      <div className="preview-actions">
        <button type="button" className="btn-secondary" onClick={() => ref.current?.close()}>Hủy</button>
        <button type="button" className="btn-primary" disabled>{action}</button>
      </div>
    </dialog>
  );
}
