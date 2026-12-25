"use client";
import { AlertTriangle, CheckCircle2, Eye, OctagonAlert, UsersRound } from "lucide-react";
import { useState, type ReactNode } from "react";
import type { Status } from "@/lib/api";

export function PageHeader({ title, subtitle, children }: { title: string; subtitle: string; children?: ReactNode }) {
  return (
    <header className="mb-5 flex flex-wrap items-end justify-between gap-3">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">{title}</h1>
        <p className="mt-1 max-w-2xl text-sm text-slate-500">{subtitle}</p>
      </div>
      {children}
    </header>
  );
}

export function Card({ title, note, action, children, className = "" }:
  { title?: string; note?: ReactNode; action?: ReactNode; children: ReactNode; className?: string }) {
  return (
    <section className={`min-w-0 rounded-xl border border-slate-200 bg-white p-4 shadow-xs ${className}`}>
      {(title || action) && (
        <div className="mb-3 flex items-start justify-between gap-3">
          <div>
            {title && <h2 className="text-sm font-semibold">{title}</h2>}
            {note && <p className="mt-0.5 text-xs text-slate-500">{note}</p>}
          </div>
          {action}
        </div>
      )}
      {children}
    </section>
  );
}

/** A chart with an accessible table view of the same numbers. */
export function ChartCard({ title, note, columns, rows, children, className }:
  { title: string; note?: ReactNode; columns: string[]; rows: (string | number)[][]; children: ReactNode; className?: string }) {
  const [table, setTable] = useState(false);
  return (
    <Card title={title} note={note} className={className} action={
      <button onClick={() => setTable(!table)} className="shrink-0 rounded-md border border-slate-200 px-2 py-1 text-xs text-slate-600 hover:bg-slate-50">
        {table ? "Chart" : "Table"}
      </button>
    }>
      {table ? <div className="h-72 overflow-auto"><Table columns={columns} rows={rows} /></div> : <div className="h-72">{children}</div>}
    </Card>
  );
}

export function Table({ columns, rows }: { columns: string[]; rows: ReactNode[][] }) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-sm">
        <thead>
          <tr className="border-b border-slate-200 text-left text-xs text-slate-500">
            {columns.map((c, i) => <th key={c} className={`px-2 py-2 font-medium ${i ? "text-right" : ""}`}>{c}</th>)}
          </tr>
        </thead>
        <tbody className="tabular-nums">
          {rows.map((r, i) => (
            <tr key={i} className="border-b border-slate-100 last:border-0">
              {r.map((v, j) => <td key={j} className={`px-2 py-2 ${j ? "text-right" : "font-medium"}`}>{v}</td>)}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function Kpi({ label, value, hint, change, goodWhenUp = true }:
  { label: string; value: string; hint?: string; change?: { value: number; text: string } | null; goodWhenUp?: boolean }) {
  const good = change ? (change.value >= 0) === goodWhenUp : false;
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
      <div className="text-xs font-medium text-slate-500">{label}</div>
      <div className="mt-1 text-2xl font-semibold tracking-tight">{value}</div>
      {change && (
        <div className={`mt-1 text-xs ${Math.abs(change.value) < 1e-9 ? "text-slate-500" : good ? "text-emerald-700" : "text-red-700"}`}>
          {change.value > 0 ? "▲" : change.value < 0 ? "▼" : "•"} {change.text}
        </div>
      )}
      {hint && <div className="mt-1 text-xs text-slate-400">{hint}</div>}
    </div>
  );
}

export const STATUS_STYLE: Record<Status, { box: string; Icon: typeof Eye; meaning: string }> = {
  Critical: { box: "bg-red-50 text-red-800 ring-red-200", Icon: OctagonAlert, meaning: "Undersupplied: intervene" },
  Watch: { box: "bg-amber-50 text-amber-900 ring-amber-200", Icon: AlertTriangle, meaning: "At risk" },
  Healthy: { box: "bg-emerald-50 text-emerald-800 ring-emerald-200", Icon: CheckCircle2, meaning: "On track" },
  Surplus: { box: "bg-blue-50 text-blue-800 ring-blue-200", Icon: UsersRound, meaning: "Oversupplied" },
};

export function Badge({ status }: { status: Status }) {
  const { box, Icon } = STATUS_STYLE[status];
  return (
    <span className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-xs font-medium ring-1 ${box}`}>
      <Icon className="size-3" aria-hidden /> {status}
    </span>
  );
}

export function Select({ label, value, onChange, options, all }:
  { label: string; value: string; onChange: (v: string) => void; options: string[]; all?: string }) {
  return (
    <label className="flex flex-col gap-1 text-xs font-medium text-slate-500">
      {label}
      <select value={value} onChange={(e) => onChange(e.target.value)}
        className="h-9 min-w-40 rounded-lg border border-slate-300 bg-white px-2 text-sm text-slate-900">
        {all && <option value="">{all}</option>}
        {options.map((o) => <option key={o} value={o}>{o}</option>)}
      </select>
    </label>
  );
}

export function State({ loading, error, retry, hasData }: { loading: boolean; error: string | null; retry: () => void; hasData: boolean }) {
  if (error) {
    return (
      <div role="alert" className="mb-4 rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-800">
        Could not load data: {error}. <button className="font-semibold underline" onClick={retry}>Try again</button>
      </div>
    );
  }
  if (loading && !hasData) return <div className="animate-pulse rounded-xl border border-slate-200 bg-white p-10 text-center text-sm text-slate-500">Loading data…</div>;
  return null;
}
