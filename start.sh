#!/usr/bin/env bash
# ─────────────────────────────────────────────────
#  AURORA — Local Development Start Script
# ─────────────────────────────────────────────────
set -e

BACKEND_DIR="$(cd "$(dirname "$0")/backend" && pwd)"
FRONTEND_DIR="$(cd "$(dirname "$0")/frontend" && pwd)"
ROOT_DIR="$(cd "$(dirname "$0")" && pwd)"

# Copy .env if not exists
if [ ! -f "$BACKEND_DIR/../.env" ]; then
  cp "$ROOT_DIR/.env.example" "$ROOT_DIR/.env"
  echo "⚠  Created .env from .env.example — add your GOOGLE_API_KEY"
fi

# Load env
if [ -f "$ROOT_DIR/.env" ]; then
  export $(grep -v '^#' "$ROOT_DIR/.env" | xargs) 2>/dev/null || true
fi

echo ""
echo "╔══════════════════════════════════════════╗"
echo "║   AURORA — Disaster Response Coordinator ║"
echo "╚══════════════════════════════════════════╝"
echo ""

# Kill existing processes on our ports
echo "► Clearing ports 8000 and 5173..."
lsof -ti:8000 | xargs kill -9 2>/dev/null || true
lsof -ti:5173 | xargs kill -9 2>/dev/null || true
sleep 1

# Start backend
echo "► Starting FastAPI backend on http://localhost:8000"
cd "$BACKEND_DIR"
PYTHONPATH="$BACKEND_DIR" uvicorn main:app --host 0.0.0.0 --port 8000 --reload &
BACKEND_PID=$!
echo "  Backend PID: $BACKEND_PID"

# Wait for backend
echo "► Waiting for backend..."
for i in {1..20}; do
  if curl -s http://localhost:8000/ > /dev/null 2>&1; then
    echo "  ✅ Backend ready!"
    break
  fi
  sleep 0.5
done

# Start frontend
echo "► Starting React frontend on http://localhost:5173"
cd "$FRONTEND_DIR"
npm run dev &
FRONTEND_PID=$!
echo "  Frontend PID: $FRONTEND_PID"

echo ""
echo "╔══════════════════════════════════════════════════════╗"
echo "║  AURORA is running!                                  ║"
echo "║                                                      ║"
echo "║  Dashboard:  http://localhost:5173                   ║"
echo "║  API:        http://localhost:8000                   ║"
echo "║  API Docs:   http://localhost:8000/docs              ║"
echo "║                                                      ║"
echo "║  Run demo:   python backend/scripts/simulate_disaster.py  ║"
echo "╚══════════════════════════════════════════════════════╝"
echo ""
echo "Press Ctrl+C to stop all services."
echo ""

# Trap Ctrl+C
trap "echo ''; echo 'Stopping AURORA...'; kill $BACKEND_PID $FRONTEND_PID 2>/dev/null; exit 0" INT TERM

wait
