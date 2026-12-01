@echo off
rem DaLoP IA - range les fichiers deposes dans a_ranger\, puis verifie le projet.
cd /d "%~dp0"
where py >nul 2>nul && (py -3 ranger.py) || (python ranger.py)
echo.
pause
