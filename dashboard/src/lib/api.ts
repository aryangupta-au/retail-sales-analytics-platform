import type { Analysis } from "./types";

const API_BASE = import.meta.env.VITE_API_BASE ?? "http://127.0.0.1:8000";

export interface AnalysisFilters {
  store?: string;
  channel?: "in-store" | "online" | "click-and-collect";
  from?: string;
  to?: string;
}

/** Fetch the full analysis payload; throws with the API's error message. */
export async function fetchAnalysis(
  filters: AnalysisFilters = {},
  token?: string,
): Promise<Analysis> {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(filters)) {
    if (value) params.set(key, value);
  }
  const response = await fetch(`${API_BASE}/api/analysis?${params.toString()}`, {
    headers: token ? { Authorization: `Bearer ${token}` } : undefined,
  });
  if (!response.ok) {
    const payload = (await response.json().catch(() => ({}))) as { error?: string };
    throw new Error(payload.error ?? `API request failed (${response.status})`);
  }
  return (await response.json()) as Analysis;
}

const aud = new Intl.NumberFormat("en-AU", {
  style: "currency",
  currency: "AUD",
});

export function formatAud(value: number | null | undefined): string {
  return value === null || value === undefined ? "—" : aud.format(value);
}

export function formatPct(value: number | null | undefined): string {
  return value === null || value === undefined ? "—" : `${value.toFixed(2)}%`;
}
