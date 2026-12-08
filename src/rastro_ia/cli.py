"""Linha de comando."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from rastro_ia import __version__, report
from rastro_ia.azure import AzureDevOps
from rastro_ia.gitscan import scan_repo
from rastro_ia.signals import Finding

EXIT_OK = 0
EXIT_FOUND = 1
EXIT_CONFIG = 2


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="rastro-ia",
        description="Procura rastros explícitos de ferramentas de IA em repositórios git.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="mode", required=True)

    local = sub.add_parser("local", help="Varre um ou mais repositórios git já clonados.")
    local.add_argument("paths", nargs="+", type=Path, help="Pastas de repositórios git.")
    _add_common(local)

    azure = sub.add_parser("azure", help="Varre todos os repositórios de um projeto do Azure DevOps.")
    azure.add_argument("--organization", required=True, help="Organização do Azure DevOps.")
    azure.add_argument("--project", required=True, help="Projeto do Azure DevOps.")
    azure.add_argument("--repo", action="append", default=[], help="Limita a um repositório; pode repetir.")
    azure.add_argument(
        "--cache",
        type=Path,
        default=Path(".rastro-ia-cache"),
        help="Onde guardar as cópias espelho (padrão: .rastro-ia-cache).",
    )
    azure.add_argument("--base-url", default="https://dev.azure.com", help="Para Azure DevOps Server.")
    _add_common(azure)
    return parser


def _add_common(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--since", help="Só commits a partir desta data (ex.: 2026-01-01).")
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("rastros-ia.xlsx"),
        help="Arquivo XLSX de saída; um JSON de mesmo nome é gerado junto.",
    )
    parser.add_argument(
        "--fail-on-findings",
        action="store_true",
        help="Termina com código 1 se encontrar algum rastro (útil em pipelines de CI).",
    )


def scan_local(paths: list[Path], since: str | None) -> tuple[list[Finding], list[str]]:
    findings: list[Finding] = []
    scanned: list[str] = []
    for path in paths:
        if not (path / ".git").exists() and not (path / "HEAD").exists():
            print(f"[aviso] {path} não é um repositório git, ignorado", file=sys.stderr)
            continue
        scanned.append(path.resolve().name)
        findings += scan_repo(path, since=since)
    return findings, scanned


def scan_azure(
    client: AzureDevOps, only: list[str], cache: Path, since: str | None
) -> tuple[list[Finding], list[str]]:
    findings: list[Finding] = []
    scanned: list[str] = []
    repos = [r for r in client.repositories() if not r.disabled]
    if only:
        wanted = {name.lower() for name in only}
        repos = [r for r in repos if r.name.lower() in wanted]
    for i, repo in enumerate(repos, start=1):
        print(f"[{i}/{len(repos)}] {repo.name}", file=sys.stderr)
        try:
            mirror = client.sync(repo, cache)
        except Exception as exc:  # noqa: BLE001 - um repositório com problema não pode derrubar a varredura
            print(f"  falhou ao sincronizar: {exc}", file=sys.stderr)
            continue
        scanned.append(repo.name)
        findings += scan_repo(mirror, name=repo.name, since=since, url_for=repo.commit_url)
    return findings, scanned


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.mode == "local":
        findings, scanned = scan_local(args.paths, args.since)
    else:
        pat = os.environ.get("AZURE_DEVOPS_PAT")
        if not pat:
            print("Defina a variável de ambiente AZURE_DEVOPS_PAT (escopo Code: Read).", file=sys.stderr)
            return EXIT_CONFIG
        client = AzureDevOps(args.organization, args.project, pat, args.base_url)
        findings, scanned = scan_azure(client, args.repo, args.cache, args.since)

    report.write_xlsx(args.output, findings, scanned)
    report.write_json(args.output.with_suffix(".json"), findings, scanned)
    print(report.render_text(findings, scanned, args.output))

    if args.fail_on_findings and findings:
        return EXIT_FOUND
    return EXIT_OK
