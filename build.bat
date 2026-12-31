@echo off
cd /d "%~dp0"
set PY=py -3
where py >nul 2>nul || set PY=python
%PY% -m venv .venv || goto :fail
set VPY=.venv\Scripts\python.exe
%VPY% -m pip install -r requirements.txt "pyinstaller>=6,<7" || goto :fail
%VPY% -m unittest tests.test_core || goto :fail
%VPY% -m PyInstaller --noconfirm --clean --onefile --windowed --name PlayCard --hidden-import PIL._tkinter_finder app.py || goto :fail
echo Checking the built app...
start /wait "" dist\PlayCard.exe --selftest
if errorlevel 1 goto :fail
echo Done: dist\PlayCard.exe
pause
exit /b 0
:fail
echo Build failed. See the messages above (and selftest-error.txt if it exists).
pause
exit /b 1
