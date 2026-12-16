"use client";

import { useRouter } from "next/navigation";
import { use, useEffect, useState, type FormEvent } from "react";
import { ErrorBox } from "@/components/ui";
import { ApiError } from "@/lib/api";
import { homeFor, useSession } from "@/lib/session";

/** Only follow links inside this app, so a crafted ?next= cannot send people elsewhere. */
function safePath(next?: string) {
  if (!next) return null;
  const url = new URL(next, window.location.origin);
  return url.origin === window.location.origin && url.pathname !== "/login" ? url.pathname : null;
}

export default function Login({
  searchParams,
}: {
  searchParams: Promise<{ next?: string; expired?: string }>;
}) {
  const { next, expired } = use(searchParams);
  const { session, error: sessionError, retry, signIn } = useSession();
  const router = useRouter();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const user = session?.user;

  useEffect(() => {
    if (user) router.replace(safePath(next) ?? homeFor(user));
  }, [user, next, router]);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const email = String(form.get("email")).trim();
    const password = String(form.get("password"));
    if (!email || !password) return setError("Enter your email and password.");
    setBusy(true);
    setError("");
    try {
      await signIn(email, password);
    } catch (caught) {
      setError((caught as ApiError).message);
      setBusy(false);
    }
  }

  return (
    <main className="login">
      <title>Sign in | Leavebook</title>
      <div className="login-intro">
        <p className="brand">Leavebook</p>
        <p>Ask for time off, get an answer, and find it again later.</p>
      </div>
      <form onSubmit={submit} noValidate>
        <h1>Sign in</h1>
        {expired && !error && (
          <p className="notice" role="status">Your session ended. Sign in to carry on.</p>
        )}
        {sessionError && <ErrorBox message={sessionError.message} onRetry={retry} />}
        {error && <ErrorBox message={error} />}
        <label htmlFor="email">Work email</label>
        <input id="email" name="email" type="email" autoComplete="username" autoFocus />
        <label htmlFor="password">Password</label>
        <input id="password" name="password" type="password" autoComplete="current-password" />
        <button className="primary" disabled={busy || !session}>{busy ? "Signing in…" : "Sign in"}</button>
      </form>
    </main>
  );
}
