"""Menu ASCII para o haylou-windows.py (setas, Enter, Esc). Só usa a biblioteca padrão."""
import asyncio
import contextlib
import io
import os
import re
import shutil
import sys
import textwrap
import time

from haylou_config import VERSION, run_daemon, trace

LEFT_W = 16          # largura interna da janela de categorias
ROWS = 10            # linhas visíveis nas janelas (encolhe em console baixo)
MIN_COLS, MIN_LINES = 45, 14   # abaixo disso o quadro não cabe: pede para aumentar a janela
FRESH_SECONDS = 30.0  # valores lidos no carregamento valem por este tempo ao entrar numa categoria
SPINNER = "|/-\\"      # indicador do carregamento (só ASCII)
AUTO_TIMEOUT = 40.0  # ligar o modo jogo sozinho (até 3 tentativas) no carregamento
OFFER_HINT = "Quando o fone estiver conectado, escolha Tentar novamente."
NO_LINK_HEAD = "Não consegui conectar."   # título do aviso de sem elo (o fone, não o modo jogo, é o problema)
OFFER = ["Tentar novamente", "Seguir sem o fone"]   # escolhas quando o fone está pareado mas desconectado
OP_TIMEOUT = 20.0    # segundos esperando o fone numa operação do menu (fone mudo não trava o menu)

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
    """Devolve up, down, left, right, enter, esc, quit, retry ou ''."""
    import msvcrt
    c = msvcrt.getwch()
    if c in ("\x00", "\xe0"):
        return {"H": "up", "P": "down", "K": "left", "M": "right"}.get(msvcrt.getwch(), "")
    return {"\r": "enter", "\x1b": "esc", "\x08": "left", "q": "quit", "\x03": "quit",
            "w": "up", "s": "down", "a": "left", "d": "right", "r": "retry"}.get(c, "")


def peek_key() -> str:
    """Tecla já digitada, sem esperar (''  se não há nenhuma). Usada na tela de carregamento."""
    try:
        import msvcrt
    except ImportError:
        return ""
    return read_key() if msvcrt.kbhit() else ""


TIMESTAMP = re.compile(r"^\d{4}-\d\d-\d\d \d\d:\d\d:\d\d\s+")


def clean_problem(printed: str) -> str:
    """Do que um comando imprimiu, a última linha que explica o erro: sem data e hora, sem 'erro:' nem o
    nome da exceção, e sem a linha 'tentativa N/M sem sucesso'."""
    linhas = [TIMESTAMP.sub("", l.strip()) for l in printed.splitlines() if l.strip()]
    linhas = [l for l in linhas if not l.startswith("tentativa ")]
    if not linhas:
        return ""
    return re.sub(r"^(?:[Ee]rro:\s*)?(?:\w+Error:\s*)?", "", linhas[-1]).strip()


def flush_keys():
    """Descarta teclas digitadas durante uma operação lenta (senão viram a próxima escolha, P-17)."""
    try:
        import msvcrt
        while msvcrt.kbhit():
            msvcrt.getwch()
    except ImportError:
        pass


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
    def __init__(self, app, sess, keys=read_key, out=None, flush=flush_keys, peek=None):
        self.app, self.sess, self.keys, self.flush = app, sess, keys, flush
        self.peek = peek or peek_key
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
        self.booting = False      # True na tela de carregamento (antes de o menu ficar pronto)
        self.step_text = ""       # etapa mostrada no carregamento
        self.boot_info = (0, 0)   # (quadro do indicador, segundos decorridos)
        self.problem = ""         # última linha de erro ao falar com o fone
        self.loaded_at = 0.0      # quando os valores foram lidos pela última vez
        self.offer = False        # True: fone pareado mas desconectado; oferece "Tentar novamente"
        self.offer_i = 0          # 0 tentar novamente, 1 seguir sem o fone
        self.want_offer = False   # uma tentativa acabou de falhar com o fone desconectado
        self.auto_pending = False  # o auto-ligar ainda não deu certo: a nova tentativa também liga o modo jogo
        self.auto_delay = 3.0

    # ------------------------------------------------------------ dados
    async def quiet(self, coro, timeout=OP_TIMEOUT):
        """Roda um comando guardando o que ele imprime (stdout e stderr, para nada estragar o quadro)
        e mostra na caixa de fala. Fone mudo não trava o menu: passou de `timeout`, desiste."""
        buf = io.StringIO()
        result = None
        try:
            with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
                result = await asyncio.wait_for(coro, timeout)
        except asyncio.TimeoutError:
            buf.write("Tempo esgotado: o fone não respondeu.\n")
            trace(f"tempo esgotado ({timeout:g} s) em {getattr(coro, '__name__', 'operação')}")
            self.sess.close()
        except Exception as e:  # noqa: BLE001
            buf.write(f"Erro: {e}\n")
            trace(f"erro em {getattr(coro, '__name__', 'operação')}: {type(e).__name__}: {e}")
            self.sess.close()
        self.link = "OK" if self.sess.sock is not None else "SEM ELO"
        if self.link != "OK" and getattr(self.sess, "unplugged", False):
            self.want_offer = True   # o Windows diz: pareado, mas desconectado (quem chamou abre a oferta)
        return result, buf.getvalue().strip()

    async def busy(self, coro, text="Consultando o fone...", timeout=OP_TIMEOUT):
        self.message = text
        self.draw()
        result, printed = await self.quiet(coro, timeout)
        self.message = printed or "Feito."
        return result

    async def refresh(self, keys):
        """Lê de uma vez (um pedido só) os valores das opções da categoria."""
        app = self.app
        tried = False

        async def ask(coro):
            """Sem elo depois de uma tentativa: não espera de novo em cada leitura (o valor fica '--')."""
            nonlocal tried
            if tried and self.sess.sock is None:
                coro.close()
                return None, ""
            tried = True
            res, printed = await self.quiet(coro)
            if self.sess.sock is None and printed:
                self.problem = clean_problem(printed)   # ex.: "Nenhum N55/Flowbuds pareado..."
            return res, printed

        attrs = [k for k in keys if k in app.ATTRS]
        if attrs:
            mask = 0
            for k in attrs:
                mask |= 1 << app.ATTRS[k][1]
            items, _ = await ask(
                app.read_values(self.sess, app.OP_GET_RUN_INFO, mask.to_bytes(4, "big")))
            got = {i: d[-1] for i, d in items or [] if d}
            for k in attrs:
                _, qid, table, _ = app.ATTRS[k]
                self.values[k] = app.name_of(table, got[qid]) if qid in got else "--"
        if "nivel" in keys:
            data, _ = await ask(app.read_config(self.sess, app.CFG_ANC_LEVEL))
            self.values["nivel"] = (app.name_of(app.ANC_LEVELS, data[1])
                                    if data and len(data) > 1 else "--")
        if "sono" in keys:
            data, _ = await ask(app.read_config(self.sess, app.CFG_SLEEP))
            self.values["sono"] = app.name_of(app.ONOFF, data[-1]) if data else "--"
        if any(k.startswith("g:") for k in keys):
            data, _ = await ask(app.read_config(self.sess, app.CFG_GESTURE))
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
        trace(f"alterar {key}={value or '-'}: {' | '.join(self.message.splitlines()) or '-'}")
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
            await self.busy(app.cmd_scan(sess), "Lendo tudo, aguarde...", timeout=120.0)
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
            name = (await run_daemon(input, "> ")).strip()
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
        # a mensagem (motivo do erro) vem antes da lista: a lista cede linhas até o mínimo de 4
        speech_h = max(1, min(max(3, len(speech)), 15, avail - 4))
        rows_n = max(4, min(ROWS, avail - speech_h))
        speech_h = max(1, min(speech_h, avail - rows_n))

        left = []
        for i, (label, _) in enumerate(CATEGORIES):
            mark = ">" if i == self.cat else " "
            left.append(f" {mark} {label}")

        rows, selected, title = [], 0, name
        if self.booting:
            frame, secs = self.boot_info
            title = "CARREGANDO"
            rows = ["", f"   {SPINNER[frame % len(SPINNER)]} {self.step_text}", "",
                    f"   {secs} s    Q: seguir sem o fone"]
        elif self.offer:
            title, selected = "FONE DESCONECTADO", self.offer_i
            for i, label in enumerate(OFFER):
                rows.append(f" {'>' if i == self.offer_i else ' '} {label}")
        elif self.depth == 2:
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
        screen = box(f"FLOWBUDS N55 v{VERSION}", [status], width - 2, 1)
        a = box("MENU", self.window(left, self.cat, rows_n), LEFT_W, rows_n)
        b = box(title.upper(), self.window(rows, selected, rows_n), right, rows_n)
        screen += [f"{x} {y}" for x, y in zip(a, b)]
        screen += box("", [" " + s for s in speech[:speech_h]], width - 2, speech_h)
        foot = (" R: tentar de novo   Enter: escolher   Esc: seguir sem o fone   Q: sair" if self.offer
                else " Setas: mover/entrar/voltar   Enter: escolher   Esc: voltar   Q: sair")
        screen.append(foot[:width])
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
                out.append(paint_window(line[:split], self.depth == 0 and not self.offer) + " "
                           + paint_window(line[split + 1:], self.depth > 0 or self.offer))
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
        if self.offer:
            return await self.handle_offer(key)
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
                    if self.link == "OK" and time.monotonic() - self.loaded_at < FRESH_SECONDS:
                        self.message = "'--' = o fone não informou essa opção."  # já lido no carregamento
                    else:
                        self.message = "Consultando o fone..."
                        self.draw()
                        await self.refresh(keys)
                        self.message = ("'--' = o fone não informou essa opção."
                                        if self.link == "OK" else self.no_link_message())
                elif key == "enter":
                    return "quit" if name == "Sair" else "console"
            elif self.depth == 1:
                await self.activate()
            elif key == "enter":
                _, value = self.choices[self.choice]
                self.depth = 1
                await self.apply(keys[self.item], value)
        elif key in ("esc", "left") and self.depth > 0:
            self.depth -= 1
            self.message = "Enter ou seta para a direita para entrar." if self.depth == 0 else "Enter confirma, Esc volta."
        return ""

    def open_offer(self):
        """Fone pareado mas desconectado: troca a janela da direita pela escolha entre tentar de novo
        e seguir sem o fone (só depois de uma tentativa que falhou, nunca por conta própria)."""
        if self.want_offer and self.link != "OK":
            self.offer, self.offer_i = True, 0
            if "Tentar novamente" not in self.message:
                self.message = (self.message + "\n" if self.message else "") + OFFER_HINT
        self.want_offer = False

    async def retry(self):
        """Repete a conexão e a leitura do menu, com a tela de carregamento (Q segue sem o fone)."""
        self.offer = self.want_offer = False
        await self.loading(self.startup(self.auto_pending, self.auto_delay))
        if self.link != "OK" and self.want_offer:
            self.message = self.no_link_message("Ainda sem conexão.")
        self.open_offer()

    async def handle_offer(self, key) -> str:
        if key in ("up", "down", "left", "right"):
            self.offer_i = 1 - self.offer_i
        elif key == "retry" or (key == "enter" and self.offer_i == 0):
            await self.retry()
        elif key in ("enter", "esc"):
            self.offer = False
            self.message = "Segui sem o fone. Entre numa categoria ou use Status > Reconectar para tentar de novo."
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

    async def _next_key(self) -> str:
        """Espera uma tecla sem travar o redesenho: se a janela mudar de tamanho, redesenha na hora.
        A leitura roda em thread daemon (run_daemon), então Ctrl+C não fica preso a ela."""
        task = asyncio.ensure_future(run_daemon(self.keys))
        try:
            while True:
                done, _ = await asyncio.wait({task}, timeout=0.3)
                if done:
                    return task.result()
                if tuple(shutil.get_terminal_size((80, 30))) != self.size:
                    self.draw()
        finally:
            if not task.done():
                task.cancel()

    def no_link_message(self, before: str = "") -> str:
        """Texto de quando o fone não respondeu: o motivo que o programa viu e o que fazer. Curto, para
        caber na caixa de fala de um console baixo."""
        problem = (self.problem or "Sem elo com o fone.").replace(". ", ".\n")  # uma frase por linha
        parts = [problem,
                 OFFER_HINT if getattr(self.sess, "unplugged", False) else
                 "Conecte o fone ao Windows (fechado no app do celular) e entre numa categoria para tentar de novo."]
        return "\n".join(([before] if before else []) + parts)

    def all_keys(self):
        return [k for _, ks in CATEGORIES for k in (ks or [])]

    async def startup(self, auto: bool, delay: float):
        """Tudo o que o menu precisa antes de ficar pronto: conecta, liga o modo jogo (se auto) e lê
        o valor de todas as opções de uma vez, para entrar nas categorias sem esperar."""
        app, auto_msg = self.app, ""
        if auto:
            self.step_text = "Esperando o fone estabilizar..."
            await asyncio.sleep(delay)
            self.step_text = "Ligando o modo jogo..."
            ok, printed = await self.quiet(app.ensure_game_mode(self.sess, True, attempts=3), AUTO_TIMEOUT)
            if ok:
                self.auto_pending = False
            auto_msg = ("Modo jogo ligado automaticamente." if ok
                        else "Não consegui ligar o modo jogo.")
            if not ok and self.sess.sock is None:
                # sem elo: ler as opções esperaria tudo de novo (os tempos se somariam); vai direto ao aviso
                self.problem = clean_problem(printed)
                self.message = self.no_link_message(NO_LINK_HEAD)
                return
        self.step_text = "Procurando o fone pareado..."
        await self.refresh(self.all_keys())
        self.loaded_at = time.monotonic()
        if self.link != "OK":
            self.message = self.no_link_message(NO_LINK_HEAD)
        elif self.values.get("gamemode", "--") == "--":
            self.message = "O fone conectou, mas não respondeu à consulta. Entre numa categoria para tentar de novo."
        else:
            self.message = auto_msg or "Tudo pronto. Escolha um caminho."

    def set_step(self, fn):
        try:
            self.sess.step = fn      # a Session chama isto a cada etapa da conexão
        except AttributeError:       # sessão de teste sem esse campo
            pass

    async def loading(self, work):
        """Tela de carregamento: indicador girando, etapa atual e segundos. Q (ou Esc) segue sem o fone."""
        task = asyncio.ensure_future(work)
        self.booting, t0, frame = True, time.monotonic(), 0
        trace(f"menu v{VERSION}: carregando")

        def on_step(text):
            self.step_text = text
            trace(f"etapa: {text} (+{time.monotonic() - t0:.1f} s)")
        self.set_step(on_step)
        try:
            while not task.done():
                self.boot_info = (frame, int(time.monotonic() - t0))
                self.message = "Abrindo o elo com o fone... pode levar alguns segundos."
                self.draw()
                frame += 1
                if self.peek() in ("quit", "esc"):
                    task.cancel()   # sem esperar: um await do WinRT pode demorar a ceder ao cancelamento
                    task.add_done_callback(lambda t: t.cancelled() or t.exception())
                    trace(f"Q: segui sem o fone depois de {time.monotonic() - t0:.1f} s")
                    self.sess.close()
                    self.link = "SEM ELO"
                    self.message = "Segui sem o fone. Entre numa categoria para tentar de novo."
                    return
                await asyncio.wait({task}, timeout=0.15)
            await asyncio.gather(task, return_exceptions=True)
        finally:
            self.booting = False
            self.set_step(lambda text: None)
            trace(f"carregamento terminou em {time.monotonic() - t0:.1f} s; elo={self.link}"
                  + (f"; {self.problem}" if self.problem and self.link != "OK" else ""))

    async def _loop(self, auto, delay) -> str:
        self.auto_pending, self.auto_delay = auto, delay
        await self.loading(self.startup(auto, delay))
        self.open_offer()
        while True:
            self.draw()
            key = await self._next_key()
            if not key:
                continue
            started = time.monotonic()
            result = await self.handle(key)
            if result:
                return result
            self.open_offer()
            if time.monotonic() - started > 0.3:
                self.flush()  # operação lenta: teclas acumuladas nela não valem (P-17)
