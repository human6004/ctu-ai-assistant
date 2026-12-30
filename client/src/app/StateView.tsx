import { CircleAlert, Inbox, LoaderCircle } from "lucide-react";
import type { ReactNode } from "react";

export type StateKind = "loading" | "empty" | "error";

export type StateViewProps = {
  kind: StateKind;
  title: string;
  description?: string;
  badge?: string;
  icon?: ReactNode;
  actions?: ReactNode;
  compact?: boolean;
};

export function StateView({
  kind,
  title,
  description,
  badge,
  icon,
  actions,
  compact = false,
}: StateViewProps) {
  const role = kind === "error" ? "alert" : kind === "loading" ? "status" : undefined;
  const visual = icon ?? (
    kind === "loading" ? <LoaderCircle className="spin" /> :
    kind === "error" ? <CircleAlert /> :
    <Inbox />
  );

  return (
    <section
      className={`state-view state-${kind}${compact ? " state-compact" : ""}`}
      role={role}
      aria-live={kind === "loading" ? "polite" : undefined}
    >
      <div className="state-icon" aria-hidden="true">{visual}</div>
      {badge && <span className="state-badge">{badge}</span>}
      <h2>{title}</h2>
      {description && <p className="state-description">{description}</p>}
      {actions && <div className="state-actions">{actions}</div>}
    </section>
  );
}
