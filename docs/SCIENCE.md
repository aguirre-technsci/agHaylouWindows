# SCIENCE

Base técnica: como o protocolo do N55 foi levantado e por que o programa funciona como funciona. Verificado leva (V-xx); o que veio do relato do autor diz "segundo o autor"; sem teste, "não verificado" + P-xx.

## 1. Origem do protocolo

- **Problema:** o modo jogo só era ligável pelo app Haylou Sound (Android).
- **Abordagem:** leitura do código decompilado (smali) do app v1.5.8 build 41, sem executar o app e sem capturar tráfego. Segundo o autor, 42.606 arquivos.
- **Escolha:** o pacote `com.liesheng.module_tws` (fabricante Liesheng) vale para o N55, modelo T021 (leitura de código, V-08). `com.yingsheng.protocol` é de relógios; JieLi, BES e Realtek são de outros modelos (segundo o autor).
- **Incerto:** protocolo antigo (BLE `0000c010`) não verificado para o N55.

## 2. Formato do frame

```
AA BB CC | TT | OP | LL LL | SN | payload | DD EE FF
```

`TT` = `C0` nos pedidos, `00` nas respostas observadas; `LL LL` = tamanho do payload + 1 (big-endian); `SN` = sequência. Sem checksum no trecho analisado. Lido no código e confirmado no aparelho para as operações `08` e `09` (V-07).

- **Incerto:** o corpo da resposta `[código, SN ecoado, ...]` é inferência a partir de poucos casos (SN 0, 1 e 2); a validação de ordem do SN pelo fone não é conhecida; só o código `00` foi visto (P-15, P-20).

## 3. Transporte

Bluetooth clássico RFCOMM, serviço `0000FD3D-0000-1000-8000-00805F9B34FB`; o `list` no PC do usuário mostrou quatro serviços (V-01). Pelo Python, usa-se WinRT (`GetRfcommServicesForIdAsync`, `StreamSocket`, `DataReader/Writer`); o `socket` do Python pede número de canal e não busca por UUID no Windows (segundo o autor), por isso não é usado.

- **Incerto:** a atualização de `connection_status` ao guardar e tirar da case (P-02).

## 4. Modo jogo

| Ação | Pedido | Resposta | Status |
| --- | --- | --- | --- |
| Ligar | op `08`, payload `02 05 01` | corpo `00 SN` | funciona (V-02) |
| Desligar | op `08`, payload `02 05 00` | corpo `00 SN` | funciona (V-02) |
| Consultar | op `09`, payload `00 00 08 00` | `... 02 0B VV` (`01` ligado, `00` desligado) | funciona (V-02) |

O app avisa que o modo não convive com LDAC, conexão de dois aparelhos e áudio espacial; ligar pode reiniciar o fone ou desligar essas opções (segundo o autor; P-23).

- **Incerto:** o significado do payload `01 02 0B`: só o último byte foi decodificado por comparação (P-20).

## 5. Persistência e `watch`

O modo volta a DESLIGADO depois de guardar o fone na case e reconectar (V-03); não se sabe se o reset vem da case ou da reconexão. Por isso o `watch` verifica a conexão a cada 3 s e, ao passar de desconectado para conectado, espera 3 s, liga e confirma (até 6 tentativas).

- **Incerto:** o `watch` no fone real (P-02) e se os 3 s de espera bastam.

## 6. Opções além do modo jogo

Atributos de definir (op `08`), consultar (op `09`), informação (op `02`) e configuração estendida (`F2`/`F3`) foram lidos no código (segundo o autor). Ids e valores estão na tabela `ATTRS` do script.

| Opção | Status |
| --- | --- |
| ANC, nível de ANC, EQ, gestos, achar fone, nome, sono, bateria, info | planejado: lido no código, não verificado (P-21) |
| Firmware e reset de fábrica | não portado por risco (D-10) |

## 7. Onde roda

| Backend | Status |
| --- | --- |
| Windows 11 + Python 3.10 + `winrt-*` 3.2.1 | funciona (V-04) |
| `winrt-*` 4.x | não verificado (P-13) |
| Python 3.14 | não verificado (P-22) |
| `.exe` PyInstaller | build e `--selftest` funcionam (V-11); uso do exe não verificado (V-12, P-12) |
