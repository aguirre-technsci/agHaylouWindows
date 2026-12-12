# AUDITORIA (2026-12-12)

Escopo: todo `src/`, `scripts/build_exe.bat`, o workflow e os testes. Método: leitura completa do código, sondas descartáveis (fuzz do parser, fuzz do menu com fone simulado) e conferência de cada correção rodando o teste novo contra o código antigo. **Nada disto foi executado no Windows nem no fone** (RULES §7): onde o texto diz "corrigido", é offline, com dublês.

## 1. Corrigido nesta rodada (V-14 a V-17)

| # | Achado | Gravidade | Prova |
| --- | --- | --- | --- |
| 1 | Parser: falso header com tamanho `FFFF` espera 65 mil bytes e esconde o frame válido que vem depois | média | reproduzido; teste novo falha no código antigo |
| 2 | `--reset-venv` apaga qualquer pasta de `HAYLOU_VENV` (ex.: Documentos) | **alta** (apaga dado do usuário) | teste novo |
| 3 | `ensure_game_mode` envia "ligar" às cegas quando a consulta não responde; pode reiniciar o fone | média | teste novo falha no código antigo |
| 4 | `reinstall` com o exe em outro disco: `relpath` levanta `ValueError` | média | teste novo |
| 5 | `reinstall`: cópia antiga achada na varredura podia vencer o `config.json` atual editado à mão | média | teste novo |
| 6 | `open_socket` deixa o socket da tentativa falha aberto | baixa | leitura |

## 2. Aberto (não corrigi, com motivo)

| # | Achado | Por que não corrigi | ID |
| --- | --- | --- | --- |
| a | Resposta atrasada é aceita: só o opcode é comparado, não o SN. O SN ecoado em `payload[0]` só foi visto no modo jogo; exigir SN nos outros comandos pode gerar timeouts falsos | precisa do fone | P-15 |
| b | `watch` consulta a conexão a cada 3 s; guardar e tirar da case mais rápido que isso deixa o modo desligado | exige escolher entre evento do WinRT e conferência periódica do modo; só se decide com o fone | P-29 |
| c | `requirements.txt` sem versão dos `winrt-*`; cada build pega o que o pip achar | decisão sua (A-02). Sugestão: rodar `pip freeze` no venv de build que funcionou (V-12) e fixar esses números | A-02, P-13 |
| d | Ctrl+C no `n55>` pode segurar o encerramento até um Enter (`input` em thread) | não reproduzível fora do Windows | P-28 |
| e | Comandos além do modo jogo (ANC, EQ, gestos, bateria, nome) vêm da leitura do app e nunca rodaram no fone; a decodificação de bateria (bit 7 = carregando) é suposição | precisa do fone | P-21 |
| f | Teclas guardadas no buffer viram a próxima escolha no menu | teste manual | P-17 |
| g | `wait_for` sobre `load_async` do WinRT: não sei se cancelar deixa o leitor em estado ruim depois de um timeout | precisa do fone | novo, junto de P-15 |

## 3. O que reescrever, em ordem (minha opinião; decisão sua)

> **Feito depois, offline (D-15):** item 2 (comandos em `haylou_commands.py`), e partes de a, b, d e c abaixo: resposta tardia por SN, `watch` a 1 s, `input` em thread daemon, `pip freeze` no build. **Item 4 feito (D-16):** só o `.exe` se instala; o venv de bootstrap ficou. **Não feito:** item 3 e a decisão de A-02.

1. **Nada antes de provar no fone** o que já existe (P-02, P-21). Reescrever comando não verificado é refatorar no escuro.
2. **`haylou-windows.py` (540 linhas) → separar `commands.py`** (todos os `cmd_*`, `handle`, `HELP`) e deixar na entrada só `main`, `console`, `watch`. Motivo: o menu hoje lê nomes da entrada por `sys.modules[__name__]` (frágil; existe um teste só para vigiar isso). Com um módulo de comandos, o menu importa direto. Custo: um arquivo novo em `APP_FILES` e no `--hidden-import`.
3. **Fonte única para opções**: `CATEGORIES`, `LABELS` e `WARN` do menu repetem o que `ATTRS` e `HELP` já dizem. Gerar menu e ajuda a partir de uma tabela evita item novo esquecido numa das três.
4. **`haylou_boot.py` (650 linhas)**: tem instalação do código-fonte, do `.exe`, tarefa, desinstalação e reinstalação. **Pergunta para você (A-07):** você ainda usa o caminho `py haylou-windows.py` (venv, `_move_files`, `_run_installed`)? Se usa só o `.exe`, esse caminho inteiro sai (RULES §1, "o que não precisa existir") e o arquivo cai quase pela metade. Se usa os dois, vale separar em `haylou_install.py`.
5. **`Session`**: casar resposta por SN (a) e tratar timeout sem deixar resposta atrasada no buffer, depois de provado o comportamento no fone.

## 4. O que está bom (verificado por leitura e sonda)

- Parser sem exceção em 20 000 entradas com ruído; frame byte a byte sai certo.
- Menu: 120 execuções de 400 teclas aleatórias, com fone ok, mudo e que cai: 0 exceções; quadro sempre cabe na janela.
- Instalação e desinstalação protegidas por checagem do nome da pasta e pergunta antes; `uninstall` e `reinstall` nunca tocam no repositório.
- `config.json`: valor inválido cai no padrão; gravação atômica.

## 5. Limpeza de documentação

- ~~`test_install.py` ainda citado~~ feito (2026-12-12): A-01 fechada como "removido"; BUILD, ARCHITECTURE, STATE, CLAUDE.md e SCIENCE-AUDIT atualizados.
- ~~`.gitignore` com `.build-venv/` e `.build-work/`~~ feito: limpo (CHANGELOG, união A+B).
