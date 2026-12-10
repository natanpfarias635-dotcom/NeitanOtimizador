@echo off
chcp 65001 >nul
title NeitanOtimizador - Publicador Automatico GitHub
color 0E

echo ================================================================
echo       PUBLICADOR AUTOMATICO GITHUB - NEITAN OTIMIZADOR
echo    Repositorio: github.com/natanpfarias635-dotcom/NeitanOtimizador
echo ================================================================
echo.

cd /d "%~dp0"

:: Verifica se o Git está instalado; se não estiver, instala via Winget
git --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [*] Instalando Git para Windows via Winget...
    winget install -e --id Git.Git --scope user --accept-package-agreements --accept-source-agreements
    set "PATH=%ProgramFiles%\Git\cmd;%LocalAppData%\Programs\Git\cmd;%PATH%"
)

:: Inicializa o repositório e vincula ao GitHub se ainda não estiver vinculado
if not exist ".git" (
    echo [*] Inicializando repositorio Git local e conectando ao seu GitHub...
    git init
    git branch -M main
    git remote add origin https://github.com/natanpfarias635-dotcom/NeitanOtimizador.git
) else (
    git remote set-url origin https://github.com/natanpfarias635-dotcom/NeitanOtimizador.git
)

set /p MSG="Digite a descricao da atualizacao (Enter para padrao): "
if "%MSG%"=="" set MSG="Atualizacao automatica do NeitanOtimizador PRO"

set /p TAG="Digite a tag da nova versao (ex: v2.0.1) ou Enter para apenas atualizar codigo: "

echo.
echo [*] Enviando arquivos atualizados para https://github.com/natanpfarias635-dotcom/NeitanOtimizador ...
git add .
git commit -m "%MSG%"
git push -u origin main

if not "%TAG%"=="" (
    echo [*] Disparando nova Release automatica (%TAG%) no GitHub Actions...
    git tag %TAG%
    git push origin %TAG%
)

echo.
echo [V] Tudo sincronizado com sucesso em:
echo     https://github.com/natanpfarias635-dotcom/NeitanOtimizador
pause
