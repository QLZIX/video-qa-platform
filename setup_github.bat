@echo off
REM ============================================
REM GitHub Setup Script for Windows
REM ============================================

echo.
echo ======================================
echo   Video QA Platform - GitHub Setup
echo ======================================
echo.

REM Check if Git is installed
where git >nul 2>nul
if %ERRORLEVEL% NEQ 0 (
    echo [ERROR] Git is not installed!
    echo Please install Git from: https://git-scm.com/download/win
    pause
    exit /b 1
)

echo [1/6] Initializing Git repository...
git init
if %ERRORLEVEL% NEQ 0 (
    echo [ERROR] Failed to initialize Git repository
    pause
    exit /b 1
)

echo.
echo [2/6] Adding remote repository...
git remote add origin https://github.com/QLZIX/video-qa-platform.git 2>nul
if %ERRORLEVEL% NEQ 0 (
    echo Remote 'origin' already exists, updating URL...
    git remote set-url origin https://github.com/QLZIX/video-qa-platform.git
)

echo.
echo [3/6] Staging all files...
git add .

echo.
echo [4/6] Creating initial commit...
git commit -m "Initial commit: Video QA Platform with RapidAPI integration

Features:
- RAG-based video question answering system
- RapidAPI integration for bypassing YouTube bot detection
- Multi-layer fallback strategy (RapidAPI -> YouTube API -> yt-dlp -> Whisper)
- Docker deployment with PostgreSQL + pgvector
- React frontend with TypeScript
- Celery background tasks for video processing
- Complete documentation and deployment guides"

if %ERRORLEVEL% NEQ 0 (
    echo [WARNING] Commit failed. Checking if there are changes to commit...
    git status
)

echo.
echo [5/6] Setting main branch...
git branch -M main

echo.
echo [6/6] Pushing to GitHub...
echo.
echo You may be prompted for GitHub credentials.
echo If you have 2FA enabled, use a Personal Access Token instead of your password.
echo.
git push -u origin main

if %ERRORLEVEL% EQU 0 (
    echo.
    echo ======================================
    echo   SUCCESS! Code pushed to GitHub!
    echo ======================================
    echo.
    echo Repository: https://github.com/QLZIX/video-qa-platform
    echo.
) else (
    echo.
    echo ======================================
    echo   PUSH FAILED!
    echo ======================================
    echo.
    echo Possible reasons:
    echo 1. Repository doesn't exist on GitHub
    echo 2. No push permissions
    echo 3. Authentication failed
    echo.
    echo Please:
    echo 1. Create the repository on GitHub: https://github.com/new
    echo 2. Make sure you have push access
    echo 3. Use a Personal Access Token if 2FA is enabled
    echo.
)

pause
