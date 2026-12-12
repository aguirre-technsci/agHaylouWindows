# STATE

Atualizar a cada entrega (sobrescreve, não acumula). Última atualização: 2026-12-12.

## Resumo

Auditoria (2026-12-12): 5 bugs corrigidos, 68 testes passam, relatório em `docs/AUDITORIA.md`. Entrega 2 (2026-12-12): menu redesenhado por posição absoluta (D-14, P-26) e `--reinstall` no fim do build (D-13, P-25); 61 testes passam offline, nenhum dos dois foi executado no Windows. O modo jogo (ligar, desligar, consultar) foi provado no fone real (V-01, V-02); o modo não persiste (V-03). Todo o resto (console completo, `watch`, auto-ligar, menu ASCII, instalação, tarefa de logon, desinstalação, opções do app e o modo `.exe`) existe como código e foi testado só com dublês. A suíte válida passa no Windows do usuário (V-05). Nada do Agendador, do `wscript`, do atalho real, do uso do `.exe` gerado (o build funciona, V-11) ou das opções além do modo jogo foi executado de verdade.

## Subsistemas

| # | Subsistema | Módulo | Status | Observação |
| --- | --- | --- | --- | --- |
| 1 | Protocolo e modo jogo | `haylou_protocol.py`, `haylou_session.py` | ✅ | V-01, V-02; `gamemode off` no console: P-01 |
| 2 | Console e comandos | `haylou-windows.py` | 🟨 | só modo jogo provado; demais comandos P-21 |
| 3 | `watch` (religar a cada conexão) | `haylou-windows.py` | 🟨 | P-02 |
| 4 | Auto-ligar do console | `haylou-windows.py` | 🟨 | P-03 |
| 5 | Menu ASCII | `menu_ascii.py` | 🟨 | P-04, P-26 |
| 6 | Bootstrap (venv) | `haylou_boot.py` | ✅ | V-04; versão do `winrt`: P-13 |
| 7 | Instalação e atalho | `haylou_boot.py` | 🟨 | P-05, P-09 |
| 8 | Tarefa de logon (VBS) | `haylou_boot.py` | 🟨 | P-06, P-07 |
| 9 | Desinstalação | `haylou_boot.py` | 🟨 | P-08 |
| 10 | Modo `.exe`, assistente e reinstalação | `haylou_boot.py`, `scripts/build_exe.bat` | ⬜ | build: V-11; assistente: V-12; P-12; V-13 a reexecutar; `--reinstall`: P-25 |
| 11 | Robustez (parser, SN, reset-venv) | vários | ⬜ | P-14 a P-19 |

## Ordem de construção

1 → 2 → 6 → 3 → 8 → 7 → 9 → 5 → 4 → 10 → 11 (já escritos até o 10; o 11 é o próximo lote).

## Próximos passos

1. Rodar `build_exe.bat` e conferir o menu e a reinstalação (P-25, P-26). Depois decidir o que reescrever, na ordem de `docs/AUDITORIA.md` §3.
2. Rodar o checklist abaixo no Windows e marcar as caixas (fecha P-02 a P-12).
3. Decidir A-02 e aplicar o lote de robustez (fecha P-13 a P-16, com teste para cada um).
4. Gerar o exe de novo, atualizar a instalação e conferir o `watch.log` (V-13, P-02).
5. Decidir A-01 (`test_install.py`) e A-04 (repositório no OneDrive) antes do primeiro push.

## Decisões em aberto (dono)

| ID | Pergunta | Quando decidir |
| --- | --- | --- |
| A-01 | `test_install.py` (suíte antiga) é removido ou reescrito? | antes do primeiro commit |
| A-02 | Fixar os 9 pacotes `winrt-*` em `==3.2.1` (o validado no fone) ou liberar o 4.x? | antes de gerar o `.exe` oficial |
| A-03 | Assinar o `.exe` ou só documentar o aviso de antivírus? | já pode ser decidido (V-11) |
| A-04 | Mover o clone para fora do OneDrive? (relato, não verificado: o OneDrive costuma travar repositórios) | antes do primeiro push |
| A-05 | O padrão "menu: sim" do assistente do `.exe` (D-08) deve virar o padrão global (D-01)? | depois de P-04 |
| A-07 | Ainda se usa o caminho `py haylou-windows.py` (venv, instalação por cópia de arquivos) ou só o `.exe`? Se só o `.exe`, esse caminho sai (AUDITORIA §3.4) | antes de refatorar `haylou_boot.py` |

## Checklist manual (só com o fone ou no Windows real)

- [ ] `build_exe.bat` com instalação existente: `config.json` igual, atalho atualizado, pasta sem sobras (P-25)
- [ ] `build_exe.bat` com o `config.json` fora do lugar (subpasta de `%LOCALAPPDATA%`) (P-25)
- [ ] Menu: 30 teclas, redimensionar a janela, sem quadros empilhados, em Windows Terminal e conhost (P-26)
- [ ] `gamemode off` no console e conferir de ouvido (P-01)
- [ ] `watch`: guardar e tirar da case, ler o `watch.log` (P-02)
- [ ] `config auto on`, abrir o console (P-03)
- [ ] Menu ASCII num console Windows (P-04)
- [ ] Atalho criado pelo instalador, com Área de Trabalho no OneDrive (P-05)
- [ ] `install-task`: `wscript` com UTF-16 e processo filho vivo depois (P-06)
- [ ] Logoff e logon: tarefa inicia o `watch` (P-07)
- [ ] `--uninstall` completo, incluindo a pasta sumir (P-08)
- [ ] Atualização de instalação antiga (P-09)
- [x] `build_exe.bat` e `--selftest` (V-11)
- [x] Assistente do `.exe` nas 4 perguntas (V-12)
- [ ] `HaylouN55.exe --uninstall` e tarefa apontando para o exe instalado (P-12)
- [ ] `scan`, `bateria`, `gesto`, `nivel` no fone, só leitura (P-21)
