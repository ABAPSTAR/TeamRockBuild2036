export type Status = "matched" | "mismatch" | "not_in_2b" | "not_in_books";
export type Priority = "high" | "medium" | "low" | "none";

export interface InvoiceBlock {
  gstin: string;
  supplier_name: string;
  invoice_no: string;
  invoice_date: string | null;
  period: string | null;
  taxable_value: number;
  cgst: number;
  sgst: number;
  igst: number;
  total_tax: number;
}

export interface ResultRow {
  id: string;
  status: Status;
  cause: string;
  confidence: number | null;
  supplier_name: string;
  gstin: string;
  invoice_no: string;
  invoice_date: string | null;
  book: InvoiceBlock | null;
  gstr2b: InvoiceBlock | null;
  itc_at_risk: number;
  itc_opportunity: number;
  priority: Priority;
  explanation: string;
  action: string;
  explained_by: string;
  flags: string[];
}

export interface Summary {
  total_book_invoices: number;
  matched: number;
  mismatch: number;
  not_in_2b: number;
  not_in_books: number;
  auto_match_rate: number;
  itc_total_books: number;
  itc_matched: number;
  itc_at_risk: number;
  itc_opportunity: number;
  cause_counts: Record<string, number>;
  risk_by_cause: Record<string, number>;
  top_suppliers_at_risk: { supplier: string; itc_at_risk: number }[];
  elapsed_ms: number;
  notes: string[];
  ml_model_loaded: boolean;
  llm_available: boolean;
  llm_used?: boolean;
  supplier_drafts: number;
}

export interface Run {
  id: number;
  created_at: string;
  name: string | null;
  summary: Summary;
  results: ResultRow[];
}

export type RunListItem = Omit<Run, "results">;

export interface ActionItem {
  id: number;
  run_id: number | null;
  kind: "supplier_email" | "notice_reply";
  supplier: string;
  gstin: string;
  to_email: string;
  subject: string;
  body: string;
  status: "pending" | "approved" | "rejected";
  meta: Record<string, unknown>;
  created_at: string | null;
  updated_at: string | null;
}

export interface AuditItem {
  id: number;
  ts: string | null;
  actor: string;
  event: string;
  detail: Record<string, unknown>;
}

export interface NoticeResult {
  notice_type: string;
  key_facts: {
    reference: string | null;
    gstins: string[];
    sections: string[];
    forms: string[];
    dates: string[];
    amounts: string[];
    periods: string[];
    reply_within_days: number | null;
  };
  summary: string;
  draft_reply: string;
  missing_info: string[];
  provisions: { id: string; source: string; title: string; text: string; score: number }[];
  checklist: string[];
  drafted_by: "llm" | "template";
  disclaimer: string;
  action_id: number;
}

export interface Health {
  status: string;
  llm_available: boolean;
  ml_model_loaded: boolean;
}
