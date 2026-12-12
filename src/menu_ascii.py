"""Menu ASCII para o haylou-windows.py (setas, Enter, Esc). Só usa a biblioteca padrão."""
import asyncio
import contextlib
import io
import os
import re
import shutil
import sys
import textwrap

LEFT_W = 16          # largura interna da janela de categorias
ROWS = 10            # linhas visíveis nas janelas (encolhe em console baixo)
MIN_COLS, MIN_LINES = 45, 14   # abaixo disso o quadro não cabe: pede para aumentar a janela

CATEGORIES = [
    ("Jogo", ["gamemode", "auto", "delay", "menu"]),
    ("Som", ["anc", "nivel", "eq", "antivento", "antivazamento", "espacial", "cena", "ldac"]),
    ("Toques", ["g:duplo:1", "g:duplo:2", "g:triplo:1", "g:triplo:2", "g:longo:1", "g:longo:2"]),
    ("Fone", ["autoplay", "sensor", "desligar", "sono", "luz", "dual", "multiponto", "achar", "nome"]),
    ("Status", ["bateria", "info", "scan", "list", "reconnect"]),
    ("Console", None),
    ("Sair", None),
]

LABELS = {
    "gamemode": "Modo jogo", "auto": "Auto-ligar ao abrir", "delay": "Espera do auto-ligar",
    "menu": "Abrir menu ao iniciar",
    "anc": "Controle de ruído", "nivel": "Nível do ANC", "eq": "Equalizador",
    "antivento": "Anti-vento", "antivazamento": "Anti-vazamento", "espacial": "Áudio espacial",
    "cena": "Cena espacial", "ldac": "LDAC", "autoplay": "Retomar na orelha",
    "sensor": "Sensor de uso", "desligar": "Desligar sozinho", "sono": "Modo sono",
    "luz": "Luz indicadora", "dual": "Um-para-dois", "multiponto": "Dois aparelhos",
    "achar": "Achar o fone", "nome": "Renomear o fone", "bateria": "Bateria",
    "info": "Nome e versão", "scan": "Ler todas as opções", "list": "Serviços Bluetooth",
    "reconnect": "Reconectar",
}
WARN = {
    "ldac": "Atenção: o fone pode reiniciar.",
    "dual": "Atenção: o fone pode reiniciar.",
    "multiponto": "Atenção: o fone pode reiniciar.",
    "achar": "TIRE OS FONES DA ORELHA: o som é muito alto.",
}


# Paleta (256 cores): janela azul-marinho, como nos RPGs antigos.
RESET = "\x1b[0m"


def fg(n: int, bold: bool = False) -> str:
    return f"\x1b[0;{'1;' if bold else ''}38;5;{n};48;5;17m"


TEXT, BORDER, TITLE, CURSOR = fg(255), fg(111), fg(220, True), fg(226, True)
MARKED, ON, OFF, DIM, ALERT = fg(220), fg(120, True), fg(210), fg(146), fg(217, True)
VALUE_COLORS = {"on": ON, "ligado": ON, "ok": ON, "off": OFF, "desligado": OFF,
                "sem elo": ALERT, "--": DIM, "?": DIM}
TOKENS = re.compile(r"(?<![\w-])(SEM ELO|LIGADO|DESLIGADO|OK|ON|OFF|on|off)(?![\w-])"
                    r"|(?<= )(--|\?)(?= |$)|(\.{2,})|(\*)")


def tint(inner: str, base: str) -> str:
    """Colore estados (on/off/--), os pontilhados e a marca * sem mudar o texto."""
    def sub(m):
        t = m.group(0)
        if m.group(3):
            color = DIM
        elif m.group(4):
            color = ON
        else:
            color = VALUE_COLORS.get(t.lower(), base)
        return f"{color}{t}{base}"
    return TOKENS.sub(sub, inner)


def paint_window(seg: str, focused: bool) -> str:
    """Colore um trecho que é uma linha de janela: '+---+' ou '|...|'."""
    if seg.startswith("+"):
        seg = re.sub(r"\[ .*? \]", lambda m: f"{TITLE}{m.group(0)}{BORDER}", seg)
        return f"{BORDER}{seg}{RESET}"
    inner = seg[1:-1]
    if inner.startswith(" > "):
        body = f"{CURSOR if focused else MARKED}{inner}"
    elif inner.lstrip().startswith(("Atenção", "TIRE", "Sem resposta", "Erro", "Não ")):
        body = f"{ALERT}{inner}"
    else:
        body = TEXT + tint(inner, TEXT)
    return f"{BORDER}|{body}{BORDER}|{RESET}"


def enable_vt() -> bool:
    """Liga as sequências ANSI no console do Windows (ctypes). False = console antigo ou sem console."""
    try:
        import ctypes
        k = ctypes.windll.kernel32
        k.GetStdHandle.restype = ctypes.c_void_p
        k.SetConsoleMode.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
        h = k.GetStdHandle(-11)  # STD_OUTPUT_HANDLE
        mode = ctypes.c_uint32()
        if not k.GetConsoleMode(ctypes.c_void_p(h), ctypes.byref(mode)):
            return False
        return bool(k.SetConsoleMode(h, mode.value | 0x0001 | 0x0004))  # PROCESSED_OUTPUT | VT_PROCESSING
    except (AttributeError, OSError, ImportError):
        return False


def read_key() -> str:
    """Devolve up, down, left, right, enter, esc, quit ou ''."""
    import msvcrt
    c = msvcrt.getwch()
    if c in ("\x00", "\xe0"):
        return {"H": "up", "P": "down", "K": "left", "M": "right"}.get(msvcrt.getwch(), "")
    return {"\r": "enter", "\x1b": "esc", "\x08": "left", "q": "quit", "\x03": "quit",
            "w": "up", "s": "down", "a": "left", "d": "right"}.get(c, "")


def box(title: str, lines, width: int, height: int):
    """Janela ASCII. width é a largura interna."""
    head = f"-[ {title} ]" if title else ""
    out = ["+" + (head + "-" * width)[:width] + "+"]
    for i in range(height):
        text = lines[i] if i < len(lines) else ""
        out.append("|" + text[:width].ljust(width) + "|")
    out.append("+" + "-" * width + "+")
    return out


class Menu:
    def __init__(self, app, sess, keys=read_key, out=None):
        self.app, self.sess, self.keys = app, sess, keys
        self.out = out or sys.stdout
        self.color = "NO_COLOR" not in os.environ
        self.vt = True            # False: console sem ANSI; redesenha com 'cls'
        self.prev = None          # último quadro escrito (só as linhas que mudam são reescritas)
        self.size = None          # (colunas, linhas) do último quadro; mudou = repinta tudo
        self.cat = 0
        self.item = 0
        self.depth = 0            # 0 categorias, 1 itens, 2 escolhas
        self.choice = 0
        self.choices = []         # [(rótulo, valor)]
        self.values = {}          # chave -> texto atual
        self.gestures = {}        # toque -> [esq, dir]
        self.message = "Bem-vindo! Escolha um caminho."
        self.link = "?"

    # ------------------------------------------------------------ dados
    async def quiet(self, coro):
        """Roda um comando guardando o que ele imprime, para mostrar na caixa de fala."""
        buf = io.StringIO()
        result = None
        try:
            with contextlib.redirect_stdout(buf):
                result = await coro
        except Exception as e:  # noqa: BLE001
            buf.write(f"Erro: {e}\n")
            self.sess.close()
        self.link = "OK" if self.sess.sock is not None else "SEM ELO"
        return result, buf.getvalue().strip()

    async def busy(self, coro, text="Consultando o fone..."):
        self.message = text
        self.draw()
        result, printed = await self.quiet(coro)
        self.message = printed or "Feito."
        return result

    async def refresh(self, keys):
        """Lê de uma vez (um pedido só) os valores das opções da categoria."""
        app = self.app
        attrs = [k for k in keys if k in app.ATTRS]
        if attrs:
            mask = 0
            for k in attrs:
                mask |= 1 << app.ATTRS[k][1]
            items, _ = await self.quiet(
                app.read_values(self.sess, app.OP_GET_RUN_INFO, mask.to_bytes(4, "big")))
            got = {i: d[-1] for i, d in items or [] if d}
            for k in attrs:
                _, qid, table, _ = app.ATTRS[k]
                self.values[k] = app.name_of(table, got[qid]) if qid in got else "--"
        if "nivel" in keys:
            data, _ = await self.quiet(app.read_config(self.sess, app.CFG_ANC_LEVEL))
            self.values["nivel"] = (app.name_of(app.ANC_LEVELS, data[1])
                                    if data and len(data) > 1 else "--")
        if "sono" in keys:
            data, _ = await self.quiet(app.read_config(self.sess, app.CFG_SLEEP))
            self.values["sono"] = app.name_of(app.ONOFF, data[-1]) if data else "--"
        if any(k.startswith("g:") for k in keys):
            data, _ = await self.quiet(app.read_config(self.sess, app.CFG_GESTURE))
            self.gestures = {}
            data = data or b""
            for i in range(0, len(data) - 2, 3):
                tap = app.name_of(app.TAPS, data[i])
                self.gestures[tap] = [app.name_of(app.GESTURES, data[i + 1]),
                                      app.name_of(app.GESTURES, data[i + 2])]
        cfg = app.load_config()
        self.values["auto"] = "on" if cfg["auto_on"] else "off"
        self.values["delay"] = f"{cfg['auto_on_delay']:g}s"
        self.values["menu"] = "on" if cfg["menu"] else "off"

    def keys_here(self):
        return CATEGORIES[self.cat][1] or []

    def label(self, key):
        if key.startswith("g:"):
            _, tap, side = key.split(":")
            return f"Toque {tap} {'esq' if side == '1' else 'dir'}"
        return LABELS[key]

    def value(self, key):
        if key.startswith("g:"):
            _, tap, side = key.split(":")
            pair = self.gestures.get(tap)
            return pair[int(side) - 1] if pair else "--"
        return self.values.get(key, "")

    def choices_for(self, key):
        app = self.app
        if key in app.ATTRS:
            return [(v, v) for v in app.ATTRS[key][2]]
        if key.startswith("g:"):
            return [(v, v) for v in app.GESTURES]
        if key == "nivel":
            return [(v, v) for v in app.ANC_LEVELS]
        if key in ("sono", "auto", "menu"):
            return [("on", "on"), ("off", "off")]
        if key == "delay":
            return [(f"{n}s", str(n)) for n in (0, 1, 3, 5, 10)]
        if key == "achar":
            return [("Cancelar", ""), ("Tocar nos dois", "on ambos"), ("Tocar no esquerdo", "on esq"),
                    ("Tocar no direito", "on dir"), ("Parar o som", "off ambos")]
        return []

    # ------------------------------------------------------------ ações
    async def apply(self, key, value):
        app, sess = self.app, self.sess
        if key == "gamemode":
            await self.busy(app.cmd_gamemode(sess, value == "on"), "Lançando o feitiço...")
        elif key in app.ATTRS:
            await self.busy(app.cmd_attr(sess, key, [value]), "Lançando o feitiço...")
        elif key == "nivel":
            await self.busy(app.cmd_anc_level(sess, [value]))
        elif key == "sono":
            await self.busy(app.cmd_sleep(sess, [value]))
        elif key in ("auto", "delay", "menu"):
            async def save():
                app.cmd_config([key, value])
            await self.busy(save())
        elif key == "achar":
            if value:
                await self.busy(app.cmd_find(sess, value.split()))
        elif key.startswith("g:"):
            _, tap, side = key.split(":")
            pair = self.gestures.get(tap)
            if not pair or any(p not in app.GESTURES for p in pair):
                self.message = "Não li os gestos atuais; nada foi alterado."
                return
            new = list(pair)
            new[int(side) - 1] = value
            await self.busy(app.cmd_gestures(sess, [tap] + new))
        message = self.message
        await self.refresh(self.keys_here())
        self.message = message

    async def activate(self):
        """Enter num item da categoria."""
        key = self.keys_here()[self.item]
        app, sess = self.app, self.sess
        if key == "bateria":
            await self.busy(app.cmd_battery(sess))
        elif key == "info":
            await self.busy(app.cmd_info(sess))
        elif key == "scan":
            await self.busy(app.cmd_scan(sess), "Lendo tudo, aguarde...")
        elif key == "list":
            await self.busy(sess.list_services())
        elif key == "reconnect":
            sess.close()
            await self.busy(sess.ensure(), "Reconectando...")
        elif key == "nome":
            self.message = "Digite o novo nome e tecle Enter (vazio cancela):"
            self.draw()
            lines = shutil.get_terminal_size((80, 30)).lines
            row = min(len(self.prev or []) + 1, lines)
            self.out.write(f"\x1b[{row};1H\x1b[K\x1b[?25h" if self.vt else "\n")  # cursor visível para digitar
            self.out.flush()
            name = (await asyncio.get_running_loop().run_in_executor(None, input, "> ")).strip()
            self.out.write("\x1b[?25l" if self.vt else "")
            self.prev = None  # o que foi digitado (e uma rolagem) sujou a tela: repinta tudo
            if name:
                await self.busy(app.cmd_name(sess, name))
            else:
                self.message = "Nome mantido."
        else:
            self.choices = self.choices_for(key)
            current = self.value(key)
            self.choice = next((i for i, (lab, _) in enumerate(self.choices) if lab == current), 0)
            self.depth = 2
            self.message = WARN.get(key, "Enter confirma, Esc volta.")

    # ------------------------------------------------------------ tela
    @staticmethod
    def window(rows, selected, n=ROWS):
        start = max(0, min(selected - n + 1, len(rows) - n))
        return rows[start:start + n]

    def render(self, cols: int, lines: int):
        """Monta o quadro (lista de linhas) para uma janela de cols x lines. Nunca passa disso:
        linha mais larga quebraria e linha a mais rolaria a tela, empilhando quadros."""
        if cols < MIN_COLS or lines < MIN_LINES:
            aviso = ["Janela pequena.", f"Aumente para {MIN_COLS}x{MIN_LINES}", "ou mais.", "(Q sai)"]
            return [a[:max(1, cols - 1)] for a in aviso][:lines]
        width = min(cols - 1, 76)
        right = width - LEFT_W - 5
        name, keys = CATEGORIES[self.cat]

        speech = []
        for part in self.message.splitlines():
            speech += textwrap.wrap(part.strip(), width - 4) or [""]
        avail = lines - 8  # sobra depois de status (3), bordas das janelas (2), da fala (2) e do rodapé (1)
        speech_h = max(1, min(max(3, len(speech)), 15, avail - ROWS))
        rows_n = max(4, min(ROWS, avail - speech_h))
        speech_h = max(1, min(speech_h, avail - rows_n))

        left = []
        for i, (label, _) in enumerate(CATEGORIES):
            mark = ">" if i == self.cat else " "
            left.append(f" {mark} {label}")

        rows, selected, title = [], 0, name
        if self.depth == 2:
            key = keys[self.item]
            title, selected = self.label(key), self.choice
            current = self.value(key)
            for i, (label, _) in enumerate(self.choices):
                star = "*" if label == current else " "
                rows.append(f" {'>' if i == self.choice else ' '} {label} {star}")
        elif keys:
            selected = self.item
            for i, key in enumerate(keys):
                mark = ">" if self.depth == 1 and i == self.item else " "
                val = self.value(key)
                label = self.label(key)
                dots = "." * max(2, right - len(label) - len(val) - 6)
                rows.append(f" {mark} {label} {dots} {val}" if val else f" {mark} {label}")
        elif name == "Console":
            rows = ["", "   Comandos digitados e o modo watch.", "   Enter para abrir."]
        else:
            rows = ["", "   Fechar o programa.", "   Enter para sair."]

        game = self.values.get("gamemode", "?")
        status = f" Elo: {self.link:<10} Modo jogo: {game.upper()}"
        screen = box("FLOWBUDS N55", [status], width - 2, 1)
        a = box("MENU", self.window(left, self.cat, rows_n), LEFT_W, rows_n)
        b = box(title.upper(), self.window(rows, selected, rows_n), right, rows_n)
        screen += [f"{x} {y}" for x, y in zip(a, b)]
        screen += box("", [" " + s for s in speech[:speech_h]], width - 2, speech_h)
        screen.append(" Setas: mover/entrar/voltar   Enter: escolher   Esc: voltar   Q: sair"[:width])
        return self.colorize(screen) if self.color else screen

    def paint(self, frame, cols: int, lines: int):
        """Escreve o quadro por cima do anterior: cada linha com posição absoluta (sem '\\n', que rolaria
        a tela) e só as que mudaram. Tamanho novo ou prev vazio repinta tudo. Sem '2J': ele empilharia
        o quadro velho no histórico."""
        if not self.vt:  # console sem ANSI: limpa e reescreve (pisca, mas não empilha)
            os.system("cls")
            self.out.write("\n".join(frame))
            self.prev, self.size = list(frame), (cols, lines)
            return
        force = self.prev is None or self.size != (cols, lines)
        prev = [] if force else self.prev
        parts = [f"\x1b[{i + 1};1H{text}\x1b[K" for i, text in enumerate(frame)
                 if force or i >= len(prev) or prev[i] != text]
        parts += [f"\x1b[{i + 1};1H\x1b[K" for i in range(len(frame), len(prev))]  # quadro encolheu
        if force and len(frame) < lines:
            parts.append(f"\x1b[{len(frame) + 1};1H\x1b[J")  # sobras de uma tela anterior
        self.prev, self.size = list(frame), (cols, lines)
        self.out.write("".join(parts))

    def draw(self):
        size = shutil.get_terminal_size((80, 30))
        self.paint(self.render(size.columns, size.lines), size.columns, size.lines)
        self.out.flush()

    def colorize(self, screen):
        """Aplica as cores linha a linha; a largura visível não muda."""
        split = LEFT_W + 2  # largura da janela da esquerda, com as bordas
        out = []
        for line in screen:
            if not line.startswith(("+", "|")):
                out.append(f"\x1b[38;5;245m{line}{RESET}")
            elif line[split:split + 2] in (" +", " |") and line[:1] == line[split - 1]:
                # duas janelas lado a lado; só a que tem o foco acende o cursor
                out.append(paint_window(line[:split], self.depth == 0) + " "
                           + paint_window(line[split + 1:], self.depth > 0))
            else:
                out.append(paint_window(line, False))
        return out

    # ------------------------------------------------------------ laço
    async def move_category(self, step):
        self.cat = (self.cat + step) % len(CATEGORIES)
        self.item = 0
        self.message = "Enter ou seta para a direita para entrar."

    async def handle(self, key) -> str:
        """Trata uma tecla. Devolve 'quit', 'console' ou ''."""
        name, keys = CATEGORIES[self.cat]
        if key == "quit":
            return "quit"
        if key in ("up", "down"):
            step = -1 if key == "up" else 1
            if self.depth == 0:
                await self.move_category(step)
            elif self.depth == 1:
                self.item = (self.item + step) % len(keys)
            else:
                self.choice = (self.choice + step) % len(self.choices)
        elif key in ("enter", "right"):
            if self.depth == 0:
                if keys:
                    self.depth, self.item = 1, 0
                    self.message = "Consultando o fone..."
                    self.draw()
                    await self.refresh(keys)
                    self.message = ("'--' = o fone não informou essa opção."
                                    if self.link == "OK" else "Sem resposta. O fone está conectado?")
                elif key == "enter":
                    return "quit" if name == "Sair" else "console"
            elif self.depth == 1:
                await self.activate()
            elif key == "enter":
                _, value = self.choices[self.choice]
                self.depth = 1
                await self.apply(keys[self.item], value)
        elif key in ("esc", "left"):
            self.depth = max(0, self.depth - 1)
            self.message = "Voltando..."
        return ""

    async def run(self, auto=False, delay=3.0) -> str:
        self.vt = enable_vt() if os.name == "nt" else True
        self.color = self.color and self.vt
        # tela alternativa (sem histórico de rolagem), cursor oculto e sem quebra automática de
        # linha; restaura em qualquer saída
        if self.vt:
            self.out.write("\x1b[?1049h\x1b[?25l\x1b[?7l")
        try:
            return await self._loop(auto, delay)
        finally:
            self.out.write("\x1b[?7h\x1b[?25h\x1b[?1049l" if self.vt else "\n")
            self.out.flush()

    async def _loop(self, auto, delay) -> str:
        app = self.app
        self.message = "Abrindo o elo com o fone..."
        self.draw()
        if auto:
            await asyncio.sleep(delay)
            ok, _ = await self.quiet(app.ensure_game_mode(self.sess, True, attempts=3))
            self.message = ("Modo jogo ligado automaticamente." if ok
                            else "Não consegui ligar o modo jogo. O fone está conectado?")
        else:
            self.message = "Bem-vindo! Escolha um caminho."
        await self.refresh(["gamemode"])
        loop = asyncio.get_running_loop()
        while True:
            self.draw()
            result = await self.handle(await loop.run_in_executor(None, self.keys))
            if result:
                return result
