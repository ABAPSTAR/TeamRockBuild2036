"use client";
import { useCallback, useEffect, useState } from "react";
import Charts from "@/components/Charts";
import InvoiceTable from "@/components/InvoiceTable";
import UploadPanel from "@/components/UploadPanel";
import { Card, ErrorBox, PageTitle, Spinner } from "@/components/ui";
import { api, exportUrl } from "@/lib/api";
import { dateTime, inr, pct } from "@/lib/format";
import type { Run, RunListItem } from "@/lib/types";

function Kpi({ label, value, hint, accent }: { label: string; value: string; hint?: string; accent?: boolean }) {
  return (
    <Card className="p-4">
      <div className="text-xs text-ink-soft">{label}</div>
      <div className={`mt-1 text-2xl font-semibold ${accent ? "text-brand" : ""}`}>{value}</div>
      {hint && <div className="mt-1 text-xs text-ink-soft">{hint}</div>}
    </Card>
  );
}

export default function Home() {
  const [run, setRun] = useState<Run | null>(null);
  const [runs, setRuns] = useState<RunListItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const refreshRuns = useCallback(async () => {
    try {
      setRuns(await api.runs());
    } catch {
      /* the main load reports connection problems */
    }
  }, []);

  useEffect(() => {
    (async () => {
      try {
        const list = await api.runs();
        setRuns(list);
        if (list.length) setRun(await api.run(list[0].id));
      } catch (e) {
        setError(e instanceof Error ? e.message : "Could not load runs");
      } finally {
        setLoading(false);
      }
    })();
  }, []);

  async function openRun(id: number) {
    setError(null);
    try {
      setRun(await api.run(id));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not load that run");
    }
  }

  const s = run?.summary;
  return (
    <div className="space-y-6">
      <PageTitle title="GST reconciliation" sub="Match your purchase register against GSTR-2B, see which input tax credit is at risk, and why." />
      <UploadPanel onDone={(r) => { setRun(r); refreshRuns(); }} />
      <ErrorBox message={error} />
      {loading && <Spinner label="Loading your latest run… the server may take a minute to wake up." />}

      {run && s && (
        <>
          <div className="flex flex-wrap items-center gap-3">
            <h2 className="mr-auto text-lg font-semibold">{run.name || "Reconciliation"} <span className="text-sm font-normal text-ink-soft">{dateTime(run.created_at)}</span></h2>
            {runs.length > 1 && (
              <select aria-label="Previous runs" value={run.id} onChange={(e) => openRun(Number(e.target.value))} className="rounded-md border border-line px-3 py-1.5 text-sm">
                {runs.map((r) => <option key={r.id} value={r.id}>Run {r.id}: {r.name || "Reconciliation"} ({dateTime(r.created_at)})</option>)}
              </select>
            )}
            <a href={exportUrl(run.id)} className="rounded-md border border-line bg-white px-3 py-1.5 text-sm hover:bg-paper">Download CSV</a>
          </div>

          <div className="grid grid-cols-2 gap-4 md:grid-cols-4">
            <Kpi label="ITC at risk" value={inr(s.itc_at_risk)} hint={`of ${inr(s.itc_total_books)} in your books`} accent />
            <Kpi label="Matched automatically" value={pct(s.auto_match_rate)} hint={`${s.matched} of ${s.total_book_invoices} invoices`} />
            <Kpi label="Need attention" value={String(s.mismatch + s.not_in_2b)} hint={`${s.not_in_2b} missing in GSTR-2B`} />
            <Kpi label="Unclaimed ITC in GSTR-2B" value={inr(s.itc_opportunity)} hint={`${s.not_in_books} invoices not in your books`} />
          </div>

          <Charts s={s} />

          <InvoiceTable rows={run.results} />

          <Card className="p-4 text-xs text-ink-soft">
            Processed in {Math.round(s.elapsed_ms)} ms. Matching and cause detection: {s.ml_model_loaded ? "trained classifier" : "rule-based fallback"}.
            Explanations: {s.llm_used ? "Claude (Reasoning Agent)" : "built-in templates (no API key configured)"}.
            {s.supplier_drafts > 0 && <> {s.supplier_drafts} supplier email draft(s) are waiting in Approvals.</>}
            {s.notes?.length > 0 && <> {s.notes.join(" · ")}</>}
          </Card>
        </>
      )}

      {!loading && !run && !error && (
        <Card className="p-8 text-center text-sm text-ink-soft">No runs yet. Upload your files above, or try the sample data to see how it works.</Card>
      )}
    </div>
  );
}
