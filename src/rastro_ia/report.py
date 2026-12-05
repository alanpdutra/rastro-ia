"""Relatórios em JSON e XLSX."""

from __future__ import annotations

import json
from collections import Counter
from dataclasses import asdict
from pathlib import Path

from rastro_ia.signals import Finding

COLUMNS = [
    ("repo", "Repositório", 26),
    ("confidence", "Confiança", 11),
    ("signal", "Sinal", 26),
    ("evidence", "Evidência", 70),
    ("ref", "Branch", 28),
    ("commit", "Commit", 14),
    ("author", "Autor", 34),
    ("date", "Data", 22),
    ("url", "Link", 50),
]
ORDER = {"alta": 0, "media": 1, "baixa": 2}


def sort(findings: list[Finding]) -> list[Finding]:
    return sorted(findings, key=lambda f: (ORDER.get(f.confidence, 9), f.repo, f.signal, f.date))


def summary(findings: list[Finding], scanned: list[str]) -> dict:
    per_repo = Counter(f.repo for f in findings)
    return {
        "repositorios_varridos": len(scanned),
        "repositorios_com_rastros": len(per_repo),
        "total_de_rastros": len(findings),
        "por_confianca": dict(Counter(f.confidence for f in findings)),
        "por_sinal": dict(Counter(f.signal for f in findings)),
        "por_repositorio": dict(per_repo.most_common()),
        "sem_rastros": sorted(set(scanned) - set(per_repo)),
    }


def write_json(path: Path, findings: list[Finding], scanned: list[str]) -> None:
    data = {"resumo": summary(findings, scanned), "rastros": [_row(f) for f in sort(findings)]}
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def write_xlsx(path: Path, findings: list[Finding], scanned: list[str]) -> None:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill

    wb = Workbook()
    ws = wb.active
    ws.title = "Rastros"
    ws.append([label for _, label, _ in COLUMNS])
    for cell in ws[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="1F2937")
    fills = {"alta": "FDE2E1", "media": "FEF3C7", "baixa": "E0F2FE"}
    for f in sort(findings):
        row = _row(f)
        ws.append([row[key] for key, _, _ in COLUMNS])
        ws.cell(ws.max_row, 2).fill = PatternFill("solid", fgColor=fills.get(f.confidence, "FFFFFF"))
        if f.url:
            ws.cell(ws.max_row, 9).hyperlink = f.url
    for i, (_, _, width) in enumerate(COLUMNS, start=1):
        ws.column_dimensions[ws.cell(1, i).column_letter].width = width
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions

    res = wb.create_sheet("Resumo")
    s = summary(findings, scanned)
    rows = [("Repositórios varridos", s["repositorios_varridos"]),
            ("Repositórios com rastros", s["repositorios_com_rastros"]),
            ("Total de rastros", s["total_de_rastros"]), ("", "")]
    rows += [(f"Confiança {k}", v) for k, v in s["por_confianca"].items()] + [("", "")]
    rows += [(f"Repositório: {k}", v) for k, v in s["por_repositorio"].items()]
    for r in rows:
        res.append(r)
    res.column_dimensions["A"].width = 48
    for row in ws.iter_rows(min_row=2):
        for cell in row:
            cell.alignment = Alignment(vertical="top", wrap_text=cell.column == 4)
    wb.save(path)


def _row(f: Finding) -> dict:
    row = asdict(f)
    row.pop("extra", None)
    row["commit"] = row["commit"][:10]
    return row
