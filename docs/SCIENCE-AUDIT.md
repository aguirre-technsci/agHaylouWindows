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
| V-09 | `test_install.py` falha igual no zip original e no atual (1 falha e 15 erros, 18 testes) | execução nesta sessão |
| V-10 | O PyInstaller 6.11.1 gera um binário **Linux** a partir de `src/` com os mesmos argumentos do `build_exe.bat` (menos `winrt`); o binário roda em modo congelado sem venv (`config`, `dry on` com os bytes de V-02) e o assistente de 4 perguntas copia o executável idêntico e grava o `config.json`. Prova caminhos, módulos coletados e o fluxo do assistente; **não** prova o `.exe` do Windows nem o `winrt` empacotado (P-10) | execução nesta sessão, 2026-12-12 |
| V-11 | No Windows do usuário (Python 3.10.11, PyInstaller 6.11.1), `build_exe.bat` gerou `HaylouN55.exe` em `%LOCALAPPDATA%\haylou-windows\build\dist` e o `--selftest` passou (`winrt` dentro do exe). Fecha P-10. Não prova o assistente nem o uso do exe com o fone | saída do console enviada pelo usuário, 2026-12-12 |
| V-12 | No Windows do usuário, o assistente do `.exe` passou pelas 4 perguntas, criou o atalho e a tarefa, e o menu leu o fone. Fecha P-11 | saída do console enviada pelo usuário, 2026-12-12 |
| V-13 | Bug: o `watch` iniciado pela tarefa durante o assistente (`setup` ainda vazio) reabria o assistente numa janela oculta e travava. Observado: processos `watch` vivos e nenhum `watch.log`. Causa lida no código e reproduzida em teste; corrigido, ainda não reexecutado no Windows | usuário e `test_watch_oculto_nunca_abre_o_assistente`, 2026-12-12 |
| V-14 | Bug reproduzido e corrigido: um falso header com tamanho 0xFFFF deixava `parse_frames` esperando 65 mil bytes e escondia o frame válido atrás dele. Agora o corpo máximo é 512 (`MAX_LENGTH`). Fuzz de 20 000 rodadas com ruído: 0 frames perdidos | `/tmp` sonda + `test_header_falso_com_tamanho_gigante_nao_trava_o_parser`, 2026-12-12 (offline) |
| V-15 | Bug de segurança corrigido: `--reset-venv` com `HAYLOU_VENV` apontando para uma pasta qualquer a apagava inteira; agora exige `pyvenv.cfg` | `test_nao_apaga_pasta_que_nao_e_venv` (offline) |
| V-16 | `ensure_game_mode` enviava "ligar" mesmo sem resposta da consulta, ainda que a confirmação dependesse dessa resposta; corrigido | `test_ensure_game_mode_nao_envia_ligar_se_a_consulta_nao_responde` (offline) |
| V-17 | Fuzz do menu: 120 execuções de 400 teclas aleatórias (fone ok, mudo e que cai), janela 80x24: 0 exceções | sonda descartável, 2026-12-12 (offline, fone simulado) |

## 2. Divergências (dono)

| ID | O que se dizia | Correção adotada |
| --- | --- | --- |
| X-01 | `.exe` como passo opcional futuro (segundo o autor) | `build_exe.bat`, workflow e modo `.exe` implementados; build local executado (V-11); workflow não executado. Implementado no código |
| X-02 | Testes: `py test_haylou.py` com 30 testes (segundo o autor) | a contagem é volátil e vive só no CHANGELOG; V-05 e V-06 registram as execuções |
| X-03 | Suíte de testes única (segundo o autor) | existe também `test_install.py`, obsoleto (V-09); decisão em A-01 |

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
| P-13 | `requirements.txt` sem versão: venv novo pega o `winrt` 4.x, não o 3.2.1 validado | criar venv novo e testar no fone | M |
| P-14 | ~~Parser travava com tamanho absurdo~~ resolvida: V-14 | | |
| P-15 | Resposta atrasada aceita (só o opcode é comparado, SN ignorado). Relato de sessão anterior | teste com resposta fora de ordem | M |
| P-16 | ~~`--reset-venv` apagava sem checar `pyvenv.cfg`~~ resolvida: V-15 | | |
| P-17 | Teclas no buffer do menu viram a próxima escolha. Relato de sessão anterior | teste manual | B |
| P-18 | `ensure_game_mode` não reenvia mais "ligar" quando a consulta não responde (V-16). Falta provar no fone que reenviar com o modo já ligado reinicia o aparelho | teste no fone | B |
| P-19 | `sess.dev` não é renovado no console depois da case. Relato, provável | teste no fone | B |
| P-20 | Significado do payload `01 02 0B`; coincidência do byte `0B` com o ordinal no app | leitura do decodificador | B |
| P-21 | Opções além do modo jogo no fone (ANC, EQ, gestos etc.) | `scan`, `bateria`, `gesto`, `nivel`; depois um comando por vez | M |
| P-22 | Python 3.14 com os pacotes `winrt-*` | tentar instalar em 3.14 | B |
| P-23 | Efeitos colaterais ao ligar o modo (reiniciar, desligar LDAC/dois aparelhos) | observar no fone | B |
| P-25 | `--reinstall` no Windows real: varredura de `%LOCALAPPDATA%`, apagar a pasta com o exe antigo/`watch` rodando, atalho no OneDrive, tarefa recriada, `config.json` devolvido igual | rodar `build_exe.bat` com instalação existente; conferir pasta, atalho e `config.json` | A |
| P-26 | Menu sem empilhar quadros no console do autor (Windows Terminal e conhost); causa do empilhamento não reproduzida: hipóteses são quadro mais alto que a janela, `2J`/rolagem e VT desligado | abrir o menu, navegar 30 teclas, reduzir e ampliar a janela | A |
| P-24 | `install_task` grava o `watch.vbs` antes de registrar a tarefa; se o registro falha, o arquivo fica sobrando (inofensivo) | ler o código e testar com PowerShell falhando | B |
| P-28 | Suspeita (não reproduzida): Ctrl+C no `n55>` com o `input` rodando em thread pode segurar o encerramento até um Enter, porque o `asyncio.run` espera a thread | Ctrl+C no console do Windows | B |
| P-29 | `watch` consulta a conexão a cada 3 s: guardar e tirar da case em menos de 3 s não é visto e o modo fica desligado. Alternativas: evento `connection_status_changed` ou conferir o modo a cada N s | fone | M |
