@echo off
set PYTHONIOENCODING=utf-8
cd /d "%~dp0"
"C:\Users\koropet\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe" -X utf8 "%~dp0tools\wait_network.py" >> "%~dp0results\autopost.log" 2>&1
if errorlevel 1 exit /b 1
"C:\Users\koropet\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe" -X utf8 "%~dp0tools\forward_test.py" --pair BNBETH >> "%~dp0results\autopost.log" 2>&1
"C:\Users\koropet\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe" -X utf8 "%~dp0tools\plot_live.py" >> "%~dp0results\autopost.log" 2>&1
"C:\Users\koropet\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe" -X utf8 "%~dp0tools\plot_trades.py" --pair BNBETH >> "%~dp0results\autopost.log" 2>&1
"C:\Users\koropet\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe" -X utf8 "%~dp0tools\post_to_telegram.py" >> "%~dp0results\autopost.log" 2>&1
