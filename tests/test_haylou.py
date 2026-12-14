"""Testes offline (sem Windows, sem fone). Rodar: py tests\test_haylou.py"""
import warnings; warnings.simplefilter("ignore", ResourceWarning)
import sys; sys.dont_write_bytecode = True
import asyncio, base64, importlib, importlib.util, io, json, os, re, sys, tempfile, unittest
from unittest import mock

ROOT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src")  # código do programa
sys.path.insert(0, ROOT)


def fresh(local):
    """Importa os módulos do zero com LOCALAPPDATA apontando para `local`."""
    os.environ["LOCALAPPDATA"] = local
    for n in [n for n in sys.modules if n.startswith("haylou_")]:
        del sys.modules[n]
    boot = importlib.import_module("haylou_boot")
    spec = importlib.util.spec_from_file_location("hw_entry", os.path.join(ROOT, "haylou-windows.py"))
    entry = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(entry)
    return boot, boot.C, entry


def rd(path, mode="rb"):
    with open(path, mode, **({} if "b" in mode else {"encoding": "utf-8"})) as fh:
        return fh.read()


def wr(path, data):
    with open(path, "wb" if isinstance(data, bytes) else "w") as fh:
        fh.write(data)


import contextlib


@contextlib.contextmanager
def contextlib_redirect(buf):
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
        yield buf


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.here = os.path.join(self.tmp, "OneDrive", "proj")
        os.makedirs(self.here)
        self.boot, self.C, self.entry = fresh(os.path.join(self.tmp, "Local"))
        self.app = self.C.APP_DIR
        self.boot.HERE = self.here
        sys.argv = ["haylou-windows.py"]
        self.ps, self.calls = [], []

    def cfg(self):
        return json.loads(rd(os.path.join(self.app, "config.json"), "r"))

    def ps_text(self, i=0):
        return base64.b64decode(self.ps[i]).decode("utf-16-le")

    def run_setup(self, answers, force=False, tty=True, ps_rc=0):
        it, b = iter(answers), self.boot
        def fake_ps(script):
            self.ps.append(base64.b64encode(script.encode("utf-16-le")))
            return ps_rc
        def fake_call(cmd, **kw):
            self.calls.append((cmd, kw)); return 0
        with mock.patch.object(b, "interactive", lambda: tty), mock.patch("builtins.input", lambda *a: next(it)), \
             mock.patch.object(b, "_powershell", fake_ps), mock.patch.object(b.subprocess, "call", fake_call):
            try:
                b.first_run_setup(force); return None
            except SystemExit as e:
                return e.code


class FonteNaoInstala(Base):
    """Rodando o código-fonte (py), nada é copiado nem instalado: só o .exe se instala (D-16)."""
    def test_fonte_nao_copia_nem_pergunta(self):
        def boom(*a): raise AssertionError("perguntou")
        with mock.patch.object(self.boot, "interactive", lambda: True), mock.patch("builtins.input", boom), \
             mock.patch.object(self.boot, "_powershell", boom):
            self.assertIsNone(self.boot.first_run_setup())
        self.assertFalse(os.path.exists(self.app))

    def test_install_no_fonte_aponta_para_o_exe(self):
        with mock.patch.object(self.boot, "interactive", lambda: True), mock.patch("builtins.print") as pr:
            self.boot.first_run_setup(True)
        self.assertIn(".exe", pr.call_args[0][0]); self.assertFalse(os.path.exists(self.app))

    def test_apostrofo_no_caminho(self):
        with mock.patch.object(self.boot, "_powershell", lambda s: self.ps.append(base64.b64encode(s.encode("utf-16-le"))) or 0):
            self.boot._create_shortcut("C:\\O'Neil\\HaylouN55.exe", "C:\\O'Neil")
        self.assertIn("C:\\O''Neil\\HaylouN55.exe", self.ps_text()); self.assertIn("--atalho", self.ps_text())

    def test_pause_so_pelo_atalho(self):
        e = self.entry
        with mock.patch.object(e.boot, "ensure_python", lambda: sys.exit("sem python")), mock.patch("builtins.input", lambda *a: ""):
            sys.argv = ["x", "--atalho"]
            with self.assertRaises(SystemExit): e.main()
            sys.argv = ["x"]
            with self.assertRaises(SystemExit) as c: e.main()
            self.assertEqual(c.exception.code, "sem python")


class ConfigEMenu(Base):
    def test_config_preserva_setup_e_menu_padrao(self):
        C = self.C
        self.assertFalse(C.load_config()["menu"])
        self.boot._set_setup("done")
        self.entry.cmd_config(["menu", "on"]); self.entry.cmd_config(["auto", "on"])
        c = self.cfg()
        self.assertEqual((c["setup"], c["menu"], c["auto_on"]), ("done", True, True))

    def test_config_invalido_volta_ao_padrao(self):
        os.makedirs(self.app)
        for txt in ("{quebrado", '{"setup": "banana", "menu": "sim"}', "[]"):
            wr(os.path.join(self.app, "config.json"), txt)
            c = self.C.load_config()
            self.assertEqual((c["setup"], c["menu"]), ("", False))

    def _rota(self, args, menu_cfg=False):
        e, visto = self.entry, []
        if menu_cfg:
            self.C.save_config(dict(self.C.CONFIG_DEFAULTS, menu=True))
        async def fm(sess, auto=False, delay=3.0): visto.append("menu"); return "console"
        async def fc(sess): visto.append("console")
        async def fh(sess, line): visto.append("cmd:" + line); return True
        import asyncio
        with mock.patch.object(e, "open_menu", fm), mock.patch.object(e, "console", fc), mock.patch.object(e, "handle", fh):
            asyncio.run(e.main_async(args))
        return visto

    def test_roteamento(self):
        self.assertEqual(self._rota([]), ["console"])
        self.assertEqual(self._rota(["menu"]), ["menu", "console"])
        self.assertEqual(self._rota(["--menu"]), ["menu", "console"])
        self.assertEqual(self._rota(["status"]), ["cmd:status"])
        self.assertEqual(self._rota([], menu_cfg=True), ["menu", "console"])
        self.assertEqual(self._rota(["--no-menu"], menu_cfg=True), ["console"])

    def test_menu_ascii_desenha_item_novo(self):
        spec = importlib.util.spec_from_file_location("ma", os.path.join(ROOT, "menu_ascii.py"))
        ma = importlib.util.module_from_spec(spec); spec.loader.exec_module(ma)
        out = io.StringIO(); m = ma.Menu(self.entry, None, keys=lambda: "", out=out)
        m.color, m.depth, m.values = False, 1, {"menu": "off", "auto": "on", "delay": "3s"}
        m.draw()
        self.assertIn("Abrir menu ao iniciar", out.getvalue())

    def _ma(self):
        spec = importlib.util.spec_from_file_location("ma", os.path.join(ROOT, "menu_ascii.py"))
        ma = importlib.util.module_from_spec(spec); spec.loader.exec_module(ma)
        return ma

    def test_menu_redesenha_no_lugar_em_tela_alternativa(self):
        import asyncio
        ma = self._ma()
        teclas = iter(["down", "down", "quit"])
        out = io.StringIO(); m = ma.Menu(self.entry, None, keys=lambda: next(teclas), out=out)

        async def nada(*a, **k):
            pass

        with mock.patch.object(m, "refresh", nada), mock.patch.object(ma.shutil, "get_terminal_size",
                                                                        lambda *a: os.terminal_size((80, 20))):
            self.assertEqual(asyncio.run(m.run()), "quit")
        s = out.getvalue()
        self.assertTrue(s.startswith("\x1b[?1049h"))                 # entra na tela alternativa
        self.assertTrue(s.endswith("\x1b[?7h\x1b[?25h\x1b[?1049l"))   # e devolve o terminal como estava
        self.assertNotIn("\x1b[2J", s)                               # 2J empilha quadros no histórico
        self.assertNotIn("\n", s)                                    # '\n' na última linha rola a tela
        linhas = [int(n) for n in re.findall(r"\x1b\[(\d+);1H", s)]
        self.assertEqual(max(linhas), 20)                            # usa até a última linha (20) e nunca passa dela

    def test_menu_so_reescreve_o_que_mudou(self):
        ma = self._ma()
        out = io.StringIO(); m = ma.Menu(self.entry, None, keys=lambda: "", out=out)
        m.color = False
        with mock.patch.object(ma.shutil, "get_terminal_size", lambda *a: os.terminal_size((80, 30))):
            m.draw(); primeiro = out.getvalue(); out.truncate(0); out.seek(0)
            m.draw()
            self.assertEqual(out.getvalue(), "")                       # quadro igual: nada é escrito
            m.cat = 1; m.draw()
        mudou = re.findall(r"\x1b\[(\d+);1H", out.getvalue())
        self.assertLess(len(mudou), len(re.findall(r"\x1b\[(\d+);1H", primeiro)))
        self.assertNotIn("Controle de ru", primeiro)                  # (Jogo era a categoria inicial)
        self.assertIn("Controle de ru", out.getvalue())

    def test_menu_quadro_cabe_em_qualquer_janela(self):
        ma = self._ma()
        m = ma.Menu(self.entry, None, keys=lambda: "", out=io.StringIO()); m.color = False
        m.message = "Mensagem longa. " * 30
        for cat, depth in ((0, 0), (3, 1), (3, 2)):
            m.cat, m.depth, m.item = cat, depth, 0
            m.choices = [("on", "on"), ("off", "off")] * 3
            for cols in (45, 60, 80, 200):
                for lines in range(ma.MIN_LINES, 45):
                    q = m.render(cols, lines)
                    self.assertLessEqual(len(q), lines, (cols, lines))
                    self.assertLessEqual(max(len(x) for x in q), cols - 1, (cols, lines))
        q = m.render(40, 30)                                          # estreita demais: só o aviso
        self.assertIn("Janela pequena.", q[0]); self.assertLessEqual(max(len(x) for x in q), 39)
        self.assertLessEqual(len(m.render(80, 10)), 10)

    def test_menu_redimensionar_repinta_tudo(self):
        ma = self._ma()
        out = io.StringIO(); m = ma.Menu(self.entry, None, keys=lambda: "", out=out); m.color = False
        tam = [os.terminal_size((80, 30))]
        with mock.patch.object(ma.shutil, "get_terminal_size", lambda *a: tam[0]):
            m.draw(); out.truncate(0); out.seek(0)
            tam[0] = os.terminal_size((100, 40)); m.draw()
        self.assertGreaterEqual(len(re.findall(r"\x1b\[\d+;1H", out.getvalue())), 21)
        self.assertIn("\x1b[J", out.getvalue())                       # limpa o que sobrou abaixo

    def test_menu_console_sem_ansi_limpa_e_nao_empilha(self):
        ma = self._ma()
        out = io.StringIO(); m = ma.Menu(self.entry, None, keys=lambda: "", out=out)
        m.vt = False; m.color = False
        with mock.patch.object(ma.os, "system") as sysm, mock.patch.object(
                ma.shutil, "get_terminal_size", lambda *a: os.terminal_size((80, 30))):
            m.draw(); m.draw()
        self.assertEqual([c.args for c in sysm.call_args_list], [("cls",), ("cls",)])
        self.assertNotIn("\x1b", out.getvalue())

    def test_enable_vt_sem_windows_devolve_false(self):
        self.assertFalse(self._ma().enable_vt())                     # ctypes.windll não existe aqui


class Divisao(Base):
    def test_menu_encontra_todos_os_nomes_na_entrada(self):
        nomes = set(re.findall(r"app\.([A-Za-z_]+)", rd(os.path.join(ROOT, "menu_ascii.py"), "r")))
        cmds = sys.modules["haylou_commands"]                      # o menu usa o módulo de comandos direto
        self.assertEqual([n for n in sorted(nomes) if not hasattr(cmds, n)], [])

    def test_build_importa_todos_os_modulos_do_programa(self):  # no .exe, módulo sem --hidden-import some
        bat = rd(os.path.join(os.path.dirname(ROOT), "scripts", "build_exe.bat"), "r")
        mods = {f[:-3] for f in os.listdir(ROOT) if f.endswith(".py") and f != "haylou-windows.py"}
        self.assertEqual([m for m in sorted(mods) if f"--hidden-import {m} " not in bat], [])

    def test_protocolo_bate_com_os_bytes_validados_no_fone(self):
        p = importlib.import_module("haylou_protocol")
        self.assertEqual(p.build_frame(8, p.game_mode_payload(True), 0), bytes.fromhex("AABBCCC0080004000205" "01DDEEFF"))
        self.assertEqual(p.build_frame(9, p.status_payload(), 1), bytes.fromhex("AABBCCC009000501000008" "00DDEEFF"))
        fr, rest = p.parse_frames(bytes.fromhex("AABBCC000900050001020B01DDEEFF"))
        self.assertTrue(p.decode_game_mode(fr[0]) and rest == b"")


class PipFixo(Base):
    def test_venv_novo_fixa_pip_e_desliga_checagem(self):
        b, cmds = self.boot, []
        wr(os.path.join(self.here, "requirements.txt"), "winrt-runtime\n")
        estado = {"ok": False}
        def fake_run(cmd, erro): cmds.append(cmd); estado["ok"] = cmd[-2:] == ["-r", os.path.join(self.here, "requirements.txt")]
        with mock.patch.dict(os.environ, {}, clear=False), \
             mock.patch.object(b, "_installed_pythons", lambda: [((3, 12), "/usr/bin/python3")]), \
             mock.patch.object(b, "_has_winrt", lambda exe: estado["ok"] and exe != sys.executable), \
             mock.patch.object(b, "_run", fake_run), mock.patch.object(b, "_relaunch", lambda exe: cmds.append(["RELAUNCH"])), \
             mock.patch("builtins.input", lambda *a: "s"):
            os.environ.pop("HAYLOU_BOOT", None)
            b.ensure_python()
        self.assertEqual(cmds[0][1:3], ["-m", "venv"])
        self.assertIn("pip==" + b.PIP_VERSION, cmds[1])
        self.assertEqual(b.PIP_VERSION, "25.3")
        for c in cmds[1:3]:
            self.assertIn("--disable-pip-version-check", c)
        self.assertEqual(cmds[-1], ["RELAUNCH"])


class TarefaEDesinstalacao(Base):
    def _fake_ps(self, rc=0):
        return lambda s: self.ps.append(base64.b64encode(s.encode("utf-16-le"))) or rc

    def test_vbs_aspas_e_janela_oculta(self):
        t = self.boot.vbs_text("C:\\Py Dir\\HaylouN55.exe")
        self.assertIn('sh.Run "\"\"C:\\Py Dir\\HaylouN55.exe\"\" watch", 0, False', t)
        self.assertTrue(t.endswith("\r\n"))

    def test_install_task_cria_vbs_utf16_e_tarefa(self):
        b = self.boot; exe = os.path.join(self.app, b.EXE_NAME)
        os.makedirs(self.app); wr(exe, "MZ")
        with mock.patch.object(b, "FROZEN", True), mock.patch.object(b, "_powershell", self._fake_ps()):
            self.assertTrue(b.install_task())
        vbs = os.path.join(self.app, "watch.vbs")
        self.assertTrue(rd(vbs).startswith((b"\xff\xfe", b"\xfe\xff")))          # BOM UTF-16
        with open(vbs, encoding="utf-16", newline="") as fh:
            self.assertEqual(fh.read(), b.vbs_text(exe))
        t = self.ps_text()
        for trecho in ("wscript.exe", "//B //Nologo", b.TASK_NAME, "AtLogOn", "ExecutionTimeLimit", "Register-ScheduledTask"):
            self.assertIn(trecho, t)

    def test_install_task_exige_instalacao_e_exe(self):
        with mock.patch.object(self.boot, "_powershell", self._fake_ps()):
            with mock.patch.object(self.boot, "FROZEN", True):
                self.assertFalse(self.boot.install_task())          # exe ainda não instalado
            self.assertFalse(self.boot.install_task())              # código-fonte: não cria tarefa
        self.assertEqual(self.ps, [])

    def test_remove_task_apaga_vbs(self):
        os.makedirs(self.app); wr(os.path.join(self.app, "watch.vbs"), "")
        with mock.patch.object(self.boot, "_powershell", self._fake_ps()):
            self.assertTrue(self.boot.remove_task())
        self.assertFalse(os.path.exists(os.path.join(self.app, "watch.vbs")))
        self.assertIn("Unregister-ScheduledTask", self.ps_text())

    def test_powershell_oculto_so_no_windows(self):
        with mock.patch.object(self.boot.os, "name", "posix"):           # Linux/macOS
            self.assertEqual(self.boot._hidden(), {})
        with mock.patch.object(self.boot.os, "name", "nt"):
            self.assertEqual(self.boot._hidden(), {"creationflags": 0x08000000})

    def test_uninstall_recusa_pasta_errada_ou_sem_console(self):
        b = self.boot
        self.C.APP_DIR = os.path.join(self.tmp, "Documentos"); os.makedirs(self.C.APP_DIR)
        with mock.patch.object(b, "_powershell", self._fake_ps()):
            self.assertFalse(b.uninstall())
        self.assertTrue(os.path.exists(self.C.APP_DIR)); self.assertEqual(self.ps, [])
        self.C.APP_DIR = self.app; os.makedirs(self.app)
        with mock.patch.object(b, "interactive", lambda: False), mock.patch.object(b, "_powershell", self._fake_ps()):
            self.assertFalse(b.uninstall())
        self.assertTrue(os.path.exists(self.app))

    def test_uninstall_cancelado_nao_apaga(self):
        os.makedirs(self.app)
        with mock.patch.object(self.boot, "interactive", lambda: True), mock.patch("builtins.input", lambda *a: ""), \
             mock.patch.object(self.boot, "_powershell", self._fake_ps()):
            self.assertFalse(self.boot.uninstall())                      # Enter = padrão N
        self.assertTrue(os.path.exists(self.app)); self.assertEqual(self.ps, [])

    def test_uninstall_confirmado_fora_do_windows(self):
        os.makedirs(self.app); wr(os.path.join(self.app, "config.json"), "{}")
        with mock.patch.object(self.boot, "interactive", lambda: True), mock.patch("builtins.input", lambda *a: "s"), \
             mock.patch.object(self.boot, "_powershell", self._fake_ps()), mock.patch.object(self.boot.os, "name", "posix"):
            self.assertTrue(self.boot.uninstall())
        self.assertFalse(os.path.exists(self.app))
        t = self.ps_text()
        self.assertIn("Unregister-ScheduledTask", t); self.assertIn("Remove-Item", t)
        self.assertTrue(os.path.exists(self.here))                       # repositório intocado

    def test_uninstall_no_windows_apaga_depois_com_cmd_oculto(self):
        os.makedirs(self.app)
        popen = mock.Mock()
        with mock.patch.object(self.boot, "interactive", lambda: True), mock.patch("builtins.input", lambda *a: "s"), \
             mock.patch.object(self.boot, "_powershell", self._fake_ps()), mock.patch.object(self.boot.subprocess, "Popen", popen), \
             mock.patch.object(self.boot.os, "name", "nt"):
            self.assertTrue(self.boot.uninstall())
        cmd, kw = popen.call_args[0][0], popen.call_args[1]
        self.assertIn(f'rmdir /s /q "{os.path.normpath(self.app)}"', cmd)
        self.assertTrue(kw["creationflags"] & 0x08000000)                # sem janela
        self.assertTrue(os.path.exists(self.app))                        # quem apaga é o cmd, depois

    def test_main_uninstall_nao_cria_venv(self):
        e = self.entry
        def boom(): raise AssertionError("ensure_python não devia rodar")
        with mock.patch.object(e.boot, "ensure_python", boom), mock.patch.object(e.boot, "uninstall", lambda: True):
            sys.argv = ["x", "--uninstall"]
            with self.assertRaises(SystemExit) as c: e.main()
        self.assertEqual(c.exception.code, 0)

    def test_main_despacha_install_task(self):
        e, visto = self.entry, []
        with mock.patch.object(e.boot, "ensure_python", lambda: None), mock.patch.object(e.boot, "first_run_setup", lambda f=False: None), \
             mock.patch.object(e.boot, "install_task", lambda: visto.append("task") or True):
            sys.argv = ["x", "install-task"]
            with self.assertRaises(SystemExit) as c: e.main()
        self.assertEqual((visto, c.exception.code), (["task"], 0))


class ModoExe(Base):
    """Comportamento dentro do HaylouN55.exe (PyInstaller): sem venv, instala o próprio exe."""
    def setUp(self):
        super().setUp()
        self.exe = os.path.join(self.here, self.boot.EXE_NAME)
        wr(self.exe, b"MZ-fake-exe")
        self.patches = [mock.patch.object(self.boot, "FROZEN", True), mock.patch.object(sys, "executable", self.exe)]
        for p in self.patches:
            p.start()
            self.addCleanup(p.stop)

    def test_watch_oculto_nunca_abre_o_assistente(self):
        # A tarefa inicia o watch no meio do assistente (setup ainda vazio), com um console oculto:
        # perguntar ali trava o processo para sempre.
        os.makedirs(self.app)
        dst = os.path.join(self.app, self.boot.EXE_NAME)
        wr(dst, b"MZ-fake-exe")
        e, visto = self.entry, []

        async def fake_main(args):
            visto.append(args)

        with mock.patch.object(sys, "executable", dst), mock.patch.object(sys, "argv", [dst, "watch"]), \
             mock.patch.object(e.boot, "FROZEN", True), mock.patch.object(e.boot, "interactive", lambda: True), \
             mock.patch.object(e, "main_async", fake_main), \
             mock.patch("builtins.input", side_effect=AssertionError("o watch perguntou algo")) as ask:
            try:
                e.main()
            except SystemExit:
                pass
        ask.assert_not_called()
        self.assertEqual(visto, [["watch"]])

    def test_sem_venv_nem_relancamento(self):
        with mock.patch.object(self.boot.subprocess, "call") as call, mock.patch.object(self.boot.subprocess, "run") as run:
            self.boot.ensure_python()
        call.assert_not_called(); run.assert_not_called()

    def test_vbs_do_exe_nao_leva_script(self):
        t = self.boot.vbs_text("C:\\App\\HaylouN55.exe")
        self.assertIn('sh.Run """C:\\App\\HaylouN55.exe"" watch", 0, False', t)

    def test_assistente_completo(self):
        self.assertIsNone(self.run_setup(["s", "s", "s", "s"]))          # instalar, atalho, watch, menu
        dst = os.path.join(self.app, self.boot.EXE_NAME)
        self.assertEqual(rd(dst), b"MZ-fake-exe")
        self.assertTrue(os.path.exists(self.exe))                         # o original fica
        self.assertEqual(self.cfg()["setup"], "done"); self.assertTrue(self.cfg()["menu"])
        todos = " ".join(self.ps_text(i) for i in range(len(self.ps)))
        self.assertIn("--atalho", todos); self.assertIn(dst, todos)
        self.assertIn("Register-ScheduledTask", todos)
        vbs = open(os.path.join(self.app, "watch.vbs"), encoding="utf-16", newline="").read()
        self.assertIn(dst + '"" watch', vbs); self.assertNotIn("pythonw", vbs)
        self.assertEqual(self.calls, [])                                  # nada de relançar

    def test_enter_aceita_padroes(self):
        self.run_setup(["", "", "", ""])
        self.assertEqual(self.cfg()["setup"], "done"); self.assertTrue(self.cfg()["menu"])
        self.assertTrue(os.path.exists(os.path.join(self.app, "watch.vbs")))

    def test_recusar_instalar_nao_copia_e_nao_pergunta_mais(self):
        self.run_setup(["n"])
        self.assertFalse(os.path.exists(self.app) and os.path.exists(os.path.join(self.app, self.boot.EXE_NAME)))
        self.assertEqual(self.cfg()["setup"], "declined")
        self.ps.clear(); self.run_setup([])                                # não pergunta de novo
        self.assertEqual(self.ps, [])

    def test_resumo_diz_a_verdade_quando_o_powershell_falha(self):
        buf = io.StringIO()
        with mock.patch("sys.stdout", buf):
            self.run_setup(["s", "s", "s", "s"], ps_rc=1)
        out = buf.getvalue()
        self.assertIn("atalho: não criado", out); self.assertIn("modo jogo automático: desligado", out)
        self.assertNotIn("use o atalho", out)

    def test_sem_watch_e_sem_menu(self):
        self.run_setup(["s", "n", "n", "n"])
        self.assertFalse(os.path.exists(os.path.join(self.app, "watch.vbs")))
        self.assertFalse(self.cfg()["menu"])

    def test_install_task_exige_exe_instalado(self):
        with mock.patch.object(self.boot, "_powershell", lambda ps: self.ps.append(ps) or 0):
            self.assertFalse(self.boot.install_task())
        self.assertEqual(self.ps, [])

    def test_sem_console_nao_pergunta(self):
        self.run_setup([], tty=False)
        self.assertEqual(self.ps, []); self.assertFalse(os.path.exists(self.app))

    def test_atualizacao_so_se_o_exe_for_diferente(self):
        self.run_setup(["s", "n", "n", "n"])                               # instala
        self.ps.clear()
        self.run_setup([])                                                 # mesmo exe de outra pasta: silêncio
        self.assertEqual(self.ps, [])
        wr(self.exe, b"MZ-versao-nova")
        self.run_setup(["s"])
        self.assertEqual(rd(os.path.join(self.app, self.boot.EXE_NAME)), b"MZ-versao-nova")


class ReinstalacaoLimpa(Base):
    """`HaylouN55.exe --reinstall` (o build chama): guarda o config.json, apaga a pasta, devolve."""
    CFG = {"auto_on": True, "auto_on_delay": 7.0, "menu": True, "setup": "done"}

    def setUp(self):
        super().setUp()
        self.exe = os.path.join(self.here, self.boot.EXE_NAME)
        wr(self.exe, b"MZ-exe-novo")
        for p in (mock.patch.object(self.boot, "FROZEN", True), mock.patch.object(sys, "executable", self.exe),
                  mock.patch.object(self.boot, "interactive", lambda: True)):
            p.start(); self.addCleanup(p.stop)
        self.local = os.path.dirname(self.app)

    def instalado(self, config=True):
        os.makedirs(os.path.join(self.app, "venv"))
        wr(os.path.join(self.app, "venv", "lixo.txt"), "x")
        for n in ("haylou-windows.py", "watch.log", "watch.vbs", "HaylouN55.exe"):
            wr(os.path.join(self.app, n), "velho")
        os.makedirs(os.path.join(self.app, "build", "dist"))
        wr(os.path.join(self.app, "build", "dist", "HaylouN55.exe"), "build")
        if config:
            wr(os.path.join(self.app, "config.json"), json.dumps(self.CFG))

    def roda(self, resp="", task=True):
        b = self.boot
        def fake_ps(script):
            self.ps.append(base64.b64encode(script.encode("utf-16-le")))
            return 0 if task or "Get-ScheduledTask" not in script else 3
        with mock.patch.object(b, "_powershell", fake_ps), mock.patch("builtins.input", lambda *a: resp):
            return b.reinstall()

    def conteudo(self):
        return sorted(os.listdir(self.app))

    def test_apaga_tudo_menos_build_e_devolve_o_config(self):
        self.instalado(); antes = rd(os.path.join(self.app, "config.json"))
        self.assertTrue(self.roda())
        self.assertEqual(self.conteudo(), ["HaylouN55.exe", "build", "config.json", "instalado.json", "watch.vbs"])  # vbs: da tarefa recriada; instalado.json: versão (sobrevive à limpeza)
        self.assertEqual(rd(os.path.join(self.app, "config.json")), antes)
        self.assertEqual(rd(os.path.join(self.app, "HaylouN55.exe")), b"MZ-exe-novo")
        self.assertTrue(os.path.exists(os.path.join(self.app, "build", "dist", "HaylouN55.exe")))
        todos = " ".join(self.ps_text(i) for i in range(len(self.ps)))
        self.assertIn("Haylou N55.lnk", todos); self.assertIn("--atalho", todos)   # atalho refeito
        self.assertIn("Register-ScheduledTask", todos)                             # tarefa recriada

    def test_sem_tarefa_antes_nao_cria_tarefa(self):
        self.instalado(); self.assertTrue(self.roda(task=False))
        self.assertNotIn("Register-ScheduledTask", " ".join(self.ps_text(i) for i in range(len(self.ps))))
        self.assertFalse(os.path.exists(os.path.join(self.app, "watch.vbs")))

    def test_acha_o_config_em_subpasta_e_ignora_os_de_outros_programas(self):
        self.instalado(config=False)
        os.makedirs(os.path.join(self.local, "Chrome", "Dados"))
        wr(os.path.join(self.local, "Chrome", "Dados", "config.json"), json.dumps({"theme": "dark", "menu": True}))
        os.makedirs(os.path.join(self.local, "Antigo", "haylou-velho"))
        wr(os.path.join(self.local, "Antigo", "haylou-velho", "config.json"), json.dumps(self.CFG))
        self.assertTrue(self.roda())
        self.assertEqual(json.loads(rd(os.path.join(self.app, "config.json"), "r")), self.CFG)

    def test_find_config_prefere_o_lugar_esperado_depois_haylou_depois_o_mais_novo(self):
        b = self.boot
        a = os.path.join(self.local, "X", "config.json"); h = os.path.join(self.local, "Y", "haylou", "config.json")
        for p, c in ((a, dict(self.CFG, auto_on_delay=1.0)), (h, dict(self.CFG, auto_on_delay=2.0))):
            os.makedirs(os.path.dirname(p)); wr(p, json.dumps(c))
        os.utime(h, (1, 1))                                        # o de 'haylou' é mais velho e ainda assim vence
        self.assertEqual(b.find_config(), h)
        os.makedirs(self.app); wr(b.C.config_path(), json.dumps(self.CFG))
        self.assertEqual(b.find_config(), b.C.config_path())       # o esperado vence a varredura

    def test_find_config_nao_entra_em_temp_nem_venv(self):
        b = self.boot
        for d in ("Temp", os.path.join("haylou-windows", "venv")):
            p = os.path.join(self.local, d, "config.json"); os.makedirs(os.path.dirname(p)); wr(p, json.dumps(self.CFG))
        self.assertIsNone(b.find_config())

    def test_sem_config_nenhum_segue_sem_config(self):
        self.instalado(config=False); self.assertTrue(self.roda())
        self.assertNotIn("config.json", self.conteudo())

    def test_cancelar_nao_apaga_nada(self):
        self.instalado(); antes = self.conteudo()
        self.assertFalse(self.roda(resp="n"))
        self.assertEqual(self.conteudo(), antes)

    def test_falha_ao_apagar_ainda_devolve_o_config_e_avisa(self):
        from contextlib import redirect_stdout
        self.instalado(); antes = rd(os.path.join(self.app, "config.json"))
        def limpeza_parcial(app, keep=()):
            os.remove(os.path.join(app, "config.json"))          # a limpeza levou o config...
            return [("venv", OSError("em uso"))]                 # ...e deixou um arquivo preso
        out = io.StringIO()
        with mock.patch.object(self.boot, "_wipe", limpeza_parcial), redirect_stdout(out):
            self.assertTrue(self.roda())                         # o exe novo já está no lugar: não é falha
        self.assertEqual(rd(os.path.join(self.app, "config.json")), antes)
        self.assertEqual(rd(os.path.join(self.app, "HaylouN55.exe")), b"MZ-exe-novo")
        self.assertIn("não consegui apagar venv", out.getvalue())

    def test_copia_que_falha_nao_apaga_nada(self):
        self.instalado(); antes = self.conteudo(); exe_velho = rd(os.path.join(self.app, "HaylouN55.exe"))
        with mock.patch.object(self.boot, "_copy_exe", lambda: False):
            self.assertFalse(self.roda())
        self.assertEqual(self.conteudo(), antes)                  # copia primeiro, apaga depois
        self.assertEqual(rd(os.path.join(self.app, "HaylouN55.exe")), exe_velho)
        self.assertEqual(json.loads(rd(os.path.join(self.app, "config.json"), "r")), self.CFG)

    def test_copia_do_exe_tenta_4_vezes_e_nao_apaga_se_falhar(self):
        self.instalado(); antes = self.conteudo()
        with mock.patch.object(self.boot, "_powershell", lambda s: 0), \
             mock.patch.object(self.boot.shutil, "copy2", side_effect=OSError("em uso")), \
             mock.patch.object(self.boot.time, "sleep") as dorme:
            self.assertFalse(self.boot._copy_exe())
        self.assertEqual(dorme.call_count, 4)
        self.assertEqual(self.conteudo(), antes)

    def test_copia_do_exe_funciona_na_segunda_tentativa(self):
        import shutil as _sh
        self.instalado(); real, vezes = _sh.copy2, []
        def instavel(a, b):
            vezes.append(1)
            if len(vezes) == 1:
                raise OSError("o Windows ainda não soltou o exe")
            return real(a, b)
        with mock.patch.object(self.boot, "_powershell", lambda s: 0), \
             mock.patch.object(self.boot.shutil, "copy2", instavel), mock.patch.object(self.boot.time, "sleep"):
            self.assertTrue(self.boot._copy_exe())
        self.assertEqual(len(vezes), 2)
        self.assertEqual(rd(os.path.join(self.app, "HaylouN55.exe")), b"MZ-exe-novo")

    def test_recusa_exe_de_dentro_da_pasta_e_pasta_errada(self):
        self.instalado()
        dentro = os.path.join(self.app, "venv", "HaylouN55.exe"); wr(dentro, "x")
        with mock.patch.object(sys, "executable", dentro):
            self.assertFalse(self.roda())
        self.assertIn("venv", self.conteudo())
        with mock.patch.object(self.C, "APP_DIR", os.path.join(self.local, "outra-pasta-qualquer")):
            self.assertFalse(self.roda())

    def test_sem_console_ou_fora_do_exe_nao_faz_nada(self):
        self.instalado(); antes = self.conteudo()
        with mock.patch.object(self.boot, "interactive", lambda: False):
            self.assertFalse(self.roda())
        with mock.patch.object(self.boot, "FROZEN", False):
            self.assertFalse(self.roda())
        self.assertEqual(self.conteudo(), antes)

    def test_main_trata_reinstall_antes_do_assistente(self):
        e = self.entry
        for argv, limpa in (([self.exe, "--reinstall"], False), ([self.exe, "--reinstall", "--clean"], True)):
            visto = []
            with mock.patch.object(sys, "argv", argv), \
                 mock.patch.object(e.boot, "update_install", lambda clean=False: visto.append(clean) or True), \
                 mock.patch.object(e.boot, "first_run_setup", side_effect=AssertionError("abriu o assistente")):
                with self.assertRaises(SystemExit) as cm:
                    e.main()
            self.assertEqual((visto, cm.exception.code), ([limpa], 0))


class AtualizacaoPorVersao(Base):
    """`HaylouN55.exe --reinstall` (o build chama): compara a versão instalada com a deste .exe e faz
    só a diferença; mesma versão pergunta se é para reparar. `--clean` é a reinstalação limpa."""
    CFG = {"auto_on": True, "auto_on_delay": 7.0, "menu": True, "setup": "done"}

    def setUp(self):
        super().setUp()
        self.exe = os.path.join(self.here, self.boot.EXE_NAME)
        wr(self.exe, b"MZ-exe-novo")
        for p in (mock.patch.object(self.boot, "FROZEN", True), mock.patch.object(sys, "executable", self.exe),
                  mock.patch.object(self.boot, "interactive", lambda: True)):
            p.start(); self.addCleanup(p.stop)
        self.dst = os.path.join(self.app, self.boot.EXE_NAME)

    def instalado(self, versao="1.0.0", exe=b"MZ-exe-velho", stamp=True, sha=None, vbs=True):
        os.makedirs(os.path.join(self.app, "venv"))
        wr(os.path.join(self.app, "venv", "lixo.txt"), "x")
        wr(os.path.join(self.app, "watch.log"), "log")
        wr(os.path.join(self.app, "config.json"), json.dumps(self.CFG))
        wr(self.dst, exe)
        if vbs:
            wr(os.path.join(self.app, "watch.vbs"), "vbs")
        if stamp:
            sha = sha or __import__("hashlib").sha256(exe).hexdigest()
            wr(os.path.join(self.app, "instalado.json"), json.dumps({"version": versao, "sha256": sha}))

    def roda(self, *resp, clean=False, atalho=True, task=True):
        b, it, self.perguntas, self.saida = self.boot, iter(resp), [], io.StringIO()
        def fake_ps(script):
            self.ps.append(base64.b64encode(script.encode("utf-16-le")))
            if "Test-Path" in script: return 0 if atalho else 3
            if "Get-ScheduledTask" in script: return 0 if task else 3
            return 0
        def fake_input(q=""):
            self.perguntas.append(q); return next(it, "")
        with mock.patch.object(b, "_powershell", fake_ps), mock.patch("builtins.input", fake_input), \
             contextlib.redirect_stdout(self.saida):
            return b.update_install(clean)

    def scripts(self):
        return " ".join(self.ps_text(i) for i in range(len(self.ps)))

    def estado(self):
        return sorted(os.listdir(self.app)), rd(self.dst), rd(os.path.join(self.app, "config.json"))

    def test_versao_antiga_troca_so_o_exe_e_deixa_o_resto(self):
        self.instalado("1.0.0"); lixo = rd(os.path.join(self.app, "venv", "lixo.txt"))
        self.assertTrue(self.roda("s"))
        self.assertEqual(rd(self.dst), b"MZ-exe-novo")
        self.assertEqual(rd(os.path.join(self.app, "venv", "lixo.txt")), lixo)           # nada foi apagado
        self.assertEqual(self.cfg(), self.CFG)
        self.assertEqual(json.loads(rd(os.path.join(self.app, "instalado.json"), "r"))["version"], self.C.VERSION)
        s = self.scripts()
        self.assertNotIn("CreateShortcut", s); self.assertNotIn("Register-ScheduledTask", s)   # atalho e tarefa já estavam
        self.assertIn("Start-ScheduledTask", s)                                                # watch volta com o exe novo
        self.assertEqual(len(self.perguntas), 1)

    def test_sem_registro_de_versao_conta_como_antiga(self):
        self.instalado(stamp=False)
        self.assertTrue(self.roda("s"))
        self.assertIn("desconhecida", self.saida.getvalue())
        self.assertEqual(rd(self.dst), b"MZ-exe-novo")

    def test_versao_compara_numeros_e_nao_texto(self):
        self.instalado("1.9.0")
        with mock.patch.object(self.C, "VERSION", "1.10.0"):
            self.assertTrue(self.roda(""))                    # Enter: 1.9.0 -> 1.10.0 é atualização (padrão sim)
        self.assertEqual(rd(self.dst), b"MZ-exe-novo")

    def test_cancelar_nao_altera_nada(self):
        self.instalado(); antes = self.estado()
        self.assertFalse(self.roda("n"))
        self.assertEqual(self.estado(), antes)

    def test_instalada_mais_nova_pergunta_e_o_padrao_e_nao(self):
        self.instalado("9.0.0"); antes = self.estado()
        self.assertFalse(self.roda(""))
        self.assertEqual(self.estado(), antes)
        self.assertIn("mais antiga", self.perguntas[0])

    def test_atualizar_refaz_o_atalho_e_a_tarefa_que_faltam(self):
        self.instalado(vbs=False)
        self.assertTrue(self.roda("s", atalho=False))
        s = self.scripts()
        self.assertIn("CreateShortcut", s); self.assertIn("Register-ScheduledTask", s)

    def test_atualizar_sem_tarefa_nao_cria_tarefa(self):
        self.instalado(vbs=False)
        self.assertTrue(self.roda("s", task=False))
        self.assertNotIn("Register-ScheduledTask", self.scripts())

    def test_mesma_versao_recusar_tudo_nao_mexe_em_nada(self):
        self.instalado(self.C.VERSION); antes = self.estado()
        self.assertTrue(self.roda("n", "n"))
        self.assertEqual(self.estado(), antes); self.assertEqual(self.ps, [])
        self.assertIn("Reparar", self.perguntas[0])

    def test_mesma_versao_trocar_mesmo_assim(self):
        self.instalado(self.C.VERSION)
        self.assertTrue(self.roda("n", "s"))
        self.assertEqual(rd(self.dst), b"MZ-exe-novo")

    def test_reparar_refaz_so_o_que_falta_e_mantem_o_exe_integro(self):
        self.instalado(self.C.VERSION, vbs=False)
        self.assertTrue(self.roda("s", atalho=False))
        self.assertEqual(rd(self.dst), b"MZ-exe-velho")        # o exe confere com o registro: fica
        s = self.scripts()
        self.assertIn("CreateShortcut", s); self.assertIn("Register-ScheduledTask", s)
        self.assertNotIn("Start-ScheduledTask -TaskName 'Haylou N55 Modo Jogo' -ErrorAction", s)  # sem troca de exe, sem reiniciar

    def test_reparar_troca_o_exe_que_nao_confere_com_o_registro(self):
        self.instalado(self.C.VERSION, sha="0" * 64)           # arquivo alterado ou corrompido
        self.assertTrue(self.roda("s"))
        self.assertEqual(rd(self.dst), b"MZ-exe-novo")

    def test_reparar_recupera_o_config_perdido(self):
        self.instalado(self.C.VERSION); os.remove(os.path.join(self.app, "config.json"))
        wr(os.path.join(self.tmp, "Local", "haylou-velho.json"), "{}")        # lixo que não é config
        os.makedirs(os.path.join(self.tmp, "Local", "Antigo", "haylou"))
        wr(os.path.join(self.tmp, "Local", "Antigo", "haylou", "config.json"), json.dumps(self.CFG))
        self.assertTrue(self.roda("s"))
        self.assertEqual(self.cfg(), self.CFG)

    def test_arquivo_identico_diz_nada_a_fazer_e_adota_o_registro(self):
        self.instalado(stamp=False, exe=b"MZ-exe-novo")
        self.assertTrue(self.roda("n"))
        self.assertIn("idêntica", self.saida.getvalue()); self.assertEqual(self.ps, [])
        self.assertEqual(len(self.perguntas), 1)
        self.assertEqual(json.loads(rd(os.path.join(self.app, "instalado.json"), "r"))["version"], self.C.VERSION)

    def test_nada_instalado_cai_na_instalacao_completa(self):
        self.assertTrue(self.roda("s"))
        self.assertEqual(rd(self.dst), b"MZ-exe-novo")
        self.assertTrue(os.path.exists(os.path.join(self.app, "instalado.json")))

    def test_clean_chama_a_reinstalacao_limpa(self):
        visto = []
        with mock.patch.object(self.boot, "reinstall", lambda: visto.append(1) or True):
            self.assertTrue(self.roda(clean=True))
        self.assertEqual(visto, [1])

    def test_sem_console_ou_fora_do_exe_nao_faz_nada(self):
        self.instalado(); antes = self.estado()
        with mock.patch.object(self.boot, "interactive", lambda: False):
            self.assertFalse(self.roda("s"))
        with mock.patch.object(self.boot, "FROZEN", False):
            self.assertFalse(self.roda("s"))
        self.assertEqual(self.estado(), antes)


class Auditoria(Base):
    """Bugs achados na auditoria de 2026-12-12 (cada um reproduzido antes de corrigir)."""
    def test_header_falso_com_tamanho_gigante_nao_trava_o_parser(self):
        P = sys.modules["haylou_protocol"]
        bom = P.build_frame(0x09, b"\x01\x02\x03", 5)
        falso = bytes([0xAA, 0xBB, 0xCC, 0xC0, 0x09, 0xFF, 0xFF])
        frames, _ = P.parse_frames(falso + bom)
        self.assertEqual([(f.op, f.payload) for f in frames], [(0x09, b"\x01\x02\x03")])
        buf, got = b"", []                                         # e chegando aos pedaços
        for b in falso + bom:
            fr, buf = P.parse_frames(buf + bytes([b])); got += fr
        self.assertEqual(len(got), 1)

    def test_ensure_game_mode_nao_envia_ligar_se_a_consulta_nao_responde(self):
        e, enviados = self.entry, []

        class Mudo:
            sock = object()
            def close(s): pass
            async def request(s, op, payload, timeout=3.0):
                enviados.append(op); return None

        cmds = sys.modules["haylou_commands"]
        with mock.patch.object(cmds, "log", lambda *a: None):
            ok = asyncio.run(e.ensure_game_mode(Mudo(), True, attempts=2, wait=0))
        self.assertFalse(ok)
        self.assertNotIn(cmds.OP_SET_DEVICE_INFO, enviados)           # só consultas, nenhum "ligar" às cegas

    def test_ensure_game_mode_envia_quando_a_consulta_diz_desligado(self):
        e, estado, enviados = self.entry, [False], []
        P = sys.modules["haylou_protocol"]

        class Fone:
            sock = object()
            def close(s): pass
            async def request(s, op, payload, timeout=3.0):
                enviados.append(op)
                if op == P.OP_SET_DEVICE_INFO:
                    estado[0] = True; return P.Frame(0, op, 0, b"\x01")
                return P.Frame(0, op, 0, b"\x01\x02\x0b" + bytes([1 if estado[0] else 0]))

        self.assertTrue(asyncio.run(e.ensure_game_mode(Fone(), True, attempts=2, wait=0)))
        self.assertEqual(enviados.count(P.OP_SET_DEVICE_INFO), 1)

    def test_reinstall_exe_em_outro_disco_nao_quebra(self):
        b = self.boot
        with mock.patch.object(b, "FROZEN", True), mock.patch.object(b, "interactive", lambda: True), \
             mock.patch.object(b.os.path, "relpath", side_effect=ValueError("discos diferentes")), \
             mock.patch.object(b, "find_config", lambda: None), mock.patch.object(b, "_ask", lambda *a, **k: False):
            self.assertFalse(b.reinstall())                        # chegou na pergunta (e o usuário disse não)

    def test_find_config_prefere_o_atual_mesmo_incompleto(self):
        b = self.boot; os.makedirs(self.app)
        wr(b.C.config_path(), json.dumps({"menu": True}))          # editado à mão: só uma chave
        velho = os.path.join(os.path.dirname(self.app), "Antigo", "config.json"); os.makedirs(os.path.dirname(velho))
        wr(velho, json.dumps({"auto_on": False, "auto_on_delay": 3.0, "menu": False, "setup": "done"}))
        self.assertEqual(b.find_config(), b.C.config_path())


class SessaoRespostaAtrasada(Base):
    def _sessao(self, chunks):
        S = sys.modules["haylou_session"]

        class Fake(S.Session):
            async def ensure(s): s.sock = object()
            async def _write(s, data): pass
            async def _read_chunk(s, timeout):
                await asyncio.sleep(0.005)
                return chunks.pop(0)() if chunks else b""
        return Fake()

    def test_resposta_tardia_de_pedido_com_timeout_e_descartada(self):
        P = sys.modules["haylou_protocol"]
        async def cenario():
            self.assertIsNone(await sess.request(P.OP_GET_RUN_INFO, b"\x00", timeout=0.03))  # SN 1: sem resposta
            tarde = P.build_frame(P.OP_GET_RUN_INFO, bytes([1, 9, 9]), 0)    # ecoa o SN 1 (velho)
            certa = lambda: P.build_frame(P.OP_GET_RUN_INFO, bytes([2, 7, 7]), 0)  # ecoa o SN 2
            sess_chunks.extend([lambda: tarde, certa])
            return await sess.request(P.OP_GET_RUN_INFO, b"\x00", timeout=1.0)
        sess_chunks = []
        sess = self._sessao(sess_chunks)
        f = asyncio.run(cenario())
        self.assertEqual(f.payload, bytes([2, 7, 7]))                       # a resposta do pedido atual
        self.assertIn(1, sess.stale)

    def test_resposta_sem_eco_de_sn_continua_aceita(self):
        P = sys.modules["haylou_protocol"]
        sess = self._sessao([lambda: P.build_frame(P.OP_GET_RUN_INFO, b"", 0)])
        f = asyncio.run(sess.request(P.OP_GET_RUN_INFO, b"\x00", timeout=1.0))
        self.assertEqual(f.op, P.OP_GET_RUN_INFO)


class ThreadDaemon(Base):
    def test_run_daemon_devolve_resultado_e_propaga_erro(self):
        C = self.C
        async def main():
            self.assertEqual(await C.run_daemon(lambda a, b: a + b, 2, 3), 5)
            with self.assertRaises(EOFError):
                def falha(): raise EOFError()
                await C.run_daemon(falha)
        asyncio.run(main())

    def test_run_daemon_nao_segura_o_encerramento(self):
        import threading, time
        C, solta = self.C, threading.Event()
        async def main():
            t = asyncio.ensure_future(C.run_daemon(solta.wait))     # "input" que nunca recebe Enter
            await asyncio.sleep(0.05); t.cancel()
        t0 = time.monotonic(); asyncio.run(main())                   # com run_in_executor isto esperaria a thread
        self.assertLess(time.monotonic() - t0, 2)
        solta.set()


class ResetVenvSeguro(Base):
    def _roda(self, pasta):
        with mock.patch.dict(os.environ, {"HAYLOU_VENV": pasta, "HAYLOU_BOOT": "1"}), \
             mock.patch.object(sys, "argv", ["haylou-windows.py", "--reset-venv"]):
            self.boot.ensure_python()

    def test_nao_apaga_pasta_que_nao_e_venv(self):
        docs = os.path.join(self.tmp, "Documentos"); os.makedirs(docs); wr(os.path.join(docs, "tese.docx"), "x")
        with self.assertRaises(SystemExit) as cm:
            self._roda(docs)
        self.assertIn("pyvenv.cfg", str(cm.exception.code))
        self.assertTrue(os.path.exists(os.path.join(docs, "tese.docx")))

    def test_apaga_venv_de_verdade(self):
        v = os.path.join(self.tmp, "venv"); os.makedirs(v); wr(os.path.join(v, "pyvenv.cfg"), "home = x")
        self._roda(v)
        self.assertFalse(os.path.exists(v))


class PortadosDeB(Base):
    """Comportamentos que vieram da outra linha de trabalho e foram unidos a esta (D-17)."""
    ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")

    def _ma(self):
        spec = importlib.util.spec_from_file_location("ma", os.path.join(ROOT, "menu_ascii.py"))
        ma = importlib.util.module_from_spec(spec); spec.loader.exec_module(ma)
        return ma

    def _menu(self, keys=()):
        import types
        ma, teclas, out = self._ma(), iter(keys), io.StringIO()
        sess = types.SimpleNamespace(sock=None, close=lambda: None)
        self.cmds = sys.modules["haylou_commands"]              # o que o menu recebe de verdade (main -> open_menu)
        m = ma.Menu(self.cmds, sess, keys=lambda: next(teclas), out=out); m.color = False
        return ma, m, out

    def test_config_com_bom_e_lido(self):
        os.makedirs(self.app)
        wr(os.path.join(self.app, "config.json"), b"\xef\xbb\xbf" + json.dumps({"auto_on": True}).encode())
        self.assertTrue(self.C.load_config()["auto_on"])

    def test_varredura_tambem_le_config_com_bom(self):
        p = os.path.join(self.tmp, "Local", "Antigo", "haylou-velho", "config.json"); os.makedirs(os.path.dirname(p))
        wr(p, b"\xef\xbb\xbf" + json.dumps(dict(self.C.CONFIG_DEFAULTS, menu=True)).encode())
        self.assertEqual(self.boot.find_config(), p)

    def test_titulo_do_menu_mostra_a_versao(self):
        ma, m, out = self._menu()
        with mock.patch.object(ma.shutil, "get_terminal_size", lambda *a: os.terminal_size((80, 30))):
            m.draw()
        self.assertIn("v" + self.C.VERSION, self.ANSI.sub("", out.getvalue()))

    def _desconectado(self):
        class Desconectado:
            sock = None
            def step(s, texto): pass
            def close(s): s.sock = None
            async def request(s, op, payload, timeout=3.0):
                raise RuntimeError("Nenhum N55/Flowbuds pareado. Pareie no Windows primeiro.")
        ma, out = self._ma(), io.StringIO()
        self.cmds = sys.modules["haylou_commands"]
        m = ma.Menu(self.cmds, Desconectado(), keys=lambda: "", out=out); m.color = False
        return ma, m

    def test_fone_desconectado_o_menu_reclama_com_o_motivo(self):
        ma, m = self._desconectado()
        asyncio.run(m.loading(m.startup(False, 0)))
        self.assertEqual(m.link, "SEM ELO")
        self.assertIn("Nenhum N55/Flowbuds pareado", m.message)       # o motivo real, não só "?"
        self.assertIn("tentar de novo", m.message)
        self.assertNotIn("Bem-vindo", m.message)
        self.assertNotIn("Tudo pronto", m.message)
        self.assertFalse(m.booting)

    def test_tela_de_carregamento_mostra_etapa_e_segundos(self):
        ma, m = self._desconectado()
        m.booting, m.step_text, m.boot_info = True, "Abrindo o canal Bluetooth...", (1, 7)
        quadro = "\n".join(m.render(80, 24))
        self.assertIn("CARREGANDO", quadro)
        self.assertIn("Abrindo o canal Bluetooth...", quadro)
        self.assertIn("7 s", quadro)
        self.assertIn("Q: seguir sem o fone", quadro)
        self.assertLessEqual(len(m.render(80, 24)), 24)

    def test_q_no_carregamento_segue_sem_o_fone(self):
        ma, m = self._desconectado()
        m.peek = lambda: "quit"
        asyncio.run(m.loading(asyncio.sleep(30)))                      # um fone que nunca responde
        self.assertFalse(m.booting)
        self.assertEqual(m.link, "SEM ELO")
        self.assertIn("Segui sem o fone", m.message)

    def test_valores_lidos_no_carregamento_evitam_nova_consulta_ao_entrar(self):
        import time
        ma, m = self._desconectado()
        m.sess.sock, m.link, m.loaded_at = object(), "OK", time.monotonic()
        async def nao_deve_consultar(*a, **k):
            raise AssertionError("consultou de novo")
        with mock.patch.object(m, "refresh", nao_deve_consultar):
            asyncio.run(m.handle("enter"))
        self.assertEqual(m.depth, 1)

    def test_sessao_falha_na_hora_se_o_windows_diz_que_o_fone_esta_desconectado(self):
        import types
        S = importlib.import_module("haylou_session")
        estado = types.SimpleNamespace(CONNECTED=1, DISCONNECTED=0)
        mods = {}
        for nome in ("winrt", "winrt.windows", "winrt.windows.devices", "winrt.windows.devices.bluetooth"):
            mods[nome] = types.ModuleType(nome)
        mods["winrt.windows.devices.bluetooth"].BluetoothConnectionStatus = estado
        with mock.patch.dict(sys.modules, mods):
            sess = S.Session()
            sess.dev = types.SimpleNamespace(connection_status=0)       # desconectado
            with self.assertRaises(RuntimeError) as ctx:
                sess._require_connected()
            self.assertIn("desconectado do Windows", str(ctx.exception))
            self.assertIsNone(sess.dev)                                 # procura de novo na próxima
            sess.dev = types.SimpleNamespace(connection_status=1)       # conectado: segue
            sess._require_connected()

            class Quebrado:                                             # propriedade que falha: não bloqueia
                @property
                def connection_status(self): raise OSError("x")
            sess.dev = Quebrado()
            sess._require_connected()

    def test_auto_sem_elo_nao_soma_a_leitura_das_opcoes(self):
        ma, m = self._desconectado()
        chamadas = []
        async def falha_o_auto(sess, on=True, attempts=6, wait=3.0):
            print("  erro: RuntimeError: O fone está pareado, mas desconectado do Windows.")
            sess.sock = None; return False
        async def nao_le(keys): chamadas.append(keys)
        m.app = types_ns = __import__("types").SimpleNamespace(ensure_game_mode=falha_o_auto)
        with mock.patch.object(m, "refresh", nao_le):
            asyncio.run(m.loading(m.startup(True, 0)))
        self.assertEqual(chamadas, [])                                  # só um tempo de espera, não dois
        self.assertIn("Não consegui conectar", m.message)               # sem elo: o problema é a conexão
        self.assertNotIn("ligar o modo jogo", m.message)
        self.assertIn("desconectado do Windows", m.message)

    def test_aviso_de_sem_elo_tem_uma_frase_por_linha(self):
        ma, m = self._desconectado()
        m.problem = ("O fone está pareado, mas desconectado do Windows. Tire-o da case ou ligue-o "
                     "e confira em Configurações > Bluetooth.")
        m.sess.unplugged = True                                         # pareado, mas desconectado
        self.assertEqual(m.no_link_message(ma.NO_LINK_HEAD).splitlines(), [
            "Não consegui conectar.",
            "O fone está pareado, mas desconectado do Windows.",
            "Tire-o da case ou ligue-o e confira em Configurações > Bluetooth.",
            "Quando o fone estiver conectado, escolha Tentar novamente."])

    def test_trace_so_grava_em_arquivo_e_registra_etapas_e_erros(self):
        ma, m = self._desconectado()
        err = io.StringIO()
        with contextlib_redirect(err) as saida:
            asyncio.run(m.loading(m.startup(False, 0)))
        self.assertEqual(saida.getvalue(), "")                          # nada impresso: o quadro do menu não suja
        arq = os.path.join(self.app, "app.log")
        texto = rd(arq, "r")
        self.assertIn("menu v" + self.C.VERSION + ": carregando", texto)
        self.assertIn("carregamento terminou", texto)
        self.assertIn("elo=SEM ELO", texto)
        self.assertIn("Nenhum N55/Flowbuds pareado", texto)             # o motivo fica no arquivo
        self.assertTrue(re.match(r"\d{4}-\d\d-\d\d \d\d:\d\d:\d\d ", texto))

    def test_trace_gira_o_arquivo_grande_e_o_log_do_watch_continua_igual(self):
        os.makedirs(self.app, exist_ok=True)
        wr(os.path.join(self.app, "app.log"), b"x" * 200_001)
        self.C.trace("novo")
        self.assertTrue(os.path.exists(os.path.join(self.app, "app.log.old")))
        self.assertIn("novo", rd(os.path.join(self.app, "app.log"), "r"))
        with mock.patch("builtins.print") as pr:
            self.C.log("do watch")
        self.assertIn("do watch", rd(os.path.join(self.app, "watch.log"), "r"))
        pr.assert_called_once()                                          # o log do watch ainda imprime

    def test_clean_problem_tira_data_erro_e_tentativas(self):
        ma = self._ma()
        sujo = ("2026-12-12 08:30:59   erro: RuntimeError: O fone está pareado, mas desconectado do Windows.\n"
                "2026-12-12 08:30:59   tentativa 3/3 sem sucesso\n")
        self.assertEqual(ma.clean_problem(sujo), "O fone está pareado, mas desconectado do Windows.")
        self.assertEqual(ma.clean_problem("Erro: Nenhum N55/Flowbuds pareado."), "Nenhum N55/Flowbuds pareado.")
        self.assertEqual(ma.clean_problem(""), "")

    def test_fone_desconectado_nao_repete_tentativas(self):
        S = importlib.import_module("haylou_session")
        cmds, chamadas = sys.modules["haylou_commands"], []

        class Fora:
            sock = None
            def close(s): pass
            async def request(s, op, payload, timeout=3.0):
                chamadas.append(op); raise S.NotConnected("O fone está pareado, mas desconectado do Windows.")

        with mock.patch.object(cmds, "log", lambda *a: None), mock.patch.object(cmds.asyncio, "sleep", side_effect=AssertionError("esperou")):
            ok = asyncio.run(cmds.ensure_game_mode(Fora(), True, attempts=3, wait=3.0))
        self.assertFalse(ok)
        self.assertEqual(len(chamadas), 1)                              # uma tentativa, sem espera de 3 s

    def test_aviso_de_sem_elo_cabe_em_console_baixo(self):
        ma, m = self._desconectado()
        m.problem = "O fone está pareado, mas desconectado do Windows. Tire-o da case ou ligue-o."
        m.message = m.no_link_message("Não consegui ligar o modo jogo.")
        for lines in (20, 18, 24):
            quadro = "\n".join(m.render(78, lines))
            self.assertIn("desconectado do Windows", quadro, lines)       # o motivo não fica escondido
            self.assertIn("tentar de novo", quadro, lines)
            self.assertLessEqual(len(m.render(78, lines)), lines)

    def _pareado_mas_fora(self):
        """Menu com um fone que o Windows diz estar pareado mas desconectado; `fone.conectado = True` o liga."""
        import types
        ma, out = self._ma(), io.StringIO()
        fone = types.SimpleNamespace(sock=None, unplugged=True, conectado=False, step=lambda t: None)
        fone.close = lambda: setattr(fone, "sock", None)

        async def read_config(sess, cfg_id):
            if not sess.conectado:
                raise RuntimeError("O fone está pareado, mas desconectado do Windows. Tire-o da case ou ligue-o.")
            sess.sock, sess.unplugged = object(), False
            return None
        app = types.SimpleNamespace(
            ATTRS={}, CFG_ANC_LEVEL=1, CFG_SLEEP=2, CFG_GESTURE=3, ANC_LEVELS={}, ONOFF={}, TAPS={}, GESTURES={},
            name_of=lambda table, v: str(v), read_config=read_config,
            load_config=lambda: {"auto_on": False, "auto_on_delay": 3.0, "menu": True})
        m = ma.Menu(app, fone, keys=lambda: "", out=out); m.color = False
        return ma, m, fone

    def test_pareado_mas_desconectado_oferece_tentar_novamente(self):
        ma, m, fone = self._pareado_mas_fora()
        asyncio.run(m.loading(m.startup(False, 0)))
        self.assertFalse(m.offer)                                       # só abre depois de quem chamou pedir
        m.open_offer()
        self.assertTrue(m.offer)
        self.assertIn("desconectado do Windows", m.message)             # o motivo continua à vista
        self.assertIn("escolha Tentar novamente", m.message)            # e o que fazer
        for lines in (18, 24, 30):
            quadro = "\n".join(m.render(78, lines))
            self.assertIn("FONE DESCONECTADO", quadro, lines)
            self.assertIn("> Tentar novamente", quadro, lines)          # a escolha já nasce marcada
            self.assertIn("Seguir sem o fone", quadro, lines)
            self.assertIn("R: tentar de novo", quadro, lines)
            self.assertLessEqual(len(m.render(78, lines)), lines)
        m.color = True
        self.assertTrue(m.render(78, 24))                               # colorido também desenha

    def test_tentar_novamente_ainda_fora_continua_oferecendo(self):
        ma, m, fone = self._pareado_mas_fora()
        asyncio.run(m.loading(m.startup(False, 0))); m.open_offer()
        self.assertEqual(asyncio.run(m.handle("enter")), "")            # Enter na primeira escolha
        self.assertTrue(m.offer)
        self.assertIn("Ainda sem conexão.", m.message)
        self.assertIn("escolha Tentar novamente", m.message)
        self.assertFalse(m.booting)

    def test_tentar_novamente_conecta_e_fecha_a_oferta(self):
        ma, m, fone = self._pareado_mas_fora()
        asyncio.run(m.loading(m.startup(False, 0))); m.open_offer()
        fone.conectado = True                                           # o usuário tirou o fone da case
        asyncio.run(m.handle("retry"))                                  # atalho R
        self.assertFalse(m.offer)
        self.assertEqual(m.link, "OK")
        self.assertNotIn("Tentar novamente", m.message)

    def test_seguir_sem_o_fone_fecha_a_oferta_e_q_ainda_sai(self):
        ma, m, fone = self._pareado_mas_fora()
        asyncio.run(m.loading(m.startup(False, 0))); m.open_offer()
        asyncio.run(m.handle("down"))
        self.assertEqual(m.offer_i, 1)
        asyncio.run(m.handle("enter"))
        self.assertFalse(m.offer)
        self.assertIn("Segui sem o fone", m.message)
        self.assertIn("Reconectar", m.message)
        m.offer = True
        self.assertEqual(asyncio.run(m.handle("quit")), "quit")
        asyncio.run(m.handle("esc"))                                    # Esc também segue sem o fone
        self.assertFalse(m.offer)

    def test_outras_falhas_de_elo_nao_abrem_a_oferta(self):
        ma, m = self._desconectado()                                    # "Nenhum N55/Flowbuds pareado": não é desconexão
        asyncio.run(m.loading(m.startup(False, 0))); m.open_offer()
        self.assertFalse(m.offer)
        self.assertIn("tentar de novo", m.message)

    def test_sessao_marca_pareado_mas_desconectado_para_o_menu(self):
        import types
        S = importlib.import_module("haylou_session")
        estado = types.SimpleNamespace(CONNECTED=1, DISCONNECTED=0)
        mods = {n: types.ModuleType(n) for n in ("winrt", "winrt.windows", "winrt.windows.devices",
                                                 "winrt.windows.devices.bluetooth")}
        mods["winrt.windows.devices.bluetooth"].BluetoothConnectionStatus = estado
        with mock.patch.dict(sys.modules, mods):
            sess = S.Session()
            self.assertFalse(sess.unplugged)
            sess.dev = types.SimpleNamespace(connection_status=0)
            with self.assertRaises(S.NotConnected):
                sess._require_connected()
            self.assertTrue(sess.unplugged)

    def test_quiet_desiste_de_fone_mudo_e_captura_stderr(self):
        import asyncio
        ma, m, out = self._menu()
        fechou = []; m.sess.close = lambda: fechou.append(1)
        async def mudo(): await asyncio.sleep(5)
        async def barulhento():
            print("fora", file=sys.stderr); print("dentro"); return 7
        r, txt = asyncio.run(m.quiet(mudo(), 0.05))
        self.assertIsNone(r); self.assertIn("Tempo esgotado", txt); self.assertEqual(fechou, [1])
        with mock.patch("sys.stderr", io.StringIO()) as err:
            r, txt = asyncio.run(m.quiet(barulhento()))
        self.assertEqual(r, 7); self.assertIn("fora", txt); self.assertEqual(err.getvalue(), "")

    def test_refresh_sem_elo_consulta_uma_vez_so(self):
        import asyncio
        ma, m, out = self._menu()
        chamadas = []
        async def rv(*a, **k): chamadas.append("values"); return None
        async def rc(*a, **k): chamadas.append("config"); return None
        with mock.patch.object(self.cmds, "read_values", rv), mock.patch.object(self.cmds, "read_config", rc):
            asyncio.run(m.refresh(["anc", "nivel", "sono"]))
        self.assertEqual(chamadas, ["values"])                  # a 1ª tentativa falhou: as outras nem esperam
        self.assertIn("auto", m.values)                          # o que é local continua aparecendo

    def test_teclas_acumuladas_em_operacao_lenta_sao_descartadas(self):
        import asyncio
        for demora, esperado in ((0.45, 1), (0.0, 0)):
            ma, m, out = self._menu(["down", "quit"])
            async def sem_refresh(keys): pass
            m.refresh = sem_refresh
            flushes = []; m.flush = lambda: flushes.append(1)
            async def lento(key, _d=demora, _o=m.handle):
                await asyncio.sleep(_d); return await _o(key)
            m.handle = lento
            with mock.patch.object(ma.shutil, "get_terminal_size", lambda *a: os.terminal_size((80, 30))):
                asyncio.run(m.run())
            self.assertEqual(len(flushes), esperado, demora)

    def test_janela_redimensionada_redesenha_sem_esperar_tecla(self):
        import asyncio, time
        ma, m, out = self._menu()
        def tecla_lenta():
            time.sleep(0.8); return "quit"
        m.keys = tecla_lenta; m.size = (80, 30)
        desenhos = []; m.draw = lambda: desenhos.append(1)
        with mock.patch.object(ma.shutil, "get_terminal_size", lambda *a: os.terminal_size((100, 40))):
            tecla = asyncio.run(m._next_key())
        self.assertEqual(tecla, "quit"); self.assertGreaterEqual(len(desenhos), 1)

    def test_esc_na_lista_de_categorias_nao_diz_voltando(self):
        import asyncio
        ma, m, out = self._menu()
        m.depth = 0; m.message = "antes"
        asyncio.run(m.handle("esc"))
        self.assertEqual((m.depth, m.message), (0, "antes"))
        m.depth = 1; asyncio.run(m.handle("esc"))
        self.assertEqual(m.depth, 0); self.assertNotIn("Voltando", m.message)

    def test_stop_watch_nao_casa_instalador_numa_pasta_com_watch_no_nome(self):
        padroes = re.findall(r"-match '([^']+)'", self.boot.STOP_WATCH_PS)
        self.assertEqual(len(padroes), 2)                        # pythonw e exe: os dois filtros
        self.assertNotIn("-like '* watch*'", self.boot.STOP_WATCH_PS)
        for padrao in padroes:
            self.assertIsNone(re.search(padrao, r'"C:\Users\x\my watch dir\HaylouN55.exe" --install'))
            self.assertTrue(re.search(padrao, r'"C:\Users\x\HaylouN55.exe" watch'))
            self.assertTrue(re.search(padrao, r'"C:\py\pythonw.exe" "C:\x\haylou-windows.py" watch '))

    def test_requirements_fixa_todas_as_versoes(self):
        linhas = [l for l in rd(os.path.join(ROOT, "requirements.txt"), "r").splitlines() if l.strip()]
        self.assertTrue(linhas and all(re.fullmatch(r"winrt-[\w.]+==\d+\.\d+\.\d+", l.strip()) for l in linhas), linhas)


class EqTestExperimental(Base):
    """eqtest (op 0xD1, P-38): só bytes e regras de segurança; nada disto prova o que o fone faz."""

    def setUp(self):
        super().setUp()
        import types
        self.P, self.cmds = sys.modules["haylou_protocol"], sys.modules["haylou_commands"]
        self.enviados = []

        class Sess:
            async def request(s, op, payload, timeout=3.0):
                self.enviados.append((op, payload))
                return types.SimpleNamespace(seq=0, payload=b"")
        self.sess = Sess()

    def roda(self, args, confirm=None):
        buf = io.StringIO()
        with contextlib_redirect(buf):
            asyncio.run(self.cmds.cmd_eqtest(self.sess, args, confirm=confirm))
        return buf.getvalue()

    def test_bytes_da_banda_batem_com_o_app(self):
        # ganho 3, 1000 Hz (03 E8), Q 1,00 -> 100 (00 64): 6 bytes por banda, sem contagem na frente
        self.assertEqual(self.P.eq_curve_payload([(3, 1000, 100)]), bytes.fromhex("0003 03E8 0064"))
        self.assertEqual(len(self.P.eq_curve_payload([(1, 31, 100), (2, 62, 70)])), 12)
        self.assertEqual(self.P.build_frame(self.P.OP_EQ_CURVE, self.P.eq_curve_payload([(3, 1000, 100)]), 0),
                         bytes.fromhex("AABBCC C0 D1 0007 00 0003 03E8 0064 DDEEFF"))

    def test_negativo_e_recusado_no_protocolo(self):
        with self.assertRaises(OverflowError):
            self.P.eq_curve_payload([(-1, 1000, 100)])

    def test_padrao_e_simulacao_e_nada_sai(self):
        out = self.roda(["3", "1000", "1"])
        self.assertIn("Simulação", out)
        self.assertIn("00 03 03 E8 00 64", out)
        self.assertEqual(self.enviados, [])

    def test_teto_comeca_em_3_e_so_sobe_por_comando(self):
        self.assertIn("fora de 0 a 3", self.roda(["4", "1000", "1"]))
        self.assertNotIn("fora de", self.roda(["3", "1000", "1"]))
        self.assertIn("Teto de ganho desta sessão: 6", self.roda(["teto", "6"]))
        self.assertNotIn("fora de", self.roda(["6", "1000", "1"]))
        self.assertIn("Uso: eqtest teto", self.roda(["teto", "13"]))      # acima do limite do app
        self.assertIn("Uso: eqtest teto", self.roda(["teto", "-1"]))
        self.assertEqual(self.cmds.EQ_TESTE["teto"], 6)                   # a recusa não alterou o teto

    def test_entradas_invalidas_nao_geram_bytes(self):
        for args, trecho in ((["-1", "1000", "1"], "fora de 0"), (["1", "10", "1"], "freq"),
                             (["1", "30000", "1"], "freq"), (["1", "1000", "20"], "q "),
                             (["1", "1000", "0"], "q "), (["1", "1000"], "3 valores"),
                             (["a", "1000", "1"], "números"), (["1,5", "1000", "1"], "inteiros")):
            out = self.roda(args)
            self.assertIn(trecho, out, args)
            self.assertNotIn("banda 1:", out, args)                           # recusou antes de montar bytes
        self.assertEqual(self.enviados, [])
        bandas = [("1", "1000", "1")] * 11
        self.assertIn("No máximo 10", self.roda([x for b in bandas for x in b]))

    def test_q_com_virgula_vira_q_vezes_100(self):
        bands, erro = self.cmds.parse_eq_bands(["2", "500", "0,7"], 3)
        self.assertIsNone(erro)
        self.assertEqual(bands, [(2, 500, 70)])

    def test_enviar_sem_confirmacao_nao_envia(self):
        self.assertIn("Cancelado", self.roda(["3", "1000", "1", "enviar"]))           # sem confirm
        async def nao(_): return False
        self.assertIn("Cancelado", self.roda(["3", "1000", "1", "enviar"], confirm=nao))
        self.assertEqual(self.enviados, [])

    def test_enviar_confirmado_envia_uma_vez_o_op_d1(self):
        perguntas = []
        async def sim(q): perguntas.append(q); return True
        out = self.roda(["3", "1000", "1", "enviar"], confirm=sim)
        self.assertEqual(self.enviados, [(0xD1, bytes.fromhex("0003 03E8 0064"))])
        self.assertEqual(len(perguntas), 1)
        self.assertIn("não prova", out)                                               # não afirma sucesso do som

    def test_reset_manda_o_preset_padrao_e_nao_a_curva(self):
        chamadas = []
        async def falso(sess, name, args): chamadas.append((name, args))
        with mock.patch.object(self.cmds, "cmd_attr", falso):
            self.roda(["reset"])
        self.assertEqual(chamadas, [("eq", ["padrao"])])
        self.assertEqual(self.enviados, [])

    def test_console_liga_o_comando_e_a_confirmacao(self):
        perguntas = []
        async def sim(q): perguntas.append(q); return True
        buf = io.StringIO()
        with mock.patch.object(self.entry, "confirmar", sim), contextlib_redirect(buf):
            asyncio.run(self.entry.handle(self.sess, "eqtest 3 1000 1 enviar"))
        self.assertEqual(len(self.enviados), 1)
        self.assertEqual(len(perguntas), 1)
        with contextlib_redirect(buf):
            asyncio.run(self.entry.handle(self.sess, "eqtest 3 1000 1"))              # sem 'enviar'
        self.assertEqual(len(self.enviados), 1)

    def test_confirmar_sem_console_conta_como_nao(self):
        async def eof(*a): raise EOFError
        with mock.patch.object(self.entry, "run_daemon", eof), contextlib_redirect(io.StringIO()):
            self.assertFalse(asyncio.run(self.entry.confirmar("Enviar?")))
        async def resp(*a): return " SIM "
        with mock.patch.object(self.entry, "run_daemon", resp):
            self.assertTrue(asyncio.run(self.entry.confirmar("Enviar?")))
        async def talvez(*a): return "talvez"
        with mock.patch.object(self.entry, "run_daemon", talvez):
            self.assertFalse(asyncio.run(self.entry.confirmar("Enviar?")))


class TestNadaNoRepositorio(unittest.TestCase):
    """Build e execução não podem gravar nada no repositório (ele pode estar no OneDrive)."""
    REPO = os.path.dirname(ROOT)

    def test_build_grava_tudo_no_localappdata(self):
        bat = rd(os.path.join(self.REPO, "scripts", "build_exe.bat"), "r")
        for antigo in (".build-venv", ".build-work", "--distpath dist"):
            self.assertNotIn(antigo, bat)
        self.assertIn(r'set "BUILD=%LOCALAPPDATA%\haylou-windows\build"', bat)
        for var in ("PIP_CACHE_DIR", "PYINSTALLER_CONFIG_DIR"):
            self.assertIn(f'set "{var}=%BUILD%', bat)
        self.assertIn("PYTHONDONTWRITEBYTECODE=1", bat)
        self.assertIn("-m pip --version", bat)  # venv quebrado é detectado e recriado

    def test_rodar_nao_cria_pycache(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(sys, "dont_write_bytecode", False), \
                mock.patch.object(sys, "pycache_prefix", tmp):  # o que escapar vai para tmp
            fresh(tmp)
            self.assertTrue(sys.dont_write_bytecode)


class TestFluxoBuildRelease(unittest.TestCase):
    """Build sem instalar e Release em rascunho: só texto dos arquivos; nada disto roda aqui (P-33, P-34)."""
    REPO = os.path.dirname(ROOT)

    def test_noinstall_pula_a_reinstalacao_e_o_workflow_usa_ele(self):
        bat = rd(os.path.join(self.REPO, "scripts", "build_exe.bat"), "r")
        self.assertLess(bat.index('if /i "%~1"=="noinstall" goto :fim'), bat.index("--reinstall"))
        self.assertLess(bat.index("if defined CI goto :fim"), bat.index("--reinstall"))
        self.assertIn("python -c", bat)  # sem o launcher `py`, aceita o python do PATH
        yml = rd(os.path.join(self.REPO, ".github", "workflows", "build-exe.yml"), "r")
        self.assertIn("scripts\\build_exe.bat noinstall", yml)
        self.assertIn('tags: ["v*"]', yml)
        self.assertIn("gh release create", yml)
        self.assertIn("--draft", yml)               # nunca publica sozinho
        self.assertIn("contents: write", yml)       # a Release precisa; nada além disso
        self.assertIn("VERSION", yml)               # a tag tem de bater com a versão do programa

    def test_arquivos_do_repositorio_estao_limpos(self):
        bat = rd(os.path.join(self.REPO, "scripts", "build_exe.bat"))
        self.assertNotIn(b"\n", bat.replace(b"\r\n", b""))   # .bat com LF puro pode errar nos rótulos
        attrs = rd(os.path.join(self.REPO, ".gitattributes"), "r")
        self.assertIn("*.bat text eol=crlf", attrs)
        ign = rd(os.path.join(self.REPO, ".gitignore"), "r").split()
        for aposentado in (".build-venv/", ".build-work/", "dist/"):   # D-12: o build não grava no repositório
            self.assertNotIn(aposentado, ign)
        for item in ("__pycache__/", "*.exe", "*.apk"):                # RULES §2: nada do app nem binário
            self.assertIn(item, ign)
        self.assertRegex(self.boot_version(), r"\d+\.\d+\.\d+")

    @staticmethod
    def boot_version():
        return re.search(r'VERSION = "([^"]+)"', rd(os.path.join(ROOT, "haylou_config.py"), "r")).group(1)


if __name__ == "__main__":
    unittest.main(verbosity=1)
