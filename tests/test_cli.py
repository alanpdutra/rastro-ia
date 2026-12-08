import json
from pathlib import Path

from openpyxl import load_workbook

from rastro_ia import cli
from rastro_ia.azure import Repo


def test_local_gera_xlsx_json_e_resumo(repo, tmp_path, capsys):
    repo.commit({"CLAUDE.md": "x"}, "Contexto")
    out = tmp_path / "saida.xlsx"

    assert cli.main(["local", str(repo.path), "--output", str(out)]) == cli.EXIT_OK

    data = json.loads(out.with_suffix(".json").read_text())
    assert data["resumo"]["total_de_rastros"] == 1
    assert data["rastros"][0]["evidence"] == "Claude: CLAUDE.md"
    wb = load_workbook(out)
    assert wb.sheetnames == ["Rastros", "Resumo"]
    assert wb["Rastros"]["D2"].value == "Claude: CLAUDE.md"
    assert "1 rastro(s) em 1" in capsys.readouterr().out


def test_fail_on_findings_devolve_1(repo, tmp_path):
    repo.commit({"AGENTS.md": "x"}, "Regras")
    args = ["local", str(repo.path), "--output", str(tmp_path / "r.xlsx"), "--fail-on-findings"]
    assert cli.main(args) == cli.EXIT_FOUND


def test_pasta_que_nao_e_repositorio_e_ignorada(tmp_path, capsys):
    (tmp_path / "solta").mkdir()
    assert cli.main(["local", str(tmp_path / "solta"), "--output", str(tmp_path / "r.xlsx")]) == 0
    assert "não é um repositório git" in capsys.readouterr().err


def test_azure_sem_pat_devolve_erro_de_configuracao(monkeypatch, tmp_path):
    monkeypatch.delenv("AZURE_DEVOPS_PAT", raising=False)
    args = ["azure", "--organization", "org", "--project", "proj", "--output", str(tmp_path / "r.xlsx")]
    assert cli.main(args) == cli.EXIT_CONFIG


class FakeAzure:
    """Cliente falso: cada repositório "sincroniza" para um repositório local."""

    def __init__(self, repos: dict[str, Path | None]):
        self.repos = repos

    def repositories(self):
        return [Repo(name, f"https://x/{name}", f"https://web/{name}") for name in self.repos]

    def sync(self, repo, cache):
        path = self.repos[repo.name]
        if path is None:
            raise RuntimeError("sem acesso")
        return path


def test_scan_azure_usa_link_do_commit_e_segue_apos_falha(repo, tmp_path, capsys):
    repo.commit({"a.txt": "a"}, "Ajuste\n\nCo-Authored-By: Claude <noreply@anthropic.com>")
    client = FakeAzure({"api": repo.path, "legado": None})

    findings, scanned = cli.scan_azure(client, [], tmp_path, None)

    assert scanned == ["api"]
    assert findings[0].url.startswith("https://web/api/commit/")
    assert "falhou ao sincronizar" in capsys.readouterr().err


def test_scan_azure_filtra_repositorios(repo, tmp_path):
    repo.commit({"a.txt": "a"}, "Inicial")
    client = FakeAzure({"api": repo.path, "web": repo.path})
    _, scanned = cli.scan_azure(client, ["WEB"], tmp_path, None)
    assert scanned == ["web"]
