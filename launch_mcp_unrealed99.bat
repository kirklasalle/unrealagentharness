@echo off
setlocal
set "ROOT_DIR=%~dp0"
if "%ROOT_DIR:~-1%"=="\" set "ROOT_DIR=%ROOT_DIR:~0,-1%"
set "UAH_MCP_STDIO=1"
set "PYTHONIOENCODING=utf-8"
set "PYTHONUTF8=1"

if exist "%ROOT_DIR%\.venv\Scripts\python.exe" (
    set "PY_EXE=%ROOT_DIR%\.venv\Scripts\python.exe"
) else (
    set "PY_EXE=python"
)

"%PY_EXE%" -m server.mcp_unrealed --root "%ROOT_DIR%" --root "G:\UnrealTournament" --log "%ROOT_DIR%\logs\mcp_unrealed_audit.jsonl" %*
endlocal
