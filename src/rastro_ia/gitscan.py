"""Varredura de um repositório git local, em todos os branches."""

from __future__ import annotations

import subprocess
from pathlib import Path

from rastro_ia import signals
from rastro_ia.signals import ALTA, BAIXA, MEDIA, Finding

SEP = "\x1f"
END = "\x1e"


def git(repo: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", "-C", str(repo), *args],
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    return result.stdout


def branches(repo: Path) -> list[str]:
    """Branches locais e remotos (sem HEAD simbólico)."""
    out = git(repo, "for-each-ref", "--format=%(refname:short)", "refs/heads", "refs/remotes")
    local = _local(repo)
    # refname:short de um HEAD remoto vira só o nome do remote ("origin"); por isso
    # um ref sem "/" só entra se for branch local.
    refs = [r for r in out.splitlines() if r and not r.endswith("/HEAD") and ("/" in r or r in local)]
    return sorted(set(refs))


def _local(repo: Path) -> set[str]:
    return set(git(repo, "for-each-ref", "--format=%(refname:short)", "refs/heads").splitlines())


def branch_name(repo: Path, ref: str, local: set[str]) -> str:
    """Nome do branch sem o prefixo do remote (origin/x -> x)."""
    return ref if ref in local else ref.split("/", 1)[-1]


def scan_repo(repo: Path, name: str | None = None, since: str | None = None, url_for=None) -> list[Finding]:
    """Varre commits, arquivos e nomes de branch. Somente leitura."""
    repo = Path(repo)
    name = name or repo.name
    url_for = url_for or (lambda sha: "")
    findings: list[Finding] = []
    refs = branches(repo)

    local = _local(repo)
    for ref in refs:
        tool = signals.match_branch(branch_name(repo, ref, local))
        if tool:
            findings.append(Finding(name, "nome de branch", BAIXA, f"{tool}: branch '{ref}'", ref=ref))

    log_args = ["log", "--all", f"--format=%H{SEP}%an{SEP}%ae{SEP}%cn{SEP}%ce{SEP}%aI{SEP}%B{END}"]
    if since:
        log_args.insert(2, f"--since={since}")
    raw = git(repo, *log_args) if refs else ""
    for record in raw.split(END):
        record = record.strip("\n")
        if not record:
            continue
        sha, an, ae, cn, ce, date, message = record.split(SEP, 6)
        author = f"{an} <{ae}>"
        for tool, line in signals.match_message(message):
            confidence = MEDIA if tool == "Genérico" else ALTA
            findings.append(Finding(name, "mensagem de commit", confidence, f"{tool}: {line}",
                                    commit=sha, author=author, date=date, url=url_for(sha)))
        for who, label in ((f"{an} <{ae}>", "autor"), (f"{cn} <{ce}>", "committer")):
            tool = signals.match_identity(*who[:-1].split(" <", 1))
            if tool:
                findings.append(Finding(name, f"{label} do commit", ALTA, f"{tool}: {who}",
                                        commit=sha, author=author, date=date, url=url_for(sha)))

    # Arquivos de agente presentes na ponta de cada branch.
    tips: dict[str, list[str]] = {}
    for ref in refs:
        for path in git(repo, "ls-tree", "-r", "--name-only", ref).splitlines():
            if signals.match_path(path):
                tips.setdefault(path, []).append(ref)
    for path, where in sorted(tips.items()):
        tool = signals.match_path(path)
        findings.append(Finding(name, "arquivo de agente", MEDIA, f"{tool}: {path}",
                                ref=", ".join(where), path=path))

    # Arquivos de agente que já existiram e foram apagados.
    added = git(repo, "log", "--all", "--diff-filter=A", "--name-only", f"--format={END}%H{SEP}%an <%ae>{SEP}%aI")
    for block in added.split(END):
        lines = [x for x in block.splitlines() if x]
        if not lines:
            continue
        sha, author, date = lines[0].split(SEP)
        for path in lines[1:]:
            if path in tips or not signals.match_path(path):
                continue
            tool = signals.match_path(path)
            findings.append(Finding(name, "arquivo de agente no histórico", MEDIA,
                                    f"{tool}: {path} (adicionado e depois removido)",
                                    commit=sha, author=author, date=date, path=path, url=url_for(sha)))
    return findings
