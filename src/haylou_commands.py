"""Comandos do fone (consultar e alterar opções) e o `config`. Cada `cmd_*` imprime o resultado.
O menu ASCII usa este módulo direto; o console e o `watch` ficam em haylou-windows.py."""
import asyncio

from haylou_config import config_path, load_config, log, save_config
from haylou_protocol import (ATTRS, CFG_ANC_LEVEL, CFG_FIND, CFG_GESTURE, CFG_NAME, CFG_SLEEP,
                             GESTURES, ANC_LEVELS, ONOFF, OP_CONFIG_SET, OP_GET_DEVICE_INFO,
                             OP_GET_RUN_INFO, OP_SET_DEVICE_INFO, SIDES, TAPS, config_payload,
                             decode_game_mode, game_mode_payload, hexs, name_of, set_attr_payload,
                             status_payload)
from haylou_session import NotConnected, Session, read_attr, read_config, read_values, send_set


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
        except NotConnected as e:  # fone fora da conexão: repetir só gasta tempo; quem chamou tenta depois
            sess.close()
            log(f"  {e}")
            return False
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
