"use client";
import Link from "next/link";
import { useState } from "react";
import { Btn, Card, Chip, ErrorBox, PageTitle, Spinner } from "@/components/ui";
import { api } from "@/lib/api";
import type { NoticeResult } from "@/lib/types";

export default function Notice() {
  const [text, setText] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [company, setCompany] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [res, setRes] = useState<NoticeResult | null>(null);
  const [copied, setCopied] = useState(false);

  async function submit() {
    setBusy(true);
    setError(null);
    setRes(null);
    try {
      setRes(await api.notice(text, file, company));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Something went wrong");
    } finally {
      setBusy(false);
    }
  }

  const f = res?.key_facts;
  return (
    <div className="space-y-6">
      <PageTitle title="Notice reply" sub="Paste a GST notice or upload a text-based PDF. The Notice Agent summarises it, pulls the relevant provisions and drafts a reply for your review." />
      <Card className="p-5">
        <textarea value={text} onChange={(e) => setText(e.target.value)} rows={8} placeholder="Paste the notice text here" aria-label="Notice text" className="w-full rounded-md border border-line px-3 py-2 text-sm" />
        <div className="mt-3 grid gap-3 md:grid-cols-2">
          <label className="block text-sm">
            <span className="mb-1 block font-medium">Or upload a PDF / .txt</span>
            <input type="file" accept=".pdf,.txt" onChange={(e) => setFile(e.target.files?.[0] ?? null)} className="block w-full text-sm file:mr-3 file:rounded-md file:border-0 file:bg-paper file:px-3 file:py-2" />
          </label>
          <label className="block text-sm">
            <span className="mb-1 block font-medium">Company name</span>
            <input value={company} onChange={(e) => setCompany(e.target.value)} placeholder="Your company" className="w-full rounded-md border border-line px-3 py-2 text-sm" />
          </label>
        </div>
        <div className="mt-4 flex items-center gap-3">
          <Btn disabled={busy || (!text.trim() && !file)} onClick={submit}>Analyse and draft reply</Btn>
          {busy && <Spinner label="Reading the notice…" />}
        </div>
        <div className="mt-4"><ErrorBox message={error} /></div>
      </Card>

      {res && f && (
        <div className="space-y-5">
          <Card className="p-5">
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="text-base font-semibold">{res.notice_type}</h2>
              <Chip tone="brand">{res.drafted_by === "llm" ? "Drafted with Claude" : "Template draft (no API key)"}</Chip>
              {f.reply_within_days && <Chip tone="amber">Reply within {f.reply_within_days} days</Chip>}
            </div>
            <p className="mt-3 text-sm">{res.summary}</p>
            <dl className="mt-4 grid gap-x-6 gap-y-2 text-sm md:grid-cols-2">
              {([
                ["Reference", f.reference ? [f.reference] : []], ["GSTIN", f.gstins], ["Sections mentioned", f.sections],
                ["Forms", f.forms], ["Dates found", f.dates], ["Amounts found", f.amounts], ["Periods", f.periods],
              ] as [string, string[]][]).filter(([, v]) => v.length).map(([k, v]) => (
                <div key={k}><dt className="text-xs text-ink-soft">{k}</dt><dd>{v.join(", ")}</dd></div>
              ))}
            </dl>
          </Card>

          <Card className="p-5">
            <h3 className="text-base font-semibold">Draft reply</h3>
            <p className="mt-1 text-sm text-ink-soft">Saved to <Link href="/approvals" className="font-medium text-brand underline">Approvals</Link> as draft #{res.action_id}. Fill every [bracketed] placeholder before using it.</p>
            <textarea readOnly value={res.draft_reply} rows={18} aria-label="Draft reply" className="mt-3 w-full rounded-md border border-line bg-paper px-3 py-2 font-mono text-sm leading-relaxed" />
            <div className="mt-3 flex gap-3">
              <Btn variant="ghost" onClick={async () => { await navigator.clipboard.writeText(res.draft_reply); setCopied(true); setTimeout(() => setCopied(false), 1500); }}>{copied ? "Copied" : "Copy draft"}</Btn>
            </div>
            {res.missing_info.length > 0 && (
              <div className="mt-4 text-sm"><h4 className="font-medium">Information you still need to supply</h4><ul className="mt-1 list-disc pl-5 text-ink-soft">{res.missing_info.map((m) => <li key={m}>{m}</li>)}</ul></div>
            )}
          </Card>

          <div className="grid gap-5 md:grid-cols-2">
            <Card className="p-5">
              <h3 className="text-base font-semibold">Documents to gather</h3>
              <ul className="mt-2 list-disc pl-5 text-sm text-ink-soft">{res.checklist.map((c) => <li key={c}>{c}</li>)}</ul>
            </Card>
            <Card className="p-5">
              <h3 className="text-base font-semibold">Relevant provisions</h3>
              <ul className="mt-2 space-y-3 text-sm">
                {res.provisions.map((p) => (
                  <li key={p.id}><div className="font-medium">{p.source}</div><div className="text-ink-soft">{p.title}</div></li>
                ))}
              </ul>
              <p className="mt-3 text-xs text-ink-soft">{res.disclaimer}</p>
            </Card>
          </div>
        </div>
      )}
    </div>
  );
}
