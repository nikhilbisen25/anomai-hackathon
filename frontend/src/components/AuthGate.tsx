"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";

import { clearSession, getUser, installAuthFetch, type SessionUser } from "@/lib/session";

/**
 * Wraps the admin area.
 *
 * Two jobs: install the bearer-token interceptor before any child fetches, and
 * bounce signed-out visitors to the sign-in screen.
 *
 * This is a convenience, not a security boundary. Every /admin route renders
 * from data the API refuses to return without a valid token, so removing this
 * component would produce empty panels, not a data leak.
 */
export default function AuthGate({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const [state, setState] = useState<"checking" | "in" | "out">("checking");

  useEffect(() => {
    installAuthFetch(() => {
      // The API rejected our token. Sign out rather than showing blank panels.
      setState("out");
      router.replace("/login");
    });

    const user: SessionUser | null = getUser();
    if (!user) {
      setState("out");
      router.replace("/login");
      return;
    }

    // Confirm with the server rather than trusting localStorage: the token may
    // have expired, or the signing secret may have rotated on restart.
    let cancelled = false;
    fetch("/api/auth/me")
      .then((r) => (r.ok ? r.json() : Promise.reject(new Error("unauthorised"))))
      .then(() => !cancelled && setState("in"))
      .catch(() => {
        if (cancelled) return;
        clearSession();
        setState("out");
        router.replace("/login");
      });

    return () => {
      cancelled = true;
    };
  }, [router]);

  if (state === "checking") {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#0D0D0D] text-sm text-[#777]">
        Verifying your session&hellip;
      </div>
    );
  }

  if (state === "out") {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#0D0D0D] text-sm text-[#777]">
        Redirecting to sign in&hellip;
      </div>
    );
  }

  return <>{children}</>;
}
