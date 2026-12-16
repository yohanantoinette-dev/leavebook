import Link from "next/link";
import { countDays, showMoment, showRange, typeLabel } from "@/lib/format";
import type { LeaveRequest } from "@/lib/types";
import { StatusBadge } from "./ui";

export function RequestList({
  heading,
  requests,
  empty,
  showEmployee = false,
}: {
  heading: string;
  requests: LeaveRequest[];
  empty: React.ReactNode;
  showEmployee?: boolean;
}) {
  return (
    <section className="sheet">
      <h2>{heading} <span className="count">{requests.length}</span></h2>
      {requests.length === 0 ? (
        <div className="empty">{empty}</div>
      ) : (
        <ul className="requests">
          {requests.map((item) => {
            const last = item.history[item.history.length - 1];
            const dates = showRange(item.start_date, item.end_date);
            return (
              <li key={item.id}>
                <div>
                  <Link href={`/requests/${item.id}`}>
                    {showEmployee ? `${item.employee.name}, ${dates}` : dates}
                  </Link>
                  {item.unread && <span className="new">New</span>}
                  <p>{typeLabel[item.leave_type]}, {countDays(item.working_days)}</p>
                </div>
                <div className="latest">
                  <StatusBadge status={item.status} />
                  <p>
                    {last.action === "submitted" ? "Sent" : `By ${last.actor.name} on`}{" "}
                    {showMoment(last.created_at)}
                  </p>
                  {last.note && <p className="note">{last.note}</p>}
                </div>
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}
