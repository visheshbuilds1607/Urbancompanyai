"use client";
import Link from "next/link";
import { useState } from "react";
import { Bars, Trend } from "@/components/charts";
import { Badge, Card, ChartCard, Kpi, PageHeader, Select, State, Table } from "@/components/ui";
import { useApi, type Intelligence, type Kpis, type Meta, type Overview } from "@/lib/api";
import { num, pct, rupees, shortDate } from "@/lib/format";

const PERIODS: Record<string, number> = { "Last 7 days": 7, "Last 28 days": 28, "Last 90 days": 90, "All 6 months": 183 };

function addDays(iso: string, n: number) {
  const d = new Date(`${iso}T00:00:00Z`);
  d.setUTCDate(d.getUTCDate() + n);
  return d.toISOString().slice(0, 10);
}

export default function OverviewPage() {
  const meta = useApi<Meta>("/api/meta");
  const [period, setPeriod] = useState("Last 28 days");
  const [custom, setCustom] = useState({ start: "2026-11-01", end: "2026-11-30" });
  const [market, setMarket] = useState("");
  const [category, setCategory] = useState("");

  const end = period === "Custom" ? custom.end : "2026-11-30";
  const start = period === "Custom" ? custom.start : addDays(end, -(PERIODS[period] - 1));
  const query = new URLSearchParams({ start, end, ...(market && { market }), ...(category && { category }) });
  const overview = useApi<Overview>(`/api/overview?${query}`);
  const intel = useApi<Intelligence>(`/api/intelligence${category ? `?category=${encodeURIComponent(category)}` : ""}`);
  const d = overview.data;

  const change = (key: keyof Kpis, kind: "rel" | "pts" = "rel") => {
    const now = d?.kpis[key], before = d?.previous?.[key];
    if (now == null || before == null || (kind === "rel" && before === 0)) return null;
    const value = kind === "pts" ? now - before : now / before - 1;
    const text = kind === "pts" ? `${value >= 0 ? "+" : ""}${(value * 100).toFixed(1)} pts` : `${value >= 0 ? "+" : ""}${(value * 100).toFixed(1)}%`;
    return { value, text: `${text} vs prior period` };
  };

  const alerts = (intel.data?.markets ?? [])
    .filter((m) => (m.status === "Critical" || m.status === "Watch") && (!market || m.market === market))
    .sort((a, b) => a.fulfilment_rate - b.fulfilment_rate)
    .slice(0, 4);

  return (
    <>
      <PageHeader title="Operations Overview" subtitle="Marketplace performance across Gurugram micro-markets. Observed values come from the synthetic booking records.">
        <div className="flex flex-wrap items-end gap-2">
          <Select label="Date" value={period} onChange={setPeriod} options={[...Object.keys(PERIODS), "Custom"]} />
          {period === "Custom" && (["start", "end"] as const).map((k) => (
            <label key={k} className="flex flex-col gap-1 text-xs font-medium text-slate-500">
              {k === "start" ? "From" : "To"}
              <input type="date" min="2026-06-01" max="2026-11-30" value={custom[k]}
                onChange={(e) => e.target.value && setCustom({ ...custom, [k]: e.target.value })}
                className="h-9 rounded-lg border border-slate-300 bg-white px-2 text-sm text-slate-900" />
            </label>
          ))}
          <Select label="Micro-market" value={market} onChange={setMarket} options={meta.data?.markets ?? []} all="All micro-markets" />
          <Select label="Service category" value={category} onChange={setCategory} options={meta.data?.categories ?? []} all="All categories" />
        </div>
      </PageHeader>

      <State {...overview} hasData={!!d} />
      {d && (
        <div className={overview.loading ? "opacity-60" : ""}>
          <p className="mb-3 text-xs text-slate-500">{shortDate(d.filters.start)} – {shortDate(d.filters.end)} 2026 · {d.days} days</p>
          <div className="grid grid-cols-2 gap-3 xl:grid-cols-4">
            <Kpi label="Total bookings" value={num(d.kpis.total_bookings)} change={change("total_bookings")} hint="All valid requests" />
            <Kpi label="Forecasted demand" value={num(d.kpis.forecast_demand)}
              hint={d.forecast_days === 0 ? "Backtest starts 1 Aug" : d.forecast_days < d.days ? `Covers ${d.forecast_days} of ${d.days} days` : "Out-of-sample model forecast"} />
            <Kpi label="Available partner capacity" value={num(d.kpis.capacity_jobs)} change={change("capacity_jobs")} hint="Jobs the attending partners could do" />
            <Kpi label="Fulfilment rate" value={pct(d.kpis.fulfilment_rate)} change={change("fulfilment_rate", "pts")} hint="Completed / valid bookings" />
            <Kpi label="Cancellation rate" value={pct(d.kpis.cancellation_rate)} change={change("cancellation_rate", "pts")} goodWhenUp={false} hint="Cancelled / valid bookings" />
            <Kpi label="Partner utilisation" value={pct(d.kpis.utilisation)} change={change("utilisation", "pts")} hint="Job time / available time" />
            <Kpi label="Average order value" value={rupees(d.kpis.aov, false)} change={change("aov")} hint="GSV / completed bookings" />
            <Kpi label="Est. contribution margin" value={rupees(d.kpis.contribution)} change={change("contribution")}
              hint={`${pct(d.kpis.contribution_pct_revenue)} of ${rupees(d.kpis.revenue)} revenue · GSV ${rupees(d.kpis.gsv)}`} />
          </div>

          {alerts.length > 0 && (
            <Card className="mt-4" title="Operational alerts" note="Simulated for the next 7 days (1–7 Dec)"
              action={<Link href="/demand" className="text-xs font-semibold text-blue-700 hover:underline">View analysis</Link>}>
              <ul className="grid gap-2 md:grid-cols-2">
                {alerts.map((a) => (
                  <li key={a.market} className="rounded-lg border border-slate-200 p-3">
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-sm font-semibold">{a.market}</span><Badge status={a.status} />
                    </div>
                    <p className="mt-1 text-xs text-slate-600">{pct(a.fulfilment_rate)} fulfilment, ~{num(a.unfulfilled)} requests unfulfilled. {a.action}</p>
                  </li>
                ))}
              </ul>
            </Card>
          )}

          <div className="mt-4 grid gap-4 xl:grid-cols-2">
            <ChartCard title="Daily booking trends" note="Bookings by outcome"
              columns={["Date", "Completed", "Cancelled", "Unfulfilled"]}
              rows={d.daily.map((r) => [shortDate(r.date), r.completed, r.cancelled, r.unfulfilled])}>
              <Bars data={d.daily} category="date" stacked series={[
                { key: "completed", name: "Completed", color: "var(--series-1)" },
                { key: "cancelled", name: "Cancelled", color: "var(--series-muted)" },
                { key: "unfulfilled", name: "Unfulfilled", color: "var(--series-2)" },
              ]} />
            </ChartCard>
            <ChartCard title="Actual vs forecasted demand" note="Forecasts were made before the day, on data available then"
              columns={["Date", "Actual", "Forecast"]}
              rows={d.daily.map((r) => [shortDate(r.date), r.demand, r.forecast == null ? "–" : Math.round(r.forecast)])}>
              <Trend data={d.daily} series={[
                { key: "demand", name: "Actual", color: "var(--series-1)" },
                { key: "forecast", name: "Forecast", color: "var(--series-2)", dashed: true },
              ]} />
            </ChartCard>
            <ChartCard title="Demand vs available supply" note="Requests against job capacity. A surplus in total can still miss a skill or time slot."
              columns={["Date", "Demand", "Capacity"]} rows={d.daily.map((r) => [shortDate(r.date), r.demand, r.capacity])}>
              <Trend data={d.daily} domain={[0, "auto"]} series={[
                { key: "demand", name: "Demand", color: "var(--series-1)" },
                { key: "capacity", name: "Capacity", color: "var(--series-3)" },
              ]} />
            </ChartCard>
            <ChartCard title="Partner utilisation trend" note="Job minutes as a share of available minutes (travel excluded)"
              columns={["Date", "Utilisation"]} rows={d.daily.map((r) => [shortDate(r.date), pct(r.utilisation)])}>
              <Trend data={d.daily} domain={[0, "auto"]} format={(v) => pct(v, 0)}
                series={[{ key: "utilisation", name: "Utilisation", color: "var(--series-1)" }]} />
            </ChartCard>
            <ChartCard title="Bookings by service category" columns={["Category", "Bookings", "Fulfilment", "Contribution / job"]}
              rows={d.categories.map((c) => [c.category, num(c.bookings), pct(c.fulfilment_rate), rupees(c.contribution_per_job, false)])}>
              <Bars data={[...d.categories].sort((a, b) => b.bookings - a.bookings)} category="category" horizontal
                series={[{ key: "bookings", name: "Bookings", color: "var(--series-1)" }]} />
            </ChartCard>
            <ChartCard title="Micro-market performance" note="Fulfilment rate, all markets shown for comparison"
              columns={["Market", "Bookings", "Fulfilment", "Utilisation"]}
              rows={d.markets.map((m) => [m.market, num(m.bookings), pct(m.fulfilment_rate), pct(m.utilisation)])}>
              <Bars data={[...d.markets].sort((a, b) => (a.fulfilment_rate ?? 0) - (b.fulfilment_rate ?? 0))} category="market" horizontal
                format={(v) => pct(v, 0)} series={[{ key: "fulfilment_rate", name: "Fulfilment", color: "var(--series-1)" }]} />
            </ChartCard>
          </div>

          <Card className="mt-4" title="Unit economics by category" note="Revenue is commission plus platform fee, not gross service value">
            <Table columns={["Category", "Revenue", "Contribution", "Margin on revenue", "Per completed job"]}
              rows={d.categories.map((c) => [c.category, rupees(c.revenue), rupees(c.contribution), pct(c.contribution_pct_revenue), rupees(c.contribution_per_job, false)])} />
          </Card>
        </div>
      )}
    </>
  );
}
