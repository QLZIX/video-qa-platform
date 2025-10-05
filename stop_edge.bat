@echo off
chcp 65001 >nul

echo ============================================================
echo   停止所有 Microsoft Edge 进程
echo ============================================================
echo.
echo ⚠️  警告: 这将关闭所有Edge窗口和WebView2进程
echo.
pause

echo.
echo 正在停止 Edge 进程...
taskkill /F /IM msedge.exe 2>nul
taskkill /F /IM msedgewebview2.exe 2>nul

echo.
echo ✅ 所有Edge进程已停止
echo.
echo 现在可以运行: export_cookies.bat edge
echo.
pause
