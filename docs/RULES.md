# RULES

Constituição do projeto. Vale para qualquer mudança, de qualquer agente.

## 1. Princípio geral (ponytail)

Antes de escrever código, percorra nesta ordem e pare no primeiro "sim":
1. Já existe em `haylou_protocol.py`, `haylou_session.py` ou no comando equivalente? Reuse.
2. A biblioteca padrão resolve? Use-a (obrigatório em `haylou_boot.py` e `haylou_config.py`, ver §3).
3. Um comando do Windows (PowerShell, `wscript`, `cmd`) resolve melhor que código novo? Use-o, sem janela.
4. Só então escreva código novo, pequeno, com teste.

**Nunca se corta:** confirmação antes de apagar ou desinstalar; validação de entrada do usuário; mensagem de erro com a ação seguinte; saída limpa quando não há console (nunca `input()` sem console).

**Trabalho real do projeto:** falar com o fone de verdade. Código que só funciona contra dublê não está provado (§7).

## 2. Lista "não construir" (dona desta lista)

- Atualização de firmware e reset de fábrica do fone (op `11`): risco de danificar o aparelho.
- Captura de tráfego Bluetooth ou execução do app Android: o protocolo vem só da leitura do código.
- Redistribuir o app Haylou Sound (zip, APK, smali): fora do repositório (`.gitignore`).
- Suporte a outros modelos de fone (outros chips e SDKs, ver SCIENCE §1).
- Telemetria, conexão com a internet em tempo de execução, atualização automática. (`pip` no bootstrap e no build é a única rede, e só quando o usuário aceita.)
- Ícone de bandeja: não agora.
- Interface gráfica (janela do Windows): o autor quer no futuro, mas não é construída nem oferecida no assistente (D-25). Só começa com a A-11 decidida.

Para tirar um item desta lista: registrar a decisão em ARCHITECTURE §10 e no CHANGELOG.

## 3. Código

- **Python:** 3.9 a 3.13. O 3.14 fica de fora do bootstrap e do build até a P-22 ser resolvida.
- **Idioma:** nomes de código em inglês ou português curto, como já está; textos para o usuário em pt-BR.
- **Fronteiras:** `haylou_protocol.py` só tem funções puras; `haylou_session.py` é o único que fala com o fone; `haylou_boot.py` e `haylou_config.py` usam só a biblioteca padrão (rodam antes de o `winrt` existir); o menu usa o módulo `haylou_commands` direto (ver ARCHITECTURE §3).
- **Imports do `winrt` ficam dentro das funções**, para os módulos importarem sem o pacote.
- **Arquivo novo importado pelo programa:** acrescentar o `--hidden-import` em `scripts/build_exe.bat`. O teste `test_build_importa_todos_os_modulos_do_programa` falha se esquecer. O programa fica em `src/`; testes em `tests/`.
- **Dependências:** sem versão nova sem justificativa no CHANGELOG (inclui PyInstaller e pip). Pacotes `winrt-*` ficam fixados (D-18).
- **Dados que saem da máquina:** nenhum.
- **Divergência** entre o que o autor relatou e a evidência vai para SCIENCE-AUDIT §2.

## 4. Segurança e limites

- Comandos que alteram o fone (`gamemode`, `anc`, `ldac`, `dual`, `nome`, `achar`...) mudam estado real; os de baixo risco de reinício estão marcados na ajuda. Reenviar "ligar" sem saber o estado pode reiniciar o fone (P-18).
- Apagar pasta só depois de checar o nome (`haylou-windows`) e de perguntar; nunca tocar na pasta do repositório. `--uninstall` pergunta `[s/N]`; `--reinstall` pergunta `[S/n]` porque guarda o `config.json` e mantém `build\` (D-13).
- Publicar é do autor: o workflow só cria Release em rascunho (D-19).
- `--reset-venv` só deve apagar uma pasta que seja mesmo um venv (P-16, ainda não aplicado).
- Sem senhas, tokens ou variáveis de ambiente no repositório.
- Uso por interoperabilidade com um fone do próprio autor; sem vínculo com a Haylou. Licença: MIT (`LICENSE`).

## 5. Testes

- **Nasce com teste:** parser de frames, comandos que geram bytes, config, instalação, tarefa de logon, desinstalação, modo `.exe`. Rodam offline em `test_haylou.py`.
- **Teste de fumaça:** os bytes de ligar e consultar o modo jogo devem sair idênticos aos validados no fone (SCIENCE-AUDIT V-02).
- **Vai para o checklist manual do STATE:** tudo que só se verifica com o fone, o Agendador, `wscript`, atalho, desinstalação real ou o `.exe` gerado.
- Os testes usam dublês de PowerShell, `cmd` e fone: não provam o comportamento no Windows nem no aparelho (BUILD §8).

## 6. Documentação: quando atualizar o quê

| Mudou... | Atualize |
| --- | --- |
| Comando, flag ou texto de uso | README, BUILD §3 |
| Módulo novo, fronteira, chave do `config.json`, arquivo em `%LOCALAPPDATA%` | ARCHITECTURE §3 a §5 |
| Decisão tomada | ARCHITECTURE §10 (novo D-xx) e CHANGELOG |
| Decisão que ficou em aberto | STATE (novo A-xx) |
| Algo foi testado (fone, Windows, build) | SCIENCE-AUDIT (V-xx; marcar a P-xx como resolvida), STATE (checklist e tabela) |
| Descoberta nova sobre o protocolo | SCIENCE e SCIENCE-AUDIT |
| Divergência entre o documento original e a evidência | SCIENCE-AUDIT §2 (novo X-xx) |
| Entrega (qualquer commit relevante) | CHANGELOG (data ISO) e STATE (sobrescreve) |
| Passo de instalação ou build | BUILD |
| Dependência nova | CHANGELOG com justificativa de uma linha, e `requirements.txt` |

## 7. Regra de evidência

Nada técnico vira fato sem fonte ou teste. Comando que ninguém executou é dito "não executado". Número que não foi medido é "não medido". Nunca escrever "funciona" sem V-xx; use *funciona (V-xx)*, *planejado*, *experimental*, *não verificado (P-xx)*.
