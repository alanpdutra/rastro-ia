"""Regras de detecção.

Cada regra procura um rastro que a própria ferramenta de IA deixa de forma
explícita: uma linha de coautoria, um arquivo de configuração, o nome de um
branch, uma conta de bot. Nenhuma regra tenta adivinhar se um trecho de código
"parece" ter sido escrito por IA. Isso é intencional: esse tipo de palpite erra
demais e pode prejudicar pessoas.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from fnmatch import fnmatch

ALTA = "alta"
MEDIA = "media"
BAIXA = "baixa"


@dataclass(frozen=True)
class Finding:
    repo: str
    signal: str
    confidence: str
    evidence: str
    ref: str = ""
    commit: str = ""
    author: str = ""
    date: str = ""
    path: str = ""
    url: str = ""
    extra: dict = field(default_factory=dict, compare=False, hash=False)


# Linhas de coautoria e assinaturas que as ferramentas acrescentam à mensagem.
MESSAGE_RULES: list[tuple[str, re.Pattern[str]]] = [
    ("Claude", re.compile(r"co-authored-by:.*(claude|anthropic)", re.I)),
    ("Claude", re.compile(r"generated with \[?claude code", re.I)),
    ("GitHub Copilot", re.compile(r"co-authored-by:.*copilot", re.I)),
    ("OpenAI Codex", re.compile(r"co-authored-by:.*(codex|openai)", re.I)),
    ("Cursor", re.compile(r"co-authored-by:.*cursor", re.I)),
    ("Gemini", re.compile(r"co-authored-by:.*(gemini|google-labs-jules|jules)", re.I)),
    ("Devin", re.compile(r"co-authored-by:.*devin", re.I)),
    ("Aider", re.compile(r"(co-authored-by:.*aider|^aider: )", re.I | re.M)),
    ("Windsurf", re.compile(r"co-authored-by:.*(windsurf|codeium)", re.I)),
    ("Genérico", re.compile(r"(generated|written|created) (with|by) (ai|an ai|a llm|chatgpt)", re.I)),
]

# Autores e committers que são contas de agentes. As regras olham para o
# e-mail e para contas de bot, nunca para um nome solto: uma pessoa pode se
# chamar Claude.
AUTHOR_RULES: list[tuple[str, re.Pattern[str]]] = [
    ("Claude", re.compile(r"@anthropic\.com>$", re.I)),
    ("GitHub Copilot", re.compile(r"copilot-swe-agent|\+copilot@users\.noreply\.github\.com>$", re.I)),
    ("OpenAI Codex", re.compile(r"chatgpt-codex-connector|codex\[bot\]", re.I)),
    ("Cursor", re.compile(r"cursoragent@cursor\.com>$|cursor\[bot\]", re.I)),
    ("Devin", re.compile(r"devin-ai-integration", re.I)),
    ("Gemini", re.compile(r"google-labs-jules|gemini-code-assist", re.I)),
]

# Arquivos e pastas de configuração de agentes.
FILE_RULES: list[tuple[str, str]] = [
    ("Claude", "CLAUDE.md"),
    ("Claude", ".claude/*"),
    ("Agentes (padrão AGENTS.md)", "AGENTS.md"),
    ("GitHub Copilot", ".github/copilot-instructions.md"),
    ("GitHub Copilot", ".github/instructions/*.instructions.md"),
    ("OpenAI Codex", ".codex/*"),
    ("Cursor", ".cursorrules"),
    ("Cursor", ".cursor/*"),
    ("Gemini", "GEMINI.md"),
    ("Gemini", ".gemini/*"),
    ("Windsurf", ".windsurfrules"),
    ("Windsurf", ".windsurf/*"),
    ("Cline", ".clinerules"),
    ("Cline", ".clinerules/*"),
    ("Aider", ".aider*"),
    ("Continue", ".continue/*"),
    ("MCP", ".mcp.json"),
]

# Prefixos de branch criados pelos agentes.
BRANCH_RULES: list[tuple[str, re.Pattern[str]]] = [
    ("Claude", re.compile(r"^claude/", re.I)),
    ("OpenAI Codex", re.compile(r"^codex/", re.I)),
    ("GitHub Copilot", re.compile(r"^copilot/", re.I)),
    ("Cursor", re.compile(r"^cursor/", re.I)),
    ("Devin", re.compile(r"^devin/", re.I)),
    ("Aider", re.compile(r"^aider/", re.I)),
]


def match_message(message: str) -> list[tuple[str, str]]:
    """Devolve (ferramenta, linha que bateu) para cada regra encontrada na mensagem."""
    hits = []
    for tool, pattern in MESSAGE_RULES:
        found = pattern.search(message)
        if found:
            line = _line_of(message, found.start())
            hits.append((tool, line))
    return _unique(hits)


def match_identity(name: str, email: str) -> str | None:
    identity = f"{name} <{email}>"
    for tool, pattern in AUTHOR_RULES:
        if pattern.search(identity):
            return tool
    return None


def match_path(path: str) -> str | None:
    """Devolve a ferramenta se o caminho for um arquivo de configuração de agente."""
    for tool, pattern in FILE_RULES:
        candidates = [path, path.rsplit("/", 1)[-1]]
        if "/" in pattern:
            # padrões com pasta valem em qualquer nível do repositório
            candidates = [path] + [path[i + 1 :] for i, c in enumerate(path) if c == "/"]
        if any(fnmatch(c, pattern) for c in candidates):
            return tool
    return None


def match_branch(name: str) -> str | None:
    for tool, pattern in BRANCH_RULES:
        if pattern.search(name):
            return tool
    return None


def _line_of(text: str, index: int) -> str:
    start = text.rfind("\n", 0, index) + 1
    end = text.find("\n", index)
    return text[start : end if end != -1 else len(text)].strip()


def _unique(items):
    seen = []
    for item in items:
        if item not in seen:
            seen.append(item)
    return seen
