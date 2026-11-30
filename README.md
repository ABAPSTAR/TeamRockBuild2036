# GST Copilot

Multi-agent assistant that reconciles a purchase register against GSTR-2B, explains every mismatch, drafts supplier emails and GST notice replies, and keeps a human in the loop. Built for TiE Build 2036 (Applied AI & Agentic Intelligence).

```
frontend/   Next.js 14 + Tailwind + Recharts   -> deploy on Vercel
backend/    FastAPI + LangGraph + scikit-learn -> deploy on Render
  app/core        parsing, features, matching engine
  app/agents      extraction, reasoning, comms, notice (RAG), LangGraph orchestrator
  app/ml          synthetic data, training script, classifier loader
  models/         cause_classifier.joblib (trained, 255 KB)
  notebooks/      train_model_colab.ipynb
  sample_data/    demo purchase register + GSTR-2B
```

## How it works
1. **Extraction Agent** reads .csv/.xlsx (header row auto-detected, common column names mapped), GSTR-2B JSON, and, with an API key, invoice PDFs/images.
2. **Reconciliation**: exact key match (GSTIN + invoice no.), then fuzzy pairing, then a **RandomForest** classifies *why* each exception failed: wrong GSTIN, period difference, rate error, amount mismatch, invoice-number typo, tax-head mismatch, not filed.
3. **Reasoning Agent** (Claude) writes a plain-language explanation and next step, only for exceptions. Without an API key, built-in templates are used.
4. **Comms Agent** drafts one email per supplier. **Notice Agent** summarises a notice, retrieves provisions (TF-IDF over a small law corpus) and drafts a reply.
5. Everything lands in **Approvals**. Nothing is sent or filed without a click. All actions go to the **Audit trail**.

The app runs fully without `ANTHROPIC_API_KEY` (rules + ML + templates). The key upgrades explanations, emails, notice drafts and PDF extraction.

## Run locally
```bash
# terminal 1: backend
cd backend
python -m venv .venv && source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env                                      # optionally add ANTHROPIC_API_KEY
uvicorn app.main:app --reload                             # http://localhost:8000/docs

# terminal 2: frontend
cd frontend
cp .env.example .env.local
npm install
npm run dev                                               # http://localhost:3000
```
Click **Try with sample data**. Tests: `cd backend && python -m pytest -q tests`.

## Train / retrain the model in Colab
1. Push the repo to GitHub (or zip the project).
2. Open `backend/notebooks/train_model_colab.ipynb` in Colab, set `REPO_URL`, Run all.
3. Download `cause_classifier.joblib` and `metrics.json` into `backend/models/`, commit, push.

The notebook pins the same scikit-learn version as `requirements.txt` (1.9.1). Keep them equal, or the model fails to load and the app silently falls back to rules (visible in `/api/health` as `ml_model_loaded: false`).
Locally: `cd backend && python -m app.ml.train`.

## Deploy
**Backend on Render**
1. Push to GitHub. Render > New > Blueprint > select the repo (uses `render.yaml`: web service + Postgres).
   Manual alternative: New Web Service, Root Directory `backend`, Build `pip install -r requirements.txt`, Start `uvicorn app.main:app --host 0.0.0.0 --port $PORT`, env `PYTHON_VERSION=3.12.3`.
2. Set `ANTHROPIC_API_KEY` in the dashboard (optional) and keep `DATABASE_URL` from the Postgres.
3. Note the URL, e.g. `https://gst-copilot-api.onrender.com`. Check `/api/health`.

**Frontend on Vercel**
1. Import the repo, set **Root Directory = `frontend`**.
2. Env var `NEXT_PUBLIC_API_URL` = your Render URL (no trailing slash). Deploy.
3. Back in Render, add the Vercel URL to `CORS_ORIGINS` (any `*.vercel.app` is already allowed by regex; set `CORS_ORIGIN_REGEX` to tighten it).

Free Render web services sleep when idle, so the first request can take up to a minute. Check Render's current free-tier limits for the database before relying on it for a long demo.

**Git**
```bash
git init && git add . && git commit -m "GST Copilot"
git branch -M main
git remote add origin https://github.com/<your-username>/gst-copilot.git
git push -u origin main
```

## Measure real numbers for the benchmark slide
```bash
cd backend && python scripts/benchmark.py 2000
```
This uses **synthetic** data with known truth (no LLM calls). Label it as synthetic on the slide. For real accuracy, label a sample of real (anonymised) invoices yourself.

## Known limits (be upfront in the demo)
- Law retrieval is TF-IDF over ~12 simplified notes, not pgvector over the full Act. Notes can be outdated; the UI and drafts say to verify with a CA.
- No live GSP/GSTN integration. GSTR-2B JSON parsing is best-effort and untested against real portal files.
- PDF/image invoice extraction needs an API key, and values must be verified by the user.
- No user login. Add auth before real client data goes in. SQLite on Render's disk is ephemeral; use the Postgres URL.
- The classifier is trained on synthetic data. Real invoices are messier.
