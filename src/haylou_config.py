"""Pasta do programa, config.json, log e trava de instância única. Só biblioteca padrão."""
import json
import os
import time

APP_DIR = os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), "haylou-windows")
_LOCK_HANDLE = None


def log(msg: str):
    """Imprime e grava em watch.log (com pythonw não há console, então o arquivo é o registro)."""
    line = time.strftime("%Y-%m-%d %H:%M:%S ") + msg
    print(line, flush=True)
    try:
        os.makedirs(APP_DIR, exist_ok=True)
        path = os.path.join(APP_DIR, "watch.log")
        if os.path.exists(path) and os.path.getsize(path) > 200_000:
            os.replace(path, path + ".old")
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(line + "\n")
    except OSError:
        pass


def single_instance() -> bool:
    """Impede dois `watch` ao mesmo tempo (trava de arquivo no Windows)."""
    global _LOCK_HANDLE
    try:
        import msvcrt
    except ImportError:
        return True
    os.makedirs(APP_DIR, exist_ok=True)
    fh = open(os.path.join(APP_DIR, "watch.lock"), "a+")
    try:
        fh.seek(0)
        msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
    except OSError:
        fh.close()
        return False
    _LOCK_HANDLE = fh  # mantém a trava até o processo sair
    return True


CONFIG_DEFAULTS = {"auto_on": False, "auto_on_delay": 3.0, "menu": False, "setup": ""}  # setup: "", "done", "declined"


def config_path() -> str:
    return os.path.join(APP_DIR, "config.json")


def load_config() -> dict:
    """Lê o config.json; valores ausentes ou inválidos caem no padrão."""
    cfg = dict(CONFIG_DEFAULTS)
    try:
        with open(config_path(), encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError):
        return cfg
    if isinstance(data, dict):
        if isinstance(data.get("auto_on"), bool):
            cfg["auto_on"] = data["auto_on"]
        if isinstance(data.get("menu"), bool):
            cfg["menu"] = data["menu"]
        d = data.get("auto_on_delay")
        if isinstance(d, (int, float)) and not isinstance(d, bool) and 0 <= d <= 60:
            cfg["auto_on_delay"] = float(d)
        if data.get("setup") in ("done", "declined"):
            cfg["setup"] = data["setup"]
    return cfg


def save_config(cfg: dict):
    os.makedirs(APP_DIR, exist_ok=True)
    tmp = config_path() + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(cfg, fh, indent=2)
    os.replace(tmp, config_path())  # troca atômica: nunca deixa o arquivo pela metade
