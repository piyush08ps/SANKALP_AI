# SANKALP AI — Madhya Pradesh CM Helpline 181 Preventive Grievance Intelligence Platform

> **SYNTHETIC DATA & GOVERNANCE DISCLAIMER:** This repository uses **100% synthetic, de-identified demonstration data** (`MP181-SYN-*`) and does **not** represent real citizen records or official Madhya Pradesh government statistics. All AI outputs are strictly **advisory** for preventive service delivery; **human officer oversight is mandatory**, and **no automated adverse action** against citizens or officers is permitted.

## Overview
A software-only full-stack AI/ML analytics platform designed to reduce **repeat grievances** on MP CM Helpline 181 by shifting from reactive complaint closure to **root-cause intelligence, geospatial hotspot detection, predictive surge alerting, explainable preventive recommendations, officer feedback loops, and before/after intervention impact measurement**.

## Tech Stack
- **Frontend:** React.js (Vite), Tailwind CSS, Leaflet.js, Chart.js (`react-chartjs-2`), Lucide Icons
- **Backend:** Python FastAPI, SQLAlchemy, Pydantic, HMAC-SHA256 JWT + RBAC
- **AI/ML & Data:** Sentence Transformers (`paraphrase-multilingual-MiniLM-L12-v2` with offline TF-IDF + TruncatedSVD LSA fallback), Scikit-learn, Pandas, NumPy, SciPy
- **Database:** PostgreSQL 16 (`database/schema.sql`) with SQLite local development fallback

## End-to-End 11-Stage Workflow
`Complaint Data → Cleaning (PII Scrub & Hash) → Bilingual NLP (hi / hi-en / en) → Explainable Classification → Semantic + Spatio-Temporal Duplicate Detection → Root-Cause Clustering (c-TF-IDF) → Geospatial Hotspot Analysis (Getis-Ord Gi*) → Predictive Surge Alerts (EWMA + Z-score) → Explainable Preventive Recommendations → Officer Feedback (Human-in-the-Loop) → Intervention Impact Measurement`

## VS Code Setup Instructions

### Option A: One-Command Docker Compose (PostgreSQL + Backend + Frontend)
```bash
docker compose up --build
```
- Frontend: `http://localhost:5173`
- Backend API Docs (Swagger): `http://localhost:8000/docs`

### Option B: Local VS Code Development
1. **Open Folder in VS Code:** Open `c:\Users\ACER\piyush` in VS Code and install recommended extensions (`.vscode/extensions.json`).
2. **Backend Setup (Terminal 1):**
   ```powershell
   cd backend
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   copy ..\.env.example .env
   python scripts/generate_synthetic_data.py
   python tests/test_pipeline.py
   uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
   ```
   *(Or press `F5` in VS Code and pick **FastAPI Backend (Uvicorn)** from `.vscode/launch.json`.)*
3. **Frontend Setup (Terminal 2):**
   ```powershell
   cd frontend
   npm install
   npm run dev
   ```
4. **Open Dashboard:** Visit `http://localhost:5173` and choose any RBAC demo role on the login screen.

## RBAC Demo Accounts (Synthetic Hackathon Evaluation)
| Role | Username | Password | Access Scope |
| :--- | :--- | :--- | :--- |
| State Nodal Analyst | `state_analyst` | `MP181@StateDemo` | Full MP statewide view, ML rerun, audit logs |
| Energy Dept Officer | `energy_officer` | `MP181@EnergyDemo` | Scoped to `ENERGY`, submits feedback & interventions |
| PHE Water Officer | `phe_officer` | `MP181@PheDemo` | Scoped to `PHE`, submits feedback & interventions |
| District Collector (Morena) | `morena_collector` | `MP181@MorenaDemo` | Scoped to `Morena` district across departments |
| Governance Auditor | `audit_officer` | `MP181@AuditDemo` | Read-only statewide view + full audit logs |

## Deploy on Render (1-Click Blueprint)
This repository includes a complete [`render.yaml`](render.yaml) Blueprint that provisions:
1. **`sankalp-ai-db`** — Free Render PostgreSQL database
2. **`sankalp-ai-api`** — Python FastAPI backend (`backend/requirements-render.txt`, lightweight `tfidf_lsa` embeddings for 512 MB Free tier)
3. **`sankalp-ai-web`** — React + Vite static site automatically wired to `sankalp-ai-api` via `VITE_API_HOST`

### Steps to Deploy on Render
1. Push this repository to GitHub (`git push -u origin main`).
2. Open [Render Blueprints](https://dashboard.render.com/blueprints) → **New Blueprint Instance** → connect `piyush08ps/SANKALP_AI`.
3. Render automatically detects `render.yaml` and deploys the PostgreSQL DB, FastAPI API, and React frontend together.
