"""Linha de comando."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from rastro_ia import __version__, report
from rastro_ia.gitscan import scan_repo


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="rastro-ia",
        description="Procura rastros explícitos de ferramentas de IA em repositórios git.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="mode", required=True)

    local = sub.add_parser("local", help="Varre um ou mais repositórios git já clonados.")
    local.add_argument("paths", nargs="+", type=Path, help="Pastas de repositórios git.")
    _common(local)

    azure = sub.add_parser("azure", help="Varre todos os repositórios de um projeto do Azure DevOps.")
    azure.add_argument("--organization", required=True, help="Organização do Azure DevOps.")
    azure.add_argument("--project", required=True, help="Projeto do Azure DevOps.")
    azure.add_argument("--repo", action="append", default=[], help="Limita a um repositório; pode repetir.")
    azure.add_argument("--cache", type=Path, default=Path(".rastro-ia-cache"),
                       help="Onde guardar as cópias espelho (padrão: .rastro-ia-cache).")
    azure.add_argument("--base-url", default="https://dev.azure.com", help="Para Azure DevOps Server.")
    _common(azure)
    return parser


def _common(p: argparse.ArgumentParser) -> None:
    p.add_argument("--since", help="Só commits a partir desta data (ex.: 2026-01-01).")
    p.add_argument("--output", type=Path, default=Path("rastros-ia.xlsx"),
                   help="Arquivo XLSX de saída; um JSON de mesmo nome é gerado junto.")


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    findings, scanned = [], []

    if args.mode == "local":
        for path in args.paths:
            if not (path / ".git").exists() and not (path / "HEAD").exists():
                print(f"[aviso] {path} não é um repositório git, ignorado", file=sys.stderr)
                continue
            scanned.append(path.resolve().name)
            findings += scan_repo(path, since=args.since)
    else:
        from rastro_ia.azure import AzureDevOps

        pat = os.environ.get("AZURE_DEVOPS_PAT")
        if not pat:
            print("Defina a variável de ambiente AZURE_DEVOPS_PAT (escopo Code: Read).", file=sys.stderr)
            return 2
        client = AzureDevOps(args.organization, args.project, pat, args.base_url)
        repos = [r for r in client.repositories() if not r.disabled]
        if args.repo:
            wanted = {r.lower() for r in args.repo}
            repos = [r for r in repos if r.name.lower() in wanted]
        for i, repo in enumerate(repos, start=1):
            print(f"[{i}/{len(repos)}] {repo.name}", file=sys.stderr)
            try:
                local = client.sync(repo, args.cache)
            except Exception as exc:  # um repositório com problema não derruba a varredura
                print(f"  falhou ao sincronizar: {exc}", file=sys.stderr)
                continue
            scanned.append(repo.name)
            web = repo.web_url
            findings += scan_repo(local, name=repo.name, since=args.since,
                                  url_for=(lambda sha, web=web: f"{web}/commit/{sha}" if web else ""))

    out = args.output
    report.write_xlsx(out, findings, scanned)
    report.write_json(out.with_suffix(".json"), findings, scanned)
    s = report.summary(findings, scanned)
    print(f"{s['repositorios_varridos']} repositório(s) varrido(s), "
          f"{s['total_de_rastros']} rastro(s) em {s['repositorios_com_rastros']}. Relatório: {out}")
    return 0
