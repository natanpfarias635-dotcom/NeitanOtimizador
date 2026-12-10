@echo off
chcp 65001 >nul
title NeitanOtimizador PRO - Inicializador
color 0E

echo ================================================================
echo         NEITAN OTIMIZADOR PRO (NOITE AMBAR · ALTO CONTRASTE)
echo ================================================================
echo.

cd /d "%~dp0"
set "PATH=%LocalAppData%\Programs\Python\Python312;%LocalAppData%\Programs\Python\Python312\Scripts;%ProgramFiles%\Python312;%ProgramFiles%\Python312\Scripts;%PATH%"

:: Verifica se está rodando como Administrador; se não, solicita elevação UAC
net session >nul 2>&1
if %errorlevel% neq 0 (
    echo [*] Solicitando privilegios de Administrador para liberar todos os ajustes...
    powershell -NoProfile -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
    exit /b
)

:: Cria ambiente virtual se não existir
if not exist ".venv\Scripts\python.exe" (
    echo [*] Criando ambiente virtual isolado (.venv)...
    python -m venv .venv
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt -q
)

echo [*] Iniciando NeitanOtimizador PRO...
start "" ".venv\Scripts\pythonw.exe" main.py
exit /b
