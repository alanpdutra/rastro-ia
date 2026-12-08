from rastro_ia import signals


def test_coautoria_do_claude():
    msg = "Corrige filtro\n\nCo-Authored-By: Claude Opus <noreply@anthropic.com>"
    assert signals.match_message(msg) == [("Claude", "Co-Authored-By: Claude Opus <noreply@anthropic.com>")]


def test_assinatura_generated_with():
    assert (
        signals.match_message("feat\n\n🤖 Generated with [Claude Code](https://claude.com)")[0][0] == "Claude"
    )


def test_mensagem_comum_nao_gera_rastro():
    assert signals.match_message("Corrige cálculo do banco de horas") == []


def test_pessoa_chamada_claude_nao_e_bot():
    assert signals.match_identity("Claude Souza", "claude.souza@empresa.com.br") is None


def test_contas_de_agente():
    assert signals.match_identity("Claude", "noreply@anthropic.com") == "Claude"
    assert signals.match_identity("Copilot", "198982749+Copilot@users.noreply.github.com") == "GitHub Copilot"
    assert signals.match_identity("devin-ai-integration[bot]", "x@users.noreply.github.com") == "Devin"


def test_arquivos_de_agente_em_qualquer_nivel():
    assert signals.match_path("CLAUDE.md") == "Claude"
    assert signals.match_path("api/CLAUDE.md") == "Claude"
    assert signals.match_path(".claude/settings.json") == "Claude"
    assert signals.match_path("web/.cursor/rules/base.mdc") == "Cursor"
    assert signals.match_path(".github/copilot-instructions.md") == "GitHub Copilot"
    assert signals.match_path("docs/claude-notas.md") is None
    assert signals.match_path("src/agents.py") is None


def test_branches():
    assert signals.match_branch("codex/evolucao-publicacao") == "OpenAI Codex"
    assert signals.match_branch("feature/claude-login") is None
    assert signals.match_branch("claude/ajusta-login") == "Claude"
