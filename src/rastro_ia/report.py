"""Saídas: resumo no terminal, JSON e XLSX."""

from __future__ import annotations

import json
from collections import Counter
from dataclasses import asdict
from pathlib import Path
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

from rastro_ia.signals import ALTA, BAIXA, MEDIA, Finding

COLUMNS: list[tuple[str, str, int]] = [
    ("repo", "Repositório", 26),
    ("confidence", "Confiança", 11),
    ("signal", "Sinal", 26),
    ("evidence", "Evidência", 70),
    ("ref", "Branch", 28),
    ("commit", "Commit", 14),
    ("author", "Autor", 34),
    ("date", "Data", 26),
    ("url", "Link", 50),
]
ORDER = {ALTA: 0, MEDIA: 1, BAIXA: 2}
FILLS = {ALTA: "FDE2E1", MEDIA: "FEF3C7", BAIXA: "E0F2FE"}
HEADER_FILL = "1F2937"


def sort(findings: list[Finding]) -> list[Finding]:
    return sorted(findings, key=lambda f: (ORDER.get(f.confidence, 9), f.repo, f.signal, f.date))


def summary(findings: list[Finding], scanned: list[str]) -> dict[str, Any]:
    per_repo = Counter(f.repo for f in findings)
    return {
        "repositorios_varridos": len(scanned),
        "repositorios_com_rastros": len(per_repo),
        "total_de_rastros": len(findings),
        "por_confianca": {level: n for level in ORDER if (n := sum(f.confidence == level for f in findings))},
        "por_sinal": dict(Counter(f.signal for f in findings).most_common()),
        "por_repositorio": dict(per_repo.most_common()),
        "sem_rastros": sorted(set(scanned) - set(per_repo)),
    }


def render_text(findings: list[Finding], scanned: list[str], output: Path) -> str:
    """Resumo legível para o terminal."""
    s = summary(findings, scanned)
    lines = [
        f"{s['repositorios_varridos']} repositório(s) varrido(s), "
        f"{s['total_de_rastros']} rastro(s) em {s['repositorios_com_rastros']}.",
    ]
    if findings:
        lines.append("  por confiança: " + ", ".join(f"{k} {v}" for k, v in s["por_confianca"].items()))
        for repo, n in s["por_repositorio"].items():
            lines.append(f"  {repo}: {n}")
    lines.append(f"Relatório: {output} e {output.with_suffix('.json')}")
    return "\n".join(lines)


def write_json(path: Path, findings: list[Finding], scanned: list[str]) -> None:
    data = {"resumo": summary(findings, scanned), "rastros": [_row(f) for f in sort(findings)]}
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def write_xlsx(path: Path, findings: list[Finding], scanned: list[str]) -> None:
    wb = Workbook()
    ws = wb.worksheets[0]
    ws.title = "Rastros"
    _write_findings(ws, findings)
    _write_summary(wb.create_sheet("Resumo"), summary(findings, scanned))
    wb.save(path)


def _write_findings(ws: Worksheet, findings: list[Finding]) -> None:
    ws.append([label for _, label, _ in COLUMNS])
    for cell in ws[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor=HEADER_FILL)
    url_col = 1 + [key for key, _, _ in COLUMNS].index("url")
    for f in sort(findings):
        row = _row(f)
        ws.append([row[key] for key, _, _ in COLUMNS])
        ws.cell(ws.max_row, 2).fill = PatternFill("solid", fgColor=FILLS.get(f.confidence, "FFFFFF"))
        if f.url:
            ws.cell(ws.max_row, url_col).hyperlink = f.url
    for i, (_, _, width) in enumerate(COLUMNS, start=1):
        ws.column_dimensions[get_column_letter(i)].width = width
    for row_cells in ws.iter_rows(min_row=2):
        for cell in row_cells:
            cell.alignment = Alignment(vertical="top", wrap_text=cell.column == 4)
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions


def _write_summary(ws: Worksheet, s: dict[str, Any]) -> None:
    rows: list[tuple[str, Any]] = [
        ("Repositórios varridos", s["repositorios_varridos"]),
        ("Repositórios com rastros", s["repositorios_com_rastros"]),
        ("Total de rastros", s["total_de_rastros"]),
        ("", ""),
        *((f"Confiança {k}", v) for k, v in s["por_confianca"].items()),
        ("", ""),
        *((f"Sinal: {k}", v) for k, v in s["por_sinal"].items()),
        ("", ""),
        *((f"Repositório: {k}", v) for k, v in s["por_repositorio"].items()),
    ]
    for row in rows:
        ws.append(list(row))
    ws.column_dimensions["A"].width = 48


def _row(f: Finding) -> dict[str, str]:
    row = asdict(f)
    row["commit"] = row["commit"][:10]
    return row
