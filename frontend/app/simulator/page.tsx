"use client";
import { RotateCcw } from "lucide-react";
import { useEffect, useState } from "react";
import { Bars, Trend } from "@/components/charts";
import { Card, ChartCard, Kpi, PageHeader, Select, State, Table } from "@/components/ui";
import { api, useApi, type Meta, type Plan, type Simulation, type Totals } from "@/lib/api";
import { num, pct, rupees, shortDate } from "@/lib/format";

const DEFAULTS = {
  market: "Sector 56", partners_delta: 5, category: "", demand_growth: 0, growth_scope: "market",
  incentive_per_job: 0, from_market: "", move_count: 0, partner_weekly_cost: 1500, elasticity: 5,
};

function Slider({ label, value, min, max, step = 1, onChange, show }:
  { label: string; value: number; min: number; max: number; step?: number; onChange: (v: number) => void; show: string }) {
  return (
    <label className="block text-xs font-medium text-slate-500">
      <span className="flex justify-between"><span>{label}</span><span className="text-sm font-semibold text-slate-900">{show}</span></span>
      <input type="range" min={min} max={max} step={step} value={value} onChange={(e) => onChange(Number(e.target.value))} className="mt-1 w-full accent-slate-900" />
    </label>
  );
}

const METRICS: [string, keyof Totals, "num" | "pct" | "rs"][] = [
  ["Total bookings (requests)", "demand", "num"], ["Fulfilled bookings", "fulfilled", "num"], ["Fulfilment rate", "fulfilment_rate", "pct"],
  ["Partner utilisation", "utilisation", "pct"], ["Gross service value", "gsv", "rs"], ["Partner payouts", "partner_payouts", "rs"],
  ["Commission", "commission", "rs"], ["Platform fees", "platform_fees", "rs"], ["Revenue", "revenue", "rs"],
  ["Incentive costs", "incentives", "rs"], ["Added partner / move costs", "partner_cost", "rs"], ["Contribution margin", "contribution", "rs"],
];
const show = (v: number, k: "num" | "pct" | "rs") => (k === "pct" ? pct(v) : k === "rs" ? rupees(v, false) : num(v));
const delta = (a: number, b: number, k: "num" | "pct" | "rs") => {
  const d = b - a, sign = d > 0.0005 ? "+" : "";
  if (k === "pct") return `${sign}${(d * 100).toFixed(1)} pts`;
  if (Math.abs(d) < 0.5) return "0";
  return `${sign}${k === "rs" ? rupees(d, false) : num(d)}`;
};

export default function SimulatorPage() {
  const meta = useApi<Meta>("/api/meta");
  const [f, setF] = useState(DEFAULTS);
  const set = <K extends keyof typeof DEFAULTS>(k: K, v: (typeof DEFAULTS)[K]) => setF((p) => ({ ...p, [k]: v }));
  const [r, setR] = useState<Simulation | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [attempt, setAttempt] = useState(0);
  const [objective, setObjective] = useState("contribution");
  const plan = useApi<Plan>(`/api/optimise?objective=${objective}&new_partners=10`);

  useEffect(() => {
    let live = true;
    const timer = setTimeout(() => {
      setLoading(true);
      setError(null);
      api<Simulation>("/api/simulate", {
        market: f.market, partners_delta: f.partners_delta, category: f.category || null,
        demand_growth: f.demand_growth / 100, growth_scope: f.growth_scope, incentive_per_job: f.incentive_per_job,
        moves: f.from_market && f.move_count ? [{ from_market: f.from_market, category: f.category || null, count: f.move_count }] : [],
        partner_weekly_cost: f.partner_weekly_cost, incentive_elasticity: f.elasticity / 100,
      })
        .then((d) => live && setR(d))
        .catch((e: Error) => live && setError(e.message))
        .finally(() => live && setLoading(false));
    }, 250);
    return () => { live = false; clearTimeout(timer); };
  }, [f, attempt]);

  const base = r?.baseline.market, scen = r?.scenario.market;
  const nearby = r?.market === f.market ? r.nearby : [];

  return (
    <>
      <PageHeader title="Scenario Simulator & Unit Economics"
        subtitle={r ? `One week (${shortDate(r.window[0])} – ${shortDate(r.window[r.window.length - 1])} 2026). Every figure here is a simulated estimate, not a business result.` : "Every figure here is a simulated estimate, not a business result."}>
        <button onClick={() => setF({ ...DEFAULTS, partners_delta: 0 })} className="flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm hover:bg-slate-50">
          <RotateCcw className="size-4" aria-hidden /> Reset levers
        </button>
      </PageHeader>

      <div className="grid gap-4 xl:grid-cols-[300px_minmax(0,1fr)]">
        <Card title="Decisions" className="h-fit">
          <div className="space-y-4">
            <Select label="Micro-market" value={f.market} options={meta.data?.markets ?? [f.market]} onChange={(v) => setF((p) => ({ ...p, market: v, from_market: "", move_count: 0 }))} />
            <Select label="Service category" value={f.category} onChange={(v) => set("category", v)} options={meta.data?.categories ?? []} all="Best mix (automatic)" />
            <Slider label="1. Add or remove partners" value={f.partners_delta} min={-5} max={15} onChange={(v) => set("partners_delta", v)} show={`${f.partners_delta > 0 ? "+" : ""}${f.partners_delta}`} />
            <Slider label="2. Demand growth" value={f.demand_growth} min={-30} max={50} step={5} onChange={(v) => set("demand_growth", v)} show={`${f.demand_growth > 0 ? "+" : ""}${f.demand_growth}%`} />
            <Select label="Apply demand change to" value={f.growth_scope === "city" ? "All Gurugram" : "Selected market"} options={["Selected market", "All Gurugram"]}
              onChange={(v) => set("growth_scope", v === "All Gurugram" ? "city" : "market")} />
            <Slider label="3. Incentive per completed job" value={f.incentive_per_job} min={0} max={150} step={10} onChange={(v) => set("incentive_per_job", v)} show={rupees(f.incentive_per_job, false)} />
            <div className="space-y-2">
              <Select label="4. Borrow partners from a nearby market" value={f.from_market} options={nearby} all="No transfer"
                onChange={(v) => setF((p) => ({ ...p, from_market: v, move_count: v ? p.move_count || 1 : 0 }))} />
              {f.from_market && <Slider label="Partners to move" value={f.move_count} min={0} max={5} onChange={(v) => set("move_count", v)} show={`${f.move_count}`} />}
            </div>
            <details className="border-t border-slate-100 pt-3">
              <summary className="cursor-pointer text-xs font-semibold text-slate-600">Editable assumptions</summary>
              <div className="mt-3 space-y-3">
                <Slider label="Weekly cost per new partner" value={f.partner_weekly_cost} min={0} max={5000} step={250} onChange={(v) => set("partner_weekly_cost", v)} show={rupees(f.partner_weekly_cost, false)} />
                <Slider label="Supply gain per ₹50 incentive" value={f.elasticity} min={0} max={15} onChange={(v) => set("elasticity", v)} show={`${f.elasticity}%`} />
              </div>
            </details>
          </div>
        </Card>

        <div className="min-w-0">
          <State loading={loading} error={error} retry={() => setAttempt((a) => a + 1)} hasData={!!r} />
          {r && base && scen && (
            <div className={loading ? "opacity-60" : ""}>
              <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
                <Kpi label={`${r.market} fulfilment`} value={pct(scen.fulfilment_rate)} change={{ value: scen.fulfilment_rate - base.fulfilment_rate, text: delta(base.fulfilment_rate, scen.fulfilment_rate, "pct") }} />
                <Kpi label="Completed jobs" value={num(scen.fulfilled)} change={{ value: scen.fulfilled - base.fulfilled, text: delta(base.fulfilled, scen.fulfilled, "num") }} />
                <Kpi label="Partner utilisation" value={pct(scen.utilisation)} change={{ value: scen.utilisation - base.utilisation, text: delta(base.utilisation, scen.utilisation, "pct") }} />
                <Kpi label="Weekly contribution" value={rupees(scen.contribution, false)} change={{ value: scen.contribution - base.contribution, text: delta(base.contribution, scen.contribution, "rs") }} />
              </div>
              {r.notes.map((n) => <p key={n} className="mt-3 rounded-lg bg-amber-50 p-3 text-sm text-amber-900">{n}</p>)}
              {(Object.keys(r.added).length > 0 || r.moved.length > 0 || r.supply_uplift > 0) && (
                <p className="mt-3 text-sm text-slate-600">
                  {Object.keys(r.added).length > 0 && `Partner mix: ${Object.entries(r.added).map(([k, v]) => `${v > 0 ? "+" : ""}${v} ${k}`).join(", ")}. `}
                  {r.moved.length > 0 && `Moved from ${r.moved[0].from_market}: ${r.moved.map((m) => m.category).join(", ")}. `}
                  {r.supply_uplift > 0 && `Incentive adds an assumed ${pct(r.supply_uplift)} more partner time.`}
                </p>
              )}

              <Card className="mt-4" title="Baseline vs scenario" note="City columns include knock-on effects on markets that lend partners">
                <Table columns={["Metric (per week)", `${r.market} baseline`, "Scenario", "Change", "City baseline", "City scenario"]}
                  rows={METRICS.map(([label, key, kind]) => [label, show(base[key], kind), show(scen[key], kind), delta(base[key], scen[key], kind),
                    show(r.baseline.city[key], kind), show(r.scenario.city[key], kind)])} />
              </Card>

              <div className="mt-4 grid gap-4 lg:grid-cols-2">
                <Card title="What drives the contribution change" note="City-wide, applied in this order">
                  {r.bridge.length ? (
                    <Table columns={["Decision", "Completed jobs", "Contribution"]}
                      rows={r.bridge.map((b) => [b.step, delta(0, b.fulfilled_change, "num"), delta(0, b.contribution_change, "rs")])} />
                  ) : <p className="text-sm text-slate-500">Move a lever to see its effect.</p>}
                </Card>
                <Card title="By category" note={r.market}>
                  <Table columns={["Category", "Partners", "Fulfilment", "Contribution"]}
                    rows={r.by_category.map((c) => [c.category,
                      `${c.partners}${c.partner_change ? ` (${c.partner_change > 0 ? "+" : ""}${num(c.partner_change, c.partner_change % 1 ? 2 : 0)})` : ""}`,
                      `${pct(c.baseline_fulfilment, 0)} → ${pct(c.scenario_fulfilment, 0)}`, delta(c.baseline_contribution, c.scenario_contribution, "rs")])} />
                </Card>
                <ChartCard title="Diminishing returns: fulfilment" note={`Partners added to ${r.market}, one at a time`} columns={["Added", "Fulfilment", "Utilisation"]}
                  rows={r.curve.map((c) => [c.added, pct(c.fulfilment_rate), pct(c.utilisation)])}>
                  <Trend data={r.curve} x="added" format={(v) => pct(v, 0)} domain={[0, 1]} series={[
                    { key: "fulfilment_rate", name: "Fulfilment", color: "var(--series-1)" },
                    { key: "utilisation", name: "Utilisation", color: "var(--series-3)" },
                  ]} />
                </ChartCard>
                <ChartCard title="Weekly contribution after partner cost" note="The peak is where hiring stops paying" columns={["Added", "Contribution"]}
                  rows={r.curve.map((c) => [c.added, rupees(c.contribution, false)])}>
                  <Bars data={r.curve.map((c) => ({ added: String(c.added), contribution: Math.round(c.contribution) }))} category="added"
                    format={(v) => rupees(v)} series={[{ key: "contribution", name: "Contribution", color: "var(--series-1)" }]} />
                </ChartCard>
              </div>
            </div>
          )}

          <Card className="mt-4" title="Recommended allocation plan" note="Greedy search: move existing partners to nearby markets first, then recruit up to 10 where the gain is positive"
            action={<Select label="Optimise for" value={objective === "contribution" ? "Contribution" : "Fulfilled jobs"} options={["Contribution", "Fulfilled jobs"]}
              onChange={(v) => setObjective(v === "Contribution" ? "contribution" : "fulfilled")} />}>
            <State {...plan} hasData={!!plan.data} />
            {plan.data && (
              <div className={plan.loading ? "opacity-60" : ""}>
                <p className="mb-3 text-sm">
                  City fulfilment {pct(plan.data.baseline.fulfilment_rate)} → <strong>{pct(plan.data.after_hires.fulfilment_rate)}</strong>; weekly contribution{" "}
                  {rupees(plan.data.baseline.contribution, false)} → <strong>{rupees(plan.data.after_hires.contribution, false)}</strong>.
                </p>
                <div className="grid gap-4 lg:grid-cols-2">
                  <Table columns={["Move 1 partner", "Jobs / week", "Contribution"]}
                    rows={plan.data.moves.map((m) => [`${m.category}: ${m.from_market} → ${m.to_market}`, delta(0, m.fulfilled_gain, "num"), delta(0, m.contribution_gain, "rs")])} />
                  <Table columns={["Recruit 1 partner", "Jobs / week", "Net contribution"]}
                    rows={plan.data.hires.map((h) => [`${h.category}: ${h.market}`, `+${num(h.fulfilled_gain, 1)}`, delta(0, h.contribution_gain, "rs")])} />
                </div>
              </div>
            )}
          </Card>

          {meta.data && (
            <Card className="mt-4" title="Formulas and assumptions">
              <ul className="list-disc space-y-1 pl-5 text-sm text-slate-600">
                <li>Expected fulfilled jobs = E[min(demand, capacity)] for each category, day and time slot, with random demand and partner attendance.</li>
                <li>Revenue = GSV × commission rate + ₹{meta.data.platform_fee} platform fee per completed job. Payouts = GSV − commission.</li>
                <li>Contribution = revenue − incentives − gateway ({pct(meta.data.gateway_pct, 0)} of GSV) − ₹{meta.data.support_cost} support per job − supplies − rework − ₹{meta.data.lost_booking_cost} per lost booking − added partner and move costs.</li>
                <li>A moved partner keeps {pct(meta.data.sim.moved_partner_efficiency, 0)} of their capacity and costs ₹{meta.data.sim.move_weekly_allowance} a week in travel allowance.</li>
                <li>Incentive supply response is capped at {pct(meta.data.sim.incentive_uplift_cap, 0)} and is an untested assumption. The incentive is paid on every completed job in the market.</li>
              </ul>
              <div className="mt-3">
                <Table columns={["Category", "Typical price", "Commission", "Supplies / job", "Rework reserve", "Job + travel (min)"]}
                  rows={Object.entries(meta.data.categories_config).map(([name, c]) => [name, rupees(c.price, false), pct(c.take, 0), rupees(c.supplies, false), pct(c.rework, 0), `${c.job} + ${c.travel}`])} />
              </div>
            </Card>
          )}
        </div>
      </div>
    </>
  );
}
