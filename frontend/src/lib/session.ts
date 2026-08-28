/**
 * Client-side session handling.
 *
 * Important framing: none of this is the access control. The server decides what
 * a user may read -- see backend/auth.py. This module only carries the bearer
 * token and remembers who is signed in so the UI can render the right things.
 * Clearing localStorage here does not grant anyone extra data; it just signs
 * them out.
 */

export type Scope = { brands: string[]; datasets: string[]; campaigns: string[] };

export type SessionUser = {
  email: string;
  name: string;
  role: "admin" | "marketer";
  brand: string | null;
  scope: Scope;
  is_admin: boolean;
};

const TOKEN_KEY = "anomai_token";
const USER_KEY = "anomai_user";

export function getToken(): string | null {
  if (typeof window === "undefined") return null;
  try {
    return window.localStorage.getItem(TOKEN_KEY);
  } catch {
    return null;
  }
}

export function getUser(): SessionUser | null {
  if (typeof window === "undefined") return null;
  try {
    const raw = window.localStorage.getItem(USER_KEY);
    return raw ? (JSON.parse(raw) as SessionUser) : null;
  } catch {
    return null;
  }
}

export function setSession(token: string, user: SessionUser): void {
  try {
    window.localStorage.setItem(TOKEN_KEY, token);
    window.localStorage.setItem(USER_KEY, JSON.stringify(user));
  } catch {
    /* private mode: the session simply will not persist */
  }
}

export function clearSession(): void {
  try {
    window.localStorage.removeItem(TOKEN_KEY);
    window.localStorage.removeItem(USER_KEY);
    // Legacy keys from the previous client-only "auth". Remove them so no code
    // path can still read a role that was never verified by anything.
    for (const stale of [
      "anomai_user_role",
      "anomai_active_tenant",
      "anomai_user_email",
      "anomai_user_name",
    ]) {
      window.localStorage.removeItem(stale);
    }
  } catch {
    /* ignore */
  }
}

export async function login(email: string, password: string): Promise<SessionUser> {
  const res = await fetch("/api/auth/login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password }),
  });

  if (!res.ok) {
    let detail = "Sign-in failed. Please try again.";
    try {
      const body = await res.json();
      if (body?.detail) detail = body.detail;
    } catch {
      /* keep the default */
    }
    throw new Error(detail);
  }

  const body = (await res.json()) as { token: string; user: SessionUser };
  setSession(body.token, body.user);
  return body.user;
}

/**
 * Attach the bearer token to same-origin /api requests, once per page load.
 *
 * The dashboard has ~30 hand-written fetch("/api/...") call sites. Wrapping
 * fetch centrally is far less error-prone than editing each one and forgetting
 * the thirty-first. Only same-origin /api/* URLs are touched, an existing
 * Authorization header always wins, and a 401 clears the session so the app
 * falls back to the sign-in screen instead of rendering empty panels.
 */
let installed = false;

export function installAuthFetch(onUnauthorized?: () => void): void {
  if (installed || typeof window === "undefined") return;
  installed = true;

  const original = window.fetch.bind(window);

  window.fetch = async (input: RequestInfo | URL, init?: RequestInit) => {
    let url = "";
    if (typeof input === "string") url = input;
    else if (input instanceof URL) url = input.toString();
    else if (input && typeof (input as Request).url === "string") url = (input as Request).url;

    const sameOriginApi =
      url.startsWith("/api/") ||
      (typeof window !== "undefined" && url.startsWith(`${window.location.origin}/api/`));

    if (!sameOriginApi) return original(input as any, init);

    const token = getToken();
    const headers = new Headers(init?.headers || (input as Request)?.headers || undefined);
    if (token && !headers.has("Authorization")) {
      headers.set("Authorization", `Bearer ${token}`);
    }

    const response = await original(input as any, { ...init, headers });

    if (response.status === 401) {
      clearSession();
      onUnauthorized?.();
    }
    return response;
  };
}
