#!/bin/bash

echo "===================================="
echo "OKX 流动池监控 - Web 服务器启动"
echo "===================================="
echo ""

# 检查 Python 是否安装
if ! command -v python3 &> /dev/null; then
    echo "[错误] 未检测到 Python，请先安装 Python 3.8+"
    exit 1
fi

echo "[1/2] 检查依赖..."
if ! python3 -c "import flask" &> /dev/null; then
    echo "[信息] 正在安装依赖..."
    pip3 install -r requirements_web.txt
    if [ $? -ne 0 ]; then
        echo "[错误] 依赖安装失败"
        exit 1
    fi
fi

echo "[2/2] 启动服务器..."
echo ""
echo "服务器将在 http://localhost:5000 启动"
echo "按 Ctrl+C 停止服务器"
echo ""

python3 web_app.py


