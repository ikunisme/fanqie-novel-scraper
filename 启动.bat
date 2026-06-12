@echo off
chcp 65001 >nul
title 番茄小说爬取工具 - 启动器

echo ========================================
echo    番茄小说爬取工具 v2.0
echo    WPF 前端 + Python 后端
echo ========================================
echo.

REM 检查 Python
python --version >nul 2>&1
if errorlevel 1 (
    echo [错误] 未检测到 Python 环境
    echo 请先安装 Python 3.8 或更高版本
    echo 下载地址: https://www.python.org/downloads/
    echo.
    pause
    exit /b 1
)

echo [信息] 已检测到 Python 环境
echo.

REM 检查 .NET SDK
dotnet --version >nul 2>&1
if errorlevel 1 (
    echo [警告] 未检测到 .NET SDK，将尝试使用已编译的程序
)

echo [信息] 正在启动 Python API 后端...

REM 启动 API 服务器（隐藏窗口）
cd /d "%~dp0"
start "API Server - 番茄小说后端" cmd /k "python api_server.py"

REM 等待服务器启动
timeout /t 2 /nobreak >nul

echo [信息] API 后端已启动
echo [信息] 正在启动 WPF 界面...
echo.

REM 启动 WPF 程序
cd /d "%~dp0src\NovelCrawler"
dotnet run

if errorlevel 1 (
    echo.
    echo [提示] 如果启动失败，请确认已安装 .NET 8.0 SDK
    echo.
)

pause
