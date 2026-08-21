# AnomAI — Real-Time Telemetry & Autonomous Anomaly Detection

Autonomous telemetry monitoring and anomaly detection platform powered by **FastAPI**, **DuckDB**, **Scikit-Learn IsolationForest**, and **Next.js 16 (Turbopack)**.

---

## 1. System Requirements & Prerequisites

* **Python**: `3.9`, `3.10`, or `3.11`
* **Node.js**: `v20.x` or `v22.x` (`v22.23.1` recommended)
* **Next.js**: `v16.3.1` (Turbopack + React 19)
* **Package Manager**: `pnpm` (`v9.x`+) or `npm` (`v10.x`+)
* **Google Cloud SDK** *(optional, for App Engine deployment)*: `gcloud` CLI

---

## 2. Quickstart (Automated 2-Terminal Local Setup)

Run the backend and frontend in two separate terminal windows:

### Terminal 1: Backend Server (FastAPI + DuckDB)
```bash
bash run_backend.sh
```
* **API Service**: `http://localhost:8000`
* **Interactive Swagger Docs**: `http://localhost:8000/docs`

### Terminal 2: Frontend Client (Next.js 16)
```bash
bash run_frontend.sh
```
* **Web UI Dashboard**: `http://localhost:3000`

---

## 3. Manual Step-by-Step Local Setup

If you prefer to configure virtual environments and dependencies manually:

### Step 1: Backend Setup
```bash
# 1. Create and activate a Python virtual environment
python3 -m venv venv
source venv/bin/activate

# 2. Install Python dependencies
pip install -r requirements.txt

# 3. Start the FastAPI development server
uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000
```

### Step 2: Frontend Setup
```bash
# 1. Navigate to the frontend directory
cd frontend

# 2. Set Node version (if using nvm)
export NVM_DIR="$HOME/.nvm"
[ -s "$NVM_DIR/nvm.sh" ] && \. "$NVM_DIR/nvm.sh"
nvm use 22

# 3. Install frontend dependencies
pnpm install

# 4. Start the Next.js development server
pnpm dev
```

---

## 4. Google App Engine Deployment

### Step 1: Compile Frontend Static Export
```bash
cd frontend
nvm use 22
pnpm build
cd ..
```
* Generates static HTML and assets in `frontend/out/`.

### Step 2: Configure `app.yaml`
Ensure `app.yaml` references your target GCP project ID:
```yaml
runtime: python311
instance_class: F2

entrypoint: uvicorn backend.main:app --host 0.0.0.0 --port $PORT

env_variables:
  ENVIRONMENT: "production"
  GCP_PROJECT: "<YOUR_GCP_PROJECT_ID>"
```

### Step 3: Deploy to App Engine
```bash
gcloud app deploy app.yaml --no-promote
```

---

## 5. Security & Privacy Guidelines (Repository Checklist)

When pushing this codebase to public or agency repositories, ensure:
1. **No GCP Project IDs or Keys**: Verify `app.yaml` contains `<YOUR_GCP_PROJECT_ID>` placeholder.
2. **Ignored Artifacts**: Ensure `.gitignore` is active and excludes `venv/`, `node_modules/`, `.next/`, `frontend/out/`, and any `.env*` or service account `*.json` files.
3. **In-Memory & Local Only**: DuckDB runs in-process with no external credentials or cloud storage dependencies required.
