@echo off
rem eco para Windows (fase 4): usa el Python embebido de la app. ECO_PYTHON lo cambia (pruebas).
setlocal
set "ECO_DIR=%~dp0"
rem Fase 9: como el lanzador de Mac, también el Python de la app enlazado en <raíz>\python (la carpeta de arriba del kit).
if defined ECO_PYTHON (set "PY=%ECO_PYTHON%") else if exist "%ECO_DIR%python\python.exe" (set "PY=%ECO_DIR%python\python.exe") else if exist "%ECO_DIR%..\python\python.exe" (set "PY=%ECO_DIR%..\python\python.exe") else (set "PY=py -3")
%PY% "%ECO_DIR%eco.py" %*
exit /b %ERRORLEVEL%
