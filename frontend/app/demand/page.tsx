"use client";
import { useState } from "react";
import { Bars, Trend } from "@/components/charts";
import { Badge, Card, ChartCard, Kpi, PageHeader, Select, State, STATUS_STYLE, Table } from "@/components/ui";
import { useApi, type Intelligence, type Meta, type Status } from "@/lib/api";
import { num, pct, shortDate } from "@/lib/format";

export default function DemandPage() {
  const meta = useApi<Meta>("/api/meta");
  const [category, setCategory] = useState("");
  const [compare, setCompare] = useState(["Sector 56", "DLF Phase 3"]);
  const intel = useApi<Intelligence>(`/api/intelligence${category ? `?category=${encodeURIComponent(category)}` : ""}`);
  const d = intel.data;
  const categories = meta.data?.categories ?? [];
  const shownCategories = category ? [category] : categories;

  const markets = d ? [...d.markets].sort((a, b) => a.fulfilment_rate - b.fulfilment_rate) : [];
  const count = (s: Status) => markets.filter((m) => m.status === s).length;
  const m = d?.metrics;
  const lift = m ? 1 - m.model_scores.mae_market_category_day / m.baseline_scores.mae_market_category_day : 0;

  return (
    <>
      <PageHeader title="Demand & Supply Intelligence"
        subtitle={d ? `Forecast demand against rostered partners for ${shortDate(d.window[0])} – ${shortDate(d.window[d.window.length - 1])} 2026.` : "Forecast demand against rostered partners."}>
        <Select label="Service category" value={category} onChange={setCategory} options={categories} all="All categories" />
      </PageHeader>
      <State {...intel} hasData={!!d} />
      {d && m && (
        <div className={intel.loading ? "opacity-60" : ""}>
          <div className="grid grid-cols-2 gap-3 xl:grid-cols-4">
            <Kpi label="Forecast requests (7 days)" value={num(d.totals.demand)} hint="Demand model" />
            <Kpi label="Expected fulfilment" value={pct(d.totals.fulfilment_rate)} hint={`~${num(d.totals.unfulfilled)} requests unfulfilled`} />
            <Kpi label="Markets needing intervention" value={`${count("Critical")}`} hint={`${count("Watch")} more on watch`} />
            <Kpi label="Oversupplied markets" value={`${count("Surplus")}`} hint="Candidates to lend partners" />
          </div>

          <Card className="mt-4" title="Micro-market × category heatmap" note="Expected fulfilment next week. Select a market name to compare it below.">
            <div className="overflow-x-auto">
              <table className="w-full min-w-[640px] border-separate border-spacing-0.5 text-sm">
                <thead>
                  <tr className="text-xs text-slate-500">
                    <th className="px-2 py-1 text-left font-medium">Micro-market</th>
                    {shownCategories.map((c) => <th key={c} className="px-2 py-1 font-medium">{c}</th>)}
                  </tr>
                </thead>
                <tbody>
                  {markets.map((row) => (
                    <tr key={row.market}>
                      <th className="px-2 py-1 text-left font-medium whitespace-nowrap">
                        <button className="hover:underline" onClick={() => setCompare((c) => (c.includes(row.market) ? c : [c[1], row.market]))}>{row.market}</button>
                      </th>
                      {shownCategories.map((c) => {
                        const cell = d.cells.find((x) => x.market === row.market && x.category === c)!;
                        const { box, Icon } = STATUS_STYLE[cell.status];
                        return (
                          <td key={c} title={`${cell.status}: ${num(cell.unfulfilled, 1)} unfulfilled of ${num(cell.demand)} requests`}
                            className={`rounded px-2 py-1.5 text-center tabular-nums ${box}`}>
                            <span className="inline-flex items-center gap-1"><Icon className="size-3" aria-label={cell.status} />{pct(cell.fulfilment_rate, 0)}</span>
                          </td>
                        );
                      })}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className="mt-3 flex flex-wrap gap-3 text-xs text-slate-600">
              {(Object.keys(STATUS_STYLE) as Status[]).map((s) => (
                <span key={s} className="flex items-center gap-1.5"><Badge status={s} /> {STATUS_STYLE[s].meaning}</span>
              ))}
            </div>
            <p className="mt-2 text-xs text-slate-500">
              Critical: below {pct(d.thresholds.critical_below, 0)} fulfilment. Watch: below {pct(d.thresholds.watch_below, 0)}. Surplus: at least{" "}
              {pct(d.thresholds.surplus_fulfilment, 0)}, or at least 90% with utilisation under {pct(d.thresholds.surplus_utilisation, 0)}.
            </p>
          </Card>

          <Card className="mt-4" title="Where to intervene">
            <Table columns={["Micro-market", "Status", "Demand", "Capacity (jobs)", "Unfulfilled", "Fulfilment", "Utilisation", "Recommended action"]}
              rows={markets.map((r) => [r.market, <Badge key="s" status={r.status} />, num(r.demand), num(r.capacity), num(r.unfulfilled),
                pct(r.fulfilment_rate), pct(r.utilisation), <span key="a" className="block min-w-64 text-left text-xs text-slate-600">{r.action}</span>])} />
          </Card>

          <div className="mt-4 grid gap-4 xl:grid-cols-2">
            <ChartCard title="Unfulfilled requests by micro-market" note="Expected, next 7 days" columns={["Market", "Unfulfilled"]}
              rows={markets.map((r) => [r.market, num(r.unfulfilled)])}>
              <Bars data={[...markets].sort((a, b) => b.unfulfilled - a.unfulfilled).map((r) => ({ ...r, unfulfilled: Math.round(r.unfulfilled) }))}
                category="market" horizontal series={[{ key: "unfulfilled", name: "Unfulfilled", color: "var(--series-2)" }]} />
            </ChartCard>
            <ChartCard title="Category fulfilment risk" note="Expected completed and unfulfilled requests"
              columns={["Category", "Demand", "Unfulfilled", "Fulfilment"]}
              rows={d.categories.map((c) => [c.category, num(c.demand), num(c.unfulfilled), pct(c.fulfilment_rate)])}>
              <Bars data={d.categories.map((c) => ({ category: c.category, fulfilled: Math.round(c.fulfilled), unfulfilled: Math.round(c.unfulfilled) }))}
                category="category" horizontal stacked series={[
                  { key: "fulfilled", name: "Fulfilled", color: "var(--series-1)" },
                  { key: "unfulfilled", name: "Unfulfilled", color: "var(--series-2)" },
                ]} />
            </ChartCard>
          </div>

          <Card className="mt-4" title="Micro-market comparison"
            action={<div className="flex flex-wrap gap-2">{[0, 1].map((i) => (
              <Select key={i} label={`Market ${i + 1}`} value={compare[i]} options={meta.data?.markets ?? []}
                onChange={(v) => setCompare((c) => c.map((x, j) => (j === i ? v : x)))} />
            ))}</div>}>
            <div className="grid gap-4 md:grid-cols-2">
              {compare.map((name, i) => {
                const row = d.markets.find((x) => x.market === name);
                if (!row) return null;
                return (
                  <div key={i}>
                    <div className="mb-2 flex items-center gap-2"><h3 className="font-semibold">{name}</h3><Badge status={row.status} /></div>
                    <p className="mb-2 text-xs text-slate-500">
                      {pct(row.fulfilment_rate)} fulfilment · {pct(row.utilisation)} utilisation · nearby: {row.nearby.slice(0, 3).join(", ") || "none"}
                    </p>
                    <Table columns={["Category", "Demand", "Capacity", "Fulfilment"]}
                      rows={d.cells.filter((x) => x.market === name).map((x) => [x.category, num(x.demand), num(x.capacity), pct(x.fulfilment_rate, 0)])} />
                  </div>
                );
              })}
            </div>
          </Card>

          <ChartCard className="mt-4" title="Demand forecast: actual, model and historical-average baseline"
            note="Last 8 weeks of rolling backtest plus 14 forecast days" columns={["Date", "Actual", "Model", "Baseline"]}
            rows={d.series.map((r) => [shortDate(r.date), r.actual == null ? "–" : num(r.actual), num(r.forecast), num(r.baseline)])}>
            <Trend data={d.series} marker={{ x: d.window[0], label: "Forecast →" }} series={[
              { key: "actual", name: "Actual", color: "var(--series-1)" },
              { key: "forecast", name: "Model", color: "var(--series-2)" },
              { key: "baseline", name: "Historical average", color: "var(--series-3)", dashed: true },
            ]} />
          </ChartCard>

          <div className="mt-4 grid gap-4 xl:grid-cols-2">
            <Card title="Model accuracy" note={`${m.model}. Rolling backtest, ${m.folds} folds, ${m.backtest_start} to ${m.backtest_end}. Lower is better.`}>
              <Table columns={["Measure", "Model", "Historical average"]} rows={[
                ["MAE per market, category and day", num(m.model_scores.mae_market_category_day, 2), num(m.baseline_scores.mae_market_category_day, 2)],
                ["MAE per market, category and slot", num(m.model_scores.mae_slot, 2), num(m.baseline_scores.mae_slot, 2)],
                ["RMSE per market, category and slot", num(m.model_scores.rmse_slot, 2), num(m.baseline_scores.rmse_slot, 2)],
                ["City daily error (WAPE)", pct(m.model_scores.wape_city_day), pct(m.baseline_scores.wape_city_day)],
                ["Bias (total over/under)", pct(m.model_scores.bias), pct(m.baseline_scores.bias)],
              ]} />
              <p className="mt-3 text-xs text-slate-600">
                The model cuts market-level error by {pct(lift)} and removes most of the baseline&apos;s bias.{" "}
                {m.model_scores.wape_city_day > m.baseline_scores.wape_city_day && "The simple average is still slightly better on city-wide daily totals, so the gain is modest."}
              </p>
            </Card>
            <Card title="Is the capacity formula credible?" note={`Check against the last ${d.validation.days} days of records`}>
              <div className="grid grid-cols-2 gap-3">
                <Kpi label="Formula's fulfilment" value={pct(d.validation.predicted_fulfilment)} hint="From forecasts and attendance" />
                <Kpi label="Observed fulfilment" value={pct(d.validation.observed_fulfilment)} hint="From booking records" />
              </div>
              <p className="mt-3 text-xs text-slate-600">
                Both come from synthetic data generated with similar mechanics, so this checks internal consistency, not real-world accuracy.
              </p>
            </Card>
          </div>
        </div>
      )}
    </>
  );
}
