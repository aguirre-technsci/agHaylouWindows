"""Protocolo do Haylou Flowbuds N55 (Liesheng, modelo T021): frames, atributos e decodificação.
Só funções puras: sem Bluetooth, sem arquivos, sem prints."""
from collections import namedtuple

HEADER = bytes([0xAA, 0xBB, 0xCC])
TRAILER = bytes([0xDD, 0xEE, 0xFF])
OP_SET_DEVICE_INFO = 0x08
OP_GET_RUN_INFO = 0x09
ATTR_GAME_MODE = 0x05          # ao definir (op 0x08)
RUNINFO_GAME_MODE = 0x0800     # ao consultar (op 0x09)

Frame = namedtuple("Frame", "type op seq payload")
MAX_LENGTH = 512  # maior corpo aceito; um falso header com tamanho gigante travaria o parser esperando bytes


# ---------------------------------------------------------------- protocolo
def build_frame(op: int, payload: bytes, seq: int = 0) -> bytes:
    length = len(payload) + 1  # +1 pelo byte de sequência
    return (
        HEADER
        + bytes([0xC0, op])
        + length.to_bytes(2, "big")
        + bytes([seq & 0xFF])
        + payload
        + TRAILER
    )


def game_mode_payload(on: bool) -> bytes:
    data = bytes([1 if on else 0])
    return bytes([len(data) + 1, ATTR_GAME_MODE]) + data  # [tam, id, dados]


def status_payload() -> bytes:
    return RUNINFO_GAME_MODE.to_bytes(4, "big")


def build_packet(on: bool, seq: int = 0) -> bytes:
    return build_frame(OP_SET_DEVICE_INFO, game_mode_payload(on), seq)


def build_status_packet(seq: int = 1) -> bytes:
    return build_frame(OP_GET_RUN_INFO, status_payload(), seq)


def parse_frames(buf: bytes):
    """Extrai frames completos do buffer. Retorna (lista de Frame, sobra)."""
    frames = []
    while True:
        i = buf.find(HEADER)
        if i < 0:
            return frames, buf[-2:]
        buf = buf[i:]
        if len(buf) < 7:
            return frames, buf
        length = int.from_bytes(buf[5:7], "big")
        if length > MAX_LENGTH:
            buf = buf[1:]  # falso header
            continue
        total = 7 + length + 3
        if len(buf) < total:
            return frames, buf
        if buf[total - 3:total] != TRAILER or length < 1:
            buf = buf[1:]  # falso header; segue procurando
            continue
        body = buf[7:7 + length]
        frames.append(Frame(buf[3], buf[4], body[0], body[1:]))
        buf = buf[total:]


def decode_game_mode(frame: Frame):
    """Resposta da consulta: payload termina com 01 (ligado) ou 00 (desligado)."""
    if frame.op != OP_GET_RUN_INFO or len(frame.payload) < 4:
        return None
    return frame.payload[-1] == 1


def hexs(b: bytes) -> str:
    return " ".join(f"{x:02X}" for x in b)


# ---------------------------------------------------------------- opções do app (mapeadas no smali)
# Só o modo jogo foi testado no fone. O resto vem da leitura do app Haylou Sound e o fone
# pode ignorar o que o N55 não tiver; use 'scan' para ver o que ele responde.
OP_GET_DEVICE_INFO = 0x02
OP_CONFIG_SET = 0xF2
OP_CONFIG_GET = 0xF3

ONOFF = {"off": 0, "on": 1}
# nome: (id para definir [op 08], id para consultar [op 09], {valor: byte}, descrição)
# O id de consulta é a posição do bit na máscara e também o id que volta na resposta.
ATTRS = {
    "gamemode": (0x05, 0x0B, ONOFF, "modo jogo (baixa latência)"),
    "anc": (0x04, 0x09, {"normal": 0, "anc": 1, "transparencia": 2, "vento": 3, "auto": 4},
            "controle de ruído"),
    "eq": (0x02, 0x0C, {"padrao": 0, "voz": 1, "rock": 2, "classico": 3, "pop": 4, "grave": 5,
                        "supergrave": 6, "suave": 7, "externo": 8, "custom": 15}, "equalizador"),
    "desligar": (0x00, 0x05, {"30min": 1, "1h": 2, "3h": 6, "5h": 10, "nunca": 255},
                 "desligamento automático"),
    "autoplay": (0x06, 0x0A, ONOFF, "retomar ao colocar na orelha"),
    "sensor": (0x0D, 0x15, ONOFF, "detecção de uso"),
    "antivento": (0x0C, 0x14, ONOFF, "redução de ruído de vento"),
    "antivazamento": (0x07, 0x0F, ONOFF, "anti-vazamento de som"),
    "ldac": (0x08, 0x10, ONOFF, "codec LDAC (pode reiniciar o fone)"),
    "dual": (0x09, 0x11, ONOFF, "um-para-dois (pode reiniciar o fone)"),
    "multiponto": (0x01, 0x0E, ONOFF, "conexão com dois aparelhos"),
    "espacial": (0x0A, 0x12, ONOFF, "áudio espacial"),
    "cena": (0x0B, 0x13, {"musica": 0, "esporte": 1, "filme": 2}, "cena do áudio espacial"),
    "luz": (0x03, 0x0D, {"off": 0, "luz": 1, "ritmo": 3}, "luz indicadora (modo esporte)"),
}
ANC_LEVELS = {"alto": 0, "medio": 1, "baixo": 2, "baixo3": 3, "baixo4": 4}
CFG_GESTURE, CFG_EQ, CFG_NAME, CFG_FIND, CFG_ANC_LEVEL = 0x02, 0x07, 0x08, 0x09, 0x0B
CFG_SLEEP, CFG_DUAL_LIST = 0x0F, 0x10
TAPS = {"duplo": 1, "triplo": 2, "longo": 3}
GESTURES = {"assistente": 0, "play": 1, "anterior": 2, "proxima": 3, "vol+": 4, "vol-": 5,
            "anc": 6, "jogo": 7, "nada": 255}
SIDES = {"esq": 1, "dir": 2, "ambos": 3}


def name_of(table: dict, value: int) -> str:
    for k, v in table.items():
        if v == value:
            return k
    return f"desconhecido ({value})"


def parse_tlv(data: bytes, id_size: int = 1):
    """[tam, id, dados] repetido. tam conta o id e os dados. Devolve [(id, dados)]."""
    out, i = [], 0
    while i < len(data):
        n = data[i]
        if n < id_size or i + 1 + n > len(data):
            break
        item = data[i + 1:i + 1 + n]
        out.append((int.from_bytes(item[:id_size], "big"), item[id_size:]))
        i += 1 + n
    return out


def set_attr_payload(set_id: int, value: int) -> bytes:
    return bytes([2, set_id, value])


def config_payload(cfg_id: int, data: bytes) -> bytes:
    return bytes([len(data) + 2]) + cfg_id.to_bytes(2, "big") + data


# ---------------------------------------------------------------- curva de EQ (EXPERIMENTAL)
# Op 0xD1 da tela de teste escondida do app (SCIENCE §8). Corpo = N bandas de 6 bytes:
# ganho, freq, Q, cada um em 2 bytes big-endian, sem contagem na frente. A escala do ganho
# não foi medida (P-38): o app só diz "Gain[dB]", "Freq[Hz]" e "Q * 100", e não converte nada.
OP_EQ_CURVE = 0xD1
EQ_MAX_BANDS = 10   # limite meu (a curva padrão do S35 tem 10); quantas o N55 aceita não foi medido
EQ_GAIN_CAP = 12    # teto absoluto do ganho no eqtest: o fim de escala da barra do app (24 passos, ±12)


def eq_curve_payload(bands) -> bytes:
    """bands: [(ganho, freq, q_x100)], inteiros de 0 a 65535. Negativo levanta OverflowError de
    propósito: a tela de teste do app só aceita dígitos, e um negativo em complemento de dois
    pode ser lido pelo fone como ganho enorme (não verificado)."""
    return b"".join(int(v).to_bytes(2, "big") for band in bands for v in band)
