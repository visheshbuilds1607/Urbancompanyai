"use client";
import { Bar, BarChart, CartesianGrid, Legend, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { shortDate } from "@/lib/format";

type Series = { key: string; name: string; color: string; dashed?: boolean };
const axis = { tick: { fontSize: 11, fill: "#667085" }, tickLine: false, axisLine: { stroke: "#d8dce3" } };
const legend = { iconSize: 10, wrapperStyle: { fontSize: 12 }, formatter: (v: string) => <span style={{ color: "#475467" }}>{v}</span> };
const tooltip = { contentStyle: { borderRadius: 8, border: "1px solid #e2e5ea", fontSize: 12 } };

export function Trend({ data, series, x = "date", format = (v: number) => v.toLocaleString("en-IN"), marker, domain }:
  { data: object[]; series: Series[]; x?: string; format?: (v: number) => string; marker?: { x: string; label: string }; domain?: [number | "auto", number | "auto"] }) {
  const label = (v: string | number) => (x === "date" ? shortDate(String(v)) : String(v));
  return (
    <ResponsiveContainer width="100%" height="100%">
      <LineChart data={data} margin={{ top: 8, right: 8, bottom: 0, left: -6 }}>
        <CartesianGrid stroke="var(--grid)" vertical={false} />
        <XAxis dataKey={x} {...axis} tickFormatter={label} minTickGap={28} />
        <YAxis {...axis} axisLine={false} tickFormatter={format} width={56} domain={domain} />
        <Tooltip {...tooltip} labelFormatter={(v) => label(v as string)} formatter={(v) => format(Number(v))} />
        {series.length > 1 && <Legend {...legend} />}
        {marker && <ReferenceLine x={marker.x} stroke="#98a2b3" strokeDasharray="3 3" label={{ value: marker.label, fontSize: 11, fill: "#667085", position: "insideTopRight" }} />}
        {series.map((s) => (
          <Line key={s.key} dataKey={s.key} name={s.name} stroke={s.color} strokeWidth={2} dot={false}
            strokeDasharray={s.dashed ? "5 4" : undefined} isAnimationActive={false} />
        ))}
      </LineChart>
    </ResponsiveContainer>
  );
}

export function Bars({ data, category, series, stacked = false, horizontal = false, format = (v: number) => v.toLocaleString("en-IN"), labelWidth = 110 }:
  { data: object[]; category: string; series: Series[]; stacked?: boolean; horizontal?: boolean; format?: (v: number) => string; labelWidth?: number }) {
  const tick = (v: string) => (category === "date" ? shortDate(v) : v);
  return (
    <ResponsiveContainer width="100%" height="100%">
      <BarChart data={data} layout={horizontal ? "vertical" : "horizontal"} margin={{ top: 8, right: 12, bottom: 0, left: -6 }} barCategoryGap="22%">
        <CartesianGrid stroke="var(--grid)" vertical={horizontal} horizontal={!horizontal} />
        {horizontal ? (
          <>
            <XAxis type="number" {...axis} tickFormatter={format} />
            <YAxis type="category" dataKey={category} {...axis} width={labelWidth} interval={0} />
          </>
        ) : (
          <>
            <XAxis dataKey={category} {...axis} tickFormatter={tick} minTickGap={16} />
            <YAxis {...axis} axisLine={false} tickFormatter={format} width={56} />
          </>
        )}
        <Tooltip {...tooltip} cursor={{ fill: "#f2f4f7" }} labelFormatter={(v) => tick(String(v))} formatter={(v) => format(Number(v))} />
        {series.length > 1 && <Legend {...legend} />}
        {series.map((s) => (
          <Bar key={s.key} dataKey={s.key} name={s.name} fill={s.color} stackId={stacked ? "a" : undefined}
            stroke="#fff" strokeWidth={stacked ? 1 : 0} maxBarSize={28} isAnimationActive={false} />
        ))}
      </BarChart>
    </ResponsiveContainer>
  );
}
