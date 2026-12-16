"use client";

import { useCallback, useEffect, useState } from "react";

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
    public fields: Record<string, string> = {},
  ) {
    super(message);
  }
}

// Set by the session provider, so any expired session is handled in one place.
let onSessionLost: () => void = () => {};
export const setSessionLostHandler = (handler: () => void) => {
  onSessionLost = handler;
};

const csrfToken = () => document.cookie.match(/(?:^|; )csrftoken=([^;]+)/)?.[1] ?? "";

export async function api<T>(path: string, options: { body?: unknown; signal?: AbortSignal } = {}) {
  const sending = "body" in options;
  let response: Response;
  try {
    response = await fetch(`/api${path}`, {
      method: sending ? "POST" : "GET",
      headers: sending ? { "Content-Type": "application/json", "X-CSRFToken": csrfToken() } : {},
      body: sending ? JSON.stringify(options.body) : undefined,
      signal: options.signal,
      cache: "no-store",
    });
  } catch (error) {
    if (options.signal?.aborted) throw error;
    throw new ApiError(0, "The server could not be reached. Check your connection and try again.");
  }
  if (response.ok) return (response.status === 204 ? undefined : await response.json()) as T;
  throw await readError(response);
}

async function readError(response: Response) {
  if (response.status === 401) onSessionLost();
  if (response.status >= 500)
    return new ApiError(response.status, "Something went wrong on the server. Try again in a moment.");
  if (response.status === 429)
    return new ApiError(429, "Too many attempts for this account. Wait a minute, then try again.");
  const body = await response.json().catch(() => ({}));
  const fields: Record<string, string> = {};
  for (const [key, value] of Object.entries(body))
    fields[key] = String(Array.isArray(value) ? value[0] : value);
  return new ApiError(response.status, fields.detail ?? "Check the highlighted fields.", fields);
}

/** Loads data, and loads it again when the person comes back to this tab. */
export function useApi<T>(path: string) {
  const [data, setData] = useState<T>();
  const [error, setError] = useState<ApiError>();

  const reload = useCallback(async () => {
    try {
      setData(await api<T>(path));
      setError(undefined);
    } catch (caught) {
      setError(caught as ApiError);
    }
  }, [path]);

  useEffect(() => {
    reload();
    window.addEventListener("focus", reload);
    return () => window.removeEventListener("focus", reload);
  }, [reload]);

  return { data, error, reload, setData };
}
