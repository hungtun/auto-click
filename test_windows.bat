@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
  py -3 -m venv .venv || python -m venv .venv
)
if not exist .venv\Scripts\python.exe (
  echo Chua co Python. Tai tai https://www.python.org/downloads/ roi chay lai file nay.
  pause
  exit /b 1
)
.venv\Scripts\python.exe -m pip install --disable-pip-version-check -q -r requirements.txt
echo Chuot se tu di chuyen vai giay, dung cham vao chuot.
.venv\Scripts\python.exe -m unittest discover -s tests
.venv\Scripts\python.exe main.py --selftest
pause
