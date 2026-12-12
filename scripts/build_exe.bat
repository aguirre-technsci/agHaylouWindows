@echo off
rem Gera HaylouN55.exe (um arquivo so, com Python e winrt dentro). Rode no Windows: scripts\build_exe.bat (de qualquer pasta)
rem Usa um Python 3.9 a 3.13 (o 3.14 nao tem os pacotes winrt-*) e um venv proprio.
rem Nada e gravado no repositorio: venv, caches, temporarios e o exe ficam em %LOCALAPPDATA%\haylou-windows\build
rem No fim, instala o exe novo comparando com a versao instalada: mais antiga, troca so o exe (config, atalho e
rem tarefa ficam); mesma versao, pergunta se e para reparar; nada instalado, instalacao completa. Pergunta antes.
rem Para so gerar o exe, sem instalar: scripts\build_exe.bat noinstall (em CI, variavel CI definida, tambem nao instala).
setlocal
cd /d "%~dp0.."

set PYV=
set "PYCMD="
for %%V in (3.12 3.11 3.13 3.10 3.9) do (
  if not defined PYV (
    py -%%V -c "import sys" >nul 2>&1 && set "PYV=%%V" && set "PYCMD=py -%%V"
  )
)
rem Sem o launcher `py` (ex.: runner do GitHub): aceita o `python` do PATH se for 3.9 a 3.13.
if not defined PYV (
  python -c "import sys;sys.exit(0 if (3,9)<=sys.version_info[:2]<=(3,13) else 1)" >nul 2>&1 && set "PYV=do PATH" && set "PYCMD=python"
)
if not defined PYV (
  echo Nenhum Python 3.9 a 3.13 encontrado. Instale o 3.12 em python.org e rode de novo.
  exit /b 1
)
echo Usando Python %PYV%

if not defined LOCALAPPDATA (
  echo A variavel LOCALAPPDATA nao existe neste console.
  exit /b 1
)
set "SRC=%CD%\src"
set "BUILD=%LOCALAPPDATA%\haylou-windows\build"
set "VPY=%BUILD%\venv\Scripts\python.exe"
set "EXE=%BUILD%\dist\HaylouN55.exe"
set "PIP_CACHE_DIR=%BUILD%\pip-cache"
set "PYINSTALLER_CONFIG_DIR=%BUILD%\pyinstaller"
set "PYTHONDONTWRITEBYTECODE=1"

rem Venv ausente ou quebrado (ex.: pip sem arquivos) e apagado e criado de novo.
"%VPY%" -m pip --version >nul 2>&1 && goto :venv_ok
if exist "%BUILD%\venv" rmdir /s /q "%BUILD%\venv"
echo Criando o venv de build...
%PYCMD% -m venv "%BUILD%\venv" || exit /b 1
:venv_ok

"%VPY%" -m pip install --disable-pip-version-check -q -r "%SRC%\requirements.txt" pyinstaller==6.11.1 || exit /b 1
"%VPY%" -m pip freeze > "%BUILD%\versoes-pip.txt"

"%VPY%" -m PyInstaller --noconfirm --clean --onefile --console --name HaylouN55 ^
  --distpath "%BUILD%\dist" --workpath "%BUILD%\work" --specpath "%BUILD%\work" --paths "%SRC%" ^
  --hidden-import menu_ascii --hidden-import haylou_boot --hidden-import haylou_config ^
  --hidden-import haylou_protocol --hidden-import haylou_session --hidden-import haylou_commands ^
  --hidden-import winrt.system ^
  --hidden-import winrt.windows.foundation --hidden-import winrt.windows.foundation.collections ^
  --hidden-import winrt.windows.devices.enumeration ^
  --hidden-import winrt.windows.devices.bluetooth --hidden-import winrt.windows.devices.bluetooth.rfcomm ^
  --hidden-import winrt.windows.networking --hidden-import winrt.windows.networking.sockets ^
  --hidden-import winrt.windows.storage.streams ^
  "%SRC%\haylou-windows.py" || exit /b 1

echo.
echo Conferindo se o winrt veio dentro do exe...
"%EXE%" --selftest || (echo FALHOU: o exe nao encontrou o winrt. & exit /b 1)
echo.
echo Pronto: "%EXE%"
if /i "%~1"=="noinstall" goto :fim
if defined CI goto :fim
echo.
echo Instalando o exe novo...
"%EXE%" --reinstall || (echo FALHOU a reinstalacao. O exe novo esta em "%EXE%". & exit /b 1)
:fim
endlocal
