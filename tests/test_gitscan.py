import json

from rastro_ia.cli import main
from rastro_ia.gitscan import scan_repo


def test_repositorio_limpo_nao_tem_rastros(repo):
    repo.commit({"app.py": "print(1)\n"}, "Primeira versão")
    assert scan_repo(repo.path) == []


def test_encontra_coautoria_arquivo_branch_e_historico(repo):
    repo.commit({"app.py": "print(1)\n"}, "Primeira versão")
    repo.commit({"app.py": "print(2)\n"}, "Ajusta saída\n\nCo-Authored-By: Claude <noreply@anthropic.com>")
    repo.commit({"AGENTS.md": "regras\n"}, "Adiciona instruções")
    repo.commit({".cursorrules": "x\n"}, "Regras do editor")
    repo.commit({}, "Remove regras", remove=[".cursorrules"])
    repo.git("branch", "codex/refatoracao")

    found = scan_repo(repo.path)
    sinais = {(f.signal, f.confidence) for f in found}

    assert ("mensagem de commit", "alta") in sinais
    assert ("arquivo de agente", "media") in sinais
    assert ("arquivo de agente no histórico", "media") in sinais
    assert ("nome de branch", "baixa") in sinais
    agentes = [f for f in found if f.signal == "arquivo de agente"]
    assert agentes[0].path == "AGENTS.md" and "codex/refatoracao" in agentes[0].ref
    removido = [f for f in found if f.signal == "arquivo de agente no histórico"][0]
    assert removido.path == ".cursorrules"


def test_commit_feito_por_conta_de_agente(repo):
    repo.commit({"a.txt": "a"}, "Inicial")
    repo.commit({"b.txt": "b"}, "Gera testes", author=("Copilot", "198982749+Copilot@users.noreply.github.com"))
    found = scan_repo(repo.path)
    assert {f.signal for f in found} == {"autor do commit", "committer do commit"}


def test_cli_local_gera_xlsx_e_json(repo, tmp_path):
    repo.commit({"CLAUDE.md": "x"}, "Contexto")
    out = tmp_path / "saida.xlsx"
    assert main(["local", str(repo.path), "--output", str(out)]) == 0
    assert out.exists()
    data = json.loads(out.with_suffix(".json").read_text())
    assert data["resumo"]["total_de_rastros"] == 1
    assert data["rastros"][0]["evidence"] == "Claude: CLAUDE.md"


def test_branch_remoto_tem_prefixo_do_remote_ignorado(repo, tmp_path):
    repo.commit({"a.txt": "a"}, "Inicial")
    repo.git("update-ref", "refs/remotes/origin/claude/ajuste", "HEAD")
    repo.git("update-ref", "refs/remotes/origin/feature/claude-login", "HEAD")
    found = [f for f in scan_repo(repo.path) if f.signal == "nome de branch"]
    assert [f.ref for f in found] == ["origin/claude/ajuste"]
