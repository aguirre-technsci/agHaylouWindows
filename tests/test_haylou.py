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


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.here = os.path.join(self.tmp, "OneDrive", "proj")
        os.makedirs(self.here)
        self.boot, self.C, self.entry = fresh(os.path.join(self.tmp, "Local"))
        self.app = self.C.APP_DIR
        self.files = {n: ("# " + n + "\n").encode() for n in self.boot.APP_FILES}
        for n, b in self.files.items():
            wr(os.path.join(self.here, n), b)
        wr(os.path.join(self.here, "outro.py"), "# nao meu\n")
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


class Instalacao(Base):
    def test_primeira_execucao_move_e_cria_atalho(self):
        self.assertEqual(self.run_setup(["s"]), 0)
        for n, b in self.files.items():
            self.assertEqual(rd(os.path.join(self.app, n)), b)
            self.assertFalse(os.path.exists(os.path.join(self.here, n)))
        self.assertTrue(os.path.exists(os.path.join(self.here, "outro.py")))
        self.assertEqual(self.cfg()["setup"], "done")
        t = self.ps_text()
        self.assertIn("GetFolderPath('Desktop')", t)
        self.assertIn(os.path.join(self.app, "haylou-windows.py"), t)
        self.assertEqual(self.calls[0][1]["env"]["HAYLOU_BOOT"], "1")

    def test_nao_repete(self):
        self.run_setup(["s"]); self.boot.HERE = self.app; self.ps.clear()
        def boom(*a): raise AssertionError("perguntou de novo")
        with mock.patch.object(self.boot, "interactive", lambda: True), mock.patch("builtins.input", boom):
            self.assertIsNone(self.boot.first_run_setup())
        self.assertEqual(self.ps, [])

    def test_recusar(self):
        self.assertIsNone(self.run_setup(["n"]))
        self.assertEqual(self.cfg()["setup"], "declined")
        self.assertTrue(os.path.exists(os.path.join(self.here, "menu_ascii.py")))
        self.assertIsNone(self.run_setup([]))          # não pergunta de novo
        self.assertEqual(self.run_setup(["s"], force=True), 0)   # --install
        self.assertEqual(self.cfg()["setup"], "done")

    def test_sem_console_nao_pergunta(self):
        self.assertIsNone(self.run_setup([], tty=False))
        self.assertFalse(os.path.exists(os.path.join(self.app, "config.json")))

    def test_atalho_falha_mas_marca_done(self):
        self.run_setup(["s"], ps_rc=1)
        self.assertEqual(self.cfg()["setup"], "done")

    def test_arquivo_faltando_adia(self):
        os.remove(os.path.join(self.here, "haylou_session.py"))
        self.assertIsNone(self.run_setup(["s"]))
        self.assertFalse(os.path.exists(os.path.join(self.app, "config.json")))

    def test_versao_nova_pergunta_atualizar(self):
        self.run_setup(["s"])
        for n, b in self.files.items():
            wr(os.path.join(self.here, n), b + (b"# v2\n" if n == "haylou_session.py" else b""))
        self.assertEqual(self.run_setup(["s"]), 0)
        self.assertEqual(rd(os.path.join(self.app, "haylou_session.py")), self.files["haylou_session.py"] + b"# v2\n")

    def test_repo_git_copia_e_mantem(self):
        os.makedirs(os.path.join(self.here, ".git"))
        self.assertEqual(self.run_setup(["s"]), 0)
        for n in self.files:
            self.assertTrue(os.path.exists(os.path.join(self.here, n)))
            self.assertTrue(os.path.exists(os.path.join(self.app, n)))

    def test_atualizacao_apaga_menu_rpg_antigo(self):
        os.makedirs(self.app); wr(os.path.join(self.app, "menu_rpg.py"), "")
        self.run_setup(["s"])
        self.assertFalse(os.path.exists(os.path.join(self.app, "menu_rpg.py")))

    def test_apostrofo_no_caminho(self):
        with mock.patch.object(self.boot, "_powershell", lambda s: self.ps.append(base64.b64encode(s.encode("utf-16-le"))) or 0):
            self.boot._create_shortcut("C:\\a\\python.exe", "C:\\O'Neil\\x.py", "C:\\O'Neil")
        self.assertIn("C:\\O''Neil\\x.py", self.ps_text())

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
        self.assertEqual([n for n in sorted(nomes) if not hasattr(self.entry, n)], [])

    def test_repo_detectado_com_git_na_pasta_acima(self):   # layout src/: .git fica na raiz
        os.makedirs(os.path.join(self.tmp, "repo", ".git")); src = os.path.join(self.tmp, "repo", "src"); os.makedirs(src)
        self.boot.HERE = src
        self.assertTrue(self.boot._is_repo())
        self.boot.HERE = self.here
        self.assertFalse(self.boot._is_repo())

    def test_app_files_acompanha_os_arquivos_do_repo(self):
        no_repo = {f for f in os.listdir(ROOT) if f.endswith(".py") and not f.startswith("test_")}
        no_repo.add("requirements.txt")
        self.assertEqual(set(self.boot.APP_FILES), no_repo)

    def test_protocolo_bate_com_os_bytes_validados_no_fone(self):
        p = importlib.import_module("haylou_protocol")
        self.assertEqual(p.build_frame(8, p.game_mode_payload(True), 0), bytes.fromhex("AABBCCC0080004000205" "01DDEEFF"))
        self.assertEqual(p.build_frame(9, p.status_payload(), 1), bytes.fromhex("AABBCCC009000501000008" "00DDEEFF"))
        fr, rest = p.parse_frames(bytes.fromhex("AABBCC000900050001020B01DDEEFF"))
        self.assertTrue(p.decode_game_mode(fr[0]) and rest == b"")


class PipFixo(Base):
    def test_venv_novo_fixa_pip_e_desliga_checagem(self):
        b, cmds = self.boot, []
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
        t = self.boot.vbs_text("C:\\Py Dir\\pythonw.exe", "C:\\App\\haylou-windows.py")
        self.assertIn('sh.Run """C:\\Py Dir\\pythonw.exe"" ""C:\\App\\haylou-windows.py"" watch", 0, False', t)
        self.assertTrue(t.endswith("\r\n"))

    def test_install_task_cria_vbs_utf16_e_tarefa(self):
        b = self.boot
        pydir = os.path.join(self.tmp, "venv", "Scripts"); os.makedirs(pydir); wr(os.path.join(pydir, "pythonw.exe"), "")
        os.makedirs(self.app); wr(os.path.join(self.app, "haylou-windows.py"), "")
        with mock.patch.object(b, "_powershell", self._fake_ps()), mock.patch.object(b.sys, "executable", os.path.join(pydir, "python.exe")):
            self.assertTrue(b.install_task())
        vbs = os.path.join(self.app, "watch.vbs")
        self.assertTrue(rd(vbs).startswith((b"\xff\xfe", b"\xfe\xff")))          # BOM UTF-16
        with open(vbs, encoding="utf-16", newline="") as fh:
            vbs_lido = fh.read()
        self.assertEqual(vbs_lido,
                         b.vbs_text(os.path.join(pydir, "pythonw.exe"), os.path.join(self.app, "haylou-windows.py")))
        t = self.ps_text()
        for trecho in ("wscript.exe", "//B //Nologo", b.TASK_NAME, "AtLogOn", "ExecutionTimeLimit", "Register-ScheduledTask", "pythonw.exe"):
            self.assertIn(trecho, t)

    def test_install_task_exige_instalacao(self):
        with mock.patch.object(self.boot, "_powershell", self._fake_ps()):
            self.assertFalse(self.boot.install_task())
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
        self.assertEqual(self.conteudo(), ["HaylouN55.exe", "build", "config.json", "watch.vbs"])  # vbs: da tarefa recriada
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

    def test_falha_ao_apagar_deixa_o_config_guardado(self):
        self.instalado(); guardado = os.path.join(self.tmp, "stage"); os.makedirs(guardado)
        with mock.patch.object(self.boot.tempfile, "mkdtemp", lambda **k: guardado), \
             mock.patch.object(self.boot, "_wipe", lambda app: [("venv", OSError("em uso"))]):
            self.assertFalse(self.roda())
        self.assertEqual(json.loads(rd(os.path.join(guardado, "config.json"), "r")), self.CFG)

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
        e, visto = self.entry, []
        with mock.patch.object(sys, "argv", [self.exe, "--reinstall"]), \
             mock.patch.object(e.boot, "reinstall", lambda: visto.append("reinstall") or True), \
             mock.patch.object(e.boot, "first_run_setup", side_effect=AssertionError("abriu o assistente")):
            with self.assertRaises(SystemExit) as cm:
                e.main()
        self.assertEqual((visto, cm.exception.code), (["reinstall"], 0))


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

        with mock.patch.object(e, "log", lambda *a: None):
            ok = asyncio.run(e.ensure_game_mode(Mudo(), True, attempts=2, wait=0))
        self.assertFalse(ok)
        self.assertNotIn(e.OP_SET_DEVICE_INFO, enviados)           # só consultas, nenhum "ligar" às cegas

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


if __name__ == "__main__":
    unittest.main(verbosity=1)
