# AI-Driven Campaign Intelligence & Anomaly Engine
## Hackathon Master Implementation Plan

---

## 1. Executive Summary & Business Context
Enterprise marketing teams are hindered by data silos across paid media, social, web analytics, and CRM platforms. Manual aggregation causes high "time-to-insight" latency, forcing teams into a reactive posture where budgets are wasted on broken pixels, click fraud, or algorithm errors.

**The Solution:** We are building a B2B SaaS platform—an automated, event-driven anomaly detection engine. It centralizes cross-channel data, continuously monitors performance metrics using Machine Learning (BQML/IsolationForest), and utilizes Generative AI (Vertex AI Gemini) to proactively alert stakeholders with plain-English insights and actionable 1-click remediation.

By adopting this, teams transition from **Data Operators** (spending 80% of time organizing data) to **Strategic Optimizers** (spending 100% of time acting on AI-surfaced insights), directly reducing media waste and increasing ROI.

---

## 2. System Architecture (Cost-Optimized & Google-Aligned)

To minimize GCP billing while utilizing the Google ecosystem, we will deploy a **Monorepo** to **Google App Engine (Standard Environment)**. GAE Standard provides a generous free tier (scaling to zero when idle).

### Tech Stack Refinement
*   **Frontend (The "Wow" Factor):** Next.js (React) + TypeScript.
*   **Styling & UI:** Tailwind CSS, Shadcn UI (for core components), and Recharts / Chart.js (for gorgeous, interactive data visualizations and dashboards). *All 100% free and open-source.*
*   **Backend (The Intelligence Engine):** Python (FastAPI). It serves the Next.js static built files on the root (`/`) and handles API logic on (`/api/*`).
*   **Data Warehouse:** 
    *   *Local/Hackathon Phase:* DuckDB (Sub-millisecond in-memory SQL execution).
    *   *Production/GCP Phase:* BigQuery Sandbox (10GB free storage / 1TB free querying per month).
*   **Machine Learning (The Watchdog):** Scikit-Learn (IsolationForest) locally, transitioning to BigQuery ML (ARIMA_PLUS) on GCP.
*   **Generative AI:** Vertex AI (Gemini 1.5 Flash). Extremely fast and highly cost-effective for contextualizing anomalies into actionable insights.
*   **Alerting Layer:** Google Chat Webhooks (Free, native to Google Workspace) replacing Slack.

---

## 3. Multi-Tenant SaaS Flow & User Personas

To position this as a viable enterprise product, the application features two distinct roles:

### A. End-Client (The Marketing Manager)
*   **Goal:** Simplicity, ROI Focus, Actionability.
*   **View:** A clean Recharts / Chart.js-based dashboard.
*   **Features:** High-level KPI cards (Spend, CPA, ROI), a timeline chart of active campaigns, and an "Insights Inbox."
*   **Actionable UI:** When an anomaly occurs, they receive a Gemini-summarized card with 1-Click Remediation buttons: **[Approve & Pause Campaign]** or **[Ignore]**.

### B. Platform Admin (The "God Mode" / Agency Operator)
*   **Goal:** Deep monitoring, System Health, ML Tuning.
*   **View:** A dark-mode, dense data grid (using Shadcn UI data tables).
*   **Features:** Global Client Health (Client A: 🟢, Client B: 🔴), live Agent Orchestration Logs (watching Agents 1-5 execute in real-time), and ML Confidence scores.
*   **Actions:** Force-triggering ML retraining, manually overriding AI decisions, or globally pausing a broken API connector.

---

## 4. Step-by-Step User Journey (Onboarding to Alerting)

1.  **Registration & Auth:** User registers (Google OAuth simulated for the hackathon).
2.  **Data Connector Wizard:** User sees a grid of integrations (Google Ads, Meta, GA4). Clicking "Connect" plays a UI animation and provisions their Tenant ID in DuckDB/BigQuery.
3.  **Define Baseline & Budget:** User inputs target KPIs (e.g., "Max CPA: $50, Daily Budget: $1,000").
4.  **Agent Activation:** A dramatic loading screen shows "Initializing BQML Models" and "Deploying Orchestration Agents." Data begins flowing into the dashboard.

---

## 5. The "Live Simulation" Hackathon Strategy (Winning Pitch)

Instead of uploading a static CSV, the demo must feel **alive**. 

**The Strategy: The "Chaos Monkey" Event Generator**
1.  **The Live Dashboard:** The Next.js frontend polls the FastAPI backend (via SSE/WebSockets), drawing a live, moving time-series chart of web traffic and ad spend.
2.  **The Dummy Simulator:** A background script (`traffic_simulator.py`) generates "normal" traffic events (1 per second) and writes to DuckDB.
3.  **The "Inject Anomaly" Button:** Hidden on the presenter's view is a red button: **"Inject Ad Fraud Spike"**.
4.  **The Payoff:** Click the button during the demo. The live chart spikes. Three seconds later, the dashboard flashes red, the anomaly engine catches it, and a Google Chat notification pings the presenter's phone. The UI shows the Gemini root-cause analysis and a **"1-Click Fix"** button.

---

## 6. Project Structure (Monorepo)

```text
anomaly-engine/
│
├── frontend/                 # Next.js, Tailwind, Shadcn, Recharts / Chart.js
│   ├── src/app/
│   │   ├── (client)/         # Client Dashboard routes
│   │   ├── (admin)/          # Admin Dashboard routes
│   │   └── onboarding/       # Registration Wizard
│
├── backend/                  # Python FastAPI application
│   ├── main.py               # API entry point & Next.js static file serving
│   ├── agents/               # 5-agent orchestration logic (Ingest, ML, Diagnostic, Remediation, Governance)
│   ├── ml_models/            # Scikit-learn IsolationForest / BQML logic
│   └── integrations/         # Google Chat webhooks & Vertex AI Gemini API calls
│
├── traffic_simulator/        # The "Chaos Monkey" live event generator
│
├── app.yaml                  # Google App Engine deployment config
└── requirements.txt          # Python dependencies
```

---

## 7. Phased Execution Plan

**Phase 1: The Foundation (FastAPI & Next.js Setup)**
*   Bootstrap FastAPI backend and port existing DuckDB/Agentic logic.
*   Bootstrap Next.js with Tailwind, Shadcn, and Recharts / Chart.js. 
*   Build the onboarding "Data Connector" Wizard.

**Phase 2: The Intelligence Engine & Simulation (Backend)**
*   Build `traffic_simulator.py` to generate live realistic marketing data.
*   Connect FastAPI endpoints to run the Scikit-learn anomaly detection on the live DuckDB stream.
*   Integrate Vertex AI Gemini API to ingest flagged anomalies and output structured JSON summaries.

**Phase 3: The User Experience (Dashboards)**
*   Build the **Client Dashboard** (Recharts / Chart.js charts, simple KPI cards, Insights Inbox).
*   Build the **Admin Dashboard** (Dense data tables, real-time agent logs).
*   Create the "1-Click Remediation" button that triggers a backend resolution state.

**Phase 4: Proactive Delivery (Google Chat)**
*   Create a Google Chat Space and Incoming Webhook.
*   Format Gemini outputs into rich Google Chat Card Messages (containing the summary, financial impact, and deep links back to the dashboard).

---

## 8. "X-Factor" Winning Additions

1.  **The "Talk to Your Data" Feature:** Add a chat window in the UI powered by Vertex AI. Judges can ask, "Why did our CPA skyrocket yesterday?" Gemini translates this to SQL, queries DuckDB/BigQuery, and returns a natural language answer.
2.  **Live Google Chat Demo:** Having your phone on the table and letting the judges *hear* the Google Chat notification ping instantly when the anomaly triggers is a massive psychological win.
3.  **Financial ROI Calculation:** Make the AI calculate exactly how much money was saved. E.g., *"By catching this broken pixel in 4 minutes instead of 3 days, this engine saved $14,500 in wasted ad spend."*
