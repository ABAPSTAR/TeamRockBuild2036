"use client";
import { useMemo, useState } from "react";
import { causeLabel, inr, priorityTone, statusTone } from "@/lib/format";
import type { ResultRow } from "@/lib/types";
import InvoiceDrawer from "./InvoiceDrawer";
import { Card, Chip } from "./ui";

const PAGE = 100;
const PRIORITY_RANK: Record<string, number> = { high: 0, medium: 1, low: 2, none: 3 };

export default function InvoiceTable({ rows }: { rows: ResultRow[] }) {
  const [status, setStatus] = useState("exceptions");
  const [q, setQ] = useState("");
  const [limit, setLimit] = useState(PAGE);
  const [open, setOpen] = useState<ResultRow | null>(null);

  const filtered = useMemo(() => {
    const needle = q.trim().toLowerCase();
    return rows
      .filter((r) => (status === "all" ? true : status === "exceptions" ? r.status !== "matched" : r.status === status))
      .filter((r) => !needle || `${r.supplier_name} ${r.invoice_no} ${r.gstin}`.toLowerCase().includes(needle))
      .sort((a, b) => PRIORITY_RANK[a.priority] - PRIORITY_RANK[b.priority] || b.itc_at_risk - a.itc_at_risk);
  }, [rows, status, q]);

  return (
    <Card>
      <div className="flex flex-wrap items-center gap-3 border-b border-line p-4">
        <h3 className="mr-auto text-sm font-semibold">Invoices ({filtered.length})</h3>
        <input value={q} onChange={(e) => { setQ(e.target.value); setLimit(PAGE); }} placeholder="Search supplier, invoice, GSTIN"
          aria-label="Search invoices" className="w-64 rounded-md border border-line px-3 py-1.5 text-sm" />
        <select value={status} onChange={(e) => { setStatus(e.target.value); setLimit(PAGE); }} aria-label="Filter by status" className="rounded-md border border-line px-3 py-1.5 text-sm">
          <option value="exceptions">Needs attention</option>
          <option value="all">All invoices</option>
          <option value="matched">Matched</option>
          <option value="mismatch">Mismatch</option>
          <option value="not_in_2b">Not in GSTR-2B</option>
          <option value="not_in_books">Not in books</option>
        </select>
      </div>
      <div className="overflow-x-auto">
        <table className="w-full min-w-[760px] text-left text-sm">
          <thead className="bg-paper text-xs text-ink-soft">
            <tr>
              <th className="px-4 py-2 font-medium">Priority</th>
              <th className="px-4 py-2 font-medium">Supplier</th>
              <th className="px-4 py-2 font-medium">Invoice</th>
              <th className="px-4 py-2 font-medium">Result</th>
              <th className="px-4 py-2 text-right font-medium">Tax in books</th>
              <th className="px-4 py-2 text-right font-medium">Tax in GSTR-2B</th>
              <th className="px-4 py-2 text-right font-medium">ITC at risk</th>
            </tr>
          </thead>
          <tbody>
            {filtered.slice(0, limit).map((r) => (
              <tr key={r.id} tabIndex={0} onClick={() => setOpen(r)} onKeyDown={(e) => e.key === "Enter" && setOpen(r)}
                className="cursor-pointer border-t border-line hover:bg-paper">
                <td className="px-4 py-2">{r.priority === "none" ? "" : <Chip tone={priorityTone(r.priority)}>{r.priority}</Chip>}</td>
                <td className="px-4 py-2">{r.supplier_name || r.gstin}</td>
                <td className="px-4 py-2 text-ink-soft">{r.invoice_no}</td>
                <td className="px-4 py-2"><Chip tone={statusTone(r.status)}>{causeLabel(r.cause)}</Chip></td>
                <td className="px-4 py-2 text-right">{r.book ? inr(r.book.total_tax) : "-"}</td>
                <td className="px-4 py-2 text-right">{r.gstr2b ? inr(r.gstr2b.total_tax) : "-"}</td>
                <td className="px-4 py-2 text-right font-medium">{r.itc_at_risk ? inr(r.itc_at_risk) : ""}</td>
              </tr>
            ))}
            {filtered.length === 0 && (
              <tr><td colSpan={7} className="px-4 py-10 text-center text-ink-soft">No invoices match this filter.</td></tr>
            )}
          </tbody>
        </table>
      </div>
      {filtered.length > limit && (
        <div className="border-t border-line p-3 text-center">
          <button className="text-sm font-medium text-brand" onClick={() => setLimit(limit + PAGE)}>Show {Math.min(PAGE, filtered.length - limit)} more</button>
        </div>
      )}
      {open && <InvoiceDrawer row={open} onClose={() => setOpen(null)} />}
    </Card>
  );
}
