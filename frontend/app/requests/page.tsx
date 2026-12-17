"use client";

import Link from "next/link";
import { RequestList } from "@/components/RequestList";
import { Shell } from "@/components/Shell";
import { ErrorBox, Loading } from "@/components/ui";
import { useApi } from "@/lib/api";
import type { Balance, LeaveRequest } from "@/lib/types";

function BalanceLine({ balance }: { balance: Balance }) {
  const { year, allowance, approved, pending, available } = balance;
  const width = (days: number) => ({ width: `${(days / Math.max(allowance, 1)) * 100}%` });
  return (
    <div className="balance">
      <p><strong>{available} {available === 1 ? "day" : "days"} left</strong> of {allowance} in {year}</p>
      <div className="bar" aria-hidden="true">
        <span className="approved" style={width(approved)} />
        <span className="pending" style={width(pending)} />
      </div>
      <p className="muted">{approved} approved, {pending} waiting for a decision</p>
    </div>
  );
}

function MyLeave() {
  const requests = useApi<LeaveRequest[]>("/leave-requests");
  const balances = useApi<Balance[]>("/balance");
  const error = requests.error ?? balances.error;
  const retry = () => { requests.reload(); balances.reload(); };

  if (!requests.data || !balances.data)
    return error ? <ErrorBox message={error.message} onRetry={retry} /> : <Loading />;

  const waiting = requests.data.filter((item) => item.status === "pending");
  const closed = requests.data.filter((item) => item.status !== "pending");
  const unread = closed.filter((item) => item.unread).length;
  return (
    <>
      {error && <ErrorBox message={`This may be out of date. ${error.message}`} onRetry={retry} />}
      {unread > 0 && (
        <p className="notice" role="status">
          {unread === 1 ? "There is 1 new decision" : `There are ${unread} new decisions`} on your requests. Look for the
          New label below.
        </p>
      )}
      <section className="sheet" aria-labelledby="balance">
        <h2 id="balance">Annual leave</h2>
        <div className="balances">
          {balances.data.map((balance) => <BalanceLine key={balance.year} balance={balance} />)}
        </div>
      </section>
      <RequestList heading="Waiting for a decision" requests={waiting} empty={<p>Nothing is waiting.</p>} />
      <RequestList
        heading="Decided and cancelled"
        requests={closed}
        empty={<p>Decisions on your requests will appear here.</p>}
      />
    </>
  );
}

export default function Page() {
  return (
    <Shell title="My leave" role="employee">
      {() => (
        <>
          <div className="heading">
            <h1>My leave</h1>
            <Link className="button primary" href="/requests/new">Request leave</Link>
          </div>
          <MyLeave />
        </>
      )}
    </Shell>
  );
}
