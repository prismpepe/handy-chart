@echo off
cd /d "%~dp0"
if not exist .venv python -m venv .venv
.venv\Scripts\python -m pip install -q -r requirements.txt
.venv\Scripts\python -m PyInstaller --noconfirm --onefile --windowed --name HandyChart --add-data "ui.html;." --add-data "THIRD_PARTY_NOTICES.md;." --add-data "vendor;vendor" --paths "..\HandyCore" --collect-submodules handy_core --collect-data handy_core handy_chart.py
echo.
echo dist\HandyChart.exe
