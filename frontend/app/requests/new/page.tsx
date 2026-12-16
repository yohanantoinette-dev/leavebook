"use client";

import { useRouter } from "next/navigation";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { Planner } from "@/components/Planner";
import { Shell } from "@/components/Shell";
import { ErrorBox } from "@/components/ui";
import { api, ApiError } from "@/lib/api";
import { countDays, typeLabel } from "@/lib/format";
import type { LeaveRequest, LeaveType, Preview, User } from "@/lib/types";

const hints: Record<LeaveType, string> = {
  annual: "Uses your yearly allowance. The days are held while you wait for a decision.",
  sick: "Does not use annual leave. Can start up to 30 days ago.",
  unpaid: "Does not use annual leave.",
};

function RequestForm({ user }: { user: User }) {
  const router = useRouter();
  const [type, setType] = useState<LeaveType>("annual");
  const [start, setStart] = useState("");
  const [end, setEnd] = useState("");
  const [reason, setReason] = useState("");
  const [preview, setPreview] = useState<Preview>();
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [failure, setFailure] = useState("");
  const [busy, setBusy] = useState(false);
  const form = useRef<HTMLFormElement>(null);

  // Ask the server what these dates mean. It applies the same rules again when sending.
  useEffect(() => {
    setPreview(undefined);
    setErrors({});
    if (!start || !end) return;
    const controller = new AbortController();
    const timer = setTimeout(() => {
      const query = new URLSearchParams({ leave_type: type, start_date: start, end_date: end });
      api<Preview>(`/leave-requests/preview?${query}`, { signal: controller.signal })
        .then((result) => {
          setPreview(result);
          setErrors(result.problems);
        })
        .catch(() => {}); // A missing preview must not stop anyone: sending still checks.
    }, 250);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [type, start, end]);

  function fail(fields: Record<string, string>) {
    setErrors(fields);
    const first = ["start_date", "end_date", "reason"].find((name) => fields[name]);
    if (first) form.current?.querySelector<HTMLElement>(`[name=${first}]`)?.focus();
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    setFailure("");
    const missing: Record<string, string> = {};
    if (!start) missing.start_date = "Choose the first day.";
    if (!end) missing.end_date = "Choose the last day.";
    if (!start || !end) return fail(missing);
    setBusy(true);
    try {
      const created = await api<LeaveRequest>("/leave-requests", {
        body: { leave_type: type, start_date: start, end_date: end, reason },
      });
      router.push(`/requests/${created.id}?sent=1`);
    } catch (caught) {
      const error = caught as ApiError;
      if (error.status === 400) fail(error.fields);
      else setFailure(error.message);
      setBusy(false);
    }
  }

  const describe = (name: string) => ({
    "aria-invalid": Boolean(errors[name]),
    "aria-describedby": errors[name] ? `${name}-error` : undefined,
  });
  const problem = (name: string) =>
    errors[name] && <p className="field-error" id={`${name}-error`}>{errors[name]}</p>;
  const ready = preview && preview.working_days !== null;

  return (
    <form ref={form} className="sheet form" onSubmit={submit} noValidate>
      {failure && <ErrorBox message={failure} />}
      <fieldset>
        <legend>Type of leave</legend>
        {(Object.keys(typeLabel) as LeaveType[]).map((value) => (
          <label key={value} className="choice">
            <input
              type="radio"
              name="leave_type"
              value={value}
              checked={type === value}
              onChange={() => setType(value)}
            />
            <span><strong>{typeLabel[value]}</strong><small>{hints[value]}</small></span>
          </label>
        ))}
      </fieldset>

      <div className="pair">
        <div>
          <label htmlFor="start">First day off</label>
          <input
            id="start" name="start_date" type="date" value={start} {...describe("start_date")}
            onChange={(event) => setStart(event.target.value)}
            onBlur={() => start && !end && setEnd(start)}
          />
          {problem("start_date")}
        </div>
        <div>
          <label htmlFor="end">Last day off</label>
          <input
            id="end" name="end_date" type="date" value={end} {...describe("end_date")}
            onChange={(event) => setEnd(event.target.value)}
          />
          {problem("end_date")}
        </div>
      </div>

      <div className="effect" aria-live="polite">
        {ready ? (
          <>
            <p>
              <strong>{countDays(preview.working_days!)}</strong>
              {preview.years.map((year) => (
                <span key={year.year}>
                  {preview.years.length > 1 ? ` ${year.days} in ${year.year},` : ","} leaving {year.remaining} of your {year.year} annual leave.
                </span>
              ))}
            </p>
            <Planner start={start} end={end} rows={[{ key: "me", name: "You", start, end, tone: "draft" }]} />
          </>
        ) : (
          <p className="muted">
            {errors.start_date || errors.end_date
              ? "Fix the dates to see how many days this uses."
              : "Choose your dates to see how many working days this uses. Weekends are not counted."}
          </p>
        )}
      </div>

      <label htmlFor="reason">Reason <span className="muted">(optional)</span></label>
      <textarea
        id="reason" name="reason" rows={3} maxLength={500} value={reason} {...describe("reason")}
        onChange={(event) => setReason(event.target.value)}
      />
      <p className="hint">{user.manager?.name} will see this. Leave out medical details.</p>
      {problem("reason")}

      <button className="primary" disabled={busy}>
        {busy ? "Sending…" : `Send to ${user.manager?.name}`}
      </button>
    </form>
  );
}

export default function Page() {
  return (
    <Shell title="Request leave" role="employee">
      {(user) => (
        <>
          <h1>Request leave</h1>
          <RequestForm user={user} />
        </>
      )}
    </Shell>
  );
}
