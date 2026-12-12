# STATE

Atualizar a cada entrega (sobrescreve, não acumula). Última atualização: 2026-12-12.

## Resumo

Versão 1.2.0 (A-08), união de duas linhas do projeto (D-17): a base é a que separou os comandos em `haylou_commands.py` e decidiu que só o `.exe` se instala (D-15, D-16); entraram as proteções da outra (pin do `winrt`, `STOP_WATCH_PS` preciso, reinstalação que copia antes de apagar, limite de 20 s no menu, teclas descartadas, BOM no `config.json`, `noinstall`, Release em rascunho). 83 testes passam no Linux, Python 3.13 (V-18); o menu ganhou tela de carregamento e avisa quando não há elo com o fone (D-20, P-35); tudo offline, com dublês. **Nada novo rodou no Windows, no fone ou no GitHub.** O modo jogo (ligar, desligar, consultar) foi provado no fone real (V-01, V-02); o modo não persiste (V-03). O build local gera o `.exe` e o `--selftest` passa (V-11); o assistente do `.exe` passou (V-12). Todo o resto (console completo, `watch`, auto-ligar, menu, tarefa de logon, desinstalação, reinstalação, Release) é código testado só com dublês.

## Subsistemas

| # | Subsistema | Módulo | Status | Observação |
| --- | --- | --- | --- | --- |
| 1 | Protocolo e modo jogo | `haylou_protocol.py`, `haylou_session.py` | ✅ | V-01, V-02; `gamemode off` no console: P-01 |
| 2 | Console e comandos | `haylou-windows.py`, `haylou_commands.py` | 🟨 | só modo jogo provado; demais comandos P-21 |
| 3 | `watch` (religar a cada conexão) | `haylou-windows.py` | 🟨 | P-02, P-29 |
| 4 | Auto-ligar do console | `haylou-windows.py` | 🟨 | P-03 |
| 5 | Menu ASCII | `menu_ascii.py` | 🟨 | P-04, P-17, P-26, P-30, P-35; fuzz offline V-20 |
| 6 | Bootstrap (venv) | `haylou_boot.py` | ✅ | V-04; pin em 3.2.1 (D-18, V-19); P-13 em parte |
| 7 | Atalho (do `.exe`) | `haylou_boot.py` | 🟨 | P-05, P-09 |
| 8 | Tarefa de logon (VBS) | `haylou_boot.py` | 🟨 | P-06, P-07, P-32 |
| 9 | Desinstalação | `haylou_boot.py` | 🟨 | P-08 |
| 10 | Modo `.exe`, assistente e reinstalação | `haylou_boot.py`, `scripts/build_exe.bat` | 🟨 | build: V-11; assistente: V-12; P-12; V-13 a reexecutar; `--reinstall`: P-25, P-31; por versão (D-23): P-37 |
| 11 | Robustez (parser, SN, reset-venv) | vários | 🟨 | P-14 e P-16 resolvidas (V-14, V-15); abertas: P-15, P-18, P-19 |
| 12 | Build sem instalar e Release em rascunho | `scripts/build_exe.bat`, `.github/workflows/build-exe.yml` | ⬜ | só texto e teste offline: P-33, P-34 |

## Ordem de construção

1 → 2 → 6 → 3 → 8 → 7 → 9 → 5 → 4 → 10 → 11 → 12 (tudo já escrito; falta provar no Windows, no fone e no GitHub).

## Próximos passos

1. Rodar `build_exe.bat` (ele reinstala) e conferir menu, reinstalação e atalho (P-25, P-26, P-30, P-31, P-34).
2. Rodar o checklist abaixo e marcar as caixas.
3. Confirmar a versão 1.2.0 e o fluxo de Release em rascunho (A-08). Depois: tag `v1.2.0`, esperar o workflow, abrir o rascunho em Releases, revisar e publicar (P-33).
4. Gerar o exe de novo, atualizar a instalação e conferir o `watch.log` (V-13, P-02).
5. Decidir A-03, A-04 e A-05 antes do primeiro push.
6. Se um dia convier: provar o venv novo em Python 3.12 ou 3.13 no fone e reavaliar o pin (P-13, A-02).
7. Criador de perfil de som (EQ): travado na escala do ganho da curva `0xD1` (P-38, A-10). SCIENCE §8 tem o que o app faz e o Windows não.

## Decisões em aberto (dono)

| ID | Pergunta | Quando decidir |
| --- | --- | --- |
| A-02 | O pin `winrt-*==3.2.1` é provisório (D-18). Liberar o 4.x só com teste no fone | quando houver motivo para sair do 3.2.1 |
| A-03 | Assinar o `.exe` ou só documentar o aviso de antivírus? | já pode ser decidido (V-11) |
| A-04 | Mover o clone para fora do OneDrive? (relato, não verificado: o OneDrive costuma travar repositórios) | antes do primeiro push |
| A-05 | O padrão "menu: sim" do assistente do `.exe` (D-08) deve virar o padrão global (D-01)? | depois de P-04 |
| A-07 | Decidida: só o `.exe` (D-16). Falta decidir se o venv de bootstrap também sai (~90 linhas) | depois de P-25 e P-26 |
| A-08 | Confirmar `VERSION = 1.2.0` (assumida) e a Release em rascunho (D-19) | antes da primeira tag |
| A-09 | A atualização por versão (D-23) só pergunta "atualizar" se `VERSION` subir; com o mesmo número pergunta "reparar". Subir para 1.3.0 agora e subir a cada mudança a instalar? | antes de rodar o build com a mudança |
| A-10 | Criador de perfil de som: construir já em modo experimental (envio só com confirmação, teto de ganho pequeno, `dry` primeiro) ou antes medir a escala do ganho no fone (P-38)? | antes de escrever o criador |

Fechadas: A-01 (`test_install.py` removido, 2026-12-12).

## Checklist manual (só com o fone, no Windows real ou no GitHub)

- [ ] `build_exe.bat` com versão antiga instalada (`VERSION` subida): troca só o exe, `config.json`/logs/`venv` intactos, `watch` volta (P-37)
- [ ] `build_exe.bat` com a mesma versão: pergunta "Reparar?"; `n` + `n` não altera nada (P-37)
- [ ] `HaylouN55.exe --reinstall --clean`: `config.json` igual, atalho atualizado, pasta sem sobras (P-25)
- [ ] `build_exe.bat` com o `config.json` fora do lugar (subpasta de `%LOCALAPPDATA%`) (P-25)
- [ ] `build_exe.bat` com o `watch` rodando: a cópia do exe passa e o `watch` antigo sai (P-31, P-32)
- [ ] `build_exe.bat noinstall`: gera o exe e não pergunta nada (P-34)
- [ ] Tag `v1.2.0`: o workflow termina e cria o rascunho com o exe anexado; tag diferente de `VERSION` falha (P-33)
- [ ] Menu: 30 teclas, redimensionar a janela, sem quadros empilhados, em Windows Terminal e conhost (P-26)
- [x] `app.log` aparece com as etapas e os segundos depois de abrir o menu (V-21)
- [x] Fone na case: o menu termina o carregamento em poucos segundos com "desconectado do Windows" (V-21)
- [ ] Fone conectado: `status` e o menu continuam funcionando, sem recusar o fone (P-36)
- [ ] Menu: tela de carregamento com o fone conectado (etapas, segundos) e com ele desconectado ("Sem elo" com o motivo); `Q` no carregamento segue sem o fone (P-35)
- [ ] Fone na case: menu mostra "FONE DESCONECTADO"; tirar da case e `R` conecta; "Seguir sem o fone" e `Esc` funcionam (D-22)
- [ ] Menu com o fone desligado ou fora do alcance: "Tempo esgotado" em cerca de 20 s e o menu continua (P-30)
- [ ] Menu: teclas apertadas durante uma consulta lenta não viram a próxima escolha (P-17)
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
