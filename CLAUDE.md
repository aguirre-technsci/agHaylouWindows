# agHaylouWindows

**Projeto arquivado em 2026-12-14** (o fone do autor quebrou; sem aparelho para testar). Versão final: 1.2.2. Não mude código nem docs sem o autor pedir; para retomar, comece por "Estado final" em docs/STATE.md.

Controla o Haylou Flowbuds N55 (modelo interno T021) pelo PC com Windows 11, sem o app Android. Foco: ligar o modo jogo (baixa latência), que não persiste ao guardar o fone na case. Uso pessoal, Bluetooth clássico (RFCOMM), sem rede.

## Leia nesta ordem antes de agir
1. docs/RULES.md: regras para qualquer mudança
2. docs/STATE.md: onde paramos, o que falta provar, próximos passos
3. docs/ARCHITECTURE.md: módulos, dados, decisões (D-xx)

## Consulte quando a tarefa pedir
- docs/BUILD.md: instalar, rodar, gerar o .exe, testes
- docs/SCIENCE.md e docs/SCIENCE-AUDIT.md: base técnica (protocolo) e o que foi verificado (V/X/P)
- docs/CHANGELOG.md: histórico por data

## Comandos
- Testes offline: `py tests\test_haylou.py` (dublês; não provam nada no fone nem no Agendador, P-06, P-07)
- Rodar: `py .\src\haylou-windows.py` (console), `... menu`, `... status`, `... watch`
- Gerar o .exe: `.\scripts\build_exe.bat` (precisa de Python 3.9 a 3.13; funciona (V-11); `noinstall` só gera, sem reinstalar)
- Release: tag `v` + `VERSION` cria um rascunho no GitHub (BUILD §4, D-19; nunca executado, P-33).

## Ao terminar qualquer tarefa
Siga a tabela de docs/RULES.md §6. Registre IDs; nunca invente número.
