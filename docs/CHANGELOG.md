# CHANGELOG

Formato: Keep a Changelog, em pt-BR. Datas ISO. Decisões em ARCHITECTURE §10; divergências e pendências em SCIENCE-AUDIT.

## [Não lançado]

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
