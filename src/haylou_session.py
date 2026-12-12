"""Conexão com o fone (WinRT/RFCOMM) e leitura de valores. Os imports do winrt ficam dentro
das funções, então este módulo importa sem o winrt instalado."""
import asyncio
import time
import uuid

from haylou_protocol import (ATTRS, OP_CONFIG_GET, OP_GET_RUN_INFO, build_frame, hexs, parse_frames,
                             parse_tlv)

HAYLOU_SPP = "0000FD3D-0000-1000-8000-00805F9B34FB"
FALLBACK_UUIDS = [
    HAYLOU_SPP,
    "df21fe2c-2515-4fdb-8886-f12c4d67927c",  # UUID_SPP_GOOGLE no app
    "00001101-0000-1000-8000-00805F9B34FB",  # SPP padrão
]
NAME_HINTS = ("n55", "flowbuds")


async def read_values(sess, op: int, payload: bytes, id_size: int = 1):
    """Consulta e devolve [(id, dados)], ou None sem resposta."""
    f = await sess.request(op, payload)
    if f is None:
        return None
    # Frame.seq = 1º byte do corpo; payload[0] = SN ecoado; o resto são os blocos TLV.
    return parse_tlv(f.payload[1:], id_size)


async def read_attr(sess, name: str):
    query_id = ATTRS[name][1]
    items = await read_values(sess, OP_GET_RUN_INFO, (1 << query_id).to_bytes(4, "big"))
    for i, data in items or []:
        if i == query_id and data:
            return data[-1]
    return None


async def send_set(sess, op: int, payload: bytes) -> bool:
    f = await sess.request(op, payload)
    if f is None:
        print("Sem resposta do fone ao comando.")
        return False
    if f.seq != 0:
        print(f"Fone recusou: código {f.seq:02X}, payload {hexs(f.payload)}")
        return False
    print("Comando aceito pelo fone.")
    return True


async def read_config(sess, cfg_id: int):
    items = await read_values(sess, OP_CONFIG_GET, cfg_id.to_bytes(2, "big"), id_size=2)
    for i, data in items or []:
        if i == cfg_id:
            return data
    return None


# ---------------------------------------------------------------- winrt
def call_any(obj, names, *args):
    """Chama o primeiro método de `names` que aceitar os argumentos (a projeção winrt
    às vezes nomeia sobrecargas de forma diferente)."""
    last = None
    for n in names:
        f = getattr(obj, n, None)
        if f is None:
            continue
        try:
            return f(*args)
        except TypeError as e:
            last = e
    raise TypeError(f"nenhuma variante de {names} aceitou {len(args)} argumento(s): {last}")


async def find_device():
    from winrt.windows.devices.bluetooth import BluetoothDevice
    from winrt.windows.devices.enumeration import DeviceInformation

    selector = BluetoothDevice.get_device_selector_from_pairing_state(True)
    infos = await call_any(
        DeviceInformation, ["find_all_async_aqs_filter", "find_all_async"], selector
    )
    cands = [i for i in infos if any(h in i.name.lower() for h in NAME_HINTS)]
    if not cands:
        print("Fones pareados encontrados:", [i.name for i in infos])
        raise RuntimeError("Nenhum N55/Flowbuds pareado. Pareie no Windows primeiro.")
    info = cands[0]
    print(f"Dispositivo: {info.name}")
    return await BluetoothDevice.from_id_async(info.id)


async def open_socket(dev):
    from winrt.windows.devices.bluetooth import BluetoothCacheMode
    from winrt.windows.devices.bluetooth.rfcomm import RfcommServiceId
    from winrt.windows.networking.sockets import StreamSocket

    for u in FALLBACK_UUIDS:
        res = await call_any(
            dev,
            ["get_rfcomm_services_for_id_with_cache_mode_async", "get_rfcomm_services_for_id_async"],
            RfcommServiceId.from_uuid(uuid.UUID(u)),
            BluetoothCacheMode.UNCACHED,
        )
        if len(res.services) == 0:
            print(f"  UUID {u}: indisponível")
            continue
        svc = res.services[0]
        sock = StreamSocket()
        try:
            await sock.connect_async(svc.connection_host_name, svc.connection_service_name)
            print(f"  UUID {u}: conectado")
            return sock
        except Exception as e:  # noqa: BLE001
            try:
                sock.close()  # não deixa o socket da tentativa falha aberto
            except Exception:  # noqa: BLE001
                pass
            print(f"  UUID {u}: falhou ao conectar ({e})")
    raise RuntimeError("Não consegui abrir o canal RFCOMM (o fone está conectado ao Windows?).")


# ---------------------------------------------------------------- sessão
class Session:
    """Mantém UMA conexão aberta com o fone durante todo o console."""

    def __init__(self):
        self.dev = None
        self.sock = None
        self.reader = None
        self.writer = None
        self.buf = b""
        self.seq = 0
        self.lock = asyncio.Lock()  # um comando por vez (o auto-ligar roda junto com o console)

    async def ensure(self):
        if self.sock is not None:
            return
        from winrt.windows.storage.streams import DataReader, DataWriter, InputStreamOptions

        if self.dev is None:
            self.dev = await find_device()
        self.sock = await open_socket(self.dev)
        self.writer = DataWriter(self.sock.output_stream)
        self.reader = DataReader(self.sock.input_stream)
        self.reader.input_stream_options = InputStreamOptions.PARTIAL
        self.buf = b""

    def close(self):
        if self.sock is not None:
            try:
                self.sock.close()
            except Exception:  # noqa: BLE001
                pass
        self.sock = self.reader = self.writer = None
        self.buf = b""

    def next_seq(self) -> int:
        self.seq = (self.seq + 1) & 0xFF
        return self.seq

    async def _write(self, data: bytes):
        self.writer.write_bytes(data)
        await self.writer.store_async()

    async def _read_chunk(self, timeout: float):
        try:
            await asyncio.wait_for(self.reader.load_async(256), timeout=timeout)
        except asyncio.TimeoutError:
            return b""
        buf = bytearray(self.reader.unconsumed_buffer_length)
        self.reader.read_bytes(buf)
        return bytes(buf)

    async def request(self, op: int, payload: bytes, timeout: float = 3.0):
        async with self.lock:
            return await self._request(op, payload, timeout)

    async def _request(self, op: int, payload: bytes, timeout: float):
        """Envia e espera a resposta com o mesmo opcode. Devolve Frame ou None."""
        await self.ensure()
        pkt = build_frame(op, payload, self.next_seq())
        try:
            await self._write(pkt)
            deadline = time.monotonic() + timeout
            while True:
                left = deadline - time.monotonic()
                if left <= 0:
                    return None
                self.buf += await self._read_chunk(left)
                frames, self.buf = parse_frames(self.buf)
                for f in frames:
                    if f.op == op:
                        return f
                    print(f"  (mensagem do fone: op={f.op:02X} payload={hexs(f.payload)})")
        except Exception as e:  # noqa: BLE001
            print(f"Conexão perdida ({e}). Vou reconectar no próximo comando.")
            self.close()
            return None

    async def raw(self, data: bytes, window: float = 2.0):
        async with self.lock:
            await self._raw(data, window)

    async def _raw(self, data: bytes, window: float):
        await self.ensure()
        try:
            print("Enviando:", hexs(data))
            await self._write(data)
            deadline = time.monotonic() + window
            got = False
            while time.monotonic() < deadline:
                chunk = await self._read_chunk(deadline - time.monotonic())
                if chunk:
                    got = True
                    print("Recebido:", hexs(chunk))
            if not got:
                print("Sem resposta.")
        except Exception as e:  # noqa: BLE001
            print(f"Conexão perdida ({e}).")
            self.close()

    async def list_services(self):
        from winrt.windows.devices.bluetooth import BluetoothCacheMode

        if self.dev is None:
            self.dev = await find_device()
        res = await call_any(
            self.dev,
            ["get_rfcomm_services_with_cache_mode_async", "get_rfcomm_services_async"],
            BluetoothCacheMode.UNCACHED,
        )
        print(f"Status: {res.error}")
        for s in res.services:
            print(f"  RFCOMM service id = {s.service_id.as_string()}")
        if len(res.services) == 0:
            print("  (nenhum serviço RFCOMM visível; o fone está conectado?)")
