# SCIENCE-AUDIT

Fontes: relato do autor (11/12/2026), saídas de teste coladas pelo usuário (12/12/2026) e execuções nesta base (12/12/2026). Relato do usuário ou de sessões anteriores é rotulado como relato. Leitura de código do app: parcial (segundo o autor; o decodificador da resposta do modo jogo não foi lido a fundo).

## 1. Verificado

| ID | Afirmação | Fonte |
| --- | --- | --- |
| V-01 | O N55 expõe o serviço RFCOMM `0000FD3D-...` e o programa conecta nele | teste do usuário, Windows 11, Python 3.10 (`list` e `on`); segundo o autor |
| V-02 | Ligar, desligar e consultar o modo jogo funcionam com os bytes do SCIENCE §4 | segundo o autor, com a transcrição do teste (usuário ouviu o modo ativar e desativar) |
| V-03 | O modo jogo não persiste depois de guardar o fone na case e reconectar | teste do usuário; segundo o autor |
| V-04 | O bootstrap escolheu o Python 3.10, criou o venv e instalou os 9 `winrt-*` na versão 3.2.1 | teste do usuário; segundo o autor |
| V-05 | `test_haylou.py` (30 testes) passa no Windows do usuário, Python 3.14, em 2026-12-12 | saída colada pelo usuário; usa dublês |
| V-06 | `test_haylou.py` (39 testes, com o modo `.exe`) passa no Linux, Python 3.13.18, em 2026-12-12 | execução nesta sessão; usa dublês |
| V-07 | Formato do frame, header, trailer, opcodes `08` e `09` batem com o código do app e com o aparelho | leitura de smali, segundo o autor e V-02 |
| V-08 | O modelo interno do N55 é `T021` (tela do S40) | leitura de `EarbudModel.smali`, segundo o autor, sem teste no aparelho além do V-02 |
| V-09 | `test_install.py` falhava igual no zip original e no atual (1 falha e 15 erros, 18 testes). Histórico: o arquivo foi removido (A-01 fechada) | execução em sessão anterior |
| V-10 | O PyInstaller 6.11.1 gera um binário **Linux** a partir de `src/` com os mesmos argumentos do `build_exe.bat` (menos `winrt`); o binário roda em modo congelado sem venv (`config`, `dry on` com os bytes de V-02) e o assistente de 4 perguntas copia o executável idêntico e grava o `config.json`. Prova caminhos, módulos coletados e o fluxo do assistente; **não** prova o `.exe` do Windows nem o `winrt` empacotado (P-10) | execução nesta sessão, 2026-12-12 |
| V-11 | No Windows do usuário (Python 3.10.11, PyInstaller 6.11.1), `build_exe.bat` gerou `HaylouN55.exe` em `%LOCALAPPDATA%\haylou-windows\build\dist` e o `--selftest` passou (`winrt` dentro do exe). Fecha P-10. Não prova o assistente nem o uso do exe com o fone | saída do console enviada pelo usuário, 2026-12-12 |
| V-12 | No Windows do usuário, o assistente do `.exe` passou pelas 4 perguntas, criou o atalho e a tarefa, e o menu leu o fone. Fecha P-11 | saída do console enviada pelo usuário, 2026-12-12 |
| V-13 | Bug: o `watch` iniciado pela tarefa durante o assistente (`setup` ainda vazio) reabria o assistente numa janela oculta e travava. Observado: processos `watch` vivos e nenhum `watch.log`. Causa lida no código e reproduzida em teste; corrigido, ainda não reexecutado no Windows | usuário e `test_watch_oculto_nunca_abre_o_assistente`, 2026-12-12 |
| V-14 | Bug reproduzido e corrigido: um falso header com tamanho 0xFFFF deixava `parse_frames` esperando 65 mil bytes e escondia o frame válido atrás dele. Agora o corpo máximo é 512 (`MAX_LENGTH`). Fuzz de 20 000 rodadas com ruído: 0 frames perdidos | `/tmp` sonda + `test_header_falso_com_tamanho_gigante_nao_trava_o_parser`, 2026-12-12 (offline) |
| V-15 | Bug de segurança corrigido: `--reset-venv` com `HAYLOU_VENV` apontando para uma pasta qualquer a apagava inteira; agora exige `pyvenv.cfg` | `test_nao_apaga_pasta_que_nao_e_venv` (offline) |
| V-16 | `ensure_game_mode` enviava "ligar" mesmo sem resposta da consulta, ainda que a confirmação dependesse dessa resposta; corrigido | `test_ensure_game_mode_nao_envia_ligar_se_a_consulta_nao_responde` (offline) |
| V-17 | Fuzz do menu: 120 execuções de 400 teclas aleatórias (fone ok, mudo e que cai), janela 80x24: 0 exceções | sonda descartável, 2026-12-12 (offline, fone simulado) |
| V-18 | A suíte (83 testes, com a tela de carregamento) passa no Linux, Python 3.13.18. `pyflakes` sem achados (só o import do `--selftest`) e nenhuma sintaxe acima do 3.9 (`ast` com `feature_version=(3,9)`). Quebrando de propósito o `noinstall` e o CRLF do `.bat`, o teste novo falha | execução nesta sessão, 2026-12-12 (offline, dublês) |
| V-19 | Os 9 pacotes `winrt-*` em 3.2.1 têm wheel `win_amd64` para Python 3.9, 3.10, 3.11, 3.12 e 3.13 (`pip download --only-binary=:all: --platform win_amd64`). Prova que o pin é instalável; não prova que funcione no fone além do 3.10 (V-04) | execução nesta sessão, 2026-12-12 |
| V-21 | No Windows do usuário, com o fone **na case**: o `connection_status` do WinRT disse DISCONNECTED, o menu parou de tentar e terminou o carregamento em 9,1 s (antes passava de 63 s), e o `app.log` nasceu com as etapas e os segundos. Não prova o outro lado (fone conectado, P-36) | `app.log` e `watch.log` enviados pelo usuário, 2026-12-12 08:30 |
| V-20 | Fuzz do menu já unificado (timeout, teclas descartadas, redimensionar): 150 execuções de 400 teclas (fone ok, mudo e que cai; janelas de 44x13 a 120x40): 0 exceções e o quadro nunca passa da janela. O "mudo" responde na hora; o limite de 20 s tem teste próprio | sonda descartável, 2026-12-12 (offline, fone simulado) |

## 2. Divergências (dono)

| ID | O que se dizia | Correção adotada |
| --- | --- | --- |
| X-01 | `.exe` como passo opcional futuro (segundo o autor) | `build_exe.bat`, workflow e modo `.exe` implementados; build local executado (V-11); workflow não executado. Implementado no código |
| X-02 | Testes: `py test_haylou.py` com 30 testes (segundo o autor) | a contagem é volátil e vive só no CHANGELOG; V-05 e V-06 registram as execuções |
| X-03 | Suíte de testes única (segundo o autor) | existiu também `test_install.py`, obsoleto (V-09); removido, A-01 fechada |

## 3. Pendências (dono do status)

Prioridade: **A** bloqueia decisão ou fase · **M** verificar antes da fase · **B** baixo risco.

| ID | Pendência | Como verificar | Prio |
| --- | --- | --- | --- |
| P-01 | `gamemode off` no console | rodar e conferir de ouvido | M |
| P-02 | `watch` no fone | guardar e tirar da case; ler `watch.log`; ver `connection_status` e a espera de 3 s | A |
| P-03 | Auto-ligar do console | `config auto on` e abrir | B |
| P-04 | Menu ASCII num console Windows real | abrir e navegar | M |
| P-05 | Atalho criado pelo PowerShell (Área de Trabalho no OneDrive) | rodar a instalação | M |
| P-06 | `wscript` com `watch.vbs` em UTF-16; filho sobrevive ao `wscript` | `install-task` e checar o processo | A |
| P-07 | Tarefa no Agendador inicia no logon | logoff/logon e `watch.log` | A |
| P-08 | `--uninstall` real, com o `cmd` oculto apagando a pasta | rodar e conferir | M |
| P-09 | Atualização de instalação antiga | rodar cópia diferente | B |
| P-12 | `--uninstall` e a tarefa de logon com o exe instalado | rodar | M |
| P-13 | Resolvida em parte: `requirements.txt` fixa 3.2.1 (D-18, V-19; era sem versão e pegava o 4.x). Falta provar no fone um venv novo em Python 3.12 ou 3.13 (V-04 foi 3.10) | criar venv novo e testar no fone | B |
| P-14 | ~~Parser travava com tamanho absurdo~~ resolvida: V-14 | | |
| P-15 | Resposta tardia: agora descartada quando o eco do SN é de um pedido com timeout (teste offline). Falta ver no fone se todas as respostas ecoam o SN e como o `wait_for` do WinRT se comporta após timeout | fone | M |
| P-16 | ~~`--reset-venv` apagava sem checar `pyvenv.cfg`~~ resolvida: V-15 | | |
| P-17 | Teclas no buffer do menu: agora descartadas depois de operação com mais de 0,3 s (teste offline). Falta ver num console Windows | teste manual | B |
| P-18 | `ensure_game_mode` não reenvia mais "ligar" quando a consulta não responde (V-16). Falta provar no fone que reenviar com o modo já ligado reinicia o aparelho | teste no fone | B |
| P-19 | `sess.dev` não é renovado no console depois da case. Relato, provável | teste no fone | B |
| P-20 | Significado do payload `01 02 0B`; coincidência do byte `0B` com o ordinal no app | leitura do decodificador | B |
| P-21 | Opções além do modo jogo no fone (ANC, EQ, gestos etc.) | `scan`, `bateria`, `gesto`, `nivel`; depois um comando por vez | M |
| P-22 | Python 3.14 com os pacotes `winrt-*` | tentar instalar em 3.14 | B |
| P-23 | Efeitos colaterais ao ligar o modo (reiniciar, desligar LDAC/dois aparelhos) | observar no fone | B |
| P-25 | `--reinstall` no Windows real: varredura de `%LOCALAPPDATA%`, apagar a pasta com o exe antigo/`watch` rodando, atalho no OneDrive, tarefa recriada, `config.json` devolvido igual | rodar `build_exe.bat` com instalação existente; conferir pasta, atalho e `config.json` | A |
| P-26 | Menu sem empilhar quadros no console do autor (Windows Terminal e conhost); causa do empilhamento não reproduzida: hipóteses são quadro mais alto que a janela, `2J`/rolagem e VT desligado | abrir o menu, navegar 30 teclas, reduzir e ampliar a janela | A |
| P-24 | `install_task` grava o `watch.vbs` antes de registrar a tarefa; se o registro falha, o arquivo fica sobrando (inofensivo) | ler o código e testar com PowerShell falhando | B |
| P-28 | `input` e teclas agora em thread daemon (teste offline de que o encerramento não espera). Falta conferir Ctrl+C no console do Windows | Ctrl+C no `n55>` e no menu | B |
| P-30 | Menu com fone mudo: desiste em 20 s por operação e mostra "Tempo esgotado" (teste offline). Falta ver no fone e se o `wait_for` do WinRT deixa o canal em estado ruim depois (junto de P-15) | desligar o fone ou tirá-lo do alcance e abrir o menu | M |
| P-31 | Reinstalação copia o exe antes de apagar e tenta 4 vezes (offline). Falta um exe travado de verdade (watch rodando, antivírus) | rodar `--reinstall` com o `watch` ativo | M |
| P-32 | `STOP_WATCH_PS` só casa `watch` no fim da linha: testado com a regex em Python, nunca no PowerShell com processos reais | `install-task`, depois `--reinstall`, e ver que só o watch caiu | M |
| P-33 | Release em rascunho por tag `v*`: o workflow nunca foi executado (tag igual a `VERSION`, `gh release create --draft`, permissão `contents: write`, exe anexado) | subir a tag `v1.2.2` e abrir o rascunho em Releases | A |
| P-34 | `build_exe.bat noinstall`, o `python` do PATH sem o launcher `py` e o arquivo em CRLF: só lidos e testados como texto | rodar no Windows e no workflow | M |
| P-35 | Tela de carregamento do menu: indicador, etapas, segundos e `Q` para seguir sem o fone, e a mensagem de "Sem elo" com o motivo (testes offline). Falta ver no console do autor com o fone ligado e desconectado, e medir onde vão os segundos da abertura | abrir o menu com o fone conectado, desconectado e fora do alcance | M |
| P-36 | Metade provada (V-21): DISCONNECTED com o fone na case. Falta CONNECTED com o fone conectado (testado só com dublê). Se mentir, o programa recusa um fone que funcionaria. O `watch` usa a mesma propriedade (P-02) | com o fone conectado, desconectado e na case, abrir o menu e rodar `status` | A |
| P-37 | `--reinstall` por versão (D-23) no Windows real: `instalado.json` gravado, comparação de versão, troca só do exe com o `watch` rodando, reparo (atalho, tarefa, exe que não confere, `config.json` perdido), `--clean`. Só testado com dublês | rodar `build_exe.bat` com (a) versão antiga instalada e `VERSION` subida, (b) a mesma versão, (c) `--reinstall --clean` | A |
| P-38 | Curva de EQ por `0xD1` (6 bytes por banda: ganho, freq, Q): vista só na tela de teste do app. Leitura do smali (SCIENCE §8): o app não converte nada; dicas `Gain[dB]`, `Freq[Hz]`, `Q * 100`; barra normal ±12. Escala do ganho (dB inteiro, décimos ou posição 0 a 24), faixas de freq e Q, número de bandas do N55, tratamento de sinal e se o fone aplica na hora: **não conhecidos**. Um ganho errado pode ficar alto demais | `eqtest` (D-24, P-42): fone fora da orelha junto ao microfone do celular, tom na frequência da banda, ganho 0, 1, 2 e 3 numa banda, anotar a variação em dB num medidor; só então subir o teto | A |
| P-42 | `eqtest` (D-24): bytes, validações, teto, confirmação e `reset` testados só offline, com dublê (11 testes; removendo cada proteção os testes falham). Nunca enviado ao fone. Não se sabe se o N55 aceita o `0xD1`, se responde com código 0 e se aplica sem o preset `custom` | `eqtest 1 1000 1`, depois `eqtest 1 1000 1 enviar`; ver a resposta e conferir de ouvido, com `eqtest reset` à mão | A |
| P-39 | Efeitos de EQ da nuvem do app chegam ao fone como arquivo (`BtSendFile2DevRequest`): não lido a fundo e não portado (parece transferência de arquivo, risco de dano) | ler o fluxo `DeviceVoiceViewModel.K/R` antes de decidir | M |
| P-40 | Configs estendidas sem uso no Windows (modo de áudio 1, atender sozinho 3, teste de ponteira 5/6, alerta de perda 12, modo de escuta 13): ids lidos, payloads não decodificados, e o N55 pode não declarar suporte | `scan` com leitura (op `F3`) de cada id; só depois pensar em escrever | M |
| P-41 | Leituras extras (série, país, protocolo, codec, MACs, TWS, estado de uso): máscaras lidas, formato da resposta não verificado | `raw` com as máscaras e comparar com o app | B |
| P-29 | `watch` agora consulta a cada 1 s (era 3); o limite continua existindo e o evento `connection_status_changed` não foi tentado. Antes: guardar e tirar da case em menos de 3 s não é visto e o modo fica desligado. Alternativas: evento `connection_status_changed` ou conferir o modo a cada N s | fone | M |
