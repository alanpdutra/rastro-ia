# rastro-ia

[![CI](https://github.com/alanpdutra/rastro-ia/actions/workflows/ci.yml/badge.svg)](https://github.com/alanpdutra/rastro-ia/actions/workflows/ci.yml)

Ferramenta de linha de comando que procura **rastros explícitos** de ferramentas de IA em repositórios git: linhas de coautoria nos commits, arquivos de configuração de agentes, branches criados por agentes e commits feitos por contas de bot.

Ela nasceu de um cenário real: equipes que trabalham sob uma regra que proíbe código gerado por IA em determinado sistema e precisam de um jeito objetivo de verificar se essa regra está sendo seguida, sem depender de achismo.

## O que ela encontra

| Sinal | Exemplo | Confiança |
|---|---|---|
| Coautoria ou assinatura na mensagem do commit | `Co-Authored-By: Claude <noreply@anthropic.com>`, `Generated with Claude Code` | alta |
| Commit feito por conta de agente | `copilot-swe-agent`, `devin-ai-integration[bot]`, `cursoragent@cursor.com` | alta |
| Arquivo de configuração de agente na ponta de algum branch | `CLAUDE.md`, `AGENTS.md`, `.cursor/`, `.github/copilot-instructions.md`, `.codex/` | média |
| Arquivo de agente que existiu e foi apagado | `.cursorrules` adicionado e depois removido | média |
| Branch com prefixo de agente | `codex/...`, `claude/...`, `copilot/...` | baixa |

A varredura cobre **todos os branches**, não só o principal, e também o histórico. Ferramentas cobertas hoje: Claude, GitHub Copilot, OpenAI Codex, Cursor, Gemini, Devin, Aider, Windsurf, Cline e Continue. As regras ficam em [`signals.py`](src/rastro_ia/signals.py) e são fáceis de estender.

## O que ela não faz, de propósito

Ela **não tenta adivinhar** se um trecho de código "parece" ter sido escrito por IA. Detectores desse tipo erram muito, para os dois lados, e um falso positivo pode prejudicar uma pessoa sem motivo. Aqui cada achado vem com a evidência literal e o link do commit, e qualquer um pode conferir.

Pelo mesmo motivo, a regra de autor olha para e-mails e contas de bot, nunca para um nome solto: alguém pode se chamar Claude.

Um rastro é um indício para uma conversa, não uma sentença. Um `AGENTS.md`, por exemplo, pode ter sido criado para outra finalidade. A ausência de rastros também não prova nada: quem apaga a linha de coautoria antes do commit não deixa esse tipo de marca.

## Instalação

Requer Python 3.10+ e git.

```bash
pip install git+https://github.com/alanpdutra/rastro-ia
```

## Uso

**Repositórios já clonados:**

```bash
rastro-ia local ~/src/api ~/src/web --output auditoria.xlsx
```

**Todos os repositórios de um projeto do Azure DevOps:**

```bash
export AZURE_DEVOPS_PAT="seu_pat"   # escopo Code (Read)
rastro-ia azure --organization minha-org --project meu-projeto --output auditoria.xlsx
```

No modo Azure, a ferramenta lista os repositórios pela API e mantém cópias espelho em `.rastro-ia-cache/`, então a segunda execução só baixa o que mudou. O PAT vai apenas no cabeçalho da chamada do git e não é gravado nas cópias. Tudo é somente leitura.

Opções úteis:

- `--repo nome` limita a um ou mais repositórios do projeto
- `--since 2026-01-01` considera só commits a partir de uma data
- `--base-url https://servidor/tfs` para Azure DevOps Server
- `--fail-on-findings` termina com código 1 quando encontra algum rastro, para bloquear um pipeline de CI

## Exemplo de saída

O script [`examples/gerar-exemplo.sh`](examples/gerar-exemplo.sh) cria três repositórios fictícios, com rastros conhecidos em dois deles, e roda a ferramenta. O resultado está em [`examples/`](examples) e qualquer pessoa pode gerar de novo.

No terminal aparece um resumo:

```
$ rastro-ia local api-pagamentos portal-web servico-notas --output relatorio-exemplo.xlsx
3 repositório(s) varrido(s), 6 rastro(s) em 2.
  por confiança: alta 2, média 3, baixa 1
  api-pagamentos: 4
  portal-web: 2
Relatório: relatorio-exemplo.xlsx e relatorio-exemplo.json
```

E são gravados dois arquivos com o mesmo nome:

**XLSX**, para quem vai analisar: uma aba com os rastros, ordenados por confiança, com filtro e link para cada commit quando a origem é o Azure DevOps, e uma aba de resumo.

![Aba de rastros do relatório](docs/relatorio-xlsx.png)

**JSON**, para integrar em outros processos ([exemplo completo](examples/relatorio-exemplo.json)):

```json
{
  "resumo": {
    "repositorios_varridos": 3,
    "repositorios_com_rastros": 2,
    "total_de_rastros": 6,
    "por_confianca": { "alta": 2, "média": 3, "baixa": 1 },
    "sem_rastros": ["servico-notas"]
  },
  "rastros": [
    {
      "repo": "api-pagamentos",
      "signal": "mensagem de commit",
      "confidence": "alta",
      "evidence": "Claude: Co-Authored-By: Claude <noreply@anthropic.com>",
      "commit": "49688c5e49",
      "author": "Bruno Costa <bruno@exemplo.com>",
      "date": "2026-03-11T16:45:00-03:00"
    }
  ]
}
```

## Desenvolvimento

```bash
pip install -e '.[dev]'
ruff check src tests      # lint
ruff format src tests     # formatação
mypy                      # tipos, em modo strict
pytest                    # testes com cobertura
```

Os testes criam repositórios git temporários com cada tipo de rastro e conferem também os casos que **não** podem gerar alerta, como uma pessoa chamada Claude ou um branch `feature/claude-login`. A integração com o Azure DevOps é testada com um cliente falso, sem rede. O CI roda tudo isso em Python 3.10 a 3.13 a cada push.

### Como está organizado

```
src/rastro_ia/
  signals.py   regras de detecção, puras e sem I/O
  gitscan.py   leitura do repositório via git (branches, commits, arquivos)
  azure.py     lista os repositórios do projeto e mantém cópias espelho
  report.py    resumo no terminal, JSON e XLSX
  cli.py       linha de comando
```

## Licença

MIT
