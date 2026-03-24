#!/usr/bin/env bash
# 启动后端服务
set -e

PROJECT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$PROJECT_DIR/backend"

pkill -f "uvicorn app.main:app" 2>/dev/null || true
sleep 1

export I2P_RERANKER_ENABLED=false
export TOKENIZERS_PARALLELISM=false
export JOBLIB_MULTIPROCESSING=0

mkdir -p "$PROJECT_DIR/logs"
nohup uvicorn app.main:app --host 0.0.0.0 --port 8000 > "$PROJECT_DIR/logs/backend.log" 2>&1 &
echo "Backend started with PID: $!"

# 等待就绪
for i in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18 19 20; do
    sleep 2
    if curl -s http://localhost:8000/api/health > /dev/null 2>&1; then
        echo "Backend is ready!"
        exit 0
    fi
    echo "Waiting... ($i)"
done
echo "Backend did not become ready in time"
exit 1
