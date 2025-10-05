@echo off
chcp 65001 >nul
echo ========================================
echo   YouTube Cookies 更新工具
echo ========================================
echo.
echo 请按照以下步骤操作:
echo.
echo 1. 在 Edge 浏览器中安装 "Get cookies.txt LOCALLY" 扩展
echo    下载地址: https://chromewebstore.google.com/detail/get-cookiestxt-locally/cclelndahbckbenkjhflpdbgdldlbecc
echo.
echo 2. 访问 https://www.youtube.com 并登录
echo.
echo 3. 点击扩展图标,选择 "Export" 导出 cookies
echo.
echo 4. 将下载的 youtube.com_cookies.txt 文件重命名为 youtube.txt
echo.
echo 5. 复制到以下目录并覆盖原文件:
echo    %~dp0backend\cookies\youtube.txt
echo.
echo ========================================
echo.

REM 检查是否有下载的 cookies 文件
set "DOWNLOADS=%USERPROFILE%\Downloads"
set "COOKIES_SOURCE=%DOWNLOADS%\youtube.com_cookies.txt"
set "COOKIES_DEST=%~dp0backend\cookies\youtube.txt"

if exist "%COOKIES_SOURCE%" (
    echo [√] 发现下载的 cookies 文件
    echo.
    echo 是否要自动复制到项目目录？
    choice /C YN /M "按 Y 继续, N 取消"
    if errorlevel 2 goto manual
    if errorlevel 1 goto copy
) else (
    echo [!] 未在下载目录找到 youtube.com_cookies.txt
    echo.
    goto manual
)

:copy
echo.
echo [*] 正在复制 cookies 文件...
copy /Y "%COOKIES_SOURCE%" "%COOKIES_DEST%"
if errorlevel 1 (
    echo [×] 复制失败
    goto manual
)
echo [√] Cookies 文件已更新！
echo.
echo [*] 重启 Celery 服务以应用新的 cookies...
docker-compose restart celery_worker
echo.
echo [√] 完成！现在可以测试 YouTube 视频下载了
goto end

:manual
echo.
echo 请手动复制 cookies 文件到:
echo %COOKIES_DEST%
echo.
echo 然后运行以下命令重启服务:
echo   docker-compose restart celery_worker
echo.

:end
pause
