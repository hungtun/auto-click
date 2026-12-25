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
.venv\Scripts\python.exe -m pip install --disable-pip-version-check -q -r requirements.txt pyinstaller
if errorlevel 1 goto fail
.venv\Scripts\python.exe -m PyInstaller --noconfirm --clean --onefile --windowed --name AutoClick main.py
if errorlevel 1 goto fail
echo.
echo Xong: dist\AutoClick.exe
pause
exit /b 0
:fail
echo Build that bai. Xem thong bao loi o tren.
pause
exit /b 1
