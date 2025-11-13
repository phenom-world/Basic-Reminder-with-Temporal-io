#!/usr/bin/env bash
set -euo pipefail

cleanup() {
    echo "Shutting down services..."
    kill $UVICORN_PID $WORKER_PID 2>/dev/null || true
    wait $UVICORN_PID $WORKER_PID 2>/dev/null || true
}

trap cleanup EXIT INT TERM

echo "Starting FastAPI server on port 8000..."
uvicorn app.main:app --reload --port 8000 &
UVICORN_PID=$!

sleep 2

echo "Starting Temporal worker..."
python -m workflows.worker &
WORKER_PID=$!

echo ""
echo "Services started:"
echo "  - API: http://localhost:8000"
echo "  - API Docs: http://localhost:8000/docs"
echo "  - Temporal UI: http://localhost:8233"
echo ""
echo "Press Ctrl+C to stop all services"

wait
