"use client";
import { useCallback, useEffect, useState } from "react";
import { Btn, Card, Chip, ErrorBox, PageTitle, Spinner } from "@/components/ui";
import { api } from "@/lib/api";
import { dateTime, inr } from "@/lib/format";
import type { ActionItem } from "@/lib/types";

function ActionCard({ a, onChange }: { a: ActionItem; onChange: () => void }) {
  const [to, setTo] = useState(a.to_email);
  const [subject, setSubject] = useState(a.subject);
  const [body, setBody] = useState(a.body);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const pending = a.status === "pending";
  const risk = typeof a.meta?.itc_at_risk === "number" ? (a.meta.itc_at_risk as number) : 0;

  async function go(fn: () => Promise<string | void>) {
    setBusy(true);
    setErr(null);
    try {
      const m = await fn();
      if (m) setMsg(m);
      onChange();
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Something went wrong");
    } finally {
      setBusy(false);
    }
  }
  const save = () => api.editAction(a.id, { to_email: to, subject, body });

  return (
    <Card className="p-5">
      <div className="flex flex-wrap items-center gap-2">
        <Chip tone="brand">{a.kind === "supplier_email" ? "Supplier email" : "Notice reply"}</Chip>
        <span className="font-medium">{a.supplier}</span>
        {risk > 0 && <Chip tone="red">ITC at risk {inr(risk)}</Chip>}
        <span className="ml-auto text-xs text-ink-soft">{dateTime(a.created_at)}</span>
        <Chip tone={a.status === "approved" ? "green" : a.status === "rejected" ? "gray" : "amber"}>{a.status}</Chip>
      </div>
      <div className="mt-4 space-y-3">
        {a.kind === "supplier_email" && (
          <input value={to} onChange={(e) => setTo(e.target.value)} disabled={!pending} placeholder="Supplier email address" aria-label="To"
            className="w-full rounded-md border border-line px-3 py-2 text-sm disabled:bg-paper" />
        )}
        <input value={subject} onChange={(e) => setSubject(e.target.value)} disabled={!pending} aria-label="Subject" className="w-full rounded-md border border-line px-3 py-2 text-sm disabled:bg-paper" />
        <textarea value={body} onChange={(e) => setBody(e.target.value)} disabled={!pending} rows={a.kind === "notice_reply" ? 16 : 10} aria-label="Body"
          className="w-full rounded-md border border-line px-3 py-2 font-mono text-sm leading-relaxed disabled:bg-paper" />
      </div>
      {pending && (
        <div className="mt-4 flex flex-wrap gap-3">
          <Btn disabled={busy} onClick={() => go(async () => { await save(); const r = await api.approve(a.id); return r.message; })}>
            {a.kind === "supplier_email" ? "Approve and send" : "Approve"}
          </Btn>
          <Btn variant="ghost" disabled={busy} onClick={() => go(async () => { await save(); return "Draft saved."; })}>Save edits</Btn>
          <Btn variant="danger" disabled={busy} onClick={() => go(async () => { await api.reject(a.id); })}>Reject</Btn>
        </div>
      )}
      <div className="mt-3 space-y-2">
        {msg && <p className="text-sm text-ink-soft">{msg}</p>}
        <ErrorBox message={err} />
      </div>
    </Card>
  );
}

export default function Approvals() {
  const [items, setItems] = useState<ActionItem[]>([]);
  const [tab, setTab] = useState("pending");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      setItems(await api.actions(tab === "all" ? undefined : tab));
      setError(null);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not load drafts");
    } finally {
      setLoading(false);
    }
  }, [tab]);
  useEffect(() => { setLoading(true); load(); }, [load]);

  return (
    <div className="space-y-5">
      <PageTitle title="Approvals" sub="Agents only draft. Review, edit and approve each item before anything leaves the system." />
      <div className="flex gap-1 text-sm">
        {["pending", "approved", "rejected", "all"].map((t) => (
          <button key={t} onClick={() => setTab(t)} className={`rounded-md px-3 py-1.5 capitalize ${tab === t ? "bg-brand-tint font-medium text-brand-dark" : "text-ink-soft hover:bg-paper"}`}>{t}</button>
        ))}
      </div>
      <ErrorBox message={error} />
      {loading && <Spinner label="Loading drafts…" />}
      {!loading && !error && items.length === 0 && (
        <Card className="p-8 text-center text-sm text-ink-soft">{tab === "pending" ? "Nothing is waiting for approval. Run a reconciliation or draft a notice reply to create drafts." : `No ${tab} items.`}</Card>
      )}
      {items.map((a) => <ActionCard key={`${a.id}-${a.status}`} a={a} onChange={load} />)}
    </div>
  );
}
