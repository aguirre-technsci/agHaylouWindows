# CHANGELOG

Formato: Keep a Changelog, em pt-BR. Datas ISO. Decisões em ARCHITECTURE §10; divergências e pendências em SCIENCE-AUDIT.

## [Não lançado]

### 2026-12-14 (projeto arquivado)
**Documentado** (sem mudança de código; `VERSION` fica em 1.2.2, nada novo a instalar)
- O lado esquerdo do fone do autor quebrou em 2026-12-14, 10:30, e não há como testar no aparelho: o projeto foi arquivado na 1.2.2. README e CLAUDE.md ganharam o aviso; STATE ganhou "Estado final" com o que foi provado e o que ficou aberto (P-13, P-15, P-18, P-19, P-33, P-37, P-42).
- Corrige o commit de arquivamento anterior, que tinha sido feito sobre uma cópia antiga (sem `eqtest`, sem a atualização por versão e sem o workflow de Release). Esta entrada refaz o arquivamento sobre a 1.2.2.

### 2026-12-12 (interface: três níveis, janela do Windows como pendência)
**Documentado** (sem mudança de código; `VERSION` fica em 1.2.2, nada novo a instalar)
- ARCHITECTURE D-25: console, menu ASCII e, no futuro, janela do Windows. O assistente continua perguntando só "Abrir o menu ao iniciar?" (chave `menu`); a janela não vira opção até existir, e quando existir a chave passa a ter três valores, lendo o `menu` antigo. STATE: A-11 (tecnologia, empacotamento, escopo) e passo 8. RULES §2: a interface gráfica sai do "não agora" genérico e passa a apontar para D-25 e A-11; o ícone de bandeja continua fora.

### 2026-12-12 (menu: aviso de sem elo, 1.2.2)
**Alterado** (pedido do autor; offline com dublês, não visto no console real)
- O aviso do menu quando o fone não conecta (desligado, na case, desconectado do Windows) abria com "Não consegui ligar o modo jogo.", que sugeria problema no comando. Agora abre com "Não consegui conectar." e cada frase do motivo vai para a sua linha: "O fone está pareado, mas desconectado do Windows." / "Tire-o da case ou ligue-o e confira em Configurações > Bluetooth." / "Quando o fone estiver conectado, escolha Tentar novamente." O "Não consegui ligar o modo jogo." continua para quando o fone está conectado e só o comando falha. Só o menu mudou; o texto do erro da `Session` é o mesmo.
- 1 teste novo, 1 ajustado; suíte: 124 (Linux). `VERSION` subiu para 1.2.2 (A-09).

### 2026-12-12 (eqtest: curva de EQ experimental, 1.2.1)
**Adicionado** (D-24; offline com dublês, nunca enviado ao fone, P-42)
- Console: `eqtest <ganho> <freq> <q> ... [enviar]`, `eqtest teto <n>`, `eqtest reset`. Simula por padrão (mostra os bytes e o frame); só envia com `enviar` e confirmação `[s/N]`; teto de ganho 3 na sessão, até 12; ganho só de 0 para cima; até 10 bandas. Sem mudança no menu.
- `haylou_protocol.py`: `OP_EQ_CURVE`, `EQ_MAX_BANDS`, `EQ_GAIN_CAP` e `eq_curve_payload` (função pura). `haylou_commands.py`: `cmd_eqtest`, `parse_eq_bands`. `haylou-windows.py`: `confirmar` e o despacho. Sem módulo novo, sem chave nova no `config.json`.
- 11 testes novos; suíte: 123 (Linux). Mutação: sem a confirmação, com teto inicial 12 ou aceitando negativo, os testes falham. `VERSION` subiu de 1.2.0 para 1.2.1 (A-09: a atualização por versão só pergunta "atualizar" se o número subir; decisão do autor: subir o patch a cada mudança a instalar).
**Documentado**
- SCIENCE §8: o app não converte o ganho; dicas `Gain[dB]`, `Freq[Hz]`, `Q * 100`; campos só de dígitos; barra normal de 24 passos (±12); botão "Set" envia só o `0xD1`; três hipóteses de escala. SCIENCE §1: o zip do app usa LZMA e o `unzip` falha sem avisar. SCIENCE-AUDIT: P-38 atualizada e P-42. STATE: A-10 fechada.

### 2026-12-12 (app Android x Windows: o que falta)
**Documentado** (sem mudança de código; leitura do smali v1.5.8, nada enviado ao fone)
- SCIENCE §8: valores do EQ por atributo e por configuração, formato da curva `0xD1`, ids das configurações estendidas, máscaras de leitura que o Windows não usa. SCIENCE-AUDIT: P-38 a P-41. STATE: A-10 e passo 7.

### 2026-12-12 (o build compara a versão instalada e atualiza só a diferença)
**Alterado** (D-23; offline com dublês, não executado no Windows, P-37)
- `HaylouN55.exe --reinstall` (o fim do `build_exe.bat`) não apaga mais a pasta toda: lê `instalado.json` (versão e hash do exe instalado, novo, gravado a cada cópia do exe) e compara com o `VERSION` do exe novo. Mais antiga ou sem registro: troca só o exe, confere atalho e tarefa e refaz só o que faltar; `config.json`, logs e `build\` ficam. Mesma versão: pergunta se é para reparar (exe que não confere com o registro, `config.json` perdido, atalho, `watch.vbs`). Instalada mais nova: pergunta com padrão não. Nada instalado: instalação completa.
- A reinstalação limpa de antes continua em `HaylouN55.exe --reinstall --clean`; o registro de versão sobrevive a ela.
- Refatoração sem mudar comportamento: as checagens iniciais do `reinstall` viraram `_guard`, usada também pela atualização.
- 16 testes novos, 2 ajustados; suíte: 112 (Linux). `VERSION` não foi alterada (A-09).

### 2026-12-12 (tentar novamente com o fone pareado mas desconectado)
**Adicionado** (D-22; offline, não verificado no Windows nem no fone)
- Quando a conexão falha e o Windows diz que o fone está pareado mas desconectado, o menu mostra a janela "FONE DESCONECTADO" com "Tentar novamente" e "Seguir sem o fone". Enter escolhe, setas alternam, `R` tenta de novo, `Esc` segue sem o fone, `Q` sai. Se continuar fora, avisa "Ainda sem conexão." e oferece de novo; conectando, o menu abre normal.
- `Session.unplugged` (nova) marca esse caso; os outros erros de elo (não pareado, fone mudo) não abrem a oferta.
- 6 testes; testes: 96.

### 2026-12-12 (depois dos logs do autor, fone na case)
**Corrigido** (`watch.log` e `app.log` do Windows do autor, V-21)
- Com o fone desconectado o auto-ligar ainda fazia 3 tentativas com 3 s de espera (9 s). Agora `NotConnected` (fone fora da conexão) encerra `ensure_game_mode` na primeira tentativa, sem esperar.
- A caixa de mensagem tinha 2 linhas num console de ~20 linhas e escondia o motivo e a dica: a lista de opções agora cede linhas (mínimo 4) para a mensagem caber. O motivo vinha com data e hora e "erro: RuntimeError:"; agora sai limpo ("O fone está pareado, mas desconectado do Windows...").
- 3 testes; testes: 90.

### 2026-12-12 (log de diagnóstico)
**Adicionado** (D-21; offline, P-37)
- `app.log` em `%LOCALAPPDATA%\haylou-windows`: o menu e o console gravam etapas da conexão com o tempo de cada uma ("Abrindo o canal Bluetooth... +2.3 s"), quanto o carregamento levou, o motivo quando não há elo, tempos esgotados, erros e o que foi alterado no fone. Só em arquivo (`trace` nunca imprime, para não sujar o quadro do menu); 200 KB e vira `app.log.old`. Nada sai da máquina. O `watch.log` continua como era.
- Serve para medir onde a abertura demora (o que o CHANGELOG anterior deixou "não medido").
- 2 testes; testes: 87.

### 2026-12-12 (carregamento que passava de 60 s com o fone desconectado)
**Corrigido** (print do autor: 63 s em "Abrindo o canal Bluetooth...", com o limite de 20 s por operação)
- Os tempos se somavam: o auto-ligar esperava até 60 s e, falhando, a leitura das opções esperava de novo. Agora o auto-ligar tem limite de 40 s e, sem elo, o menu vai direto ao aviso, sem repetir a espera.
- `Session` confere `connection_status` antes de abrir o canal e falha na hora com "O fone está pareado, mas desconectado do Windows" (abrir o canal com o fone fora da conexão leva dezenas de segundos para falhar; **não medido**, a causa é a mais provável pelo print, P-36). Se a propriedade faltar ou der erro, segue como antes.
- `Q` no carregamento não espera mais o cancelamento terminar (um `await` do WinRT pode demorar a ceder).
- 2 testes; testes: 85.

### 2026-12-12 (tela de carregamento do menu)
**Corrigido** (visto no console do autor: com o fone desconectado o menu ficava em "Abrindo o elo com o fone..." sem dizer nada e depois mostrava "Bem-vindo")
- Fone sem elo: o menu agora diz "Sem elo com o fone." com o motivo que o programa viu (ex.: "Nenhum N55/Flowbuds pareado") e o que conferir. Fone conectado que não responde à consulta também é avisado; "Tudo pronto" só aparece com o modo jogo lido.

**Adicionado** (D-20; offline, falta ver no Windows, P-35)
- Tela de carregamento antes de o menu ficar pronto: indicador girando, etapa atual ("Procurando o fone pareado...", "Abrindo o canal Bluetooth...", "Lendo o estado do fone..."), segundos decorridos e `Q` para seguir sem o fone. O limite de 20 s por operação continua valendo.
- O carregamento já lê o valor de todas as opções (uma consulta por tipo, não uma por categoria); entrar numa categoria nos 30 s seguintes não consulta de novo.
- 4 testes (reclama com o motivo, tela de carregamento, Q segue sem o fone, sem nova consulta ao entrar); testes: 83. Tirando o motivo da mensagem, o teste falha.
- Onde o tempo de abertura é gasto (enumerar dispositivos, tentar os 3 UUIDs, consultar) **não foi medido**: a tela de carregamento mostra a etapa e os segundos para isso aparecer.

### 2026-12-12 (união das linhas A e B, 1.2.0)
Duas cópias do projeto, saídas do mesmo ponto, seguiram caminhos diferentes. Base: a linha A (D-15, D-16); entram de B só as proteções abaixo (D-17). Todos os números são offline (V-18 a V-20).

**Adicionado**
- `build_exe.bat noinstall`: só gera o exe, sem reinstalar (em CI continua valendo a variável `CI`). Sem o launcher `py`, o build aceita o `python` do PATH se for 3.9 a 3.13 (o runner do GitHub pode não ter o `py`; P-34).
- Workflow `build-exe`: tag `v*` cria uma **Release em rascunho** com o exe anexado (`gh release create --draft`); a tag precisa ser igual a `VERSION` (D-19; P-33). O "Source code (zip)" que o GitHub anexa a toda Release é o download do código-fonte.
- `.gitattributes`: `.bat` em CRLF (arquivo `.bat` com LF puro pode errar rótulos e `goto` no `cmd`). `build_exe.bat` passou a ser gravado em CRLF.
- `VERSION = "1.2.0"` em `haylou_config.py`, mostrada no título do menu (a numeração é decisão do autor, A-08).
- 2 testes (fluxo de build e Release; arquivos do repositório); testes: 79 (83 depois da tela de carregamento, acima).

**Alterado** (vindo de B; cada item com teste offline, falta provar no Windows e no fone)
- `winrt-*` fixados em `==3.2.1`, a versão validada no fone (V-04). Justificativa de dependência (RULES §3): evita que um venv novo pegue o 4.x sem teste; os 9 pacotes têm wheel de Windows 64 bits em Python 3.9 a 3.13 (V-19). Decisão provisória (D-18, A-02).
- `STOP_WATCH_PS` só casa processo cujo último argumento é `watch`: o antigo casava a palavra em qualquer parte da linha de comando, inclusive no caminho da pasta, e podia matar o instalador (P-32).
- Reinstalação copia o exe **antes** de apagar a pasta (4 tentativas): se a cópia falhar, a instalação antiga fica intacta. O `config.json` volta mesmo que algum arquivo velho fique preso (P-31).
- Menu: 20 s de limite por operação (fone mudo não prende o menu em "Consultando"); teclas digitadas durante operação lenta são descartadas (P-17); redesenha ao redimensionar a janela sem tecla; o Esc na lista de categorias não mostra "Voltando..." (P-30).
- `config.json` com BOM (gravado por editores do Windows) é lido, inclusive na varredura da reinstalação.
- `.gitignore` limpo: saem `.build-venv/`, `.build-work/` e `dist/` (D-12); entram `*.exe`, `*.apk`, `smali*/`, `*.zip` e `*.py[cod]` (RULES §2).
- Comentário do `STOP_WATCH_PS` corrigido: ele também encerra um `HaylouN55.exe watch` aberto à mão num console.

**Revisão geral** (V-18 a V-20): `pyflakes` sem achados (só o import do `--selftest`, de propósito); nenhuma sintaxe acima do Python 3.9; fuzz do menu unificado sem exceção. Nenhum bug funcional novo achado; o que apareceu foi robustez do build (itens acima) e documentação desatualizada (esta entrega).

**Removido**: as referências a `test_install.py` (A-01 fechada: o arquivo não existe mais).

### 2026-12-12 (fim do caminho de instalação pelo código-fonte)
**Removido** (D-16; A-07 fechada: autor usa só o `.exe`)
- Instalação por cópia de arquivos a partir do código-fonte (`APP_FILES`, `_move_files`, `_is_repo`, `_run_installed`, `OBSOLETE_FILES`), a tarefa de logon com `pythonw` e o parâmetro `script` do atalho e do VBS. `py haylou-windows.py` agora só roda; `--install` nele aponta para o `.exe`.
- `haylou_boot.py`: 648 para 570 linhas (já contando a reinstalação, que é nova). Menos que o estimado: a instalação por cópia era pequena; o venv de bootstrap ficou.

**Alterado**
- O teste `test_app_files_acompanha_os_arquivos_do_repo` virou `test_build_importa_todos_os_modulos_do_programa` (confere o `--hidden-import` de cada módulo no `build_exe.bat`). 10 testes do caminho antigo saíram e 4 entraram; testes: 64.

### 2026-12-12 (ajustes pós-auditoria)
**Alterado** (D-15; só offline, falta provar no fone e no Windows)
- Comandos separados em `haylou_commands.py` (`haylou-windows.py` caiu de 540 para ~350 linhas); o menu usa o módulo direto. Arquivo novo em `APP_FILES` e no `--hidden-import`.
- `input` e leitura de tecla em thread daemon (`run_daemon`): Ctrl+C com o prompt aberto não deve mais esperar um Enter (P-28).
- `Session`: resposta tardia de um pedido que deu timeout é descartada pelo eco do SN; resposta sem eco continua aceita (P-15).
- `watch` confere a conexão a cada 1 s, não 3 (P-29).
- `build_exe.bat` grava `build\versoes-pip.txt` (`pip freeze`) para fixar os `winrt-*` (A-02).
- 4 testes novos (resposta tardia, sem eco, `run_daemon` x2); testes: 72.

### 2026-12-12 (auditoria)
**Corrigido** (cada um reproduzido antes; V-14 a V-16)
- Parser: falso header com tamanho gigante travava a leitura e escondia o frame válido (`MAX_LENGTH` = 512).
- `--reset-venv` apagava qualquer pasta apontada por `HAYLOU_VENV`; agora só apaga se houver `pyvenv.cfg`.
- `ensure_game_mode` não envia mais "ligar" quando a consulta ao fone não responde (P-18).
- `--reinstall`: exe em outro disco (`relpath` levantava `ValueError`) e preferência pelo `config.json` atual, mesmo incompleto, sobre cópias antigas da varredura.
- Socket de tentativa falha em `open_socket` agora é fechado.

**Documentação**: `docs/AUDITORIA.md` (achados, o que reescrever e em que ordem).

### 2026-12-12 (2ª entrega)
**Corrigido**
- Menu ASCII ainda empilhava quadros no console do autor. Agora cada linha é escrita com posição absoluta e só se mudou (sem `\n`, sem `2J`); o quadro nunca passa da altura nem da largura da janela (janelas e mensagem encolhem; abaixo de 45x14 mostra só "Janela pequena"); redimensionar repinta tudo; o VT é ligado por `ctypes` e, sem VT, o menu usa `cls`; o prompt de "Renomear o fone" fica na linha certa (D-14; causa exata não reproduzida, falta conferir no Windows, P-26).

**Adicionado**
- `HaylouN55.exe --reinstall`, chamado no fim do `build_exe.bat`: guarda o `config.json` (lugar esperado; senão varre `%LOCALAPPDATA%`), apaga a pasta instalada menos `build\`, copia o exe, devolve o `config.json`, refaz o atalho e a tarefa de logon (D-13; P-25). Em CI o build não instala.
- 16 testes: 5 do menu (sem `\n`/`2J`, só o que mudou, cabe em qualquer janela, redimensionar, sem ANSI) e 11 da reinstalação.

### 2026-12-12
**Corrigido**
- Menu ASCII: redesenha no lugar, em tela alternativa, sem empilhar quadros no histórico do terminal; a caixa de mensagem encolhe em janela baixa (falta conferir no Windows).
- `watch` nunca abre o assistente de primeiro uso: a tarefa o iniciava antes de o `setup` ser gravado e ele travava esperando resposta numa janela oculta (V-13).
- `build_exe.bat` não grava mais no repositório: venv, caches, `work`, `.spec` e o exe vão para `%LOCALAPPDATA%\haylou-windows\build` (D-12). Venv de build quebrado é recriado. Rodar o programa e os testes não cria `__pycache__`. Workflow atualizado para o novo caminho do exe.

**Adicionado**
- Modo `.exe`: `build_exe.bat`, workflow `build-exe`, comando `--selftest`, assistente de primeiras 4 perguntas, instalação copiando o próprio exe, tarefa de logon e desinstalação com o exe (D-08; X-01; P-10, P-11, P-12).
- Base de contexto: `CLAUDE.md`, `docs/RULES.md`, `ARCHITECTURE.md`, `BUILD.md`, `STATE.md`, `CHANGELOG.md`, `SCIENCE.md`, `SCIENCE-AUDIT.md`.
- `.gitignore` com `.build-venv/`, `.build-work/`, `dist/`.
- Dependência de build: PyInstaller 6.11.1, só para gerar o `.exe` (empacota Python e `winrt` num arquivo, para uso sem Python).

**Alterado**
- Reorganização das pastas: `src/` (programa), `tests/`, `scripts/` (D-11). `_is_repo` passou a olhar também a pasta acima de `src/`; `build_exe.bat` e o workflow usam os novos caminhos.
- `docs/PROJETO.md` substituído pelos documentos novos; o README aponta para STATE e SCIENCE (X-01, X-02).
- `vbs_text`, `install_task`, `_create_shortcut` e `STOP_WATCH_PS` aceitam o exe no lugar do `pythonw` + script.

**Corrigido**
- Assistente do `.exe`: o resumo final agora diz se o atalho e a tarefa foram mesmo criados (V-10).
- `test_haylou.py`: `rd` lê texto em UTF-8; dois testes dependiam de `os.name` e agora o simulam; arquivo do VBS é fechado (V-05, V-06).

### 2026-12-11
**Adicionado**
- Opções do app portadas (ANC, EQ, gestos, bateria, nome, achar fone, sono, entre outras), só lidas no código (P-21).
- Menu ASCII opcional (D-01), `config menu on|off`.
- Instalação na primeira execução com `setup` no `config.json` (D-04), atalho na Área de Trabalho.
- `install-task` e `remove-task` por VBS oculto (D-05); `--uninstall`.
- Divisão em módulos (D-06); pip fixado em 25.3 (D-07).

**Alterado**
- `menu_rpg.py` virou `menu_ascii.py`; o instalador apaga o nome antigo na atualização.

### Antes de 2026-12-11
- Modo jogo provado no fone, console, bootstrap de venv, `watch` e auto-ligar escritos (V-01 a V-04). [PENDENTE: datas exatas, sem registro.]
