# agHaylouWindows

> **PROJETO ARQUIVADO (14/12/2026).** O lado esquerdo do fone do autor quebrou (14/12/2026, 10:30), então não há mais como testar no aparelho e o código não será mais atualizado. Fica aqui como referência, na versão 1.2.2: o protocolo levantado está em [docs/SCIENCE.md](docs/SCIENCE.md) e o que foi provado ou não, em [docs/STATE.md](docs/STATE.md) (seção "Estado final"). Se for retomar, leia essa seção antes de rodar.

Controle do **Haylou Flowbuds N55** pelo PC com Windows 11, sem o app Android. O foco é o **modo jogo** (baixa latência), que não persiste ao guardar o fone na case, então o programa também pode religá-lo sozinho a cada conexão.

> **Estado:** só o modo jogo (ligar, desligar e consultar) foi confirmado no fone. As demais opções vêm da leitura do app Haylou Sound e estão marcadas como não testadas. Estado, decisões e pendências em [docs/STATE.md](docs/STATE.md); protocolo em [docs/SCIENCE.md](docs/SCIENCE.md).

## Requisitos

- Windows 11, fone N55 pareado e conectado ao Windows, e o app Haylou fechado no celular.
- Python 3.9 a 3.13 (o 3.14 não foi testado com os pacotes `winrt-*`). Os `winrt-*` ficam fixados em 3.2.1.

## Uso

```powershell
py .\src\haylou-windows.py            # console de comandos (n55>)
py .\src\haylou-windows.py menu       # menu ASCII (setas)
py .\src\haylou-windows.py status     # um comando e sai
py .\src\haylou-windows.py watch      # religa o modo jogo toda vez que o fone conectar
```

Com `py` é o modo de desenvolvimento: na primeira execução o script cria um venv em `%LOCALAPPDATA%\haylou-windows\venv` e instala as dependências. **Nada é instalado nem copiado**; atalho, tarefa de logon e desinstalação são do `.exe` (abaixo).

## Executável (.exe)

Um arquivo só, sem precisar de Python. Na primeira abertura ele roda um assistente de 4 perguntas (instalar, atalho, modo jogo automático, menu ao iniciar), cada uma com o motivo e um padrão: Enter aceita.

```powershell
.\scripts\build_exe.bat          # gera %LOCALAPPDATA%\haylou-windows\build\dist\HaylouN55.exe e instala (usa Python 3.9 a 3.13; o 3.14 não tem os pacotes winrt)
```

`.\scripts\build_exe.bat noinstall` só gera o exe, sem reinstalar. Sem Python local: o workflow `build-exe` (GitHub Actions, aba Actions > Run workflow) gera o `.exe` como artefato. `HaylouN55.exe --uninstall` desfaz tudo (atalho, tarefa e pasta); `--install` refaz o assistente; `install-task` e `remove-task` ligam e desligam o `watch` no logon.

O build termina instalando o exe novo (`HaylouN55.exe --reinstall`, pergunta antes): guarda o `config.json` (se não estiver no lugar, procura nas subpastas de `%LOCALAPPDATA%`), apaga a pasta instalada, copia o exe, devolve o `config.json` e refaz o atalho da Área de Trabalho. A subpasta `build` é mantida.

**Download.** Quando houver Release publicada, o `HaylouN55.exe` e o "Source code (zip)" ficam na aba Releases. As Releases nascem como rascunho, criadas por uma tag `v*` (igual à versão do programa, hoje 1.2.2), e o autor publica depois de conferir (BUILD §4). O exe não é assinado: o antivírus pode avisar (A-03).

## Configuração

`%LOCALAPPDATA%\haylou-windows\config.json`, alterado pelo comando `config`:

| Chave | Padrão | Comando | O que faz |
| --- | --- | --- | --- |
| `menu` | `false` | `config menu on` | Abre o menu ASCII ao iniciar, em vez do console |
| `auto_on` | `false` | `config auto on` | Liga o modo jogo ao abrir |
| `auto_on_delay` | `3.0` | `config delay <seg>` | Espera antes de ligar (0 a 60 s) |
| `setup` | `""` | `--install` | `done` ou `declined`: marca que a instalação já foi decidida |

## Desenvolvimento

```powershell
py tests\test_haylou.py      # testes offline (sem fone, sem Windows)
```

Layout do repositório:

| Pasta | Conteúdo |
| --- | --- |
| `src/` | o programa (os arquivos abaixo, todos na mesma pasta) |
| `tests/` | testes offline |
| `scripts/` | `build_exe.bat` (gravado em CRLF) |
| `docs/` | documentação (comece por `docs/STATE.md`) |

Arquivos de `src/` (cada módulo precisa de um `--hidden-import` em `scripts/build_exe.bat`; um teste confere):

| Arquivo | Papel |
| --- | --- |
| `haylou-windows.py` | Entrada: comandos, console, `watch` |
| `haylou_commands.py` | Comandos do fone (`cmd_*`) e `config`; o menu usa direto |
| `haylou_protocol.py` | Frames e atributos (funções puras) |
| `haylou_session.py` | Conexão com o fone (WinRT/RFCOMM) |
| `haylou_config.py` | `config.json`, log e trava |
| `haylou_boot.py` | Venv, assistente e instalação do `.exe`, tarefa de logon, desinstalação, reinstalação |
| `menu_ascii.py` | Menu ASCII opcional |

## Aviso

Projeto independente, sem vínculo com a Haylou. O protocolo foi levantado para interoperar com um fone do próprio autor. Use por sua conta e risco: alguns comandos (LDAC, dois aparelhos) podem reiniciar o fone.
