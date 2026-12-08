"""Varredura de um repositório git local, em todos os branches. Somente leitura."""

from __future__ import annotations

import subprocess
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path

from rastro_ia import signals
from rastro_ia.signals import ALTA, BAIXA, MEDIA, Finding

UrlFor = Callable[[str], str]

_SEP = "\x1f"  # separador de campos no --format do git
_END = "\x1e"  # separador de registros


@dataclass(frozen=True)
class Commit:
    sha: str
    author_name: str
    author_email: str
    committer_name: str
    committer_email: str
    date: str
    message: str

    @property
    def author(self) -> str:
        return f"{self.author_name} <{self.author_email}>"

    @property
    def committer(self) -> str:
        return f"{self.committer_name} <{self.committer_email}>"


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


def local_branches(repo: Path) -> set[str]:
    return set(git(repo, "for-each-ref", "--format=%(refname:short)", "refs/heads").splitlines())


def branches(repo: Path) -> list[str]:
    """Branches locais e remotos, sem o HEAD simbólico dos remotes."""
    out = git(repo, "for-each-ref", "--format=%(refname:short)", "refs/heads", "refs/remotes")
    local = local_branches(repo)
    # O refname:short do HEAD de um remote vira só o nome do remote ("origin"),
    # por isso um ref sem "/" só entra se for branch local.
    refs = {r for r in out.splitlines() if r and not r.endswith("/HEAD") and ("/" in r or r in local)}
    return sorted(refs)


def branch_name(ref: str, local: set[str]) -> str:
    """Nome do branch sem o prefixo do remote (origin/x -> x)."""
    return ref if ref in local else ref.split("/", 1)[-1]


def commits(repo: Path, since: str | None = None) -> Iterator[Commit]:
    """Todos os commits alcançáveis por qualquer ref."""
    fmt = _SEP.join(["%H", "%an", "%ae", "%cn", "%ce", "%aI", "%B"]) + _END
    args = ["log", "--all", f"--format={fmt}"]
    if since:
        args.append(f"--since={since}")
    for raw in git(repo, *args).split(_END):
        record = raw.strip("\n")
        if record:
            yield Commit(*record.split(_SEP, 6))


def scan_repo(
    repo: Path,
    name: str | None = None,
    since: str | None = None,
    url_for: UrlFor | None = None,
) -> list[Finding]:
    """Varre nomes de branch, commits e arquivos de agente de um repositório."""
    repo = Path(repo)
    name = name or repo.name
    url_for = url_for or (lambda _sha: "")
    refs = branches(repo)
    if not refs:  # repositório sem nenhum commit
        return []
    return [
        *_scan_branch_names(name, refs, local_branches(repo)),
        *_scan_commits(name, repo, since, url_for),
        *_scan_agent_files(name, repo, refs, url_for),
    ]


def _scan_branch_names(name: str, refs: list[str], local: set[str]) -> Iterator[Finding]:
    for ref in refs:
        tool = signals.match_branch(branch_name(ref, local))
        if tool:
            yield Finding(name, "nome de branch", BAIXA, f"{tool}: branch '{ref}'", ref=ref)


def _scan_commits(name: str, repo: Path, since: str | None, url_for: UrlFor) -> Iterator[Finding]:
    for c in commits(repo, since):
        common = {"commit": c.sha, "author": c.author, "date": c.date, "url": url_for(c.sha)}
        for tool, line in signals.match_message(c.message):
            confidence = MEDIA if tool == signals.GENERIC else ALTA
            yield Finding(name, "mensagem de commit", confidence, f"{tool}: {line}", **common)
        identities = [("autor", c.author_name, c.author_email)]
        if c.committer != c.author:
            identities.append(("committer", c.committer_name, c.committer_email))
        for label, who_name, who_email in identities:
            bot = signals.match_identity(who_name, who_email)
            if bot:
                evidence = f"{bot}: {who_name} <{who_email}>"
                yield Finding(name, f"{label} do commit", ALTA, evidence, **common)


def _scan_agent_files(name: str, repo: Path, refs: list[str], url_for: UrlFor) -> Iterator[Finding]:
    # Arquivos presentes hoje na ponta de cada branch.
    present: dict[str, list[str]] = {}
    for ref in refs:
        for path in git(repo, "ls-tree", "-r", "--name-only", ref).splitlines():
            if signals.match_path(path):
                present.setdefault(path, []).append(ref)
    for path, where in sorted(present.items()):
        evidence = f"{signals.match_path(path)}: {path}"
        yield Finding(name, "arquivo de agente", MEDIA, evidence, ref=", ".join(where), path=path)

    # Arquivos que já existiram e foram apagados.
    fmt = f"{_END}%H{_SEP}%an <%ae>{_SEP}%aI"
    log = git(repo, "log", "--all", "--diff-filter=A", "--name-only", f"--format={fmt}")
    for block in log.split(_END):
        lines = [line for line in block.splitlines() if line]
        if not lines:
            continue
        sha, author, date = lines[0].split(_SEP)
        for path in lines[1:]:
            tool = signals.match_path(path)
            if tool and path not in present:
                yield Finding(
                    name,
                    "arquivo de agente no histórico",
                    MEDIA,
                    f"{tool}: {path} (adicionado e depois removido)",
                    commit=sha,
                    author=author,
                    date=date,
                    path=path,
                    url=url_for(sha),
                )
