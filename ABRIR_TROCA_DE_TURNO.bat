@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Ambiente Python nao encontrado.
  echo Execute primeiro: python -m venv .venv
  echo Depois: .venv\Scripts\activate
  echo E: pip install -r requirements.txt
  pause
  exit /b 1
)
start "" "http://trocadeturnoautonomoz.localhost:5000"
.venv\Scripts\python.exe app.py
