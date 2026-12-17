@echo off
chcp 65001 >nul
cd /d "%~dp0"
title 地产研究前端 · 服务窗口（关闭此窗口即停止服务）
echo ============================================
echo   中国房地产研究系统 · 前端测试入口
echo ============================================
where python >nul 2>nul
if errorlevel 1 (
    echo [错误] 未找到 python，请安装 Python 并勾选 Add to PATH
    pause
    exit /b 1
)
if exist scripts\standardize_nbs.py (
    echo [1/3] 重新生成标准化数据...
    python scripts\standardize_nbs.py
    if errorlevel 1 echo [警告] 标准化脚本失败，沿用已有数据
) else (
    echo [提示] 未找到 standardize_nbs.py，跳过数据生成
)
netstat -ano | findstr :8000 | findstr LISTENING >nul
if not errorlevel 1 (
    echo [2/3] 清理占用 8000 端口的旧服务...
    for /f "tokens=5" %%a in ('netstat -ano ^| findstr :8000 ^| findstr LISTENING') do taskkill /PID %%a /F >nul 2>nul
    timeout /t 1 >nul
)
echo [3/3] 启动服务并打开浏览器；本窗口保留访问日志，排障用
echo.
start "" http://localhost:8000/site/
python -m http.server 8000
pause