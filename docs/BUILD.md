# BUILD

> **Aviso (2026-12-12):** o código para rodar com Python existe e o modo jogo foi provado no fone (V-01 a V-04). A suíte `test_haylou.py` foi executada no Windows do usuário (V-05), mas com dublês. `build_exe.bat` gera o `.exe` e o `--selftest` passa no Windows (V-11). O assistente do `.exe` passa (V-12). O workflow do GitHub ainda não foi executado. Itens não executados estão no STATE (checklist).

## 1. Pré-requisitos

| Item | Versão | Conferir |
| --- | --- | --- |
| Windows | 11 | `winver` |
| Python (para rodar o código-fonte) | 3.9 a 3.13 (preferência 3.12) | `py -0p` |
| Fone | N55 pareado e conectado ao Windows; app Haylou fechado no celular | Configurações > Bluetooth |
| PowerShell, `wscript`, `cmd` | os do Windows | já vêm no sistema |
| Para gerar o `.exe` | Python 3.9 a 3.13 (o 3.14 não tem os pacotes `winrt-*`, P-22), PyInstaller 6.11.1 | `build_exe.bat` instala |

## 2. Instalação padrão

1. `py .\src\haylou-windows.py` na pasta do projeto. O bootstrap pergunta `[S/n]`, cria o venv em `%LOCALAPPDATA%\haylou-windows\venv`, fixa o pip em 25.3, instala o `requirements.txt` e relança.
2. Depois oferece instalar (copiar os arquivos para `%LOCALAPPDATA%\haylou-windows`) e criar o atalho. Num clone git, copia e mantém os originais.
3. **Não fazer:** digitar só `.\haylou-windows.py` (o Windows abre o arquivo no editor); usar `pip` solto (pode ser de outro Python).
4. Manual: `py -3.10 -m pip install -r requirements.txt`.
5. `winrt-*` ainda sem versão fixa: um venv novo instala o 4.x, não o 3.2.1 validado (A-02, P-13).

## 3. Rodar

```powershell
py .\src\haylou-windows.py            # console n55>
py .\src\haylou-windows.py menu       # menu ASCII (config menu on: sempre)
py .\src\haylou-windows.py status     # um comando e sai
py .\src\haylou-windows.py watch      # religa o modo jogo a cada conexão (Ctrl+C para parar)
py .\src\haylou-windows.py install-task   # watch no logon, sem janela
py .\src\haylou-windows.py remove-task
py .\src\haylou-windows.py --install      # refaz a instalação
py .\src\haylou-windows.py --uninstall    # remove tarefa, atalho e a pasta instalada
py .\src\haylou-windows.py --reset-venv   # apaga o venv (ver RULES §4, P-16)
HaylouN55.exe --reinstall                 # só no .exe (o build chama): troca a pasta instalada, mantendo o config.json
```

Auto-ligar do console: `config auto on`, `config delay <seg>`. Menu: `config menu on|off`. Flags de uma execução: `--auto`, `--no-auto`, `--menu`, `--no-menu`.

## 4. Gerar o `.exe`

```powershell
.\scripts\build_exe.bat       # gera o exe e roda --selftest
```

- Fim do build (`--reinstall`, D-13; não executado no Windows, P-25): procura o `config.json` no lugar esperado e, se não achar, varre as subpastas de `%LOCALAPPDATA%` (só vale arquivo com as chaves do programa; prefere caminho com `haylou`, depois o mais recente) e guarda uma cópia em `%TEMP%`; pergunta `[S/n]`; encerra o `watch`; apaga a pasta instalada **menos `build\`** (o exe novo roda de lá e o venv poupa um `pip install`); copia o exe, devolve o `config.json`, confere, refaz o atalho e, se havia tarefa de logon, recria (o `watch.vbs` sai junto). Falha ao apagar: para e diz onde ficou o `config.json`. Em CI (variável `CI`) o build só gera o exe.
- Saída: `%LOCALAPPDATA%\haylou-windows\build\dist\HaylouN55.exe`. Venv, caches, `work` e `.spec` também ficam em `build\`; nada é gravado no repositório (D-12).
- Um venv de build quebrado (`pip --version` falha) é apagado e recriado.
- Usa um Python 3.9 a 3.13 num venv próprio, instala `requirements.txt` e PyInstaller 6.11.1, e roda `HaylouN55.exe --selftest` (importa os módulos `winrt` de dentro do exe).
- Sem Python local: workflow `build-exe` (GitHub Actions, `workflow_dispatch`) gera o artefato.
- Funciona (V-11). Se o `--selftest` falhar, o exe não achou o `winrt`. Rodar num terminal **sem** administrador: o PyInstaller 7.0 vai bloquear o build como admin.
- O exe, ao abrir pela primeira vez, roda o assistente: instalar, atalho, modo jogo automático, tela inicial (D-08).

## 5. Atualizar

Rodar uma cópia diferente de fora da pasta instalada pergunta "versão diferente, atualizar?". Se o `watch` em segundo plano estiver usando o exe instalado, ele é encerrado antes da cópia e a tarefa é reiniciada (P-09, P-11).

## 6. Testes

```powershell
py tests\test_haylou.py    # suíte válida, offline
```

`test_install.py` é obsoleto e falha mesmo na versão original (A-01); não usar.

## 7. O que os testes NÃO provam

Nada do fone, do `wscript` com UTF-16, do Agendador, do atalho, da desinstalação real, do `winrt` empacotado ou do assistente do `.exe`. Tudo isso usa dublês (RULES §5; P-02 a P-12).

## 8. Problemas comuns

| Sintoma | Causa provável | Solução |
| --- | --- | --- |
| `.\src\haylou-windows.py` abre o VS Code | `.py` associado a um editor | `py .\src\haylou-windows.py` |
| `ModuleNotFoundError: winrt` | dependências fora do Python usado | deixar o bootstrap criar o venv |
| `Invalid requirement: 'pip install ...'` | `requirements.txt` com o comando inteiro | só nomes de pacote, um por linha |
| pip velho, Python 3.7 | `winrt-*` exigem 3.9+ | `py -3.10`; o bootstrap escolhe sozinho |
| `HostName` ausente | falta `winrt-Windows.Networking` | está no `requirements.txt` |
| `TypeError: Invalid parameter count` | sobrecargas com outros nomes no `winrt` | `call_any` tenta as variantes |
| `Conexão perdida [WinError -2147014843]` | fone saiu da conexão (case) | esperado; reconecta no próximo comando |
| `unzip` erro 81 (sandbox do Claude) | não investigado | extrair com `zipfile` do Python |
| `--uninstall` "Recusei" | pasta não se chama `haylou-windows` | proteção intencional |
| `--reinstall`: "Não consegui apagar ..." | arquivo em uso (console aberto na pasta, antivírus) | fechar o programa e rodar `HaylouN55.exe --reinstall` de novo; o `config.json` fica em `%TEMP%\haylou-reinstall-*` |
| Menu "Janela pequena" | console menor que 45x14 | aumentar a janela |
