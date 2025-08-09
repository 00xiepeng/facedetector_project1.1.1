@echo off
chcp 65001 >nul
setlocal
title FaceDetector v1.1.1 环境配置

set "PROJ_DIR=%~dp0"
cd /d "%PROJ_DIR%"

echo [1/5] 创建虚拟环境 .venv ...
if not exist ".venv\Scripts\python.exe" (
  python -m venv .venv || (echo 创建虚拟环境失败 & pause & exit /b 1)
)

echo [2/5] 升级 pip/setuptools/wheel ...
call ".venv\Scripts\activate"
python -m pip install --upgrade pip setuptools wheel

echo [3/5] 安装 PyTorch CPU（避免 CUDA 依赖）...
python -m pip install --index-url https://download.pytorch.org/whl/cpu torch torchvision --upgrade

echo [4/5] 安装项目依赖 ...
python -m pip install -r requirements.txt

echo [5/5] 首次运行准备（预下载模型权重、检测摄像头）...
python "tools\first_run_downloads.py"

echo.
echo 环境配置完成！可直接双击 StartApp.bat 启动。
pause
endlocal
