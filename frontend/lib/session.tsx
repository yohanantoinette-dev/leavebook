"use client";

import { useRouter } from "next/navigation";
import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import { api, ApiError, setSessionLostHandler } from "./api";
import type { User } from "./types";

type Session = { user: User | null; today: string };
type SessionValue = {
  session?: Session; // undefined until the server has answered
  error?: ApiError;
  signIn: (email: string, password: string) => Promise<void>;
  signOut: () => Promise<void>;
  retry: () => void;
};

const SessionContext = createContext<SessionValue | null>(null);

export function SessionProvider({ children }: { children: ReactNode }) {
  const router = useRouter();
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
      const here = window.location.pathname;
      setSession((old) => (old ? { ...old, user: null } : old));
      router.replace(`/login?expired=1&next=${encodeURIComponent(here)}`);
    });
  }, [load, router]);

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
