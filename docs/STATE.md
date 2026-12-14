# STATE

Atualizar a cada entrega (sobrescreve, não acumula). Última atualização: 2026-12-14 (projeto arquivado).

## Resumo

Versão 1.2.2 (A-08; 1.2.0 mais o `eqtest` e o novo aviso de sem elo, A-09), união de duas linhas do projeto (D-17): a base é a que separou os comandos em `haylou_commands.py` e decidiu que só o `.exe` se instala (D-15, D-16); entraram as proteções da outra (pin do `winrt`, `STOP_WATCH_PS` preciso, reinstalação que copia antes de apagar, limite de 20 s no menu, teclas descartadas, BOM no `config.json`, `noinstall`, Release em rascunho). 124 testes passam no Linux, Python 3.13, com dublês (rodados em 2026-12-12; V-18 registrou a contagem de antes); o menu ganhou tela de carregamento e avisa quando não há elo com o fone (D-20, P-35); tudo offline, com dublês. Entrou o `eqtest` (curva de EQ experimental, D-24): simula por padrão e só envia com `enviar`, confirmação e teto de ganho 3 (máximo 12); nunca foi enviado ao fone (P-42). **Nada novo rodou no Windows, no fone ou no GitHub.** O modo jogo (ligar, desligar, consultar) foi provado no fone real (V-01, V-02); o modo não persiste (V-03). O build local gera o `.exe` e o `--selftest` passa (V-11); o assistente do `.exe` passou (V-12). Todo o resto (console completo, `watch`, auto-ligar, menu, tarefa de logon, desinstalação, reinstalação, Release) é código testado só com dublês.

## Estado final: projeto arquivado (2026-12-14)

O **lado esquerdo** do Flowbuds N55 do autor quebrou em **14/12/2026, às 10:30**. Sem o aparelho não há como provar mais nada no fone, então o projeto foi arquivado na **versão 1.2.2**, sem mudança de código. Para quem for retomar:

- **Provado no fone:** só o modo jogo (ligar, desligar, consultar: V-01, V-02); ele não persiste ao guardar o fone na case (V-03).
- **Provado no Windows:** o build local gera o `.exe` e o `--selftest` passa (V-11); o assistente do `.exe` passou (V-12).
- **Nunca rodou no fone, no Windows nem no GitHub** (só código e testes offline com dublês, 124 testes): `eqtest` (nunca enviado ao fone, P-42), `watch`, auto-ligar, menu ASCII, tarefa de logon, desinstalação, reinstalação e atualização por versão (P-37), Release em rascunho (P-33). A tabela de subsistemas e o checklist abaixo dizem o que falta de cada um.
- **Pendências técnicas abertas na auditoria:** P-15 (resposta tardia e o `wait_for` do WinRT), P-18 (reenviar "ligar" com o modo já ligado pode reiniciar o fone), P-19 (`sess.dev` não renovado no console depois da case) e P-13 (venv novo em Python 3.12 ou 3.13 no fone).
- **Para limpar a instalação local:** `HaylouN55.exe remove-task` e depois `HaylouN55.exe --uninstall`.
- Os "Próximos passos" e as decisões em aberto abaixo ficam como roteiro; **nenhum será executado** enquanto o projeto estiver arquivado.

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
| 13 | Curva de EQ experimental (`eqtest`) | `haylou_protocol.py`, `haylou_commands.py`, `haylou-windows.py` | 🟨 | só console; offline com dublê: P-38, P-42 |
| 12 | Build sem instalar e Release em rascunho | `scripts/build_exe.bat`, `.github/workflows/build-exe.yml` | ⬜ | só texto e teste offline: P-33, P-34 |

## Ordem de construção

1 → 2 → 6 → 3 → 8 → 7 → 9 → 5 → 4 → 10 → 11 → 12 (tudo já escrito; falta provar no Windows, no fone e no GitHub).

## Próximos passos

1. Rodar `build_exe.bat` (ele reinstala) e conferir menu, reinstalação e atalho (P-25, P-26, P-30, P-31, P-34).
2. Rodar o checklist abaixo e marcar as caixas.
3. Confirmar a versão 1.2.2 e o fluxo de Release em rascunho (A-08). Depois: tag `v1.2.2`, esperar o workflow, abrir o rascunho em Releases, revisar e publicar (P-33).
4. Gerar o exe de novo, atualizar a instalação e conferir o `watch.log` (V-13, P-02).
5. Decidir A-03, A-04 e A-05 antes do primeiro push.
6. Se um dia convier: provar o venv novo em Python 3.12 ou 3.13 no fone e reavaliar o pin (P-13, A-02).
7. Medir a escala do ganho do `0xD1` com o `eqtest` (P-38, P-42): `eqtest 1 1000 1` (simulação), depois com `enviar`, fone fora da orelha junto ao microfone do celular, tom de 1 kHz, ganho 0, 1, 2 e 3, anotando a variação em dB; `eqtest reset` volta ao normal. Só depois subir o teto e construir o criador de perfil (arquivo local). SCIENCE §8 tem o que o app faz e o Windows não.
8. Janela do Windows: só documentada (D-25, A-11). Não construir nem oferecer no assistente antes de decidir a A-11.

## Decisões em aberto (dono)

| ID | Pergunta | Quando decidir |
| --- | --- | --- |
| A-02 | O pin `winrt-*==3.2.1` é provisório (D-18). Liberar o 4.x só com teste no fone | quando houver motivo para sair do 3.2.1 |
| A-03 | Assinar o `.exe` ou só documentar o aviso de antivírus? | já pode ser decidido (V-11) |
| A-04 | Mover o clone para fora do OneDrive? (relato, não verificado: o OneDrive costuma travar repositórios) | antes do primeiro push |
| A-05 | O padrão "menu: sim" do assistente do `.exe` (D-08) deve virar o padrão global (D-01)? | depois de P-04 |
| A-07 | Decidida: só o `.exe` (D-16). Falta decidir se o venv de bootstrap também sai (~90 linhas) | depois de P-25 e P-26 |
| A-08 | Confirmar `VERSION = 1.2.2` (assumida) e a Release em rascunho (D-19) | antes da primeira tag |
| A-11 | Janela do Windows (interface gráfica): com que tecnologia (tkinter, da biblioteca padrão, ou outra), com que empacotamento (o `.exe` atual é `--console`), o que entra na primeira versão (modo jogo, EQ, equivalente do menu) e se o criador de perfil de EQ nasce nela? Enquanto estiver aberta, o assistente não oferece a opção (D-25) | sem data; sugestão: depois de P-04 e P-26 (menu ASCII provado no Windows), para não abrir duas frentes de interface ao mesmo tempo |

Fechadas: A-01 (`test_install.py` removido, 2026-12-12); A-09 (subir o patch a cada mudança a instalar: 1.2.1 e 1.2.2, 2026-12-12); A-10 (medir a escala usando o `eqtest` experimental, D-24, 2026-12-12).

## Checklist manual (só com o fone, no Windows real ou no GitHub)

- [ ] `build_exe.bat` com a 1.2.1 instalada (agora `VERSION` = 1.2.2): pergunta "atualizar" e troca só o exe, `config.json`/logs/`venv` intactos, `watch` volta (P-37)
- [ ] `build_exe.bat` com a mesma versão: pergunta "Reparar?"; `n` + `n` não altera nada (P-37)
- [ ] `HaylouN55.exe --reinstall --clean`: `config.json` igual, atalho atualizado, pasta sem sobras (P-25)
- [ ] `build_exe.bat` com o `config.json` fora do lugar (subpasta de `%LOCALAPPDATA%`) (P-25)
- [ ] `build_exe.bat` com o `watch` rodando: a cópia do exe passa e o `watch` antigo sai (P-31, P-32)
- [ ] `build_exe.bat noinstall`: gera o exe e não pergunta nada (P-34)
- [ ] Tag `v1.2.2`: o workflow termina e cria o rascunho com o exe anexado; tag diferente de `VERSION` falha (P-33)
- [ ] Menu: 30 teclas, redimensionar a janela, sem quadros empilhados, em Windows Terminal e conhost (P-26)
- [x] `app.log` aparece com as etapas e os segundos depois de abrir o menu (V-21)
- [x] Fone na case: o menu termina o carregamento em poucos segundos com "desconectado do Windows" (V-21)
- [ ] Fone conectado: `status` e o menu continuam funcionando, sem recusar o fone (P-36)
- [ ] Menu: tela de carregamento com o fone conectado (etapas, segundos) e com ele desconectado ("Sem elo" com o motivo); `Q` no carregamento segue sem o fone (P-35)
- [ ] Aviso de sem elo (fone na case ou desligado): quatro linhas, "Não consegui conectar." / "O fone está pareado, mas desconectado do Windows." / "Tire-o da case ou ligue-o e confira em Configurações > Bluetooth." / "Quando o fone estiver conectado, escolha Tentar novamente." (1.2.2)
- [ ] Fone na case: menu mostra "FONE DESCONECTADO"; tirar da case e `R` conecta; "Seguir sem o fone" e `Esc` funcionam (D-22)
- [ ] Menu com o fone desligado ou fora do alcance: "Tempo esgotado" em cerca de 20 s e o menu continua (P-30)
- [ ] Menu: teclas apertadas durante uma consulta lenta não viram a próxima escolha (P-17)
- [ ] `eqtest 1 1000 1` mostra os bytes `00 01 03 E8 00 64` e nada é enviado; com `enviar` pede `[s/N]`; `n` cancela (P-42)
- [ ] `eqtest 1 1000 1 enviar` com `s`: o fone responde (aceito ou recusado) e `eqtest reset` volta ao normal (P-38, P-42)
- [ ] Medir a escala: ganho 0, 1, 2 e 3 numa banda, variação em dB no medidor, fone fora da orelha (P-38)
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
