#!/bin/bash
set -e

echo "=========================================="
echo "  Starting AnomAI Backend (FastAPI + DuckDB) "
echo "=========================================="

# 1. Cleanly free port 8000 if occupied by a previous server
if command -v lsof &> /dev/null; then
    lsof -ti :8000 | xargs kill -9 2>/dev/null || true
elif command -v fuser &> /dev/null; then
    fuser -k 8000/tcp 2>/dev/null || true
fi

# 2. Create virtual environment if it does not exist
if [ ! -d "venv" ]; then
    echo "📦 Creating Python virtual environment (venv)..."
    python3 -m venv venv
fi

# 3. Install dependencies if uvicorn is not installed
if [ ! -f "venv/bin/uvicorn" ]; then
    echo "📥 Installing backend dependencies from requirements.txt..."
    venv/bin/pip install --upgrade pip
    venv/bin/pip install -r requirements.txt
fi

# 4. Start FastAPI server
echo "🚀 Backend running at: http://localhost:8000"
echo "📖 Swagger API Docs at: http://localhost:8000/docs"
venv/bin/uvicorn backend.main:app --reload --reload-dir backend --host 0.0.0.0 --port 8000
