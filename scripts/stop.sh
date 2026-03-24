#!/usr/bin/env bash
# ─── Image2Poetry 一键停止脚本 ───

set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
PID_DIR="$PROJECT_DIR/.pids"

echo "================================================"
echo "  Image2Poetry - 停止服务"
echo "================================================"

stop_service() {
    local name=$1
    local pid_file="$PID_DIR/${name}.pid"

    if [ -f "$pid_file" ]; then
        local pid=$(cat "$pid_file")
        if kill -0 "$pid" 2>/dev/null; then
            echo "  停止 $name (PID: $pid)..."
            kill "$pid" 2>/dev/null || true
            # 等待进程退出
            for i in $(seq 1 10); do
                if ! kill -0 "$pid" 2>/dev/null; then
                    break
                fi
                sleep 0.5
            done
            # 如果还没退出，强制终止
            if kill -0 "$pid" 2>/dev/null; then
                kill -9 "$pid" 2>/dev/null || true
            fi
            echo "  ✅ $name 已停止"
        else
            echo "  ⚠️  $name 进程不存在 (PID: $pid)"
        fi
        rm -f "$pid_file"
    else
        echo "  ⚠️  $name PID 文件不存在"
    fi
}

stop_service "frontend"
stop_service "backend"

# 清理可能残留的进程
echo ""
echo "  清理残留进程..."
pkill -f "uvicorn app.main:app" 2>/dev/null || true
pkill -f "next dev" 2>/dev/null || true

echo ""
echo "================================================"
echo "  所有服务已停止"
echo "================================================"
