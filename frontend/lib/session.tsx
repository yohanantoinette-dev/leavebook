"use client";

import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import { api, ApiError, setSessionLostHandler } from "./api";
import type { User } from "./types";

type Session = { user: User | null; today: string; expired?: boolean };
type SessionValue = {
  session?: Session; // undefined until the server has answered
  error?: ApiError;
  signIn: (email: string, password: string) => Promise<void>;
  signOut: () => Promise<void>;
  retry: () => void;
};

const SessionContext = createContext<SessionValue | null>(null);

export function SessionProvider({ children }: { children: ReactNode }) {
  const [session, setSession] = useState<Session>();
  const [error, setError] = useState<ApiError>();

  const load = useCallback(async () => {
    try {
      setError(undefined);
      setSession(await api<Session>("/auth/session"));
    } catch (caught) {
      setError(caught as ApiError);
    }
  }, []);

  useEffect(() => {
    load();
    setSessionLostHandler(() => {
      // Only record it. The Shell does the redirect, so there is never a second one racing it.
      setSession((old) => (old?.user ? { ...old, user: null, expired: true } : old));
    });
  }, [load]);

  const signIn = async (email: string, password: string) =>
    setSession(await api<Session>("/auth/login", { body: { email, password } }));

  const signOut = async () => {
    await api("/auth/logout", { body: {} });
    // A full page load clears everything the previous person had on screen.
    window.location.assign("/login");
  };

  return (
    <SessionContext value={{ session, error, signIn, signOut, retry: load }}>{children}</SessionContext>
  );
}

export function useSession() {
  const value = useContext(SessionContext);
  if (!value) throw new Error("useSession needs a SessionProvider");
  return value;
}

export const homeFor = (user: User) => (user.role === "manager" ? "/review" : "/requests");
