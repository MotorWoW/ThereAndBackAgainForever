@echo off
rem There and Back Again Forever: double-click this to install it (or to update it). Windows 10 / 11.
title There and Back Again Forever
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0windows\install.ps1" %*
echo.
pause
