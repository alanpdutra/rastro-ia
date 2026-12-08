#!/usr/bin/env bash
# Cria três repositórios fictícios com rastros conhecidos e roda o rastro-ia
# sobre eles. É assim que o relatório de exemplo desta pasta foi gerado.
#
#   bash examples/gerar-exemplo.sh
set -euo pipefail

dest="$(cd "$(dirname "$0")" && pwd)"
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
export GIT_CONFIG_GLOBAL=/dev/null

commit() { # repo, data, autor, email, mensagem
  GIT_AUTHOR_DATE="$2" GIT_COMMITTER_DATE="$2" \
  GIT_AUTHOR_NAME="$3" GIT_AUTHOR_EMAIL="$4" GIT_COMMITTER_NAME="$3" GIT_COMMITTER_EMAIL="$4" \
    git -C "$1" commit -q --allow-empty -m "$5"
}

# api-pagamentos: coautoria do Claude, CLAUDE.md, .cursorrules apagado e branch do Codex
r="$work/api-pagamentos"; git init -q -b main "$r"
echo "app" > "$r/app.py"; git -C "$r" add .
commit "$r" 2026-03-02T09:10:00-03:00 "Ana Ribeiro" ana@exemplo.com "Estrutura inicial da API"
echo "regras" > "$r/.cursorrules"; git -C "$r" add .
commit "$r" 2026-03-05T14:22:00-03:00 "Bruno Costa" bruno@exemplo.com "Configura editor"
git -C "$r" rm -q .cursorrules
commit "$r" 2026-03-06T10:01:00-03:00 "Bruno Costa" bruno@exemplo.com "Remove configuração local"
echo "calc" >> "$r/app.py"; git -C "$r" add .
commit "$r" 2026-03-11T16:45:00-03:00 "Bruno Costa" bruno@exemplo.com \
  "Corrige arredondamento das parcelas

Co-Authored-By: Claude <noreply@anthropic.com>"
echo "contexto" > "$r/CLAUDE.md"; git -C "$r" add .
commit "$r" 2026-03-12T11:30:00-03:00 "Bruno Costa" bruno@exemplo.com "Adiciona notas do projeto"
git -C "$r" branch codex/ajusta-validacao

# portal-web: commit feito pelo agente do Copilot e instruções do Copilot
r="$work/portal-web"; git init -q -b main "$r"
echo "<html>" > "$r/index.html"; git -C "$r" add .
commit "$r" 2026-04-01T08:00:00-03:00 "Carla Mendes" carla@exemplo.com "Primeira versão do portal"
mkdir -p "$r/.github"; echo "use pt-BR" > "$r/.github/copilot-instructions.md"; git -C "$r" add .
commit "$r" 2026-04-03T15:12:00-03:00 "Copilot" 198982749+Copilot@users.noreply.github.com "Adiciona testes do formulário"

# servico-notas: nenhum rastro
r="$work/servico-notas"; git init -q -b main "$r"
echo "ok" > "$r/main.go"; git -C "$r" add .
commit "$r" 2026-02-20T13:00:00-03:00 "Diego Lima" diego@exemplo.com "Serviço de emissão de notas"

rastro-ia local "$work/api-pagamentos" "$work/portal-web" "$work/servico-notas" \
  --output "$dest/relatorio-exemplo.xlsx"
