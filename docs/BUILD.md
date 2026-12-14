# BUILD

> **Aviso (2026-12-12):** o código para rodar com Python existe e o modo jogo foi provado no fone (V-01 a V-04). A suíte `test_haylou.py` foi executada no Windows do usuário (V-05), mas com dublês. `build_exe.bat` gera o `.exe` e o `--selftest` passa no Windows (V-11). O assistente do `.exe` passa (V-12). O workflow do GitHub (artefato e Release em rascunho) ainda não foi executado (P-33), nem o `noinstall` (P-34). Itens não executados estão no STATE (checklist).

## 1. Pré-requisitos

| Item | Versão | Conferir |
| --- | --- | --- |
| Windows | 11 | `winver` |
| Python (para rodar o código-fonte) | 3.9 a 3.13 (preferência 3.12) | `py -0p` |
| Fone | N55 pareado e conectado ao Windows; app Haylou fechado no celular | Configurações > Bluetooth |
| PowerShell, `wscript`, `cmd` | os do Windows | já vêm no sistema |
| Para gerar o `.exe` | Python 3.9 a 3.13 (o 3.14 não tem os pacotes `winrt-*`, P-22), PyInstaller 6.11.1 | `build_exe.bat` instala |

## 2. Instalação padrão

1. `py .\src\haylou-windows.py` na pasta do projeto (modo de desenvolvimento). O bootstrap pergunta `[S/n]`, cria o venv em `%LOCALAPPDATA%\haylou-windows\venv`, fixa o pip em 25.3, instala o `requirements.txt` e relança.
2. Nada é copiado nem instalado a partir do código-fonte (D-16). Para uso diário: gerar o `.exe` (§4), que se instala pelo assistente.
3. **Não fazer:** digitar só `.\haylou-windows.py` (o Windows abre o arquivo no editor); usar `pip` solto (pode ser de outro Python).
4. Manual: `py -3.10 -m pip install -r requirements.txt`.
5. `winrt-*` fixados em 3.2.1, o validado no fone (D-18, V-19; provisório, A-02). Um venv novo instala esses números; foi provado no fone com Python 3.10 (V-04), não com 3.12 ou 3.13 (P-13).

## 3. Rodar

```powershell
py .\src\haylou-windows.py            # console n55>
py .\src\haylou-windows.py menu       # menu ASCII (config menu on: sempre)
py .\src\haylou-windows.py status     # um comando e sai
py .\src\haylou-windows.py watch      # religa o modo jogo a cada conexão (Ctrl+C para parar)
HaylouN55.exe install-task                # watch no logon, sem janela (só o .exe)
HaylouN55.exe remove-task
HaylouN55.exe --install                   # refaz o assistente (só o .exe)
HaylouN55.exe --uninstall                 # remove tarefa, atalho e a pasta instalada
py .\src\haylou-windows.py --reset-venv   # apaga o venv (ver RULES §4, P-16)
HaylouN55.exe --reinstall                 # só no .exe (o build chama): compara a versão instalada e atualiza só a diferença (D-23)
HaylouN55.exe --reinstall --clean         # reinstalação limpa: apaga a pasta (menos build), devolve o config.json (D-13)
```

Auto-ligar do console: `config auto on`, `config delay <seg>`. Menu: `config menu on|off`. Flags de uma execução: `--auto`, `--no-auto`, `--menu`, `--no-menu`.

Curva de EQ (EXPERIMENTAL, só no console; D-24, P-38): `eqtest 3 1000 1` mostra os bytes e **não envia**; `eqtest 3 1000 1 enviar` pede confirmação `[s/N]` e envia; `eqtest teto <n>` sobe o teto de ganho da sessão (começa em 3, máximo 12); `eqtest reset` volta ao preset `padrao`. Antes de enviar: fone fora da orelha e volume baixo. A escala do ganho não foi medida.

## 4. Gerar o `.exe`

```powershell
.\scripts\build_exe.bat              # gera o exe, roda --selftest e reinstala (pergunta antes)
.\scripts\build_exe.bat noinstall     # só gera e roda --selftest; não mexe na instalação
```

- Fim do build (`--reinstall`, D-23; não executado no Windows, P-37): lê `instalado.json` (versão e hash do exe instalado). **Versão mais antiga** (ou sem registro): pergunta `[S/n]`, encerra o `watch`, troca só o exe e confere atalho e tarefa, refazendo só o que faltar; `config.json`, logs e `build\` não são tocados. **Mesma versão:** pergunta `[s/N]` "Reparar a instalação?" (confere o exe contra o registro, recupera o `config.json` perdido, refaz atalho e tarefa que faltarem); se não, pergunta se troca o exe mesmo assim. **Nada instalado:** instalação completa, como abaixo. Para subir a versão e ver a pergunta de atualização, mude `VERSION` em `src/haylou_config.py`.
- Reinstalação limpa (`--reinstall --clean`, D-13; não executado no Windows, P-25): procura o `config.json` no lugar esperado e, se não achar, varre as subpastas de `%LOCALAPPDATA%` (só vale arquivo com as chaves do programa; prefere caminho com `haylou`, depois o mais recente) e guarda uma cópia em `%TEMP%`; pergunta `[S/n]`; encerra o `watch`; apaga a pasta instalada **menos `build\`** (o exe novo roda de lá e o venv poupa um `pip install`); copia o exe, devolve o `config.json`, confere, refaz o atalho e, se havia tarefa de logon, recria (o `watch.vbs` sai junto). Falha ao apagar: para e diz onde ficou o `config.json`. Em CI (variável `CI`) ou com `noinstall` o build só gera o exe.
- `build\versoes-pip.txt`: `pip freeze` do venv de build, para fixar os `winrt-*` no `requirements.txt` (A-02).
- Saída: `%LOCALAPPDATA%\haylou-windows\build\dist\HaylouN55.exe`. Venv, caches, `work` e `.spec` também ficam em `build\`; nada é gravado no repositório (D-12).
- Um venv de build quebrado (`pip --version` falha) é apagado e recriado.
- Usa um Python 3.9 a 3.13 num venv próprio, instala `requirements.txt` e PyInstaller 6.11.1, e roda `HaylouN55.exe --selftest` (importa os módulos `winrt` de dentro do exe).
- Sem o launcher `py` (runner do GitHub), o build usa o `python` do PATH se for 3.9 a 3.13 (P-34).
- Sem Python local: workflow `build-exe` (GitHub Actions, `workflow_dispatch`) gera o artefato.
- Funciona (V-11). Se o `--selftest` falhar, o exe não achou o `winrt`. Rodar num terminal **sem** administrador: o PyInstaller 7.0 vai bloquear o build como admin.
- O exe, ao abrir pela primeira vez, roda o assistente: instalar, atalho, modo jogo automático, tela inicial (D-08).
- `scripts\build_exe.bat` é gravado em CRLF (`.gitattributes`); com LF puro o `cmd` pode errar rótulos e `goto`.

### Release (D-19; nunca executada, P-33)

1. Conferir `VERSION` em `src/haylou_config.py` (hoje 1.2.2), registrar no CHANGELOG e fazer o commit.
2. `git tag v1.2.2` e `git push origin v1.2.2` (a tag tem de ser `v` + `VERSION`, senão o workflow falha).
3. O workflow roda os testes, gera o exe com `noinstall` e cria a Release **em rascunho** com `HaylouN55.exe` anexado. O GitHub junta o "Source code (zip)", que é o download do código-fonte.
4. Em Releases, abrir o rascunho, revisar as notas geradas e publicar. Nada é publicado sozinho.

## 5. Atualizar

O `build_exe.bat` já faz isso no fim (§4, D-23): versão mais antiga, troca só o exe; mesma versão, pergunta se repara.

Rodar uma cópia diferente de fora da pasta instalada pergunta "versão diferente, atualizar?". Se o `watch` em segundo plano estiver usando o exe instalado, ele é encerrado antes da cópia e a tarefa é reiniciada (P-09, P-11).

## 6. Testes

```powershell
py tests\test_haylou.py    # suíte válida, offline
```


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
| Menu lento ou "Sem elo" sem explicação | não se sabe em que etapa demorou | abrir `%LOCALAPPDATA%\haylou-windows\app.log` (etapas com segundos, motivo do erro); o `watch` grava em `watch.log` |
| Menu "FONE DESCONECTADO" | o Windows vê o fone pareado, mas fora da conexão (na case, desligado ou longe) | tirar da case ou ligar o fone e escolher "Tentar novamente" (`R`) |
| Menu "Tempo esgotado: o fone não respondeu" | fone desligado, fora do alcance ou preso ao celular | conferir o pareamento e fechar o app do celular |
| Workflow falha em "A tag tem de ser igual a VERSION" | tag `v1.2.3` com `VERSION = "1.2.2"` (ou o contrário) | ajustar um dos dois e criar a tag de novo |
