"""Bootstrap (Python + venv), instalação na primeira execução, tarefa de logon e desinstalação.
Só biblioteca padrão: roda antes de o winrt existir."""
import base64
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

import haylou_config as C

# ---------------------------------------------------------------- bootstrap (Python + venv)
# Roda antes de tudo e usa só recursos do Python 3.7+, então funciona mesmo se você
# chamar o script com um Python antigo ou novo demais. Os imports do winrt ficam dentro
# das funções acima, por isso nada aqui depende dele.
PREFERRED = [(3, 12), (3, 11), (3, 10), (3, 13), (3, 9)]  # versões aceitas, por preferência
PROBE = "import winrt.windows.devices.bluetooth.rfcomm, winrt.windows.storage.streams"
HERE = os.path.dirname(os.path.abspath(__file__))
FROZEN = bool(getattr(sys, "frozen", False))  # True dentro do HaylouN55.exe (PyInstaller)
EXE_NAME = "HaylouN55.exe"
ENTRY = os.path.abspath(sys.argv[0])  # script de entrada (haylou-windows.py), para relançar


def venv_dir() -> str:
    return os.environ.get("HAYLOU_VENV") or os.path.join(C.APP_DIR, "venv")


def _venv_python() -> str:
    sub, exe = ("Scripts", "python.exe") if os.name == "nt" else ("bin", "python")
    return os.path.join(venv_dir(), sub, exe)


def _has_winrt(exe: str) -> bool:
    return subprocess.run([exe, "-c", PROBE], capture_output=True).returncode == 0


def _installed_pythons():
    """Pythons compatíveis, lidos do launcher `py -0p`. Devolve [((maior, menor), caminho)]."""
    found = []
    try:
        out = subprocess.run(["py", "-0p"], capture_output=True, text=True).stdout
        for m in re.finditer(r"-V:(\d+)\.(\d+)\S*\s+\*?\s*(.+?)\s*$", out, re.M):
            found.append(((int(m.group(1)), int(m.group(2))), m.group(3)))
    except FileNotFoundError:
        pass
    cur = (sys.version_info[0], sys.version_info[1])
    if all(p[1] != sys.executable for p in found):
        found.append((cur, sys.executable))
    found = [p for p in found if p[0] in PREFERRED and os.path.exists(p[1])]
    return sorted(found, key=lambda p: PREFERRED.index(p[0]))


def _relaunch(exe: str):
    env = dict(os.environ, HAYLOU_BOOT="1")  # evita laço infinito
    sys.exit(subprocess.call([exe, ENTRY] + sys.argv[1:], env=env))


def _run(cmd, erro: str):
    try:
        subprocess.check_call(cmd)
    except subprocess.CalledProcessError:
        sys.exit(f"{erro}\nSe for problema de arquivo travado, tente de novo com "
                 f"'py haylou-windows.py --reset-venv'.")


PIP_VERSION = "25.3"  # exige Python >= 3.9, igual ao resto do programa
PIP_FLAGS = ["--disable-pip-version-check"]


def ensure_python():
    if FROZEN:  # o .exe já traz Python e winrt dentro: não há venv nem relançamento
        if "--reset-venv" in sys.argv:
            sys.argv.remove("--reset-venv")
        return
    if "--reset-venv" in sys.argv:
        sys.argv.remove("--reset-venv")
        if os.path.isdir(venv_dir()) and not os.path.exists(os.path.join(venv_dir(), "pyvenv.cfg")):
            sys.exit(f"Recusei: {venv_dir()} não parece um venv (sem pyvenv.cfg). Confira HAYLOU_VENV.")
        shutil.rmtree(venv_dir(), ignore_errors=True)
        print(f"Venv removido: {venv_dir()}")
    if os.environ.get("HAYLOU_BOOT") or _has_winrt(sys.executable):
        return  # já estamos num Python que funciona

    venv_py = _venv_python()
    if not (os.path.exists(venv_py) and _has_winrt(venv_py)):
        criar = not os.path.exists(venv_py)
        base = None
        if criar:
            cands = _installed_pythons()
            if not cands:
                sys.exit("Nenhum Python 3.9 a 3.13 encontrado. Instale o 3.12 em python.org.")
            base = cands[0]
            alvo = f"criar o venv em {venv_dir()} (Python {base[0][0]}.{base[0][1]}) e instalar"
        else:
            alvo = f"instalar no venv existente ({venv_dir()})"
        req = os.path.join(HERE, "requirements.txt")
        if not os.path.exists(req):
            sys.exit(f"requirements.txt não encontrado em {HERE}.")
        resp = input(f"winrt não encontrado. Posso {alvo} o requirements.txt? [S/n] ")
        if resp.strip().lower() in ("n", "nao", "não"):
            sys.exit(1)
        if criar:
            os.makedirs(os.path.dirname(venv_dir()), exist_ok=True)
            _run([base[1], "-m", "venv", venv_dir()], "Falha ao criar o venv.")
            _run([venv_py, "-m", "pip", "install", *PIP_FLAGS, f"pip=={PIP_VERSION}"],
                 f"Falha ao fixar o pip em {PIP_VERSION}.")
        _run([venv_py, "-m", "pip", "install", *PIP_FLAGS, "-r", req],
             "Falha ao instalar as dependências.")
        if not _has_winrt(venv_py):
            sys.exit("Instalou, mas o winrt ainda não importa no venv. Rode com --reset-venv.")
    print(f"Usando {venv_py}")
    _relaunch(venv_py)


# ---------------------------------------------------------------- instalação (1ª execução)
# Move os arquivos do programa para C.APP_DIR e cria o atalho na Área de Trabalho. O resultado
# fica em config.json ("setup": "done" | "declined"), para não perguntar de novo.
# ATENÇÃO: se criar um .py novo que o programa importa, acrescente-o em APP_FILES.
APP_FILES = ("haylou-windows.py", "menu_ascii.py", "haylou_protocol.py", "haylou_config.py",
             "haylou_session.py", "haylou_boot.py", "requirements.txt")
OBSOLETE_FILES = ("menu_rpg.py",)  # nomes antigos: apagados da pasta instalada na atualização
SHORTCUT_NAME = "Haylou N55.lnk"


def _same_dir(a: str, b: str) -> bool:
    return os.path.normcase(os.path.realpath(a)) == os.path.normcase(os.path.realpath(b))


def _read_bytes(path: str):
    try:
        with open(path, "rb") as fh:
            return fh.read()
    except OSError:
        return None


def interactive() -> bool:
    """False em pythonw / Agendador de Tarefas (sem stdin): nunca chamar input() ali."""
    try:
        return bool(sys.stdin) and sys.stdin.isatty()
    except (OSError, ValueError):
        return False


def _ask(question: str, default: bool = True) -> bool:
    try:
        resp = input(f"{question} {'[S/n]' if default else '[s/N]'} ").strip().lower()
    except EOFError:
        return False
    if not resp:
        return default
    return resp in ("s", "sim", "y", "yes")


def _set_setup(state: str):
    cfg = C.load_config()
    cfg["setup"] = state
    try:
        C.save_config(cfg)
    except OSError as e:
        print(f"Aviso: não consegui gravar o config.json ({e}); vou perguntar de novo na próxima vez.")


CREATE_NO_WINDOW = 0x08000000


def _hidden() -> dict:
    """Sem isto, chamar o PowerShell a partir do pythonw (sem console) pisca uma janela."""
    return {"creationflags": CREATE_NO_WINDOW} if os.name == "nt" else {}


def _powershell(script: str) -> int:
    """Roda um script PowerShell sem janela. -EncodedCommand: acentos e aspas nos caminhos não quebram."""
    enc = base64.b64encode(script.encode("utf-16-le")).decode("ascii")
    try:
        return subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-EncodedCommand", enc],
                              capture_output=True, **_hidden()).returncode
    except OSError:
        return -1


def _create_shortcut(target: str, script, workdir: str) -> bool:
    """Atalho na Área de Trabalho via PowerShell/WScript.Shell. O script segue em
    -EncodedCommand para acentos e espaços nos caminhos não quebrarem aspas."""
    def q(t: str) -> str:
        return t.replace("'", "''")

    ps = (
        "$ErrorActionPreference='Stop';"
        "$lnk=Join-Path ([Environment]::GetFolderPath('Desktop')) '" + q(SHORTCUT_NAME) + "';"
        "$s=(New-Object -ComObject WScript.Shell).CreateShortcut($lnk);"
        "$s.TargetPath='" + q(target) + "';"
        "$s.Arguments='" + ("\"" + q(script) + "\" " if script else "") + "--atalho';"
        "$s.WorkingDirectory='" + q(workdir) + "';"
        "$s.Description='Haylou Flowbuds N55 - modo jogo e opcoes';"
        "$s.Save();"
        "if(-not (Test-Path -LiteralPath $lnk)){exit 3}"
    )
    return _powershell(ps) == 0


def _is_repo() -> bool:
    """Pasta do script é um clone do git? Então copia em vez de mover, para não apagar do repositório."""
    # o .git fica na raiz do repositório, uma pasta acima de src/
    return any(os.path.exists(os.path.join(d, ".git")) for d in (HERE, os.path.dirname(HERE)))


def _move_files() -> bool:
    """Copia APP_FILES de HERE para C.APP_DIR e confere o conteúdo. Fora de um repositório git,
    apaga os originais (mover); dentro de um, mantém. Só mexe nesses arquivos."""
    os.makedirs(C.APP_DIR, exist_ok=True)
    for n in APP_FILES:
        shutil.copy2(os.path.join(HERE, n), os.path.join(C.APP_DIR, n))
    if any(_read_bytes(os.path.join(HERE, n)) != _read_bytes(os.path.join(C.APP_DIR, n)) for n in APP_FILES):
        print("A cópia não conferiu com o original; não apaguei nada.")
        return False
    for n in OBSOLETE_FILES:
        try:
            os.remove(os.path.join(C.APP_DIR, n))
        except OSError:
            pass
    if _is_repo():
        print("Pasta do script é um repositório git: copiei os arquivos e mantive os originais.")
        return True
    for n in APP_FILES:
        try:
            os.remove(os.path.join(HERE, n))
        except OSError as e:
            print(f"Copiei, mas não consegui apagar {n} da pasta antiga ({e}).")
    return True


def _run_installed():
    """Relança a partir da pasta instalada (sem os flags de instalação) e encerra."""
    args = [a for a in sys.argv[1:] if a != "--install"]
    env = dict(os.environ, HAYLOU_BOOT="1")  # o interpretador atual já funciona
    sys.exit(subprocess.call([sys.executable, os.path.join(C.APP_DIR, APP_FILES[0])] + args, env=env))


def first_run_setup(force: bool = False):
    if not interactive():
        return
    if FROZEN:
        return _setup_exe(force)
    state = C.load_config()["setup"]
    missing = [n for n in APP_FILES if not os.path.exists(os.path.join(HERE, n))]
    inside = _same_dir(HERE, C.APP_DIR)

    if inside:
        if state == "done" and not force:
            return
        if not _ask(f"Criar o atalho \"{SHORTCUT_NAME[:-4]}\" na Área de Trabalho?"):
            _set_setup("declined")
            return
    else:
        if state == "declined" and not force:
            return
        if missing:
            print(f"Instalação adiada: faltam na pasta do script: {', '.join(missing)}.")
            return
        if state == "done" and not force:
            # já instalado; esta é outra cópia (ex.: versão nova baixada). Só age se for diferente.
            if all(_read_bytes(os.path.join(HERE, n)) == _read_bytes(os.path.join(C.APP_DIR, n))
                   for n in APP_FILES):
                return
            if _ask(f"Há uma versão diferente instalada em {C.APP_DIR}. Atualizar com esta (move os arquivos)?"):
                if _move_files():
                    _run_installed()
            return
        if not _ask(
            f"Primeira execução. Posso instalar em {C.APP_DIR}?\n"
            f"  - {'COPIAR' if _is_repo() else 'MOVER'} {', '.join(APP_FILES)} para lá"
            f"{'' if _is_repo() else ' (saem desta pasta)'}\n"
            f"  - criar o atalho \"{SHORTCUT_NAME[:-4]}\" na Área de Trabalho\n"
            f"  (o venv e o config.json já ficam nessa pasta)"
        ):
            _set_setup("declined")
            print("Ok, não instalo. Para instalar depois: py haylou-windows.py --install")
            return
        if not _move_files():
            return  # não marca como feito; tenta de novo na próxima

    script = os.path.join(C.APP_DIR, APP_FILES[0])
    if _create_shortcut(sys.executable, script, C.APP_DIR):
        print(f"Atalho \"{SHORTCUT_NAME[:-4]}\" criado na Área de Trabalho.")
    else:
        print("Não consegui criar o atalho. Para tentar de novo: py haylou-windows.py --install")
    _set_setup("done")  # marca mesmo sem o atalho, para não repetir a cada execução
    if not inside:
        _run_installed()


# ---------------------------------------------------------------- tarefa de logon (watch) e desinstalação
TASK_NAME = "Haylou N55 Modo Jogo"
VBS_NAME = "watch.vbs"
# Encerra só o watch em segundo plano (pythonw), nunca um console aberto pelo usuário.
STOP_WATCH_PS = (
    "Get-CimInstance Win32_Process -Filter \"Name='pythonw.exe'\" | "
    "Where-Object { $_.CommandLine -like '*haylou-windows.py*' -and $_.CommandLine -like '* watch*' } | "
    "ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue };"
    "Get-CimInstance Win32_Process -Filter \"Name='" + EXE_NAME + "'\" | "
    "Where-Object { $_.CommandLine -like '* watch*' } | "
    "ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue };"
)


def vbs_text(pythonw: str, script=None) -> str:
    """VBScript que inicia o watch com janela oculta (estilo 0) e sem esperar. Dentro de uma
    string VBS, "" vale um aspas literal; por isso cada caminho vai entre "" duplos."""
    cmd = f'""{pythonw}""' + (f' ""{script}""' if script else "") + " watch"
    return ("' Gerado pelo haylou-windows.py (install-task). Inicia o watch sem janela.\r\n"
            'Set sh = CreateObject("WScript.Shell")\r\n'
            f'sh.Run "{cmd}", 0, False\r\n')


def _q(t: str) -> str:
    return t.replace("'", "''")


def install_task() -> bool:
    """Cria a tarefa de logon que roda o watch sem nenhuma janela:
    Agendador -> wscript //B watch.vbs -> pythonw (oculto). Recria se já existir."""
    if FROZEN:
        script = None
        pyw = os.path.join(C.APP_DIR, EXE_NAME)  # a tarefa sempre usa a cópia instalada
        if not os.path.exists(pyw):
            print(f"O programa ainda não está instalado. Rode primeiro: {EXE_NAME} --install")
            return False
    else:
        script = os.path.join(C.APP_DIR, APP_FILES[0])
        if not os.path.exists(script):
            print("O programa ainda não está instalado. Rode primeiro: py haylou-windows.py --install")
            return False
        pyw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
        if not os.path.exists(pyw):
            pyw = sys.executable  # a janela continua oculta pelo VBS (estilo 0)
    vbs = os.path.join(C.APP_DIR, VBS_NAME)
    try:
        with open(vbs, "w", encoding="utf-16", newline="") as fh:  # UTF-16 com BOM: aceita acentos no caminho
            fh.write(vbs_text(pyw, script))
    except OSError as e:
        print(f"Não consegui gravar {vbs}: {e}")
        return False
    ps = (
        "$ErrorActionPreference='Stop';" + STOP_WATCH_PS +
        "$a=New-ScheduledTaskAction -Execute 'wscript.exe' -Argument '//B //Nologo \"" + _q(vbs) + "\"';"
        "$t=New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME;"
        "$s=New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries "
        "-ExecutionTimeLimit ([TimeSpan]::Zero) -MultipleInstances IgnoreNew;"
        "Register-ScheduledTask -TaskName '" + _q(TASK_NAME) + "' -Action $a -Trigger $t -Settings $s -Force | Out-Null;"
        "Start-ScheduledTask -TaskName '" + _q(TASK_NAME) + "'"
    )
    if _powershell(ps) != 0:
        print("Não consegui criar a tarefa no Agendador de Tarefas.")
        return False
    print(f"Tarefa \"{TASK_NAME}\" criada: o watch inicia sozinho no logon, sem janela, e já foi iniciado.")
    print(f"Registro em {os.path.join(C.APP_DIR, 'watch.log')}. Para remover: "
          f"{(EXE_NAME if FROZEN else 'py haylou-windows.py')} remove-task")
    return True


def remove_task() -> bool:
    ps = (STOP_WATCH_PS +
          "Unregister-ScheduledTask -TaskName '" + _q(TASK_NAME) + "' -Confirm:$false -ErrorAction SilentlyContinue")
    ok = _powershell(ps) == 0
    try:
        os.remove(os.path.join(C.APP_DIR, VBS_NAME))
    except OSError:
        pass
    print("Tarefa removida e watch em segundo plano encerrado." if ok else "Não consegui remover a tarefa.")
    return ok


def uninstall() -> bool:
    """Remove tarefa, atalho e a pasta instalada (venv, config, log e cópias). Não toca na pasta
    do repositório. A pasta é apagada por um cmd separado, depois que este processo sair
    (o python.exe do venv fica travado enquanto roda)."""
    app = os.path.normpath(C.APP_DIR)
    if os.path.basename(app).lower() != "haylou-windows" or len(app) < 12:
        print(f"Recusei: {app} não parece a pasta do programa.")
        return False
    if not interactive():
        print("A desinstalação precisa de um console.")
        return False
    print("Vou remover:")
    print(f"  - a tarefa \"{TASK_NAME}\" (e encerrar o watch em segundo plano)")
    print(f"  - o atalho \"{SHORTCUT_NAME[:-4]}\" da Área de Trabalho")
    print(f"  - a pasta {app} (venv, build, config.json, logs e as cópias dos arquivos)")
    print("A pasta do repositório não é tocada.")
    if not _ask("Continuar?", default=False):
        print("Cancelado.")
        return False
    ps = (STOP_WATCH_PS +
          "Unregister-ScheduledTask -TaskName '" + _q(TASK_NAME) + "' -Confirm:$false -ErrorAction SilentlyContinue;"
          "Remove-Item -LiteralPath (Join-Path ([Environment]::GetFolderPath('Desktop')) '" + _q(SHORTCUT_NAME) + "') "
          "-Force -ErrorAction SilentlyContinue")
    _powershell(ps)
    if os.name == "nt":
        flags = CREATE_NO_WINDOW | 0x00000008  # DETACHED_PROCESS
        subprocess.Popen(f'cmd /c ping -n 4 127.0.0.1 >nul & rmdir /s /q "{app}"', creationflags=flags,
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         close_fds=True)
        print(f"Desinstalado. A pasta {app} some em alguns segundos.")
    else:
        shutil.rmtree(app, ignore_errors=True)
        print(f"Desinstalado: {app}")
    return True


# ---------------------------------------------------------------- assistente do .exe (1º uso)
def _same_file(a: str, b: str) -> bool:
    try:
        return os.path.getsize(a) == os.path.getsize(b) and _read_bytes(a) == _read_bytes(b)
    except OSError:
        return False


def _copy_exe() -> bool:
    """Copia este .exe para a pasta do programa. Se o watch em segundo plano estiver rodando a
    cópia antiga, ele é encerrado antes (o Windows não deixa sobrescrever um .exe em uso)."""
    dst = os.path.join(C.APP_DIR, EXE_NAME)
    try:
        os.makedirs(C.APP_DIR, exist_ok=True)
        if os.path.exists(dst):
            _powershell(STOP_WATCH_PS)
        shutil.copy2(sys.executable, dst)
    except OSError as e:
        print(f"Não consegui copiar para {C.APP_DIR} ({e}).")
        return False
    if not _same_file(sys.executable, dst):
        print("A cópia não conferiu com o original.")
        return False
    return True


def _step(n: int, total: int, title: str, why: str):
    print(f"\n[{n}/{total}] {title}")
    print(f"      {why}")


def _setup_exe(force: bool = False):
    """Assistente de primeiro uso do .exe: poucas perguntas, cada uma com o motivo e um padrão
    que serve para quase todo mundo. Enter aceita o padrão; nada é feito sem o 'sim'."""
    state = C.load_config()["setup"]
    here_dir = os.path.dirname(os.path.abspath(sys.executable))
    inside = _same_dir(here_dir, C.APP_DIR)
    dst = os.path.join(C.APP_DIR, EXE_NAME)

    if state in ("done", "declined") and not force:
        # Já decidido. Só age se este .exe é outro (versão nova) diferente da instalada.
        if state == "done" and not inside and os.path.exists(dst) and not _same_file(sys.executable, dst):
            if _ask(f"Há uma versão diferente instalada em {C.APP_DIR}. Atualizar com esta?"):
                if _copy_exe():
                    _powershell("Start-ScheduledTask -TaskName '" + _q(TASK_NAME) + "' -ErrorAction SilentlyContinue")
                    print("Atualizado. A próxima abertura já usa a versão nova (pode apagar este arquivo).")
        return

    total = 3 if inside else 4
    n = 0
    print("=" * 60)
    print(" Haylou Flowbuds N55 - modo jogo no Windows")
    print(" Configuração inicial: leva cerca de 1 minuto.")
    print(" Enter aceita a opção entre colchetes. Dá para mudar tudo depois.")
    print("=" * 60)

    if not inside:
        n += 1
        _step(n, total, "Instalar o programa",
              f"Copia este arquivo para {C.APP_DIR}. Nada fora dessa pasta é alterado.")
        if not _ask("Instalar agora?"):
            _set_setup("declined")
            print(f"Ok, não instalo. O programa abre normalmente. Para instalar depois: {EXE_NAME} --install")
            return
        if not _copy_exe():
            return  # não marca como feito; tenta de novo na próxima

    n += 1
    _step(n, total, "Atalho na Área de Trabalho", "Para abrir o programa com dois cliques.")
    atalho = tarefa = False
    if _ask("Criar o atalho?"):
        atalho = _create_shortcut(dst, None, C.APP_DIR)
        if atalho:
            print(f"      Atalho \"{SHORTCUT_NAME[:-4]}\" criado na Área de Trabalho.")
        else:
            print(f"      Não consegui criar o atalho. Para tentar de novo: {EXE_NAME} --install")

    n += 1
    _step(n, total, "Modo jogo automático",
          "O modo jogo volta a DESLIGADO sempre que o fone vai para a case. Posso deixar um\n"
          "      processo discreto (sem janela, inicia com o Windows) que religa a cada conexão.")
    if _ask("Ligar o modo jogo sozinho quando o fone conectar?"):
        tarefa = install_task()

    n += 1
    _step(n, total, "Tela inicial",
          "O menu usa as setas do teclado; o console aceita comandos digitados (ex.: status).")
    cfg = C.load_config()
    cfg["menu"] = _ask("Abrir o menu ao iniciar?", default=True)
    try:
        C.save_config(cfg)
    except OSError as e:
        print(f"      Aviso: não consegui gravar a configuração ({e}).")
    _set_setup("done")

    print("\nPronto. Resumo do que ficou configurado:")
    print(f"  - programa: {dst if os.path.exists(dst) else sys.executable}")
    print(f"  - atalho: {'criado' if atalho else 'não criado (' + EXE_NAME + ' --install tenta de novo)'}")
    print(f"  - modo jogo automático: {'ativo' if tarefa else 'desligado (' + EXE_NAME + ' install-task liga depois)'}")
    print(f"  - tela inicial: {'menu' if cfg['menu'] else 'console'}  (mudar: config menu on|off)")
    print(f"  - desfazer tudo: {EXE_NAME} --uninstall")
    if not inside:
        print("  - este arquivo baixado pode ser apagado; abra pela cópia instalada" + (" ou pelo atalho." if atalho else "."))
    print("O fone precisa estar pareado, conectado ao Windows e fechado no app do celular.\n")


# ---------------------------------------------------------------- reinstalação limpa (usada pelo build)
CONFIG_KEYS = tuple(C.CONFIG_DEFAULTS)           # chaves que o nosso config.json sempre grava
SWEEP_SKIP = {"temp", "node_modules", "site-packages", "__pycache__", ".git", "venv", "pip-cache"}
KEEP_ON_WIPE = {"build"}  # o exe novo roda de dentro de build\dist, e o venv de lá poupa um pip install por build


def _is_json_dict(path: str) -> bool:
    try:
        with open(path, encoding="utf-8") as fh:
            return isinstance(json.load(fh), dict)
    except (OSError, ValueError):
        return False


def _is_our_config(path: str) -> bool:
    """config.json de outro programa também se chama assim: só vale o que tem as nossas chaves."""
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError):
        return False
    return isinstance(data, dict) and sum(k in data for k in CONFIG_KEYS) >= 3


def find_config(root=None, max_depth: int = 6, seconds: float = 30.0):
    """Caminho do config.json: primeiro o lugar esperado (C.config_path()); se não achar, varre as
    subpastas de %LOCALAPPDATA% (ou de `root`). Entre vários, prefere caminho com 'haylou' e o mais
    recente. Devolve None se não achar."""
    if _is_json_dict(C.config_path()):  # o atual vence qualquer cópia antiga achada na varredura
        return C.config_path()
    root = os.path.normpath(root or os.path.dirname(os.path.normpath(C.APP_DIR)))
    base, limit, found = root.count(os.sep), time.time() + seconds, []
    for d, dirs, files in os.walk(root):
        if time.time() > limit:
            print(f"  (busca interrompida após {seconds:g}s)")
            break
        dirs[:] = [x for x in dirs if x.lower() not in SWEEP_SKIP] if d.count(os.sep) - base < max_depth else []
        p = os.path.join(d, "config.json")
        if "config.json" in files and _is_our_config(p):
            found.append(p)
    if not found:
        return None
    return max(found, key=lambda p: ("haylou" in p.lower(), os.path.getmtime(p)))


def _wipe(app: str):
    """Apaga tudo dentro de `app`, menos KEEP_ON_WIPE. Devolve [(nome, erro)] do que não saiu."""
    erros = []
    for n in os.listdir(app):
        if n.lower() in KEEP_ON_WIPE:
            continue
        p = os.path.join(app, n)
        try:
            if os.path.isdir(p) and not os.path.islink(p):
                shutil.rmtree(p)
            else:
                os.remove(p)
        except OSError as e:
            erros.append((n, e))
    return erros


def _write_atomic(path: str, data: bytes):
    tmp = path + ".tmp"
    with open(tmp, "wb") as fh:
        fh.write(data)
    os.replace(tmp, path)


def reinstall() -> bool:
    """Reinstalação limpa a partir DESTE .exe (o build chama no fim): guarda o config.json, apaga a
    pasta instalada, copia o exe, devolve o config.json e refaz o atalho. Se havia tarefa de logon,
    ela é recriada (o watch.vbs some junto com a pasta). A configuração nunca fica só na pasta
    apagada: a cópia de segurança em %TEMP% só é removida depois de conferida."""
    app = os.path.normpath(C.APP_DIR)
    exe = os.path.abspath(sys.executable)
    if not FROZEN:
        print("--reinstall é do .exe (o build usa). Para o código-fonte: py haylou-windows.py --install")
        return False
    if os.path.basename(app).lower() != "haylou-windows" or len(app) < 12:
        print(f"Recusei: {app} não parece a pasta do programa.")
        return False
    try:
        rel = os.path.relpath(exe, app)
    except ValueError:  # outro disco (D: x C:): certamente fora da pasta instalada
        rel = ".."
    if not rel.startswith("..") and rel.split(os.sep)[0].lower() not in KEEP_ON_WIPE:
        print("Este .exe está dentro da pasta instalada e seria apagado. Rode o exe novo, de fora dela.")
        return False
    if not interactive():
        print("A reinstalação precisa de um console (ela pergunta antes de apagar).")
        return False

    print("Procurando o config.json...")
    cfg = find_config() or (C.config_path() if os.path.exists(C.config_path()) else None)
    stage = tempfile.mkdtemp(prefix="haylou-reinstall-")
    saved = None
    if cfg:
        saved = os.path.join(stage, "config.json")
        shutil.copy2(cfg, saved)
        print(f"  achei e guardei: {cfg}")
    else:
        print("  não achei nenhum config.json: o assistente de primeiro uso roda de novo.")
    print(f"Vou apagar o conteúdo de {app} (menos a subpasta build), copiar o exe novo,")
    print("devolver o config.json e refazer o atalho da Área de Trabalho.")
    if not _ask("Continuar?"):
        shutil.rmtree(stage, ignore_errors=True)
        print("Cancelado. Nada foi apagado.")
        return False

    had_task = _powershell("if(-not (Get-ScheduledTask -TaskName '" + _q(TASK_NAME) + "' -ErrorAction SilentlyContinue)){exit 3}") == 0
    _powershell(STOP_WATCH_PS)
    os.makedirs(app, exist_ok=True)
    erros = _wipe(app)
    if erros:
        for n, e in erros:
            print(f"Não consegui apagar {n}: {e}")
        print(f"Pare o programa e rode de novo. Seu config.json está guardado em {saved or '(não havia)'}.")
        return False
    if saved:  # config primeiro: se o resto falhar, a configuração já está no lugar
        _write_atomic(C.config_path(), _read_bytes(saved))
    dst = os.path.join(app, EXE_NAME)
    try:
        shutil.copy2(exe, dst)
    except OSError as e:
        print(f"Não consegui copiar o exe para {app}: {e}")
        return False
    if not _same_file(exe, dst):
        print("A cópia do exe não conferiu com o original.")
        return False
    if saved and _read_bytes(C.config_path()) != _read_bytes(saved):
        print(f"O config.json devolvido não confere; a cópia está em {saved}.")
        return False
    shutil.rmtree(stage, ignore_errors=True)
    atalho = _create_shortcut(dst, None, app)
    tarefa = install_task() if had_task else None
    print("\nReinstalado:")
    print(f"  - programa: {dst}")
    print(f"  - config.json: {'devolvido' if saved else 'novo (assistente na primeira abertura)'}")
    print(f"  - atalho: {'atualizado' if atalho else 'NÃO consegui atualizar (' + EXE_NAME + ' --install tenta de novo)'}")
    if had_task:
        print(f"  - tarefa de logon: {'recriada' if tarefa else 'NÃO consegui recriar (' + EXE_NAME + ' install-task)'}")
    return True
