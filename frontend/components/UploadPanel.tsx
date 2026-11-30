"use client";
import { useState } from "react";
import { api } from "@/lib/api";
import type { Run } from "@/lib/types";
import { Btn, Card, ErrorBox, Spinner } from "./ui";

export default function UploadPanel({ onDone }: { onDone: (run: Run) => void }) {
  const [purchase, setPurchase] = useState<File[]>([]);
  const [gstr2b, setGstr2b] = useState<File | null>(null);
  const [company, setCompany] = useState("");
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function run(fn: () => Promise<Run>, label: string) {
    setBusy(label);
    setError(null);
    try {
      onDone(await fn());
    } catch (e) {
      setError(e instanceof Error ? e.message : "Something went wrong");
    } finally {
      setBusy(null);
    }
  }

  return (
    <Card className="p-5">
      <h2 className="text-base font-semibold">Start a reconciliation</h2>
      <p className="mt-1 text-sm text-ink-soft">
        Upload your purchase register and the GSTR-2B file. Spreadsheets (.csv, .xlsx) and GSTR-2B JSON work without AI; invoice PDFs and images need an Anthropic API key on the server.
      </p>
      <div className="mt-4 grid gap-4 md:grid-cols-3">
        <label className="block text-sm">
          <span className="mb-1 block font-medium">Purchase register or invoices</span>
          <input type="file" multiple accept=".csv,.xlsx,.xlsm,.pdf,.png,.jpg,.jpeg,.webp"
            onChange={(e) => setPurchase(Array.from(e.target.files ?? []))} className="block w-full text-sm file:mr-3 file:rounded-md file:border-0 file:bg-paper file:px-3 file:py-2" />
        </label>
        <label className="block text-sm">
          <span className="mb-1 block font-medium">GSTR-2B file</span>
          <input type="file" accept=".csv,.xlsx,.xlsm,.json"
            onChange={(e) => setGstr2b(e.target.files?.[0] ?? null)} className="block w-full text-sm file:mr-3 file:rounded-md file:border-0 file:bg-paper file:px-3 file:py-2" />
        </label>
        <label className="block text-sm">
          <span className="mb-1 block font-medium">Company name (for email drafts)</span>
          <input value={company} onChange={(e) => setCompany(e.target.value)} placeholder="Your company"
            className="w-full rounded-md border border-line px-3 py-2 text-sm" />
        </label>
      </div>
      <div className="mt-5 flex flex-wrap items-center gap-3">
        <Btn disabled={!purchase.length || !gstr2b || !!busy} onClick={() => gstr2b && run(() => api.reconcile(purchase, gstr2b, company), "Reconciling your invoices")}>
          Reconcile
        </Btn>
        <Btn variant="ghost" disabled={!!busy} onClick={() => run(() => api.sample(), "Running the sample data")}>Try with sample data</Btn>
        {busy && <Spinner label={`${busy}… the server may take a minute to wake up.`} />}
      </div>
      <div className="mt-4"><ErrorBox message={error} /></div>
    </Card>
  );
}
