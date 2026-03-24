#!/usr/bin/env bash
# ─── Image2Poetry 一键启动脚本 ───
# 按依赖顺序启动: FastAPI 后端 -> Next.js 前端

set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
PID_DIR="$PROJECT_DIR/.pids"

mkdir -p "$PID_DIR" "$PROJECT_DIR/logs"

echo "================================================"
echo "  Image2Poetry - 启动服务"
echo "================================================"

# ── 1. 启动 FastAPI 后端 ──
echo ""
echo "[1/2] 启动 FastAPI 后端 (port 8000)..."
cd "$PROJECT_DIR/backend"

if [ ! -d ".venv" ]; then
    echo "  创建 Python 虚拟环境..."
    python3 -m venv .venv
    source .venv/bin/activate
    pip install -e ".[dev]" 2>&1 | tail -3
else
    source .venv/bin/activate
fi

# 创建必要目录
mkdir -p "$PROJECT_DIR/data" "$PROJECT_DIR/vector_data" "$PROJECT_DIR/models"

# 设置环境变量 (无 torch 时使用 mock 模型)
export I2P_RERANKER_ENABLED=false
# 禁用 tokenizers 并行，避免 fork 后 deadlock
export TOKENIZERS_PARALLELISM=false
# 禁用 joblib 多进程（沙箱环境限制）
export JOBLIB_MULTIPROCESSING=0

nohup uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload \
    > "$PROJECT_DIR/logs/backend.log" 2>&1 &
BACKEND_PID=$!
echo "$BACKEND_PID" > "$PID_DIR/backend.pid"
echo "  ✅ 后端已启动 (PID: $BACKEND_PID)"

# 等待后端就绪
echo "  等待后端就绪..."
for i in $(seq 1 30); do
    if curl -s http://localhost:8000/api/health > /dev/null 2>&1; then
        echo "  ✅ 后端已就绪"
        break
    fi
    sleep 1
done

# ── 2. 启动 Next.js 前端 ──
echo ""
echo "[2/2] 启动 Next.js 前端 (port 3000)..."
cd "$PROJECT_DIR/frontend"

if [ ! -d "node_modules" ]; then
    echo "  安装前端依赖..."
    npm install 2>&1 | tail -3
fi

mkdir -p "$PROJECT_DIR/logs"

nohup npm run dev > "$PROJECT_DIR/logs/frontend.log" 2>&1 &
FRONTEND_PID=$!
echo "$FRONTEND_PID" > "$PID_DIR/frontend.pid"
echo "  ✅ 前端已启动 (PID: $FRONTEND_PID)"

echo ""
echo "================================================"
echo "  所有服务已启动!"
echo "  前端: http://localhost:3000"
echo "  后端: http://localhost:8000"
echo "  API 文档: http://localhost:8000/docs"
echo "  日志: $PROJECT_DIR/logs/"
echo "  停止: ./scripts/stop.sh"
echo "================================================"
echo "  日志: $PROJECT_DIR/logs/"
echo "  停止: ./scripts/stop.sh"
echo "================================================"
