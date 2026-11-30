import type { Priority, Status } from "./types";

const inrFmt = new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR", maximumFractionDigits: 0 });
const inrFmt2 = new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR", minimumFractionDigits: 2, maximumFractionDigits: 2 });

export const inr = (n: number | null | undefined) => inrFmt.format(n ?? 0);
export const inr2 = (n: number | null | undefined) => inrFmt2.format(n ?? 0);
export const pct = (n: number) => `${(n * 100).toFixed(1)}%`;

export const dateTime = (iso: string | null) =>
  iso ? new Date(iso).toLocaleString("en-IN", { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit" }) : "";

export const CAUSE_LABELS: Record<string, string> = {
  matched: "Matched",
  gstin_mismatch: "GSTIN mismatch",
  period_difference: "Period difference",
  rate_error: "Rate error",
  amount_mismatch: "Amount mismatch",
  invoice_no_typo: "Invoice number typo",
  tax_type_mismatch: "Tax head mismatch",
  not_filed: "Missing in GSTR-2B",
  not_in_books: "Missing in books",
};
export const causeLabel = (c: string) => CAUSE_LABELS[c] ?? c;

export const STATUS_LABELS: Record<Status, string> = {
  matched: "Matched",
  mismatch: "Mismatch",
  not_in_2b: "Not in GSTR-2B",
  not_in_books: "Not in books",
};

export const statusTone = (s: Status): "green" | "amber" | "red" | "gray" =>
  s === "matched" ? "green" : s === "mismatch" ? "amber" : s === "not_in_2b" ? "red" : "gray";

export const priorityTone = (p: Priority): "green" | "amber" | "red" | "gray" =>
  p === "high" ? "red" : p === "medium" ? "amber" : p === "low" ? "gray" : "green";

export const AUDIT_LABELS: Record<string, string> = {
  run_created: "Reconciliation run",
  supplier_emails_drafted: "Supplier emails drafted",
  action_edited: "Draft edited",
  action_approved: "Draft approved",
  action_rejected: "Draft rejected",
  notice_drafted: "Notice reply drafted",
};
