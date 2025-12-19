@echo off
setlocal enableextensions

cd /d "%~dp0"

echo [UI2UnityPrefab] 启动本地 Web 工具...

REM 尽量使用当前 python。建议你已安装依赖：pip install -r requirements.txt
REM 若你希望自动创建 venv，可自行改造此脚本。

python -c "import fastapi, uvicorn; print('deps ok')" >nul 2>nul
if errorlevel 1 (
  echo [UI2UnityPrefab] 未检测到 Web 依赖，正在安装...
  pip install -r requirements.txt
)

echo [UI2UnityPrefab] 打开浏览器: http://127.0.0.1:8848
start "" "http://127.0.0.1:8848"

python -m uvicorn tools.ui2unity.webapp:app --host 127.0.0.1 --port 8848

endlocal


