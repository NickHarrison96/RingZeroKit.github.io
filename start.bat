@echo off
cd /d "%~dp0"
where py >nul 2>nul && (py -3 serve.py %* & goto :eof)
python serve.py %*
