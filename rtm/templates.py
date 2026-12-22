"""Input templates: an empty workbook with a 'Read me' sheet, and the demo city in the same shape."""
from __future__ import annotations

import io

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill

from .schema import TABLES

HEADER_FILL = PatternFill("solid", fgColor="EEF2F7")


def template_workbook() -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Read me"
    ws["A1"] = "Route-to-market planner: input template"
    ws["A1"].font = Font(bold=True, size=14)
    ws["A2"] = ("Fill the 'outlets' and 'distributors' sheets (required) and 'monthly' (optional). Keep the header row. "
                "Extra columns are ignored. Column names in brackets are also accepted.")
    ws["A2"].alignment = Alignment(wrap_text=True)
    ws.merge_cells("A2:F2")
    ws.row_dimensions[2].height = 32
    r = 4
    for table, cols in TABLES.items():
        ws.cell(row=r, column=1, value=f"Sheet '{table}'").font = Font(bold=True, size=12)
        r += 1
        for j, h in enumerate(["Column", "Required", "Meaning", "Example", "Also accepted"], start=1):
            c = ws.cell(row=r, column=j, value=h)
            c.font, c.fill = Font(bold=True), HEADER_FILL
        r += 1
        for col in cols:
            vals = [col.name, "Yes" if col.required else "No", col.description, col.example, ", ".join(col.aliases)]
            for j, v in enumerate(vals, start=1):
                ws.cell(row=r, column=j, value=v).alignment = Alignment(wrap_text=True, vertical="top")
            r += 1
        r += 1
    for letter, w in zip("ABCDE", (24, 10, 80, 16, 36), strict=True):
        ws.column_dimensions[letter].width = w
    for table, cols in TABLES.items():
        s = wb.create_sheet(table)
        for j, col in enumerate(cols, start=1):
            c = s.cell(row=1, column=j, value=col.name)
            c.font = Font(bold=True)
            c.fill = HEADER_FILL
            s.column_dimensions[c.column_letter].width = max(14, len(col.name) + 2)
        s.freeze_panes = "A2"
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def tables_workbook(tables: dict[str, pd.DataFrame]) -> bytes:
    """Write input-shaped tables (e.g. the demo city) to one workbook."""
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as xw:
        for name, df in tables.items():
            df.to_excel(xw, sheet_name=name, index=False)
    return buf.getvalue()
