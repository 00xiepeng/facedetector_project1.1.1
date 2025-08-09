@echo off
chcp 65001 >nul
setlocal ENABLEDELAYEDEXPANSION
title FaceDetector v1.1.1 启动器

set "PROJ_DIR=%~dp0"
cd /d "%PROJ_DIR%"

echo [1/3] 检查 Python...
where python >nul 2>nul || (
  echo 未检测到 Python，请先安装 Python 3.10+ 再重试。
  pause
  exit /b 1
)

echo [2/3] 检查虚拟环境...
if not exist ".venv\Scripts\python.exe" (
  echo 未发现 .venv，即将自动配置环境...
  call "%PROJ_DIR%\setup_env.bat" || (
    echo 环境配置失败，请查看上方报错。
    pause
    exit /b 1
  )
)

echo [3/3] 启动程序...
call ".venv\Scripts\activate"
set "PYTHONIOENCODING=UTF-8"
python "env_check.py"
if errorlevel 1 (
  echo 依赖检查失败，请按提示修复后重试。
  pause
  exit /b 1
)

python "main\dashboard_app.py"
endlocal
