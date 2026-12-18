@echo off
chcp 65001 >nul
setlocal
title LIMPIAR NOVA POS - borrado total
color 0C

net session >nul 2>&1
if %errorlevel% neq 0 (
    echo Pidiendo permisos de administrador...
    powershell -NoProfile -ExecutionPolicy Bypass -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
    exit /b
)

echo.
echo  ==========================================================
echo   LIMPIAR NOVA POS - se borra TODO: programa, datos,
echo   PostgreSQL 16, servicios, registro, tareas y accesos.
echo   Esto NO se puede deshacer.
echo  ==========================================================
echo.

powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0purge_novapos.ps1"
set RC=%errorlevel%

echo.
if %RC% neq 0 (
    echo TERMINADO CON ERRORES. Revise el log en C:\novapos-purge-*.log
) else (
    echo TERMINADO. Log en C:\novapos-purge-*.log
)
echo.
timeout /t 15 >nul
exit /b %RC%
