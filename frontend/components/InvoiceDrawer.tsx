"use client";
import Link from "next/link";
import { causeLabel, inr2 } from "@/lib/format";
import type { InvoiceBlock, ResultRow } from "@/lib/types";
import { Chip } from "./ui";

const FIELDS: { label: string; get: (b: InvoiceBlock) => string }[] = [
  { label: "Invoice no.", get: (b) => b.invoice_no },
  { label: "Date", get: (b) => b.invoice_date ?? "" },
  { label: "GSTIN", get: (b) => b.gstin },
  { label: "Period", get: (b) => b.period ?? "" },
  { label: "Taxable value", get: (b) => inr2(b.taxable_value) },
  { label: "CGST", get: (b) => inr2(b.cgst) },
  { label: "SGST", get: (b) => inr2(b.sgst) },
  { label: "IGST", get: (b) => inr2(b.igst) },
  { label: "Total tax", get: (b) => inr2(b.total_tax) },
];

export default function InvoiceDrawer({ row, onClose }: { row: ResultRow; onClose: () => void }) {
  return (
    <div className="fixed inset-0 z-40 flex justify-end bg-black/30" onClick={onClose}>
      <aside role="dialog" aria-label="Invoice detail" className="h-full w-full max-w-xl overflow-y-auto bg-white p-6 shadow-xl" onClick={(e) => e.stopPropagation()}>
        <div className="flex items-start justify-between gap-4">
          <div>
            <h2 className="text-lg font-semibold">{row.supplier_name || row.gstin}</h2>
            <p className="text-sm text-ink-soft">Invoice {row.invoice_no}</p>
          </div>
          <button onClick={onClose} className="rounded-md border border-line px-3 py-1 text-sm hover:bg-paper">Close</button>
        </div>

        <div className="mt-4 flex flex-wrap items-center gap-2">
          <Chip tone={row.status === "matched" ? "green" : "brand"}>{causeLabel(row.cause)}</Chip>
          {row.confidence !== null && row.status !== "matched" && <Chip>Classifier confidence {Math.round(row.confidence * 100)}%</Chip>}
          {row.itc_at_risk > 0 && <Chip tone="red">ITC at risk {inr2(row.itc_at_risk)}</Chip>}
          {row.itc_opportunity > 0 && <Chip tone="green">Unclaimed ITC {inr2(row.itc_opportunity)}</Chip>}
          {row.flags.includes("invalid_gstin_in_books") && <Chip tone="amber">GSTIN in books looks invalid</Chip>}
        </div>

        {row.explanation && (
          <section className="mt-5 rounded-md bg-brand-tint p-4 text-sm">
            <h3 className="font-semibold text-brand-dark">What happened</h3>
            <p className="mt-1">{row.explanation}</p>
            <h3 className="mt-3 font-semibold text-brand-dark">What to do</h3>
            <p className="mt-1">{row.action}</p>
            <p className="mt-3 text-xs text-ink-soft">{row.explained_by === "llm" ? "Explained by the Reasoning Agent (Claude)." : "Explained from built-in templates."} Please verify against the source invoice.</p>
          </section>
        )}

        <section className="mt-5">
          <h3 className="mb-2 text-sm font-semibold">Books vs GSTR-2B</h3>
          <table className="w-full text-sm">
            <thead>
              <tr className="text-left text-xs text-ink-soft"><th className="py-1 pr-2 font-medium" /><th className="py-1 pr-2 font-medium">Purchase register</th><th className="py-1 font-medium">GSTR-2B</th></tr>
            </thead>
            <tbody>
              {FIELDS.map((f) => {
                const a = row.book ? f.get(row.book) : "-";
                const b = row.gstr2b ? f.get(row.gstr2b) : "-";
                const differs = row.book && row.gstr2b && a !== b;
                return (
                  <tr key={f.label} className="border-t border-line">
                    <td className="py-1.5 pr-2 text-ink-soft">{f.label}</td>
                    <td className="py-1.5 pr-2">{a}</td>
                    <td className={`py-1.5 ${differs ? "font-semibold text-brand-dark" : ""}`}>{b}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </section>

        {row.book && row.status !== "matched" && row.status !== "not_in_books" && (
          <p className="mt-5 text-sm">
            A supplier email covering this invoice is waiting in <Link href="/approvals" className="font-medium text-brand underline">Approvals</Link>.
          </p>
        )}
      </aside>
    </div>
  );
}
