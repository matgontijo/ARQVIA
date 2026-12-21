@echo off
cd /d %~dp0
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --port 8001
pause
