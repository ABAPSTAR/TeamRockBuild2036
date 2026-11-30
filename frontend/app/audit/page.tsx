"use client";
import { useEffect, useState } from "react";
import { Card, ErrorBox, PageTitle, Spinner } from "@/components/ui";
import { api } from "@/lib/api";
import { AUDIT_LABELS, dateTime } from "@/lib/format";
import type { AuditItem } from "@/lib/types";

export default function Audit() {
  const [rows, setRows] = useState<AuditItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.audit().then(setRows).catch((e: unknown) => setError(e instanceof Error ? e.message : "Could not load the audit trail")).finally(() => setLoading(false));
  }, []);

  return (
    <div className="space-y-5">
      <PageTitle title="Audit trail" sub="Every agent action and every human decision, newest first." />
      <ErrorBox message={error} />
      {loading && <Spinner label="Loading…" />}
      {!loading && !error && (
        <Card className="overflow-x-auto">
          <table className="w-full min-w-[640px] text-left text-sm">
            <thead className="bg-paper text-xs text-ink-soft"><tr><th className="px-4 py-2 font-medium">When</th><th className="px-4 py-2 font-medium">Who</th><th className="px-4 py-2 font-medium">Event</th><th className="px-4 py-2 font-medium">Details</th></tr></thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.id} className="border-t border-line align-top">
                  <td className="whitespace-nowrap px-4 py-2 text-ink-soft">{dateTime(r.ts)}</td>
                  <td className="px-4 py-2">{r.actor}</td>
                  <td className="px-4 py-2">{AUDIT_LABELS[r.event] ?? r.event}</td>
                  <td className="px-4 py-2 font-mono text-xs text-ink-soft">{Object.entries(r.detail).map(([k, v]) => `${k}: ${typeof v === "object" ? JSON.stringify(v) : String(v)}`).join("  ")}</td>
                </tr>
              ))}
              {rows.length === 0 && <tr><td colSpan={4} className="px-4 py-10 text-center text-ink-soft">No activity yet.</td></tr>}
            </tbody>
          </table>
        </Card>
      )}
    </div>
  );
}
