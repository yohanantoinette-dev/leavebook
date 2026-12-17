"use client";

import Link from "next/link";
import { use, useEffect, useState } from "react";
import { Planner } from "@/components/Planner";
import { Shell } from "@/components/Shell";
import { ConfirmButton, ErrorBox, Loading, StatusBadge } from "@/components/ui";
import { api, ApiError, useApi } from "@/lib/api";
import { countDays, firstName, showMoment, showRange, typeLabel } from "@/lib/format";
import { homeFor } from "@/lib/session";
import type { HistoryEvent, LeaveRequest, User } from "@/lib/types";

const eventText: Record<HistoryEvent["action"], string> = {
  submitted: "sent the request",
  approved: "approved it",
  rejected: "rejected it",
  cancelled: "cancelled it",
};

function outcome(item: LeaveRequest, user: User) {
  const last = item.history[item.history.length - 1];
  const mine = item.employee.id === user.id;
  const who = last.actor.id === user.id ? "You" : last.actor.name;
  if (item.status === "pending")
    return mine
      ? `Waiting for ${user.manager?.name} to decide. The dates are held for you until then.`
      : `${item.employee.name} is waiting for your decision.`;
  if (item.status === "approved") return `${who} approved this leave.`;
  if (item.status === "rejected")
    return `${who} rejected this request.${mine ? " You can send a new one with different dates." : ""}`;
  return `${who} cancelled this request. The dates are free again.`;
}

function Details({ id, sent, user }: { id: string; sent: boolean; user: User }) {
  const { data: item, error, reload, setData } = useApi<LeaveRequest>(`/leave-requests/${id}`);
  const [note, setNote] = useState("");
  const [noteError, setNoteError] = useState("");
  const [failure, setFailure] = useState("");
  const [done, setDone] = useState(sent ? "Request sent." : "");

  // Opening the request counts as reading the decision. If this fails the marker simply stays.
  const unread = item?.unread;
  useEffect(() => {
    if (unread) api(`/leave-requests/${id}/read`, { body: {} }).catch(() => {});
  }, [unread, id]);

  if (!item) {
    if (error?.status === 404)
      return (
        <div className="sheet">
          <h1>Request not found</h1>
          <p>It does not exist, or it belongs to someone whose leave you cannot see.</p>
        </div>
      );
    return error ? <ErrorBox message={error.message} onRetry={reload} /> : <Loading />;
  }

  async function act(action: "approve" | "reject" | "cancel", message: string) {
    setFailure("");
    setDone("");
    try {
      setData(await api<LeaveRequest>(`/leave-requests/${id}/${action}`, { body: { note } }));
      setDone(message);
    } catch (caught) {
      const error = caught as ApiError;
      if (error.fields.note) setNoteError(error.fields.note);
      else setFailure(error.message);
      // 409: it changed elsewhere, for example in another tab. Show what is true now.
      if (error.status === 409) await reload();
    }
  }

  const days = countDays(item.working_days);
  const name = firstName(item.employee.name);
  const mine = item.employee.id === user.id;

  return (
    <>
      <div className="heading">
        <h1>{mine ? "" : `${item.employee.name}, `}{showRange(item.start_date, item.end_date)}</h1>
        <StatusBadge status={item.status} />
      </div>
      {done && <p className="notice good" role="status">{done}</p>}
      {failure && <ErrorBox message={failure} />}

      <section className="sheet">
        <p className="outcome">{outcome(item, user)}</p>
        <dl className="facts">
          <div><dt>Type</dt><dd>{typeLabel[item.leave_type]}</dd></div>
          <div><dt>Length</dt><dd>{days}</dd></div>
          <div><dt>Reason</dt><dd>{item.reason || "None given"}</dd></div>
          {item.leave_type === "annual" &&
            item.balances?.map((balance) => (
              <div key={balance.year}>
                <dt>{balance.year} annual leave</dt>
                <dd>
                  {balance.available} of {balance.allowance} days left
                  {item.can_decide && ", with this request already counted"}
                </dd>
              </div>
            ))}
        </dl>
        <Planner
          start={item.start_date}
          end={item.end_date}
          rows={[
            { key: "own", name: mine ? "You" : item.employee.name, start: item.start_date, end: item.end_date, tone: item.status },
            ...(item.team_away ?? []).map((other) => ({
              key: other.id, name: other.name, start: other.start_date, end: other.end_date, tone: other.status,
            })),
          ]}
        />
        {item.team_away &&
          (item.team_away.length === 0 ? (
            <p>Nobody else in your team has leave on these dates.</p>
          ) : (
            <ul className="away">
              {item.team_away.map((other) => (
                <li key={other.id}>
                  <strong>{other.name}</strong> is {other.status === "approved" ? "away" : "also asking for"}{" "}
                  {showRange(other.start_date, other.end_date)}.
                </li>
              ))}
            </ul>
          ))}
      </section>

      {item.can_decide && (
        <section className="sheet form">
          <h2>Your decision</h2>
          <label htmlFor="note">Note to {name} <span className="muted">(needed to reject)</span></label>
          <textarea
            id="note" rows={3} maxLength={500} value={note}
            aria-invalid={Boolean(noteError)}
            aria-describedby={noteError ? "note-error" : undefined}
            onChange={(event) => { setNote(event.target.value); setNoteError(""); }}
          />
          {noteError && <p className="field-error" id="note-error" role="alert">{noteError}</p>}
          <div className="actions">
            <ConfirmButton
              label="Approve" confirmLabel="Yes, approve" className="approve"
              question={`Approve ${days} for ${name}? You cannot change this afterwards.`}
              onConfirm={() => act("approve", `Approved. ${name} will see this in Leavebook.`)}
            />
            <ConfirmButton
              label="Reject" confirmLabel="Yes, reject" className="reject"
              question={`Reject this request? ${name} will see your note. You cannot change this afterwards.`}
              onAsk={() => {
                if (note.trim()) return true;
                setNoteError(`Give a reason so ${name} knows why.`);
                document.getElementById("note")?.focus();
                return false;
              }}
              onConfirm={() => act("reject", `Rejected. ${name} will see your note in Leavebook.`)}
            />
          </div>
        </section>
      )}

      <section className="sheet">
        <h2>History</h2>
        <ol className="history">
          {item.history.map((event) => (
            <li key={event.id} className={event.action}>
              <p><strong>{event.actor.id === user.id ? "You" : event.actor.name}</strong> {eventText[event.action]}</p>
              <p className="muted">{showMoment(event.created_at)}</p>
              {event.note && <p className="note">{event.note}</p>}
            </li>
          ))}
        </ol>
        {item.can_cancel && (
          <ConfirmButton
            label="Cancel request" confirmLabel="Yes, cancel it" className="reject"
            question={`Cancel this request? ${user.manager?.name} will see that you cancelled it.`}
            onConfirm={() => act("cancel", "Request cancelled.")}
          />
        )}
      </section>
    </>
  );
}

export default function Page({
  params,
  searchParams,
}: {
  params: Promise<{ id: string }>;
  searchParams: Promise<{ sent?: string }>;
}) {
  const { id } = use(params);
  const { sent } = use(searchParams);
  return (
    <Shell title="Leave request">
      {(user) => (
        <>
          <p><Link href={homeFor(user)}>Back to {user.role === "manager" ? "team requests" : "my leave"}</Link></p>
          <Details id={id} sent={Boolean(sent)} user={user} />
        </>
      )}
    </Shell>
  );
}
