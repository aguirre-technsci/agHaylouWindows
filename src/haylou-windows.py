"""
Console interativo do Haylou Flowbuds N55 no Windows 11 (modo jogo / baixa latência).

Baseado na engenharia reversa do app Haylou Sound v1.5.8 (modelo interno "T021").
Confirmado no aparelho: canal RFCOMM 0000FD3D-..., comando de ligar/desligar o modo jogo
e consulta de estado.

Uso:
    py haylou-windows.py              # abre o console (ou o menu, se "menu" estiver on no config)
    py haylou-windows.py menu         # abre o menu ASCII (setas; precisa do menu_ascii.py)
    py haylou-windows.py console      # console de comandos digitados
    py haylou-windows.py status       # executa um comando e sai
    py haylou-windows.py config       # mostra/altera a configuração (ex.: config auto on)
    py haylou-windows.py --auto       # auto-ligar ligado só nesta execução (--no-auto: desligado)
    py haylou-windows.py --menu       # menu só nesta execução (--no-menu: console)
    py haylou-windows.py watch        # fica rodando e liga o modo jogo toda vez que o fone conectar
    py haylou-windows.py --reset-venv # apaga o ambiente virtual e recria na próxima execução
    py haylou-windows.py --install    # refaz a instalação (move os arquivos e recria o atalho)
    py haylou-windows.py --uninstall  # remove tarefa, atalho e a pasta instalada (pergunta antes)
    HaylouN55.exe --reinstall         # (o build chama) apaga a pasta instalada, mantém o config.json e refaz o atalho
    py haylou-windows.py install-task # tarefa de logon que roda o watch SEM janela (via VBS)
    py haylou-windows.py remove-task  # remove essa tarefa e encerra o watch em segundo plano

Primeira execução: o script oferece instalar em %LOCALAPPDATA%\\haylou-windows (move o
haylou-windows.py, o menu_ascii.py e o requirements.txt para lá) e criar o atalho "Haylou N55"
na Área de Trabalho. O resultado fica no config.json ("setup": "done" ou "declined"), então a
pergunta não se repete.

Auto-ligar (DESATIVADO por padrão): com 'config auto on', ao abrir o console o script espera
alguns segundos (padrão 3) e liga o modo jogo sozinho; se já estiver ligado, não reenvia nada.
A configuração fica em %LOCALAPPDATA%\\haylou-windows\\config.json.

Na primeira execução o script escolhe sozinho um Python compatível (3.9 a 3.13), cria um
ambiente virtual e instala o requirements.txt nele. Nas seguintes só relança no venv.

Comandos no console (só o modo jogo foi testado no fone):
    gamemode on        liga o modo jogo (e confirma consultando o estado)
    gamemode off       desliga o modo jogo
    status             mostra se o modo jogo está LIGADO ou DESLIGADO
    scan               lê todas as opções do fone (não altera nada)
    bateria | info     bateria; nome, versão e VID/PID
    anc [normal|anc|transparencia|vento|auto]     sem valor, só consulta
    nivel [alto|medio|baixo|baixo3|baixo4]        nível do ANC
    eq [padrao|voz|rock|classico|pop|grave|supergrave|suave|externo|custom]
    desligar [30min|1h|3h|5h|nunca]               desligamento automático
    autoplay|sensor|antivento|antivazamento|espacial [on|off]
    ldac|dual|multiponto [on|off]                 podem reiniciar o fone
    cena [musica|esporte|filme]    luz [off|luz|ritmo]    sono [on|off]
    gesto [duplo|triplo|longo <esq> <dir>]        funções: assistente play anterior
                                                  proxima vol+ vol- anc jogo nada
    achar on|off [esq|dir|ambos]                  toca som alto no fone
    nome <novo nome>                              renomeia o fone
    list               lista os serviços RFCOMM do fone (diagnóstico)
    raw <hex>          envia bytes crus (frame completo) e mostra as respostas
    dry on|off|status  mostra os bytes do comando sem enviar
    reconnect          fecha e reabre a conexão com o fone
    watch              fica rodando e liga o modo jogo sempre que o fone conectar (Ctrl+C para parar)
    config             mostra a configuração; 'config auto on|off', 'config delay <seg>' e
                       'config menu on|off' (abrir o menu ASCII ao iniciar) alteram
    menu               abre o menu ASCII
    help               mostra esta ajuda
    exit | quit        sai

Dependências: ficam no requirements.txt (pacotes winrt-*), instalados automaticamente no venv.
Pasta do venv: %LOCALAPPDATA%\\haylou-windows\\venv (fora do OneDrive). Para mudar, defina a
variável de ambiente HAYLOU_VENV com outro caminho.

O fone precisa estar pareado e conectado ao Windows e FECHADO no app do celular.

Modo watch: o modo jogo NÃO persiste (volta a DESLIGADO ao guardar o fone na case), então o
`watch` religa a cada conexão. Log em %LOCALAPPDATA%\\haylou-windows\\watch.log. Para rodar sem
janela no logon, use o pythonw.exe do venv (veja a documentação do projeto).

Formato do frame (derivado do app; confirmado no aparelho):
    AA BB CC | TT | OP | LL LL | SN | payload | DD EE FF
    TT = C0 nos pedidos (00 nas respostas), LL LL = 1 + tamanho do payload (big-endian)
"""
import asyncio
import os
import sys
import traceback

sys.dont_write_bytecode = True  # antes dos imports locais: sem __pycache__ no repositório
import haylou_boot as boot
from haylou_config import config_path, load_config, log, save_config, single_instance
from haylou_protocol import (ATTRS, CFG_ANC_LEVEL, CFG_FIND, CFG_GESTURE, CFG_NAME, CFG_SLEEP,
                             GESTURES, ANC_LEVELS, ONOFF, OP_CONFIG_SET, OP_GET_DEVICE_INFO,
                             OP_GET_RUN_INFO, OP_SET_DEVICE_INFO, SIDES, TAPS, build_packet,
                             build_status_packet, config_payload, decode_game_mode,
                             game_mode_payload, hexs, name_of, set_attr_payload, status_payload)
from haylou_session import Session, find_device, read_attr, read_config, read_values, send_set


async def cmd_attr(sess, name: str, args):
    set_id, _, values, desc = ATTRS[name]
    if args:
        if args[0] not in values:
            print(f"Uso: {name} {'|'.join(values)}")
            return
        if not await send_set(sess, OP_SET_DEVICE_INFO, set_attr_payload(set_id, values[args[0]])):
            return
    v = await read_attr(sess, name)
    print(f"{desc}: {'sem resposta' if v is None else name_of(values, v)}")


async def cmd_scan(sess):
    """Só leitura: pergunta cada opção ao fone."""
    for name, (_, _, values, desc) in ATTRS.items():
        v = await read_attr(sess, name)
        print(f"  {name:14} {desc:36} {'-' if v is None else name_of(values, v)}")
        if sess.sock is None:
            break


async def cmd_battery(sess):
    items = await read_values(sess, OP_GET_DEVICE_INFO, (0x4 | 0x400).to_bytes(4, "big"))
    if not items:
        print("Sem resposta de bateria.")
        return
    for i, data in items:
        txt = []
        for label, b in zip(("esquerdo", "direito", "case") if len(data) > 1 else ("fone",), data):
            if b == 0xFF:
                txt.append(f"{label}: ausente")
            elif b & 0x7F <= 100:
                # bit 7 = carregando é suposição; por isso o '?'
                txt.append(f"{label}: {b & 0x7F}%" + (" (carregando?)" if b & 0x80 else ""))
            else:
                txt.append(f"{label}: ? ({b:02X})")
        print("  " + ", ".join(txt))


async def cmd_info(sess):
    items = await read_values(sess, OP_GET_DEVICE_INFO, (0x1 | 0x2 | 0x10).to_bytes(4, "big"))
    if not items:
        print("Sem resposta.")
        return
    labels = {0: "nome", 1: "versão", 4: "VID/PID"}
    for i, data in items:
        value = data.decode("utf-8", "replace") if i == 0 else hexs(data)
        print(f"  {labels.get(i, f'id {i}')}: {value}")


async def cmd_anc_level(sess, args):
    if args:
        if args[0] not in ANC_LEVELS:
            print(f"Uso: nivel {'|'.join(ANC_LEVELS)}")
            return
        data = bytes([1, ANC_LEVELS[args[0]]])
        if not await send_set(sess, OP_CONFIG_SET, config_payload(CFG_ANC_LEVEL, data)):
            return
    data = await read_config(sess, CFG_ANC_LEVEL)
    if data is None or len(data) < 2:
        print("Nível de ANC: sem resposta", "" if data is None else hexs(data))
    else:
        print("Nível de ANC:", name_of(ANC_LEVELS, data[1]))


async def cmd_gestures(sess, args):
    if args:
        if len(args) != 3 or args[0] not in TAPS or args[1] not in GESTURES or args[2] not in GESTURES:
            print(f"Uso: gesto <{'|'.join(TAPS)}> <esquerdo> <direito>")
            print(f"  funções: {', '.join(GESTURES)}")
            return
        data = bytes([TAPS[args[0]], GESTURES[args[1]], GESTURES[args[2]]])
        if not await send_set(sess, OP_CONFIG_SET, config_payload(CFG_GESTURE, data)):
            return
    data = await read_config(sess, CFG_GESTURE)
    if not data:
        print("Gestos: sem resposta.")
        return
    for i in range(0, len(data) - 2, 3):
        print(f"  toque {name_of(TAPS, data[i]):7} esquerdo={name_of(GESTURES, data[i + 1])}"
              f"  direito={name_of(GESTURES, data[i + 2])}")


async def cmd_find(sess, args):
    if not args or args[0] not in ONOFF or (args[1:] and args[1] not in SIDES):
        print("Uso: achar on|off [esq|dir|ambos]   (toca um som ALTO: tire os fones da orelha)")
        return
    side = SIDES[args[1]] if args[1:] else SIDES["ambos"]
    await send_set(sess, OP_CONFIG_SET, config_payload(CFG_FIND, bytes([ONOFF[args[0]], side])))


async def cmd_name(sess, raw_name: str):
    data = raw_name.encode("utf-8")
    if not 1 <= len(data) <= 30:  # limite meu, por segurança
        print("Uso: nome <novo nome, até 30 bytes>")
        return
    await send_set(sess, OP_CONFIG_SET, config_payload(CFG_NAME, data))


async def cmd_sleep(sess, args):
    if args:
        if args[0] not in ONOFF:
            print("Uso: sono on|off")
            return
        if not await send_set(sess, OP_CONFIG_SET, config_payload(CFG_SLEEP, bytes([ONOFF[args[0]]]))):
            return
    data = await read_config(sess, CFG_SLEEP)
    print("Modo sono:", "sem resposta" if not data else name_of(ONOFF, data[-1]))


# ---------------------------------------------------------------- comandos
async def cmd_status(sess: Session):
    f = await sess.request(OP_GET_RUN_INFO, status_payload())
    if f is None:
        print("Sem resposta do fone.")
        return None
    state = decode_game_mode(f)
    if state is None:
        print(f"Resposta em formato inesperado: op={f.op:02X} payload={hexs(f.payload)}")
        return None
    print("Modo jogo:", "LIGADO" if state else "DESLIGADO")
    return state


async def cmd_gamemode(sess: Session, on: bool):
    f = await sess.request(OP_SET_DEVICE_INFO, game_mode_payload(on))
    if f is None:
        print("Sem resposta do fone ao comando.")
        return
    # Corpo da resposta = [código, SN ecoado, ...]; o código 00 indica sucesso.
    # (Frame.seq guarda o 1º byte do corpo, que no pedido é o SN e na resposta é o código.)
    print("Comando aceito pelo fone." if f.seq == 0
          else f"Resposta do fone: código {f.seq:02X}, payload {hexs(f.payload)}")
    await cmd_status(sess)  # confirma o estado real


async def ensure_game_mode(sess: Session, on: bool = True, attempts: int = 6, wait: float = 3.0):
    """Consulta o estado, envia o comando se preciso e confirma, com novas tentativas.
    Devolve True se o estado final é o pedido."""
    for i in range(1, attempts + 1):
        try:
            st = await sess.request(OP_GET_RUN_INFO, status_payload())
            if st is not None and decode_game_mode(st) == on:
                return True  # já está no estado pedido: não reenvia (o fone pode reiniciar)
            # Sem resposta à consulta, não envia: a confirmação também precisaria dela, e reenviar
            # "ligar" às cegas pode reiniciar o fone (P-18). Fecha e tenta de novo.
            f = await sess.request(OP_SET_DEVICE_INFO, game_mode_payload(on)) if st is not None else None
            if f is not None and f.seq == 0:
                st = await sess.request(OP_GET_RUN_INFO, status_payload())
                if st is not None and decode_game_mode(st) == on:
                    return True
        except Exception as e:  # noqa: BLE001
            log(f"  erro: {type(e).__name__}: {e}")
        sess.close()
        log(f"  tentativa {i}/{attempts} sem sucesso")
        if i < attempts:
            await asyncio.sleep(wait)
    return False


def cmd_config(args):
    """config | config auto on|off | config menu on|off | config delay <segundos>"""
    cfg = load_config()
    if args[:1] == ["auto"] and args[1:2] in (["on"], ["off"]):
        cfg["auto_on"] = args[1] == "on"
    elif args[:1] == ["menu"] and args[1:2] in (["on"], ["off"]):
        cfg["menu"] = args[1] == "on"
    elif args[:1] == ["delay"] and len(args) == 2:
        try:
            v = float(args[1].replace(",", "."))
        except ValueError:
            v = -1
        if not 0 <= v <= 60:
            print("Uso: config delay <segundos entre 0 e 60>")
            return
        cfg["auto_on_delay"] = v
    elif args:
        print("Uso: config | config auto on|off | config menu on|off | config delay <segundos>")
        return
    else:
        print(f"Arquivo: {config_path()}")
    if args:
        try:
            save_config(cfg)
        except OSError as e:
            print(f"Não consegui gravar a configuração: {e}")
            return
        print("Gravado. Vale a partir da próxima vez que o console abrir.")
    print(f"  auto-ligar ao abrir o console: {'LIGADO' if cfg['auto_on'] else 'DESLIGADO'}")
    print(f"  espera antes de ligar: {cfg['auto_on_delay']:g} s")
    print(f"  abrir o menu ASCII ao iniciar: {'LIGADO' if cfg['menu'] else 'DESLIGADO'}")


async def auto_on(sess: Session, delay: float = 3.0):
    """Ao abrir o console: espera `delay` s e liga o modo jogo."""
    await asyncio.sleep(delay)
    ok = await ensure_game_mode(sess, True, attempts=3)
    msg = ("[auto] Modo jogo LIGADO e confirmado." if ok else
           "[auto] Não consegui ligar o modo jogo (o fone está conectado?). Use 'gamemode on'.")
    print(msg)


async def watch(sess: Session, interval: float = 3.0, settle: float = 3.0, retry_wait: float = 15.0):
    """Verifica a conexão do fone a cada `interval` s; ao conectar, liga o modo jogo."""
    if not single_instance():
        log("Já existe um 'watch' rodando; saindo.")
        return
    from winrt.windows.devices.bluetooth import BluetoothConnectionStatus

    log("watch iniciado: vou ligar o modo jogo toda vez que o fone conectar (Ctrl+C para parar).")
    was_connected = False
    while True:
        try:
            if sess.dev is None:
                sess.dev = await find_device()
            connected = sess.dev.connection_status == BluetoothConnectionStatus.CONNECTED
        except Exception as e:  # noqa: BLE001
            log(f"Aguardando o fone ({e})")
            sess.dev = None
            was_connected = False
            await asyncio.sleep(retry_wait)
            continue
        if connected and not was_connected:
            log("Fone conectado. Aguardando estabilizar...")
            await asyncio.sleep(settle)
            ok = await ensure_game_mode(sess, True)
            sess.close()  # libera o canal RFCOMM
            log("Modo jogo LIGADO e confirmado." if ok
                else f"Não consegui ligar o modo jogo; tento de novo em {retry_wait:.0f}s.")
            was_connected = ok
            if not ok:
                await asyncio.sleep(retry_wait)
            continue
        if was_connected and not connected:
            log("Fone desconectado.")
            sess.close()
        was_connected = connected
        await asyncio.sleep(interval)


HELP = """
 MODO JOGO
  gamemode on|off      liga ou desliga          status    consulta o estado
 SOM
  anc [normal|anc|transparencia|vento|auto]
  nivel [alto|medio|baixo|baixo3|baixo4]
  eq [padrao|voz|rock|classico|pop|grave|supergrave|suave|externo|custom]
  antivento | antivazamento | espacial  [on|off]
  cena [musica|esporte|filme]
  ldac [on|off]        (pode reiniciar o fone)
 TOQUES
  gesto [duplo|triplo|longo <esq> <dir>]
    funções: assistente play anterior proxima vol+ vol- anc jogo nada
 FONE
  autoplay | sensor | sono  [on|off]
  desligar [30min|1h|3h|5h|nunca]       luz [off|luz|ritmo]
  dual | multiponto [on|off]            (podem reiniciar o fone)
  achar on|off [esq|dir|ambos]          (som ALTO: tire da orelha)
  nome <novo nome>
 CONSULTAS
  scan    bateria    info    list
 PROGRAMA
  watch                liga o modo jogo sempre que o fone conectar
  install-task | remove-task    tarefa de logon do watch, sem janela (VBS)
  config [auto on|off | delay <seg> | menu on|off]
  menu                 abre o menu ASCII
  dry on|off|status    raw <hex>        reconnect
  help                 exit

 Sem valor, o comando só consulta. Só o modo jogo foi testado no fone."""


async def handle(sess: Session, line: str) -> bool:
    """Executa uma linha de comando. Devolve False para sair."""
    parts = line.strip().split()
    if not parts:
        return True
    cmd, rest = parts[0].lower(), [p.lower() for p in parts[1:]]

    if cmd in ("exit", "quit", "sair"):
        return False
    if cmd in ("help", "ajuda", "?"):
        print(HELP)
    elif cmd == "status":
        await cmd_status(sess)
    elif cmd == "gamemode" and rest[:1] in (["on"], ["off"]):
        await cmd_gamemode(sess, rest[0] == "on")
    elif cmd == "gamemode":
        await cmd_status(sess)  # "gamemode" sozinho = consultar
    elif cmd in ("on", "off"):  # atalhos
        await cmd_gamemode(sess, cmd == "on")
    elif cmd == "scan":
        await cmd_scan(sess)
    elif cmd == "bateria":
        await cmd_battery(sess)
    elif cmd == "info":
        await cmd_info(sess)
    elif cmd in ATTRS:  # 'gamemode' já foi tratado acima
        await cmd_attr(sess, cmd, rest)
    elif cmd == "nivel":
        await cmd_anc_level(sess, rest)
    elif cmd in ("gesto", "gestos"):
        await cmd_gestures(sess, rest)
    elif cmd == "achar":
        await cmd_find(sess, rest)
    elif cmd == "nome":
        await cmd_name(sess, " ".join(parts[1:]))  # preserva maiúsculas
    elif cmd == "sono":
        await cmd_sleep(sess, rest)
    elif cmd == "config":
        cmd_config(rest)
    elif cmd == "install-task":
        boot.install_task()
    elif cmd == "remove-task":
        boot.remove_task()
    elif cmd == "menu":
        if await open_menu(sess) == "quit":
            return False
    elif cmd == "watch":
        await watch(sess)
    elif cmd == "list":
        await sess.list_services()
    elif cmd == "reconnect":
        sess.close()
        await sess.ensure()
    elif cmd == "dry":
        what = rest[:1]
        if what == ["status"]:
            print(hexs(build_status_packet()))
        elif what in (["on"], ["off"]):
            print(hexs(build_packet(what == ["on"])))
        else:
            print("Uso: dry on | dry off | dry status")
    elif cmd == "raw":
        try:
            data = bytes.fromhex("".join(parts[1:]))
        except ValueError:
            print("Uso: raw AA BB CC C0 09 ... (bytes em hexadecimal)")
            return True
        await sess.raw(data)
    else:
        print(f"Comando desconhecido: {line.strip()!r}. Digite help.")
    return True


async def console(sess: Session):
    print("Haylou N55 — console. Digite 'help' para ver os comandos, 'exit' para sair.")
    loop = asyncio.get_running_loop()
    while True:
        try:
            line = await loop.run_in_executor(None, input, "n55> ")
        except (EOFError, KeyboardInterrupt):
            print()
            break
        try:
            if not await handle(sess, line):
                break
        except RuntimeError as e:
            print(f"Erro: {e}")
        except Exception as e:  # noqa: BLE001
            print(f"Erro inesperado: {type(e).__name__}: {e}")
            sess.close()


async def open_menu(sess: Session, auto: bool = False, delay: float = 3.0):
    """Abre o menu ASCII. Devolve 'quit', 'console' ou None (menu indisponível)."""
    if os.name != "nt" or not boot.interactive():
        print("O menu ASCII precisa de um console do Windows.")
        return None
    try:
        from menu_ascii import Menu
    except ImportError:
        print("menu_ascii.py não encontrado; abrindo o console de texto.")
        return None
    return await Menu(sys.modules[__name__], sess).run(auto, delay)


async def main_async(args):
    cfg = load_config()
    auto, want_menu = cfg["auto_on"], cfg["menu"]
    if "--auto" in args:        # só nesta execução; não altera o arquivo
        auto = True
    if "--no-auto" in args:
        auto = False
    if "--menu" in args:
        want_menu = True
    if "--no-menu" in args:
        want_menu = False
    args = [a for a in args if a not in ("--auto", "--no-auto", "--menu", "--no-menu")]
    if args == ["menu"]:
        want_menu, args = True, []
    elif args == ["console"]:
        want_menu, args = False, []
    sess = Session()
    try:
        if args:
            await handle(sess, " ".join(args))
            return
        if want_menu:
            if await open_menu(sess, auto, cfg["auto_on_delay"]) == "quit":
                return
            auto = False  # já foi feito pelo menu (ou o menu nem abriu: segue sem repetir)
        if auto:
            await auto_on(sess, cfg["auto_on_delay"])  # antes do prompt, sem atropelar
        await console(sess)
    finally:
        sess.close()


def main():
    # lançado pelo atalho ou por duplo clique no .exe: segura a janela se der erro
    pause = "--atalho" in sys.argv or (boot.FROZEN and len(sys.argv) == 1)
    if sys.argv[1:] == ["--selftest"]:  # usado pelo build: confirma que o winrt veio dentro do .exe
        try:
            import winrt.windows.devices.bluetooth.rfcomm, winrt.windows.devices.enumeration  # noqa: F401
            import winrt.windows.networking.sockets, winrt.windows.storage.streams  # noqa: F401
        except Exception:  # noqa: BLE001
            traceback.print_exc()
            sys.exit(1)
        print("selftest ok")
        sys.exit(0)
    try:
        if "--uninstall" in sys.argv:  # antes de tudo: não cria venv só para apagá-lo
            sys.exit(0 if boot.uninstall() else 1)
        if "--reinstall" in sys.argv:  # build: troca a pasta instalada por este .exe, guardando o config.json
            sys.exit(0 if boot.reinstall() else 1)
        boot.ensure_python()
        if "watch" not in sys.argv[1:]:  # roda oculto pela tarefa: nunca perguntar nada
            boot.first_run_setup("--install" in sys.argv)
        sys.argv = [a for a in sys.argv if a not in ("--install", "--atalho")]
        if sys.argv[1:] in (["install-task"], ["remove-task"]):
            ok = boot.install_task() if sys.argv[1] == "install-task" else boot.remove_task()
            sys.exit(0 if ok else 1)
        asyncio.run(main_async(sys.argv[1:]))
    except KeyboardInterrupt:
        pass
    except SystemExit as e:
        if pause and isinstance(e.code, str):  # sys.exit("mensagem"): mostra e espera
            print(e.code)
            input("Enter para fechar...")
            sys.exit(1)
        raise
    except Exception:  # noqa: BLE001
        traceback.print_exc()
        if pause:
            input("Erro. Enter para fechar...")
        sys.exit(1)


if __name__ == "__main__":
    main()
