@echo off
rem Creates the voices again and keeps the old ones as .bak. Does not start the game.
rem Usage: force_voices.bat (asks which page) or force_voices.bat 2 (only page 2)
set "page=%~1"
if not defined page set /p "page=Page number (press Enter for all): "
call "%~dp0start.bat" force_voices %page%
