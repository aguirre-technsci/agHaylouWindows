# SCIENCE

Base técnica: como o protocolo do N55 foi levantado e por que o programa funciona como funciona. Verificado leva (V-xx); o que veio do relato do autor diz "segundo o autor"; sem teste, "não verificado" + P-xx.

## 1. Origem do protocolo

- **Problema:** o modo jogo só era ligável pelo app Haylou Sound (Android).
- **Abordagem:** leitura do código decompilado (smali) do app v1.5.8 build 41, sem executar o app e sem capturar tráfego. Segundo o autor, 42.606 arquivos. Para reabrir o zip: ele usa compressão LZMA (método 14), que o `unzip` do Linux não lê e para sem avisar depois de ~900 arquivos; use o `zipfile` do Python.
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

## 8. O que o app faz e o Windows não (leitura do smali, 2026-12-12)

Fonte: `com.liesheng.module_tws` do app v1.5.8 build 41 (nomes de classes, enums e valores constantes). **Nada daqui foi enviado ao fone**; payloads não decodificados estão marcados.

**Valores do EQ (lidos).** Pelo atributo (op `08`, id `02`): padrão 0, voz 1, rock 2, clássico 3, pop 4, grave 5, supergrave 6, suave 7, externo 8, personalizado 15 (igual à tabela `ATTRS`). Pela configuração (op `F2`, id `07`, `CFG_EQ`, hoje sem uso): os mesmos, mas personalizado = `0xF0`.

**Curva personalizada.** Só uma tela de teste escondida do app (`TestDiyDeviceEQActivity`) monta e envia uma curva: opcode `0xD1`, corpo = N bandas de 6 bytes, cada uma `ganho`, `freq`, `Q` em 2 bytes big-endian (`BtSetDeviceEQModeSettingRequest`). Os números vêm de campos de texto sem conversão no código (leitura do smali de `BtSetDeviceEQModeSettingRequest` e da tela): ganho, freq e Q vão como inteiros de 16 bits big-endian, sem contagem de bandas na frente, e o botão "Set" envia só o `0xD1` (não troca o preset antes). Os campos têm as dicas `Gain[dB]`, `Freq[Hz]` e `Q * 100` e são `inputType="number"` (só dígitos: a tela de teste não envia ganho negativo). A barra do equalizador normal (`TwsEqualizerLayout`) tem 24 passos (`rsb_max=24`, `maxGain` padrão 24) e parece usar `valor + maxGain/2` para a posição, ou seja, ±12 em passos inteiros; esse valor nunca chega ao fone pelo `0xD1` no fluxo normal. Hipóteses para o ganho do `0xD1`, **todas não verificadas (P-38)**: (1) dB inteiro, a mais provável pela dica; (2) décimos de dB; (3) posição 0 a 24 com 12 = plano. A tela normal guarda os perfis só no banco local do celular (tabela `EqDataTable`) e os "efeitos" baixados da nuvem seguem como arquivo (`BtSendFile2DevRequest`, caminho de transferência de arquivo). O único padrão de curva nos assets é o do S35: 10 bandas (31 Hz a 16 kHz), tipo PEAK, Q 1.0, ganho 0.0; o T021 (N55) não tem arquivo padrão, embora conste entre os modelos que aceitam EQ personalizado.

**Configurações estendidas (op `F2`/`F3`, ids lidos):** 1 modo de áudio (normal, escuta, HD), 2 botões (= gestos, já feito), 3 atender sozinho, 4 e 16 multiponto/dois aparelhos, 5 e 6 teste de ajuste da ponteira, 7 EQ, 8 nome, 9 achar, 10 modo de ruído, 11 nível de ruído, 12 alerta de perda, 13 modo de escuta, 14 pacote do app em primeiro plano, 15 sono. Feitos no Windows: 2, 7 (só pelo atributo), 8, 9, 11, 15, e o 10 pelo atributo `anc`. Sem uso: 1, 3, 4, 5, 6, 12, 13.

**Leituras que o Windows não faz.** Informação (op `02`, máscara): número de série `0x20`, país `0x40`, versão do protocolo `0x08`, status BR/EDR `0x80`, uboot `0x200`, codec `0x800`, economia `0x1000`, tecla de função `0x2000`, palavra-chave `0x4000`, charset `0x8000`. Estado (op `09`, máscara): MAC EDR `0x1`, MAC BLE `0x2`, MTU `0x4`, status do Bluetooth clássico `0x8`, modo de energia `0x10`, status TWS `0x40`, endereço virtual `0x80`, dongle `0x100`, estado do ANC `0x200`, suporte a LDAC `0x10000`, suporte a dois aparelhos `0x20000`, **estado de uso (na orelha ou não) `0x400000`**.

**Outros pedidos do app:** reiniciar o fone, acordar o Bluetooth clássico, modo BLE, vídeo (três pedidos), consulta de recursos suportados, país, e avisos de rotina (infos do celular, desconexão, desvinculação). Reset de fábrica e envio de arquivo/atualização seguem fora (D-10, RULES §2).

