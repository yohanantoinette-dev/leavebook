"use client";

import { useEffect, useRef, useState, type ReactNode } from "react";
import { statusLabel } from "@/lib/format";
import type { Status } from "@/lib/types";

export const StatusBadge = ({ status }: { status: Status }) => (
  <span className={`badge ${status}`}>{statusLabel[status]}</span>
);

export const Loading = () => <p className="muted" role="status">Loading…</p>;

export const ErrorBox = ({ message, onRetry }: { message: string; onRetry?: () => void }) => (
  <div className="notice bad" role="alert">
    <p>{message}</p>
    {onRetry && <button onClick={onRetry}>Try again</button>}
  </div>
);

/** A button that asks once more, in place, before doing something that cannot be undone. */
export function ConfirmButton({
  label,
  question,
  confirmLabel,
  onConfirm,
  onAsk,
  className = "",
}: {
  label: string;
  question: ReactNode;
  confirmLabel: string;
  onConfirm: () => Promise<void>;
  /** Return false to stop before asking, for example when a field is missing. */
  onAsk?: () => boolean;
  className?: string;
}) {
  const [asking, setAsking] = useState(false);
  const [busy, setBusy] = useState(false);
  const box = useRef<HTMLDivElement>(null);
  const opener = useRef<HTMLButtonElement>(null);
  const returnFocus = useRef(false);

  useEffect(() => {
    if (asking) box.current?.focus();
    else if (returnFocus.current) opener.current?.focus();
    returnFocus.current = asking;
  }, [asking]);

  if (!asking)
    return (
      <button ref={opener} type="button" className={className} onClick={() => setAsking(onAsk?.() ?? true)}>
        {label}
      </button>
    );

  return (
    <div
      ref={box}
      className="confirm"
      role="group"
      aria-label={label}
      tabIndex={-1}
      onKeyDown={(event) => event.key === "Escape" && !busy && setAsking(false)}
    >
      <p>{question}</p>
      <div className="actions">
        <button
          type="button"
          className={className}
          disabled={busy}
          onClick={async () => {
            setBusy(true);
            await onConfirm();
            setBusy(false);
            setAsking(false);
          }}
        >
          {busy ? "Saving…" : confirmLabel}
        </button>
        <button type="button" disabled={busy} onClick={() => setAsking(false)}>Go back</button>
      </div>
    </div>
  );
}
