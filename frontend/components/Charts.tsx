"use client";
import { Bar, BarChart, Cell, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { causeLabel, inr } from "@/lib/format";
import type { Summary } from "@/lib/types";
import { Card } from "./ui";

const STATUS_COLORS = ["#2E7D32", "#B26A00", "#E10600", "#8A9296"];

export default function Charts({ s }: { s: Summary }) {
  const risk = Object.entries(s.risk_by_cause)
    .map(([k, v]) => ({ name: causeLabel(k), value: v }))
    .sort((a, b) => b.value - a.value);
  const status = [
    { name: "Matched", value: s.matched },
    { name: "Mismatch", value: s.mismatch },
    { name: "Not in GSTR-2B", value: s.not_in_2b },
    { name: "Not in books", value: s.not_in_books },
  ].filter((d) => d.value > 0);

  return (
    <div className="grid gap-4 md:grid-cols-5">
      <Card className="p-4 md:col-span-3">
        <h3 className="text-sm font-semibold">ITC at risk by cause</h3>
        {risk.length === 0 ? (
          <p className="mt-6 text-sm text-ink-soft">Nothing at risk in this run.</p>
        ) : (
          <div className="mt-3 h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={risk} layout="vertical" margin={{ left: 8, right: 16 }}>
                <XAxis type="number" tickFormatter={(v: number) => inr(v)} fontSize={11} />
                <YAxis type="category" dataKey="name" width={130} fontSize={12} />
                <Tooltip formatter={(v: number) => inr(v)} />
                <Bar dataKey="value" fill="#E10600" radius={[0, 3, 3, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        )}
      </Card>
      <Card className="p-4 md:col-span-2">
        <h3 className="text-sm font-semibold">Invoices by status</h3>
        <div className="mt-3 h-64">
          <ResponsiveContainer width="100%" height="100%">
            <PieChart>
              <Pie data={status} dataKey="value" nameKey="name" innerRadius={50} outerRadius={85} paddingAngle={2}>
                {status.map((d, i) => <Cell key={d.name} fill={STATUS_COLORS[["Matched", "Mismatch", "Not in GSTR-2B", "Not in books"].indexOf(d.name)] ?? STATUS_COLORS[i % 4]} />)}
              </Pie>
              <Tooltip />
            </PieChart>
          </ResponsiveContainer>
        </div>
        <ul className="mt-1 flex flex-wrap gap-x-4 gap-y-1 text-xs text-ink-soft">
          {status.map((d) => <li key={d.name}>{d.name}: {d.value}</li>)}
        </ul>
      </Card>
    </div>
  );
}
