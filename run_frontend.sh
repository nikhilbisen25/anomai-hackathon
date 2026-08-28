#!/bin/bash
set -e

echo "=========================================="
echo "  Starting AnomAI Frontend (Next.js 16)   "
echo "=========================================="

# 1. Cleanly free port 3000 if occupied by a previous dev server
if command -v lsof &> /dev/null; then
    lsof -ti :3000 | xargs kill -9 2>/dev/null || true
elif command -v fuser &> /dev/null; then
    fuser -k 3000/tcp 2>/dev/null || true
fi

# 2. Load NVM environment if installed
export NVM_DIR="$HOME/.nvm"
if [ -s "$NVM_DIR/nvm.sh" ]; then
    \. "$NVM_DIR/nvm.sh"
    nvm use 22 2>/dev/null || nvm use 20 2>/dev/null || true
fi

cd frontend

# 3. Check if pnpm is installed, fallback to npm if needed
if ! command -v pnpm &> /dev/null; then
    echo "📦 pnpm not detected globally, installing pnpm..."
    npm install -g pnpm 2>/dev/null || true
fi

# 4. Install frontend node modules if missing
if [ ! -d "node_modules" ]; then
    echo "📥 Installing frontend dependencies (pnpm install)..."
    if command -v pnpm &> /dev/null; then
        pnpm install
    else
        npm install
    fi
fi

# 5. Start Next.js Development Server
echo "✨ Frontend running at: http://localhost:3000"
if command -v pnpm &> /dev/null; then
    pnpm dev
else
    npm run dev
fi
