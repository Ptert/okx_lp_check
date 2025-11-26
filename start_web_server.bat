@echo off
echo ====================================
echo OKX 流动池监控 - Web 服务器启动
echo ====================================
echo.

REM 检查 Python 是否安装
python --version >nul 2>&1
if errorlevel 1 (
    echo [错误] 未检测到 Python，请先安装 Python 3.8+
    pause
    exit /b 1
)

echo [1/2] 检查依赖...
pip show Flask >nul 2>&1
if errorlevel 1 (
    echo [信息] 正在安装依赖...
    pip install -r requirements_web.txt
    if errorlevel 1 (
        echo [错误] 依赖安装失败
        pause
        exit /b 1
    )
)

echo [2/2] 启动服务器...
echo.
echo 服务器将在 http://localhost:5000 启动
echo 按 Ctrl+C 停止服务器
echo.

python web_app.py

pause


