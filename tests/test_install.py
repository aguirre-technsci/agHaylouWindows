"""Testes offline da instalação na 1ª execução (sem Windows, sem fone).
Rodar: python3 test_install.py   (na pasta onde está o haylou-windows.py)"""
import warnings; warnings.simplefilter("ignore", ResourceWarning)
import base64, importlib.util, json, os, sys, tempfile, unittest
from unittest import mock

SRC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src", "haylou-windows.py")
FILES = {"haylou-windows.py": b"# main\n", "menu_ascii.py": b"# menu\n", "requirements.txt": b"winrt-runtime\n"}


def load(app_dir, here):
    os.environ["LOCALAPPDATA"] = os.path.dirname(app_dir)
    spec = importlib.util.spec_from_file_location("hw", SRC)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    m.APP_DIR, m.HERE = app_dir, here
    return m


class T(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.here = os.path.join(self.tmp, "OneDrive", "proj")
        self.lad = os.path.join(self.tmp, "Local")
        self.app = os.path.join(self.lad, "haylou-windows")
        os.makedirs(self.here)
        for n, b in FILES.items():
            open(os.path.join(self.here, n), "wb").write(b)
        open(os.path.join(self.here, "outro.py"), "w").write("# nao meu\n")
        self.m = load(self.app, self.here)
        self.m.sys.argv = ["haylou-windows.py"]
        self.ps = []
        self.calls = []

    def run_setup(self, answers, force=False, tty=True, ps_rc=0):
        it = iter(answers)
        def fake_run(cmd, **kw):
            self.ps.append(cmd)
            return mock.Mock(returncode=ps_rc)
        def fake_call(cmd, **kw):
            self.calls.append((cmd, kw))
            return 0
        with mock.patch.object(self.m, "_interactive", lambda: tty), \
             mock.patch("builtins.input", lambda *a: next(it)), \
             mock.patch.object(self.m.subprocess, "run", fake_run), \
             mock.patch.object(self.m.subprocess, "call", fake_call):
            try:
                self.m.first_run_setup(force)
                return None
            except SystemExit as e:
                return e.code

    def cfg(self):
        return json.load(open(os.path.join(self.app, "config.json")))

    def test_primeira_execucao_move_e_cria_atalho(self):
        code = self.run_setup(["s"])
        self.assertEqual(code, 0)                                   # relançou da pasta instalada
        for n, b in FILES.items():
            self.assertEqual(open(os.path.join(self.app, n), "rb").read(), b)
            self.assertFalse(os.path.exists(os.path.join(self.here, n)))   # moveu
        self.assertTrue(os.path.exists(os.path.join(self.here, "outro.py")))  # não tocou em outro .py
        self.assertEqual(self.cfg()["setup"], "done")
        self.assertEqual(len(self.ps), 1)
        script = base64.b64decode(self.ps[0][-1]).decode("utf-16-le")
        self.assertIn("GetFolderPath('Desktop')", script)
        self.assertIn(os.path.join(self.app, "haylou-windows.py"), script)
        self.assertIn("--atalho", script)
        cmd, kw = self.calls[0]
        self.assertEqual(cmd[1], os.path.join(self.app, "haylou-windows.py"))
        self.assertEqual(kw["env"]["HAYLOU_BOOT"], "1")

    def test_nao_repete_depois_de_feito(self):
        self.run_setup(["s"])
        for n, b in FILES.items():   # roda de dentro da pasta instalada
            pass
        self.m.HERE = self.app
        self.ps.clear()
        def boom(*a): raise AssertionError("não devia perguntar")
        with mock.patch.object(self.m, "_interactive", lambda: True), mock.patch("builtins.input", boom):
            self.assertIsNone(self.m.first_run_setup())
        self.assertEqual(self.ps, [])

    def test_recusar_grava_declined_e_nao_mexe(self):
        self.assertIsNone(self.run_setup(["n"]))
        self.assertEqual(self.cfg()["setup"], "declined")
        self.assertTrue(os.path.exists(os.path.join(self.here, "menu_ascii.py")))
        self.assertEqual(self.ps, [])
        def boom(*a): raise AssertionError("perguntou de novo")
        with mock.patch.object(self.m, "_interactive", lambda: True), mock.patch("builtins.input", boom):
            self.m.first_run_setup()

    def test_force_depois_de_recusar(self):
        self.run_setup(["n"])
        self.assertEqual(self.run_setup(["s"], force=True), 0)
        self.assertEqual(self.cfg()["setup"], "done")

    def test_sem_console_nao_pergunta(self):   # pythonw / Agendador
        def boom(*a): raise AssertionError("input sem console")
        with mock.patch.object(self.m, "_interactive", lambda: False), mock.patch("builtins.input", boom):
            self.assertIsNone(self.m.first_run_setup())
        self.assertFalse(os.path.exists(os.path.join(self.app, "config.json")))

    def test_atalho_falha_mas_marca_done(self):
        self.run_setup(["s"], ps_rc=1)
        self.assertEqual(self.cfg()["setup"], "done")

    def test_arquivo_faltando_adia(self):
        os.remove(os.path.join(self.here, "menu_ascii.py"))
        self.assertIsNone(self.run_setup(["s"]))
        self.assertFalse(os.path.exists(os.path.join(self.app, "config.json")))

    def test_versao_nova_pergunta_atualizar(self):
        self.run_setup(["s"])
        for n, b in FILES.items():   # nova cópia baixada, com main diferente
            open(os.path.join(self.here, n), "wb").write(b + b"# v2\n" if n == "haylou-windows.py" else b)
        self.assertEqual(self.run_setup(["s"]), 0)
        self.assertEqual(open(os.path.join(self.app, "haylou-windows.py"), "rb").read(), FILES["haylou-windows.py"] + b"# v2\n")
        self.assertFalse(os.path.exists(os.path.join(self.here, "haylou-windows.py")))

    def test_cmd_config_preserva_setup(self):
        self.m._set_setup("done")
        self.m.cmd_config(["auto", "on"])
        c = self.cfg()
        self.assertEqual((c["setup"], c["auto_on"]), ("done", True))

    def test_config_quebrado_ou_valor_invalido(self):
        os.makedirs(self.app)
        for txt in ("{quebrado", '{"setup": "banana"}', "[]"):
            open(os.path.join(self.app, "config.json"), "w").write(txt)
            self.assertEqual(self.m.load_config()["setup"], "")

    def test_apostrofo_no_caminho(self):
        self.m.APP_DIR = os.path.join(self.tmp, "O'Neil")
        with mock.patch.object(self.m.subprocess, "run", lambda c, **k: self.ps.append(c) or mock.Mock(returncode=0)):
            self.m._create_shortcut("C:\\a\\python.exe", "C:\\O'Neil\\x.py", "C:\\O'Neil")
        self.assertIn("C:\\O''Neil\\x.py", base64.b64decode(self.ps[0][-1]).decode("utf-16-le"))

    def test_main_segura_janela_so_pelo_atalho(self):
        m = self.m
        with mock.patch.object(m, "ensure_python", lambda: sys.exit("sem python")), \
             mock.patch("builtins.input", lambda *a: "") as inp:
            m.sys.argv = ["x", "--atalho"]
            with self.assertRaises(SystemExit): m.main()
            m.sys.argv = ["x"]
            with self.assertRaises(SystemExit) as c: m.main()
            self.assertEqual(c.exception.code, "sem python")   # sem pausa fora do atalho


    # --- menu configurável, modo repositório e limpeza de nome antigo ---

    def test_repo_git_copia_e_mantem_originais(self):
        os.makedirs(os.path.join(self.here, ".git"))
        self.assertEqual(self.run_setup(["s"]), 0)
        for n, b in FILES.items():
            self.assertEqual(open(os.path.join(self.app, n), "rb").read(), b)
            self.assertTrue(os.path.exists(os.path.join(self.here, n)))   # repo intacto
        self.assertEqual(self.cfg()["setup"], "done")

    def test_atualizacao_apaga_menu_rpg_antigo(self):
        os.makedirs(self.app)
        open(os.path.join(self.app, "menu_rpg.py"), "w").close()
        self.run_setup(["s"])
        self.assertFalse(os.path.exists(os.path.join(self.app, "menu_rpg.py")))

    def test_config_menu_padrao_e_gravacao(self):
        self.assertFalse(self.m.load_config()["menu"])             # padrão: sem menu
        self.m.cmd_config(["menu", "on"])
        self.assertTrue(self.cfg()["menu"])
        self.m.cmd_config(["menu", "off"])
        self.assertFalse(self.cfg()["menu"])
        os.makedirs(self.app, exist_ok=True)
        open(os.path.join(self.app, "config.json"), "w").write('{"menu": "sim"}')
        self.assertFalse(self.m.load_config()["menu"])             # valor inválido -> padrão

    def _rota(self, args, menu_cfg=False):
        import asyncio
        m, visto = self.m, []
        if menu_cfg:
            m.save_config(dict(m.CONFIG_DEFAULTS, menu=True))
        async def fake_menu(sess, auto=False, delay=3.0):
            visto.append("menu"); return "console"
        async def fake_console(sess): visto.append("console")
        async def fake_handle(sess, line): visto.append("cmd:" + line); return True
        with mock.patch.object(m, "open_menu", fake_menu), mock.patch.object(m, "console", fake_console), \
             mock.patch.object(m, "handle", fake_handle):
            asyncio.run(m.main_async(args))
        return visto

    def test_roteamento_menu(self):
        self.assertEqual(self._rota([]), ["console"])                      # padrão: console
        self.assertEqual(self._rota(["menu"]), ["menu", "console"])
        self.assertEqual(self._rota(["--menu"]), ["menu", "console"])
        self.assertEqual(self._rota(["status"]), ["cmd:status"])
        self.assertEqual(self._rota(["console"]), ["console"])

    def test_roteamento_com_config_menu_on(self):
        self.assertEqual(self._rota([], menu_cfg=True), ["menu", "console"])
        self.assertEqual(self._rota(["--no-menu"], menu_cfg=True), ["console"])
        self.assertEqual(self._rota(["console"], menu_cfg=True), ["console"])

    def test_menu_ascii_desenha_item_novo(self):
        import io
        spec = importlib.util.spec_from_file_location("ma", os.path.join(os.path.dirname(SRC), "menu_ascii.py"))
        ma = importlib.util.module_from_spec(spec); spec.loader.exec_module(ma)
        out = io.StringIO()
        menu = ma.Menu(self.m, None, keys=lambda: "", out=out)
        menu.color = False
        menu.depth, menu.values = 1, {"menu": "off", "auto": "on", "delay": "3s"}
        menu.draw()
        self.assertIn("Abrir menu ao iniciar", out.getvalue())
        self.assertEqual(menu.choices_for("menu"), [("on", "on"), ("off", "off")])


if __name__ == "__main__":
    unittest.main(verbosity=2)
