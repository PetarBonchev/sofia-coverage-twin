// Shared states and controls (core/view/usability).
import { useId, useState, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { Rings } from "../style/Rings";

/** Rule 1: anything not obvious sits behind an `i`. */
export function Info({ text }: { text: string }) {
  const [open, setOpen] = useState(false);
  const id = useId();
  const { t } = useTranslation();
  return (
    <span className="info">
      <button type="button" className="info-btn" aria-label={t("ui.more_info")} aria-expanded={open}
        aria-controls={id} onClick={() => setOpen((v) => !v)}>i</button>
      {open && <span id={id} role="note" className="info-text">{text}</span>}
    </span>
  );
}

/** Rule 4: one sentence where it happened, in the error colour; no pop-up. */
export function ErrorLine({ children }: { children: ReactNode }) {
  return <p role="alert" className="error-line">{children}</p>;
}

/** Rule 3: the ring motif and the one action that fills the screen. */
export function Empty({ action, onAction }: { action: string; onAction: () => void }) {
  return (
    <div className="empty">
      <Rings size={64} count={4} />
      <button type="button" className="btn btn-primary" onClick={onAction}>{action}</button>
    </div>
  );
}

/** Rule 6: status in words, a glyph only when needed. */
export function Status({ kind, children }: { kind: "ok" | "warning" | "error" | "plain"; children: ReactNode }) {
  const glyph = kind === "ok" ? "✓ " : kind === "warning" || kind === "error" ? "! " : "";
  return <span className={`status status-${kind}`}>{glyph}{children}</span>;
}

/** Rule 2: a thin line growing along the bottom edge of the top strip. */
export function ComputingLine({ progress }: { progress: number | null }) {
  const { t } = useTranslation();
  if (progress === null) return null;
  return (
    <div className="computing" role="progressbar" aria-label={t("ui.computing")} aria-valuemin={0} aria-valuemax={1}
      aria-valuenow={progress}>
      <div className="computing-bar" style={{ width: `${Math.max(2, progress * 100)}%` }} />
    </div>
  );
}

/** Rule 7: a control that cannot be used yet is greyed and takes no click. */
export function NotReady({ ready, children }: { ready: boolean; children: ReactNode }) {
  return <span className={ready ? undefined : "not-ready"} aria-disabled={!ready || undefined}
    onClickCapture={(e) => { if (!ready) { e.preventDefault(); e.stopPropagation(); } }}>{children}</span>;
}

/** Rule 11: confirmation only for deleting; it names exactly what is deleted. */
export function ConfirmDelete({ question, onConfirm, onCancel }: { question: string; onConfirm: () => void; onCancel: () => void }) {
  const { t } = useTranslation();
  return (
    <div role="dialog" aria-modal="true" aria-label={question} className="confirm box">
      <p>{question}</p>
      <div className="confirm-actions">
        <button type="button" className="btn" onClick={onCancel}>{t("ui.cancel")}</button>
        <button type="button" className="btn btn-danger" onClick={onConfirm}>{t("ui.delete")}</button>
      </div>
    </div>
  );
}
