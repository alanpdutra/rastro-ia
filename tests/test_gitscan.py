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
    assert ("arquivo de agente", "média") in sinais
    assert ("arquivo de agente no histórico", "média") in sinais
    assert ("nome de branch", "baixa") in sinais
    agentes = [f for f in found if f.signal == "arquivo de agente"]
    assert agentes[0].path == "AGENTS.md" and "codex/refatoracao" in agentes[0].ref
    removido = next(f for f in found if f.signal == "arquivo de agente no histórico")
    assert removido.path == ".cursorrules"


def test_commit_feito_por_conta_de_agente(repo):
    repo.commit({"a.txt": "a"}, "Inicial")
    repo.commit(
        {"b.txt": "b"}, "Gera testes", author=("Copilot", "198982749+Copilot@users.noreply.github.com")
    )
    found = scan_repo(repo.path)
    assert [f.signal for f in found] == ["autor do commit"]


def test_branch_remoto_tem_prefixo_do_remote_ignorado(repo, tmp_path):
    repo.commit({"a.txt": "a"}, "Inicial")
    repo.git("update-ref", "refs/remotes/origin/claude/ajuste", "HEAD")
    repo.git("update-ref", "refs/remotes/origin/feature/claude-login", "HEAD")
    found = [f for f in scan_repo(repo.path) if f.signal == "nome de branch"]
    assert [f.ref for f in found] == ["origin/claude/ajuste"]


def test_committer_de_agente_diferente_do_autor(repo):
    repo.commit({"a.txt": "a"}, "Inicial")
    repo.git(
        "commit",
        "-q",
        "--allow-empty",
        "-m",
        "Rebase automático",
        env={"GIT_COMMITTER_NAME": "Cursor Agent", "GIT_COMMITTER_EMAIL": "cursoragent@cursor.com"},
    )
    found = scan_repo(repo.path)
    assert [(f.signal, f.author) for f in found] == [("committer do commit", "Pessoa Dev <dev@exemplo.com>")]
