@echo off
chcp 65001 >nul
REM YouTube Cookies Export Tool for Windows

echo ============================================================
echo   YouTube Cookies 自动导出工具 (Windows)
echo ============================================================
echo.

REM 检查yt-dlp是否安装
python -m yt_dlp --version >nul 2>&1
if %ERRORLEVEL% NEQ 0 (
    echo [错误] 未安装 yt-dlp
    echo.
    echo 请先安装 yt-dlp:
    echo   pip install yt-dlp
    echo.
    pause
    exit /b 1
)

REM 获取浏览器参数 (默认edge)
set BROWSER=%1
if "%BROWSER%"=="" set BROWSER=edge

echo ⚠️  重要: 请先关闭 %BROWSER% 浏览器!
echo.
echo 如果浏览器正在运行，cookies数据库会被锁定。
echo.
pause
echo.
echo [信息] 从 %BROWSER% 导出 YouTube cookies...
echo [信息] 目标文件: backend\cookies\youtube.txt
echo.

REM 使用Python脚本导出 (更可靠)
python export_cookies.py %BROWSER%

echo.
pause
