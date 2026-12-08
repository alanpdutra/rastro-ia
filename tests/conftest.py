import os
import subprocess
from pathlib import Path

import pytest


class Repo:
    def __init__(self, path: Path):
        self.path = path
        path.mkdir(parents=True)
        self.git("init", "-q", "-b", "main")

    def git(self, *args, env=None):
        full_env = {
            **os.environ,
            "GIT_CONFIG_GLOBAL": "/dev/null",
            "GIT_AUTHOR_NAME": "Pessoa Dev",
            "GIT_AUTHOR_EMAIL": "dev@exemplo.com",
            "GIT_COMMITTER_NAME": "Pessoa Dev",
            "GIT_COMMITTER_EMAIL": "dev@exemplo.com",
            **(env or {}),
        }
        return subprocess.run(
            ["git", "-C", str(self.path), *args], check=True, capture_output=True, text=True, env=full_env
        ).stdout

    def commit(self, files: dict, message: str, remove=(), **who):
        for name, content in files.items():
            f = self.path / name
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(content)
            self.git("add", name)
        for name in remove:
            self.git("rm", "-q", name)
        env = {}
        if "author" in who:
            n, e = who["author"]
            env.update(GIT_AUTHOR_NAME=n, GIT_AUTHOR_EMAIL=e, GIT_COMMITTER_NAME=n, GIT_COMMITTER_EMAIL=e)
        self.git("commit", "-q", "-m", message, env=env)


@pytest.fixture
def repo(tmp_path):
    return Repo(tmp_path / "projeto")
