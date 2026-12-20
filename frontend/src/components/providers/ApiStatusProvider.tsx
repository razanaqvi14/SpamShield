"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { fetchHealth } from "@/lib/api";
import type { HealthResponse } from "@/lib/types";

/**
 * Shares the backend's liveness across the page.
 *
 * Pinging /health on first load also starts waking a sleeping Render Free instance, so by
 * the time someone has typed a message the API is usually ready. /health performs no
 * database query, so this never wakes the Neon database.
 */
export type ApiStatus = "checking" | "waking" | "online" | "degraded" | "offline";

interface ApiStatusValue {
  status: ApiStatus;
  health: HealthResponse | null;
  recheck: () => void;
  markOnline: () => void;
  markOffline: () => void;
}

const ApiStatusContext = createContext<ApiStatusValue | null>(null);

const WAKING_AFTER_MS = 3_000;

export function ApiStatusProvider({ children }: { children: React.ReactNode }) {
  const [status, setStatus] = useState<ApiStatus>("checking");
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let active = true;
    const wakingTimer = setTimeout(() => {
      if (active) setStatus((s) => (s === "checking" ? "waking" : s));
    }, WAKING_AFTER_MS);

    fetchHealth()
      .then((res) => {
        if (!active) return;
        setHealth(res);
        setStatus(res.status === "ok" ? "online" : "degraded");
      })
      .catch(() => {
        if (active) setStatus("offline");
      })
      .finally(() => clearTimeout(wakingTimer));

    return () => {
      active = false;
      clearTimeout(wakingTimer);
    };
  }, [attempt]);

  const recheck = useCallback(() => {
    setStatus("checking");
    setAttempt((n) => n + 1);
  }, []);

  const markOnline = useCallback(() => setStatus("online"), []);
  const markOffline = useCallback(() => setStatus("offline"), []);

  const value = useMemo(
    () => ({ status, health, recheck, markOnline, markOffline }),
    [status, health, recheck, markOnline, markOffline],
  );

  return <ApiStatusContext.Provider value={value}>{children}</ApiStatusContext.Provider>;
}

export function useApiStatus(): ApiStatusValue {
  const ctx = useContext(ApiStatusContext);
  if (!ctx) throw new Error("useApiStatus must be used inside <ApiStatusProvider>");
  return ctx;
}
