"""Busca os repositórios de um projeto do Azure DevOps e mantém cópias locais.

Somente leitura: lista repositórios pela API REST e faz `git clone --mirror`
(ou `git remote update` quando a cópia já existe). O PAT vai num cabeçalho
HTTP da chamada do git e nunca é gravado na configuração das cópias.
"""

from __future__ import annotations

import base64
import json
import subprocess
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Repo:
    name: str
    remote_url: str
    web_url: str
    disabled: bool = False

    def commit_url(self, sha: str) -> str:
        return f"{self.web_url}/commit/{sha}" if self.web_url else ""


class AzureDevOps:
    def __init__(
        self, organization: str, project: str, pat: str, base_url: str = "https://dev.azure.com"
    ) -> None:
        if urllib.parse.urlsplit(base_url).scheme not in {"https", "http"}:
            raise ValueError(f"URL base inválida: {base_url}")
        self.organization = organization
        self.project = project
        self.base = f"{base_url.rstrip('/')}/{urllib.parse.quote(organization)}/{urllib.parse.quote(project)}"
        token = base64.b64encode(f":{pat}".encode()).decode()
        self.auth_header = f"Authorization: Basic {token}"

    def repositories(self) -> list[Repo]:
        url = f"{self.base}/_apis/git/repositories?api-version=7.1"
        request = urllib.request.Request(  # noqa: S310 - esquema validado no __init__
            url,
            headers={
                "Authorization": self.auth_header.split(": ", 1)[1],
                "Accept": "application/json",
            },
        )
        with urllib.request.urlopen(request, timeout=60) as response:  # noqa: S310
            data = json.load(response)
        repos = [
            Repo(r["name"], r["remoteUrl"], r.get("webUrl", ""), r.get("isDisabled", False))
            for r in data.get("value", [])
        ]
        return sorted(repos, key=lambda r: r.name.lower())

    def sync(self, repo: Repo, cache: Path) -> Path:
        """Clona (ou atualiza) uma cópia espelho do repositório em `cache`."""
        target = cache / f"{repo.name}.git"
        header = ["-c", f"http.extraHeader={self.auth_header}"]
        if target.exists():
            cmd = ["git", *header, "-C", str(target), "remote", "update", "--prune"]
        else:
            cache.mkdir(parents=True, exist_ok=True)
            cmd = [
                "git",
                *header,
                "clone",
                "--mirror",
                "--quiet",
                _without_user(repo.remote_url),
                str(target),
            ]
        subprocess.run(cmd, check=True, capture_output=True, text=True)
        return target


def _without_user(url: str) -> str:
    parts = urllib.parse.urlsplit(url)
    netloc = parts.netloc.split("@", 1)[-1]
    return urllib.parse.urlunsplit((parts.scheme, netloc, parts.path, parts.query, parts.fragment))
