# ARCHITECTURE

Status (2026-12-12, versão 1.2.2, união das linhas A e B, D-17): código escrito para console, menu ASCII, `watch`, instalação, tarefa de logon, desinstalação e modo `.exe`. No fone real só o modo jogo foi provado (SCIENCE-AUDIT V-01 a V-03). Escopo: o que NÃO se constrói está em RULES §2.

## 1. Ambiente alvo (dono)

| Item | Valor |
| --- | --- |
| Sistema | Windows 11 |
| Fone | Haylou Flowbuds N55, modelo interno T021, pareado e conectado ao Windows, fechado no app do celular |
| Python (fonte) | 3.9 a 3.13; testado no fone com 3.10 (V-04) |
| Python (testes offline) | 3.13 no Linux e 3.14 no Windows do usuário (V-05, V-06) |
| Transporte | Bluetooth clássico, RFCOMM, UUID `0000FD3D-0000-1000-8000-00805F9B34FB` |
| API | WinRT pelos pacotes `winrt-*` (`requirements.txt`) |

## 2. Visão geral

```
haylou-windows.py (entrada, console, watch, despacho de comandos)
   ├─ haylou_commands.py cmd_* (consultar/alterar opções), ensure_game_mode, config
   ├─ haylou_boot.py     venv, instalação, tarefa de logon, desinstalação, assistente do .exe
   ├─ haylou_config.py   config.json, watch.log, trava de instância única
   ├─ haylou_session.py  conexão RFCOMM com o fone, leitura de valores
   │     └─ haylou_protocol.py   frames e atributos (funções puras)
   └─ menu_ascii.py      menu opcional (lê comandos da entrada)
```

Fluxo de uma execução: `main()` → (`--selftest` e `--uninstall` saem antes de tudo) → `ensure_python()` (relança no venv; no `.exe` não faz nada) → `first_run_setup()` → comando direto, menu ou console.

## 3. Componentes

| Módulo | Função pública principal | Depende de |
| --- | --- | --- |
| `haylou-windows.py` | `main`, `handle`, `console`, `watch`, `open_menu` | todos |
| `haylou_commands.py` | `cmd_*`, `ensure_game_mode`, `cmd_config` | config, protocol, session |
| `haylou_protocol.py` | `build_packet`, `decode_game_mode`, `ATTRS`, parser de frames | nada |
| `haylou_session.py` | `Session`, `find_device`, `read_attr`, `send_set` | protocol, winrt |
| `haylou_config.py` | `load_config`, `save_config`, `log`, `single_instance`, `run_daemon`, `VERSION` | stdlib |
| `haylou_boot.py` | `ensure_python`, `first_run_setup`, `install_task`, `remove_task`, `uninstall`, `reinstall`, `find_config` | config, stdlib |
| `menu_ascii.py` | `Menu` (`render` monta o quadro, `paint` escreve só o que mudou, `enable_vt`) | `haylou_commands` (passado ao `Menu`), config (`run_daemon`) |

**Regras de fronteira:** ver RULES §3. O menu recebe o módulo `haylou_commands` e usa seus nomes; o teste `test_menu_encontra_todos_os_nomes_na_entrada` confere que todos existem.

## 4. Layout do repositório

| Existe | Caminho |
| --- | --- |
| sim | `src/`: `haylou-windows.py`, `haylou_*.py`, `menu_ascii.py`, `requirements.txt` (tudo junto) |
| sim | `tests/`: `test_haylou.py` (suíte única, offline) |
| sim | `scripts/build_exe.bat` (`noinstall` só gera; `.bat` funciona (V-11), gravado em CRLF), `.github/workflows/build-exe.yml` (artefato manual; tag `v*` cria Release em rascunho; nunca executado, P-33) |
| sim | `README.md`, `CLAUDE.md`, `docs/`, `LICENSE`, `.gitignore`, `.gitattributes` (`.bat` em CRLF) |

## 5. Dados e estado

- **Pasta instalada:** `%LOCALAPPDATA%\haylou-windows` (`APP_DIR`): cópias dos arquivos (ou `HaylouN55.exe`), `venv/` (só na versão Python), `config.json`, `instalado.json` (versão e hash do exe instalado, D-23), `watch.log` (+ `.old`), `app.log` (+ `.old`, diagnóstico do menu e do console, D-21), `watch.lock`, `watch.vbs`, `build/` (só em quem gera o `.exe`: `venv/`, `work/`, `dist/`, `pip-cache/`, `pyinstaller/`).
- **`config.json`:** `auto_on` (bool, padrão `false`), `auto_on_delay` (0 a 60 s, padrão 3.0), `menu` (bool, padrão `false`), `setup` (`""`, `"done"`, `"declined"`). Valor ausente ou inválido cai no padrão. Lido também com BOM (editores do Windows gravam). Gravação atômica.
- **`instalado.json`:** `version` (o `VERSION` do exe copiado) e `sha256` (hash dele). Gravado a cada cópia do exe; o `--reinstall` compara com ele (D-23). Sem ele a versão instalada é "desconhecida" e vale a comparação de bytes.
- **Tarefa do Agendador:** `Haylou N55 Modo Jogo`, no logon, só para o usuário; `wscript.exe //B watch.vbs` → processo do programa com janela oculta (D-05).
- **Atalho:** `Haylou N55.lnk` na Área de Trabalho.
- **Instância única do `watch`:** trava de arquivo (`msvcrt`).

## 6. Interface de comandos

Ver BUILD §3 e a ajuda do programa (`help`). Os comandos além do modo jogo (ANC, EQ, gestos etc.) foram lidos no código do app e **não** foram testados no fone (P-21). `eqtest` (curva de EQ, EXPERIMENTAL) só existe no console, não no menu (D-24). Interfaces: console de comandos, menu ASCII e, no futuro, uma janela do Windows (planejada, não construída; D-25, A-11).

## 7. Erros

| Situação | Comportamento |
| --- | --- |
| Fone não conectado | `watch` aguarda e tenta de novo; console avisa e reconecta no comando seguinte |
| Sem resposta do fone | mensagem "Sem resposta do fone."; `ensure_game_mode` tenta até 6 vezes |
| Código de resposta diferente de `00` | mostra o código e o payload crus |
| Sem console (pythonw, Agendador, `.exe` oculto) | nunca chama `input()`; registra em `watch.log` |
| Cópia da instalação não confere | não apaga os originais, não marca `setup` |
| Pasta com nome errado no `--uninstall` | recusa |
| Atalho falha | avisa, marca `setup: done` mesmo assim, ensina o `--install` |
| `--reinstall --clean` não apaga algo | para antes de copiar; o `config.json` fica em `%TEMP%\haylou-reinstall-*` |
| `--reinstall` sem `config.json` em lugar nenhum | segue; o assistente roda na próxima abertura |
| `--reinstall` (por versão): a cópia do exe falha | para; nada mais é alterado (o `config.json` nem é tocado) |
| Console menor que 45x14 | o menu mostra só "Janela pequena" |
| Fone mudo no menu | cada operação desiste em 20 s ("Tempo esgotado"), fecha a conexão e o menu segue (P-30) |
| Cópia do exe falha na reinstalação | tenta 4 vezes; se não der, nada foi apagado (D-17, P-31) |
| Fone desconectado do Windows (`connection_status`) | `Session.ensure` falha na hora com a explicação, sem tentar abrir o canal (P-36) |
| Menu sem elo com o fone (desconectado, não pareado, mudo) | tela de carregamento termina em "Sem elo com o fone." com o motivo; entrar numa categoria tenta de novo (D-20); se for pareado mas desconectado, oferece "Tentar novamente" (D-22) |
| Tag da Release diferente de `VERSION` | o workflow falha antes de gerar o exe (D-19) |

## 8. Parte isolada de maior risco: comandos que alteram o fone

Qualquer comando de escrita muda estado real do aparelho; alguns podem reiniciar o fone ou desligar LDAC e a conexão de dois aparelhos. Pontos não verificados: reenvio de "ligar" sem confirmar o estado (P-18), resposta atrasada aceita (P-15), parser com tamanho absurdo (P-14), conexão velha no console (P-19). Opções além do modo jogo: P-21. Curva de EQ (`eqtest`): a escala do ganho não foi medida, por isso simula por padrão, tem teto e confirmação (D-24, P-38, P-42).

## 9. Testes

Estratégia em RULES §5 e BUILD §8: `test_haylou.py` offline, com dublês; checklist manual no STATE.

## 10. Decisões tomadas (dono)

| ID | Decisão | Motivo | Origem |
| --- | --- | --- | --- |
| D-01 | O console é a tela inicial; o menu ASCII é opcional (`config menu on`) | pedido do autor; console é o fluxo validado | PROJETO §16 |
| D-02 | Venv e `config.json` em `%LOCALAPPDATA%\haylou-windows` | OneDrive não deve sincronizar milhares de arquivos | PROJETO §2 |
| D-03 | Python 3.9–3.13, preferência 3.12, 3.11, 3.10, 3.13, 3.9; 3.14 excluído | pacotes `winrt-*` exigem 3.9+; 3.14 não testado (P-22) | PROJETO §2 |
| D-04 | 1ª execução decidida por `setup` no `config.json`; clone git → copia e mantém originais (a parte de copiar arquivos foi revogada por D-16) | não repetir pergunta; não sujar o repositório | PROJETO §2.2 |
| D-05 | Tarefa de logon via `wscript //B` + `watch.vbs` em UTF-16, janela oculta, sem esperar | nada aparece na tela; acentos no caminho | PROJETO §2.1 |
| D-06 | Código dividido em arquivos (`APP_FILES` saiu em D-16; vale o `--hidden-import`) | arquivo único passava de 1000 linhas | PROJETO §17 |
| D-07 | pip fixado em 25.3 e `--disable-pip-version-check` | reprodutibilidade (aceita Python ≥ 3.9) | PROJETO §17 |
| D-08 | `.exe` PyInstaller `--onefile --console`, que se instala copiando a si mesmo; assistente de 4 perguntas com padrões; no assistente o menu vem como padrão "sim" | uso sem Python; primeiro uso guiado. Revisável: o padrão do menu difere de D-01 só no assistente | esta sessão (2026-12-12) |
| D-09 | `haylou_boot.py` e `haylou_config.py` só com biblioteca padrão | rodam antes do `winrt` existir | código |
| D-10 | Firmware e reset de fábrica não portados | risco | relato do autor |
| D-11 | Layout `src/` (programa), `tests/`, `scripts/`, `docs/`; a raiz só tem README, LICENSE, CLAUDE.md, `.gitignore`. `_is_repo` procura o `.git` em `src/` e na pasta acima | raiz enxuta; o instalador continua copiando só `APP_FILES` | esta sessão (2026-12-12) |
| D-12 | Build e execução não gravam no repositório: tudo do build em `%LOCALAPPDATA%\haylou-windows\build`; sem `__pycache__` | o repositório fica no OneDrive; um `.build-venv` lá dentro ficou com o `pip` incompleto (causa não provada) | esta sessão (2026-12-12) |
| D-13 | `HaylouN55.exe --reinstall` (chamado no fim do `build_exe.bat`): guarda o `config.json` (esperado, senão varredura de `%LOCALAPPDATA%` com validação das chaves), copia o exe (**antes** de apagar, D-17), apaga a pasta instalada **exceto `build\`**, devolve o `config.json`, refaz atalho e tarefa. Pergunta `[S/n]` antes de apagar (RULES §1). Pulado quando `CI` está definida | pedido do autor (pasta sem sobras, configuração preservada). `build\` fica porque o exe novo roda de lá e o venv de build evita reinstalar pacotes; o pedido era "apagar tudo", então é revisável | esta sessão (2026-12-12) |
| D-14 | O menu escreve cada linha com posição absoluta (`ESC[l;1H`), só as que mudaram, sem `\n` e sem `2J`; quadro limitado à altura e largura da janela; `ctypes` liga o VT; sem VT usa `cls` | `\n` na última linha rola a tela e `2J` empilha o quadro velho no histórico; causa do empilhamento no console do autor não reproduzida (P-26) | esta sessão (2026-12-12) |

| D-15 | Comandos movidos de `haylou-windows.py` para `haylou_commands.py`; o menu o recebe direto (fim do `sys.modules[__name__]`). Leitura de tecla e `input` rodam em thread daemon (`run_daemon`). `watch` confere a conexão a cada 1 s (era 3). Resposta tardia é descartada só se o eco do SN for de um pedido que deu timeout | auditoria (AUDITORIA §3.2, P-15, P-28, P-29); comportamento do fone não alterado | esta sessão (2026-12-12) |

| D-16 | Só o `.exe` se instala (assistente, atalho, tarefa, desinstalação, reinstalação). Rodar o código-fonte nunca copia nem instala; o venv de bootstrap fica como modo de desenvolvimento e plano B se o antivírus barrar o exe. Saem `APP_FILES`, `OBSOLETE_FILES`, `_move_files`, `_is_repo`, `_run_installed` e a tarefa com `pythonw`. Fica a parada de `pythonw` no `STOP_WATCH_PS`, para instalações antigas | autor usa só o `.exe` (A-07 fechada); a cópia de arquivos era o trecho com mais estados (git x não, mover x copiar) e duplicava o que o exe já faz. O venv ficou: é a única forma provada no fone (V-04), custa ~90 linhas e não depende da instalação | esta sessão (2026-12-12) |
| D-17 | União de duas linhas do projeto: base = a que tem `haylou_commands.py`, menu por posição absoluta e só o `.exe` se instala (D-14 a D-16); entram da outra `STOP_WATCH_PS` preciso, cópia do exe com 4 tentativas e **antes** de apagar a pasta, limite de 20 s por operação do menu, descarte de teclas durante operação lenta, redesenho ao redimensionar, `VERSION` no título, BOM no `config.json`, `noinstall`. IDs que tinham outro sentido na outra linha (V-14 a V-16, P-17, P-25 a P-28, D-13 a D-15) ficam com o significado daqui; o que veio de lá recebe IDs novos (V-18+, P-30+, D-17+) | duas cópias divergentes do mesmo ponto de partida; manter uma só linha de numeração | esta sessão (2026-12-12) |
| D-18 | Os 9 `winrt-*` ficam fixados em `==3.2.1` (o validado no fone, V-04) até haver motivo e teste no fone para o 4.x. Provisório (A-02, P-13) | build reprodutível; um venv novo não pega o 4.x sem teste. Há wheel de Windows 64 bits em Python 3.9 a 3.13 (V-19) | esta sessão (2026-12-12) |
| D-19 | Release em **rascunho**: tag `v*` (igual a `VERSION`) roda os testes, gera o exe com `build_exe.bat noinstall` e cria a Release em rascunho com o exe; quem publica é o autor. O código-fonte é o "Source code (zip)" que o GitHub já anexa. O workflow tem só a permissão `contents: write`. `.bat` em CRLF via `.gitattributes` | publicar é irreversível (RULES §4): o autor confere antes. Nunca executado (P-33) | esta sessão (2026-12-12) |
| D-20 | O menu abre numa tela de carregamento (indicador, etapa, segundos, `Q` segue sem o fone) que conecta, liga o modo jogo (se `auto`) e lê todas as opções de uma vez; a `Session` avisa a etapa por `step`. Valores lidos valem 30 s ao entrar numa categoria. Sem elo, o menu mostra o motivo em vez de "Bem-vindo" | no console do autor o menu parecia travado com o fone desconectado e demorava a abrir; a espera passa a ser visível e curta de abandonar | esta sessão (2026-12-12) |
| D-21 | `app.log` separado do `watch.log`: `trace()` só grava em arquivo (o log do `watch` imprime e grava). Registra etapas com tempo, erros, timeouts e alterações no fone; rotação em 200 KB. Sem telemetria (RULES §2) | o menu lento não deixava rastro; imprimir no meio do menu estragaria o quadro | esta sessão (2026-12-12) |
| D-22 | Fone pareado mas desconectado (`Session.unplugged`, marcada por `_require_connected`): depois da tentativa que falhou, o menu troca a janela da direita por "Tentar novamente" / "Seguir sem o fone" (Enter, setas, `R`, `Esc`). Tentar de novo refaz o carregamento inteiro (com o auto-ligar, se ele ainda não deu certo) e mostra "Ainda sem conexão." se continuar fora. Outras falhas (não pareado, mudo) seguem com a dica antiga | antes a única saída era lembrar de entrar numa categoria ou usar Status > Reconectar | pedido do autor (2026-12-12) |
| D-23 | `HaylouN55.exe --reinstall` (o build chama) compara a versão instalada com o `VERSION` deste exe, lida de `instalado.json` (versão + sha256, gravado a cada cópia do exe; sem ele a versão é "desconhecida" e conta como antiga). **Mais antiga ou desconhecida:** pergunta `[S/n]` e troca só o exe; confere atalho e tarefa (refaz só o que faltar; reinicia o `watch` se havia tarefa); `config.json`, logs e `build\` nem são tocados. **Mesma versão:** pergunta `[s/N]` "Reparar?" (troca o exe só se não confere com o registro; recupera o `config.json` perdido; refaz atalho e `watch.vbs`) e, se não, `[s/N]` "Trocar mesmo assim?"; exe idêntico: "Nada a fazer". **Instalada mais nova:** pergunta com padrão não. **Nada instalado:** instalação completa (D-13). `--reinstall --clean` mantém a reinstalação limpa de D-13. Versões comparam por número (`1.10.0` > `1.9.0`) | o build perdia tempo refazendo o que já estava certo. Só há um arquivo de programa, então "só a diferença" = o exe mais a conferência do que o acompanha. O PyInstaller não gera o mesmo arquivo duas vezes, então o que decide é o número: **`VERSION` tem de subir** a cada mudança que o autor quer instalada sem a pergunta de "mesma versão" (A-09). Não executado no Windows (P-37) | pedido do autor, esta sessão (2026-12-12) |
| D-24 | `eqtest` (só console, não no menu) monta a curva do op `0xD1` (6 bytes por banda: ganho, freq, Q×100, 2 bytes big-endian, até 10 bandas, limite meu). **Simula por padrão**; só envia com `enviar` no fim **e** confirmação `[s/N]` (sem console ou Ctrl+C = não). Teto de ganho da sessão começa em **3** e sobe só por `eqtest teto <n>`, no máximo **12** (fim de escala da barra do app). Ganho só de 0 para cima: a tela de teste do app só aceita dígitos e um negativo em complemento de dois pode virar ganho enorme se o fone ler sem sinal (não verificado). Freq 20 a 20000 Hz, Q 0,1 a 10. Sem leitura de volta (a consulta não é conhecida): o "aceito" do fone não prova que o som mudou. `eqtest reset` = `eq padrao`. Perfis em arquivo e tela de EQ no menu ficam para depois da medição | decide A-10: medir a escala usando o próprio modo experimental. O teto 12 é seguro sob as três hipóteses de escala (dB inteiro = +12 dB; décimos = 1,2 dB; posição 0 a 24 com 12 = plano), e o erro perigoso (achar que são décimos e mandar 30 sendo dB) é barrado pelo teto | pedido do autor ("pode seguir"), esta sessão (2026-12-12). Offline com dublês, nunca enviado ao fone (P-42) |
| D-25 | **Três níveis de interface, só dois oferecidos hoje.** (1) Sem interface: o console de comandos digitados (`n55>`); o `watch` sem janela, iniciado pela tarefa de logon, é um modo de rodar e não uma tela. (2) Menu ASCII, com setas. (3) **Janela do Windows: planejada, não construída.** Hoje o assistente de primeiro uso (D-08, passo 4, "Tela inicial") pergunta só "Abrir o menu ao iniciar?" e grava `menu` (booleano) no `config.json`; `config menu on|off`, `--menu` e `--no-menu` mudam depois (padrão sem assistente: console, D-01; padrão no assistente: menu, D-08). **A janela não vira opção no assistente enquanto não existir**: oferecer uma escolha que não leva a nada não faz sentido. Quando existir, o passo 4 passa a perguntar entre console, menu e janela, e a chave `menu` (booleano) é trocada por uma de três valores, **lendo o `menu` antigo** para não quebrar `config.json` já gravados. Em aberto (A-11): tecnologia (tkinter, da biblioteca padrão, segue a RULES §1; outra exige justificativa no CHANGELOG), empacotamento (o `.exe` é `--console`, D-08; uma janela pode pedir build sem console ou um segundo exe), escopo da primeira versão e se o criador de perfil de EQ nasce nela. O ícone de bandeja continua fora (RULES §2) | o autor quer, no futuro, uma janela de Windows bem cuidada; fica registrado para a ideia não se perder e para não ser oferecida antes da hora | pedido do autor, esta sessão (2026-12-12). Só documentação: nenhum código mudou |

## 11. Fora de escopo

Ver RULES §2.
