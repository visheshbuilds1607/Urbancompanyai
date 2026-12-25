"use client";
import { useCallback, useEffect, useState } from "react";

export async function api<T>(path: string, body?: unknown): Promise<T> {
  const response = await fetch(path, body === undefined ? undefined : {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
  });
  if (!response.ok) {
    const detail = await response.json().then((j) => j.detail).catch(() => null);
    throw new Error(typeof detail === "string" ? detail : `Request failed (${response.status})`);
  }
  return response.json();
}

/** GET with loading and error state; keeps the previous data while refetching. */
export function useApi<T>(path: string) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    let live = true;
    setLoading(true);
    setError(null);
    api<T>(path)
      .then((d) => live && setData(d))
      .catch((e: Error) => live && setError(e.message))
      .finally(() => live && setLoading(false));
    return () => { live = false; };
  }, [path, attempt]);
  const retry = useCallback(() => setAttempt((a) => a + 1), []);
  return { data, error, loading, retry };
}

export type Meta = {
  markets: string[]; categories: string[]; history_start: string; history_end: string; planning_dates: string[];
  categories_config: Record<string, { price: number; take: number; supplies: number; rework: number; job: number; travel: number }>;
  sim: Record<string, number>; platform_fee: number; gateway_pct: number; support_cost: number; lost_booking_cost: number;
};

export type Kpis = {
  total_bookings: number; forecast_demand: number | null; capacity_jobs: number; fulfilment_rate: number | null;
  cancellation_rate: number | null; utilisation: number | null; aov: number | null; gsv: number; revenue: number;
  contribution: number; contribution_pct_revenue: number | null;
};

export type Daily = {
  date: string; completed: number; cancelled: number; unfulfilled: number; demand: number; capacity: number;
  forecast: number | null; utilisation: number | null;
};

export type Overview = {
  filters: { start: string; end: string; market: string | null; category: string | null };
  kpis: Kpis; previous: Kpis | null; forecast_days: number; days: number; daily: Daily[];
  categories: { category: string; bookings: number; fulfilment_rate: number; revenue: number; contribution: number;
    contribution_per_job: number | null; contribution_pct_revenue: number | null }[];
  markets: { market: string; bookings: number; fulfilment_rate: number | null; cancellation_rate: number | null;
    utilisation: number | null; contribution: number }[];
};

export type Status = "Critical" | "Watch" | "Healthy" | "Surplus";

export type GapRow = {
  market: string; category: string; demand: number; capacity: number; fulfilled: number; unfulfilled: number;
  cover: number | null; fulfilment_rate: number; utilisation: number; contribution: number; status: Status;
};

type Scores = { mae_slot: number; rmse_slot: number; mae_market_category_day: number; wape_city_day: number; bias: number };

export type Intelligence = {
  window: string[];
  totals: Totals;
  markets: (GapRow & { action: string; nearby: string[] })[];
  categories: GapRow[];
  cells: GapRow[];
  series: { date: string; actual: number | null; forecast: number; baseline: number }[];
  metrics: { model: string; baseline: string; backtest_start: string; backtest_end: string; folds: number;
    horizon_days: number; model_scores: Scores; baseline_scores: Scores };
  validation: { days: number; predicted_fulfilment: number; observed_fulfilment: number };
  thresholds: Record<string, number>;
};

export type Totals = {
  demand: number; cancelled: number; fulfilled: number; unfulfilled: number; capacity: number;
  fulfilment_rate: number; utilisation: number; gsv: number; partner_payouts: number; commission: number;
  platform_fees: number; revenue: number; incentives: number; gateway: number; support: number; supplies: number;
  rework: number; lost_booking_cost: number; partner_cost: number; contribution: number;
};

export type Simulation = {
  market: string; window: string[];
  baseline: { city: Totals; market: Totals };
  scenario: { city: Totals; market: Totals };
  bridge: { step: string; contribution_change: number; fulfilled_change: number }[];
  by_category: { category: string; partners: number; partner_change: number; baseline_fulfilment: number;
    scenario_fulfilment: number; baseline_contribution: number; scenario_contribution: number }[];
  added: Record<string, number>;
  moved: { from_market: string; category: string }[];
  supply_uplift: number; notes: string[]; nearby: string[];
  curve: { added: number; fulfilment_rate: number; utilisation: number; contribution: number }[];
};

export type Plan = {
  objective: string; baseline: Totals; after_moves: Totals; after_hires: Totals;
  moves: { category: string; from_market: string; to_market: string; contribution_gain: number; fulfilled_gain: number }[];
  hires: { market: string; category: string; contribution_gain: number; fulfilled_gain: number }[];
};
