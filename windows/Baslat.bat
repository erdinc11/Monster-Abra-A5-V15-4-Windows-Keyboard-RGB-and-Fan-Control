@echo off
chcp 65001 >nul
cd /d "%~dp0"
where pythonw >nul 2>&1 && (start "" pythonw "%~dp0abra_control_win.py" & exit /b)
python "%~dp0abra_control_win.py"
pause
