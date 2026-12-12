# ARCHITECTURE

Status (2026-12-12): código escrito para console, menu ASCII, `watch`, instalação, tarefa de logon, desinstalação e modo `.exe`. No fone real só o modo jogo foi provado (SCIENCE-AUDIT V-01 a V-03). Escopo: o que NÃO se constrói está em RULES §2.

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
haylou-windows.py (entrada, comandos, console, watch)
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
| `haylou-windows.py` | `main`, `handle`, `ensure_game_mode`, `watch`, `cmd_config` | todos |
| `haylou_protocol.py` | `build_packet`, `decode_game_mode`, `ATTRS`, parser de frames | nada |
| `haylou_session.py` | `Session`, `find_device`, `read_attr`, `send_set` | protocol, winrt |
| `haylou_config.py` | `load_config`, `save_config`, `log`, `single_instance` | stdlib |
| `haylou_boot.py` | `ensure_python`, `first_run_setup`, `install_task`, `remove_task`, `uninstall`, `reinstall`, `find_config` | config, stdlib |
| `menu_ascii.py` | `Menu` (`render` monta o quadro, `paint` escreve só o que mudou, `enable_vt`) | entrada (por `sys.modules`) |

**Regras de fronteira:** ver RULES §3. O menu acessa a entrada por nome; o teste `test_menu_encontra_todos_os_nomes_na_entrada` confere que todos os nomes existem.

## 4. Layout do repositório

| Existe | Caminho |
| --- | --- |
| sim | `src/`: `haylou-windows.py`, `haylou_*.py`, `menu_ascii.py`, `requirements.txt` (tudo junto: é o que `APP_FILES` leva) |
| sim | `tests/`: `test_haylou.py` (suíte válida), `test_install.py` (obsoleto, A-01) |
| sim | `scripts/build_exe.bat`, `.github/workflows/build-exe.yml` (`.bat` funciona (V-11); workflow não executado) |
| sim | `README.md`, `CLAUDE.md`, `docs/`, `LICENSE`, `.gitignore` |

## 5. Dados e estado

- **Pasta instalada:** `%LOCALAPPDATA%\haylou-windows` (`APP_DIR`): cópias dos arquivos (ou `HaylouN55.exe`), `venv/` (só na versão Python), `config.json`, `watch.log` (+ `.old`), `watch.lock`, `watch.vbs`, `build/` (só em quem gera o `.exe`: `venv/`, `work/`, `dist/`, `pip-cache/`, `pyinstaller/`).
- **`config.json`:** `auto_on` (bool, padrão `false`), `auto_on_delay` (0 a 60 s, padrão 3.0), `menu` (bool, padrão `false`), `setup` (`""`, `"done"`, `"declined"`). Valor ausente ou inválido cai no padrão. Gravação atômica.
- **Tarefa do Agendador:** `Haylou N55 Modo Jogo`, no logon, só para o usuário; `wscript.exe //B watch.vbs` → processo do programa com janela oculta (D-05).
- **Atalho:** `Haylou N55.lnk` na Área de Trabalho.
- **Instância única do `watch`:** trava de arquivo (`msvcrt`).

## 6. Interface de comandos

Ver BUILD §3 e a ajuda do programa (`help`). Os comandos além do modo jogo (ANC, EQ, gestos etc.) foram lidos no código do app e **não** foram testados no fone (P-21).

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
| `--reinstall` não apaga algo | para antes de copiar; o `config.json` fica em `%TEMP%\haylou-reinstall-*` |
| `--reinstall` sem `config.json` em lugar nenhum | segue; o assistente roda na próxima abertura |
| Console menor que 45x14 | o menu mostra só "Janela pequena" |

## 8. Parte isolada de maior risco: comandos que alteram o fone

Qualquer comando de escrita muda estado real do aparelho; alguns podem reiniciar o fone ou desligar LDAC e a conexão de dois aparelhos. Pontos não verificados: reenvio de "ligar" sem confirmar o estado (P-18), resposta atrasada aceita (P-15), parser com tamanho absurdo (P-14), conexão velha no console (P-19). Opções além do modo jogo: P-21.

## 9. Testes

Estratégia em RULES §5 e BUILD §8: `test_haylou.py` offline, com dublês; checklist manual no STATE.

## 10. Decisões tomadas (dono)

| ID | Decisão | Motivo | Origem |
| --- | --- | --- | --- |
| D-01 | O console é a tela inicial; o menu ASCII é opcional (`config menu on`) | pedido do autor; console é o fluxo validado | PROJETO §16 |
| D-02 | Venv e `config.json` em `%LOCALAPPDATA%\haylou-windows` | OneDrive não deve sincronizar milhares de arquivos | PROJETO §2 |
| D-03 | Python 3.9–3.13, preferência 3.12, 3.11, 3.10, 3.13, 3.9; 3.14 excluído | pacotes `winrt-*` exigem 3.9+; 3.14 não testado (P-22) | PROJETO §2 |
| D-04 | 1ª execução decidida por `setup` no `config.json`; clone git → copia e mantém originais | não repetir pergunta; não sujar o repositório | PROJETO §2.2 |
| D-05 | Tarefa de logon via `wscript //B` + `watch.vbs` em UTF-16, janela oculta, sem esperar | nada aparece na tela; acentos no caminho | PROJETO §2.1 |
| D-06 | Código dividido em arquivos, com `APP_FILES` | arquivo único passava de 1000 linhas | PROJETO §17 |
| D-07 | pip fixado em 25.3 e `--disable-pip-version-check` | reprodutibilidade (aceita Python ≥ 3.9) | PROJETO §17 |
| D-08 | `.exe` PyInstaller `--onefile --console`, que se instala copiando a si mesmo; assistente de 4 perguntas com padrões; no assistente o menu vem como padrão "sim" | uso sem Python; primeiro uso guiado. Revisável: o padrão do menu difere de D-01 só no assistente | esta sessão (2026-12-12) |
| D-09 | `haylou_boot.py` e `haylou_config.py` só com biblioteca padrão | rodam antes do `winrt` existir | código |
| D-10 | Firmware e reset de fábrica não portados | risco | relato do autor |
| D-11 | Layout `src/` (programa), `tests/`, `scripts/`, `docs/`; a raiz só tem README, LICENSE, CLAUDE.md, `.gitignore`. `_is_repo` procura o `.git` em `src/` e na pasta acima | raiz enxuta; o instalador continua copiando só `APP_FILES` | esta sessão (2026-12-12) |
| D-12 | Build e execução não gravam no repositório: tudo do build em `%LOCALAPPDATA%\haylou-windows\build`; sem `__pycache__` | o repositório fica no OneDrive; um `.build-venv` lá dentro ficou com o `pip` incompleto (causa não provada) | esta sessão (2026-12-12) |
| D-13 | `HaylouN55.exe --reinstall` (chamado no fim do `build_exe.bat`): guarda o `config.json` (esperado, senão varredura de `%LOCALAPPDATA%` com validação das chaves), apaga a pasta instalada **exceto `build\`**, copia o exe, devolve o `config.json`, refaz atalho e tarefa. Pergunta `[S/n]` antes de apagar (RULES §1). Pulado quando `CI` está definida | pedido do autor (pasta sem sobras, configuração preservada). `build\` fica porque o exe novo roda de lá e o venv de build evita reinstalar pacotes; o pedido era "apagar tudo", então é revisável | esta sessão (2026-12-12) |
| D-14 | O menu escreve cada linha com posição absoluta (`ESC[l;1H`), só as que mudaram, sem `\n` e sem `2J`; quadro limitado à altura e largura da janela; `ctypes` liga o VT; sem VT usa `cls` | `\n` na última linha rola a tela e `2J` empilha o quadro velho no histórico; causa do empilhamento no console do autor não reproduzida (P-26) | esta sessão (2026-12-12) |

## 11. Fora de escopo

Ver RULES §2.
