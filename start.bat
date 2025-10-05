@echo off
chcp 65001 >nul
echo ========================================
echo   视频问答系统 - 快速启动
echo ========================================
echo.

REM 检查Docker是否运行
docker info >nul 2>&1
if errorlevel 1 (
    echo [错误] Docker Desktop未启动
    echo.
    echo 请先启动Docker Desktop,然后重新运行此脚本
    echo.
    pause
    exit /b 1
)

echo [√] Docker已启动
echo.

REM 检查.env文件
if not exist ".env" (
    echo [警告] .env文件不存在
    echo.
    echo 正在从.env.example创建.env...
    copy .env.example .env
    echo.
    echo [!] 请编辑.env文件,填入您的API密钥:
    echo     - OPENAI_API_KEY (必需)
    echo     - YOUTUBE_API_KEY (可选)
    echo.
    notepad .env
    echo.
    echo 配置完成后,请重新运行此脚本
    pause
    exit /b 0
)

echo [√] 环境配置已就绪
echo.

REM 检查是否需要更新依赖
echo [*] 检查依赖更新...
docker-compose pull

echo.
echo [*] 启动服务...
echo.
docker-compose up -d

echo.
echo [*] 等待服务启动...
timeout /t 10 /nobreak >nul

echo.
echo ========================================
echo   服务状态
echo ========================================
docker-compose ps

echo.
echo ========================================
echo   访问地址
echo ========================================
echo.
echo  前端界面: http://localhost:3000
echo  API文档:  http://localhost:8000/docs
echo  健康检查: http://localhost:8000/health
echo.

REM 测试健康检查
echo [*] 测试API连接...
curl -s http://localhost:8000/health >nul 2>&1
if errorlevel 1 (
    echo [警告] API尚未就绪,请稍候...
    echo.
    echo 可以运行以下命令查看日志:
    echo   docker-compose logs -f api
) else (
    echo [√] API已就绪!
)

echo.
echo ========================================
echo   常用命令
echo ========================================
echo.
echo  查看日志:     docker-compose logs -f
echo  停止服务:     docker-compose down
echo  重启服务:     docker-compose restart
echo  查看状态:     docker-compose ps
echo.
echo ========================================
echo.

pause
