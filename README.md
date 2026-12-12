# agHaylouWindows

Controle do **Haylou Flowbuds N55** pelo PC com Windows 11, sem o app Android. O foco é o **modo jogo** (baixa latência), que não persiste ao guardar o fone na case, então o programa também pode religá-lo sozinho a cada conexão.

> **Estado:** só o modo jogo (ligar, desligar e consultar) foi confirmado no fone. As demais opções vêm da leitura do app Haylou Sound e estão marcadas como não testadas. Estado, decisões e pendências em [docs/STATE.md](docs/STATE.md); protocolo em [docs/SCIENCE.md](docs/SCIENCE.md).

## Requisitos

- Windows 11, fone N55 pareado e conectado ao Windows, e o app Haylou fechado no celular.
- Python 3.9 a 3.13 (o 3.14 não foi testado com os pacotes `winrt-*`).

## Uso

```powershell
py .\src\haylou-windows.py            # console de comandos (n55>)
py .\src\haylou-windows.py menu       # menu ASCII (setas)
py .\src\haylou-windows.py status     # um comando e sai
py .\src\haylou-windows.py watch      # religa o modo jogo toda vez que o fone conectar
```

Na primeira execução o script cria um venv, instala as dependências e oferece instalar em `%LOCALAPPDATA%\haylou-windows` com um atalho na Área de Trabalho. Rodando de um clone do git, ele **copia** os arquivos e não apaga nada do repositório.

```powershell
py .\src\haylou-windows.py install-task   # watch no logon, sem janela (Agendador + VBS oculto)
py .\src\haylou-windows.py remove-task    # remove a tarefa
py .\src\haylou-windows.py --install      # refaz a instalação e o atalho
py .\src\haylou-windows.py --uninstall    # remove tarefa, atalho e a pasta instalada (pergunta antes)
```

## Executável (.exe)

Um arquivo só, sem precisar de Python. Na primeira abertura ele roda um assistente de 4 perguntas (instalar, atalho, modo jogo automático, menu ao iniciar), cada uma com o motivo e um padrão: Enter aceita.

```powershell
.\scripts\build_exe.bat          # gera %LOCALAPPDATA%\haylou-windows\build\dist\HaylouN55.exe e instala (usa Python 3.9 a 3.13; o 3.14 não tem os pacotes winrt)
```

Sem Python local: o workflow `build-exe` (GitHub Actions, aba Actions > Run workflow) gera o `.exe` como artefato. `HaylouN55.exe --uninstall` desfaz tudo; `--install` refaz o assistente.

O build termina instalando o exe novo (`HaylouN55.exe --reinstall`, pergunta antes): guarda o `config.json` (se não estiver no lugar, procura nas subpastas de `%LOCALAPPDATA%`), apaga a pasta instalada, copia o exe, devolve o `config.json` e refaz o atalho da Área de Trabalho. A subpasta `build` é mantida.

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
| `scripts/` | `build_exe.bat` |
| `docs/` | documentação (comece por `docs/STATE.md`) |

Arquivos de `src/` (a lista `APP_FILES` em `haylou_boot.py` é o que o instalador leva):

| Arquivo | Papel |
| --- | --- |
| `haylou-windows.py` | Entrada: comandos, console, `watch` |
| `haylou_protocol.py` | Frames e atributos (funções puras) |
| `haylou_session.py` | Conexão com o fone (WinRT/RFCOMM) |
| `haylou_config.py` | `config.json`, log e trava |
| `haylou_boot.py` | Venv, instalação, tarefa de logon, desinstalação |
| `menu_ascii.py` | Menu ASCII opcional |

## Aviso

Projeto independente, sem vínculo com a Haylou. O protocolo foi levantado para interoperar com um fone do próprio autor. Use por sua conta e risco: alguns comandos (LDAC, dois aparelhos) podem reiniciar o fone.
