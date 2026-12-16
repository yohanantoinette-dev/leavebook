"use client";

import { RequestList } from "@/components/RequestList";
import { Shell } from "@/components/Shell";
import { ErrorBox, Loading } from "@/components/ui";
import { useApi } from "@/lib/api";
import type { LeaveRequest } from "@/lib/types";

function TeamRequests() {
  const waiting = useApi<LeaveRequest[]>("/leave-requests?status=pending");
  const all = useApi<LeaveRequest[]>("/leave-requests");
  const error = waiting.error ?? all.error;
  const retry = () => { waiting.reload(); all.reload(); };

  if (!waiting.data || !all.data)
    return error ? <ErrorBox message={error.message} onRetry={retry} /> : <Loading />;
  return (
    <>
      {error && <ErrorBox message={`This may be out of date. ${error.message}`} onRetry={retry} />}
      <RequestList
        showEmployee
        heading="Waiting for you"
        requests={waiting.data}
        empty={<p>You are up to date. New requests from your team appear here, longest waiting first.</p>}
      />
      <RequestList
        showEmployee
        heading="Decided and cancelled"
        requests={all.data.filter((item) => item.status !== "pending")}
        empty={<p>Requests you have decided will appear here.</p>}
      />
    </>
  );
}

export default function Page() {
  return (
    <Shell title="Team requests" role="manager">
      {() => (
        <>
          <h1>Team requests</h1>
          <TeamRequests />
        </>
      )}
    </Shell>
  );
}
