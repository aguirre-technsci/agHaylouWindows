@echo off
rem Gera dist\HaylouN55.exe (um arquivo so, com Python e winrt dentro). Rode no Windows: scripts\build_exe.bat (de qualquer pasta)
rem Usa um Python 3.9 a 3.13 (o 3.14 nao tem os pacotes winrt-*) e um venv proprio em .build-venv.
setlocal
cd /d "%~dp0.."

set PYV=
for %%V in (3.12 3.11 3.13 3.10 3.9) do (
  if not defined PYV (
    py -%%V -c "import sys" >nul 2>&1 && set PYV=%%V
  )
)
if not defined PYV (
  echo Nenhum Python 3.9 a 3.13 encontrado. Instale o 3.12 em python.org e rode de novo.
  exit /b 1
)
echo Usando Python %PYV%

if not exist .build-venv\Scripts\python.exe (
  py -%PYV% -m venv .build-venv || exit /b 1
)
set VPY=.build-venv\Scripts\python.exe
%VPY% -m pip install --disable-pip-version-check -q -r src\requirements.txt pyinstaller==6.11.1 || exit /b 1

%VPY% -m PyInstaller --noconfirm --clean --onefile --console --name HaylouN55 ^
  --distpath dist --workpath .build-work --specpath .build-work --paths src ^
  --hidden-import menu_ascii --hidden-import haylou_boot --hidden-import haylou_config ^
  --hidden-import haylou_protocol --hidden-import haylou_session ^
  --hidden-import winrt.system ^
  --hidden-import winrt.windows.foundation --hidden-import winrt.windows.foundation.collections ^
  --hidden-import winrt.windows.devices.enumeration ^
  --hidden-import winrt.windows.devices.bluetooth --hidden-import winrt.windows.devices.bluetooth.rfcomm ^
  --hidden-import winrt.windows.networking --hidden-import winrt.windows.networking.sockets ^
  --hidden-import winrt.windows.storage.streams ^
  src\haylou-windows.py || exit /b 1

echo.
echo Conferindo se o winrt veio dentro do exe...
dist\HaylouN55.exe --selftest || (echo FALHOU: o exe nao encontrou o winrt. & exit /b 1)
echo.
echo Pronto: %CD%\dist\HaylouN55.exe
endlocal
