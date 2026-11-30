import type { ActionItem, AuditItem, Health, NoticeResult, Run, RunListItem } from "./types";

export const API_BASE = (process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000").replace(/\/$/, "");

async function req<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(API_BASE + path, init);
  } catch {
    throw new Error(`Cannot reach the API at ${API_BASE}. Is the backend running? (On Render's free plan the first request can take up to a minute.)`);
  }
  if (!res.ok) {
    let msg = res.statusText;
    try {
      const j = await res.json();
      msg = typeof j.detail === "string" ? j.detail : JSON.stringify(j.detail ?? j);
    } catch {
      /* keep statusText */
    }
    throw new Error(msg);
  }
  return res.json() as Promise<T>;
}

const json = (body: unknown): RequestInit => ({
  method: "PATCH",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(body),
});

export const api = {
  health: () => req<Health>("/api/health"),
  runs: () => req<RunListItem[]>("/api/runs"),
  run: (id: number) => req<Run>(`/api/runs/${id}`),
  reconcile: (purchase: File[], gstr2b: File, company: string) => {
    const fd = new FormData();
    purchase.forEach((f) => fd.append("purchase_files", f));
    fd.append("gstr2b_file", gstr2b);
    fd.append("company_name", company);
    return req<Run>("/api/reconcile", { method: "POST", body: fd });
  },
  sample: () => req<Run>("/api/reconcile/sample", { method: "POST" }),
  actions: (status?: string) => req<ActionItem[]>(`/api/actions${status ? `?status=${status}` : ""}`),
  editAction: (id: number, body: Partial<Pick<ActionItem, "to_email" | "subject" | "body">>) => req<ActionItem>(`/api/actions/${id}`, json(body)),
  approve: (id: number) => req<{ action: ActionItem; sent: boolean; message: string }>(`/api/actions/${id}/approve`, { method: "POST" }),
  reject: (id: number) => req<{ action: ActionItem }>(`/api/actions/${id}/reject`, { method: "POST" }),
  notice: (text: string, file: File | null, company: string) => {
    const fd = new FormData();
    fd.append("text", text);
    fd.append("company_name", company);
    if (file) fd.append("file", file);
    return req<NoticeResult>("/api/notice", { method: "POST", body: fd });
  },
  audit: () => req<AuditItem[]>("/api/audit?limit=200"),
};

export const exportUrl = (runId: number) => `${API_BASE}/api/runs/${runId}/export.csv`;
