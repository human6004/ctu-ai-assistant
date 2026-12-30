import type { ComponentProps } from "react";
import { ArrowLeft } from "lucide-react";
import { PreviewDialog } from "../app/PreviewDialog";
import { StateView } from "../app/StateView";

export function SampleDialog({ children, ...props }: ComponentProps<typeof PreviewDialog>) {
  return <PreviewDialog {...props}>
    <p><strong>Dữ liệu mẫu</strong> · Chỉ xem trước, không lưu thay đổi.</p>
    {children}
  </PreviewDialog>;
}

export function Filter({ label, value, options, onChange }: {
  label: string;
  value: string;
  options: string[];
  onChange: (value: string) => void;
}) {
  return <label>{label}
    <select className="control" value={value} onChange={event => onChange(event.target.value)}>
      <option value="">Tất cả</option>
      {Array.from(new Set(options)).map(option => <option key={option}>{option}</option>)}
    </select>
  </label>;
}

export function Back({ to, label }: { to: string; label: string }) {
  return <a className="legal-back" href={"#/legal/" + to}><ArrowLeft />{label}</a>;
}

export function Missing() {
  return <StateView kind="error" title="Không tìm thấy mục này"
    actions={<a href="#/legal">Về tổng quan pháp chế</a>} />;
}
