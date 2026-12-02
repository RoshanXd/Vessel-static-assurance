"""Exports for the tools the team already uses: an Excel audit workbook and a Power BI star schema."""

from __future__ import annotations

import datetime as dt
from pathlib import Path

import pandas as pd
from openpyxl.formatting.rule import CellIsRule, ColorScaleRule
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

from .audit import STATUSES

NAVY, TEAL = "0B1F33", "0F766E"
FILLS = {
    "Critical": PatternFill("solid", fgColor="FEE2E2"), "Major": PatternFill("solid", fgColor="FEF3C7"),
    "Minor": PatternFill("solid", fgColor="E0F2FE"), "Red": PatternFill("solid", fgColor="FEE2E2"),
    "Amber": PatternFill("solid", fgColor="FEF3C7"), "Green": PatternFill("solid", fgColor="DCFCE7"),
}
HEADER_FILL = PatternFill("solid", fgColor=NAVY)
HEADER_FONT = Font(color="FFFFFF", bold=True)


def _style_table(ws, df: pd.DataFrame, max_width: int = 60):
    for c in ws[1]:
        c.fill, c.font = HEADER_FILL, HEADER_FONT
        c.alignment = Alignment(vertical="center", wrap_text=True)
    ws.freeze_panes = "B2"
    if len(df):
        ws.auto_filter.ref = ws.dimensions
    for i, col in enumerate(df.columns, start=1):
        sample = df[col].head(200).map(lambda x: len(str(x)))
        width = min(max(len(str(col)), int(sample.max()) if len(sample) else 0) + 2, max_width)
        ws.column_dimensions[get_column_letter(i)].width = width


def _col(df: pd.DataFrame, name: str) -> str:
    return get_column_letter(list(df.columns).index(name) + 1)


def excel_workbook(path: Path, register: pd.DataFrame, scores: pd.DataFrame, catalogue: pd.DataFrame,
                   dictionary: pd.DataFrame, sample: pd.DataFrame, trail: pd.DataFrame, as_of: dt.date) -> Path:
    path = Path(path)
    reg = register.copy()
    for c in ("detected_date", "due_date", "closed_date"):
        reg[c] = pd.to_datetime(reg[c]).dt.date
    sheets = {"Findings": reg, "Vessel scores": scores, "Audit sample": sample, "Rule catalogue": catalogue,
              "Data dictionary": dictionary, "Audit trail": trail}
    with pd.ExcelWriter(path, engine="openpyxl") as xw:
        pd.DataFrame().to_excel(xw, sheet_name="Summary", index=False)
        for name, df in sheets.items():
            df.to_excel(xw, sheet_name=name, index=False)
        wb = xw.book

        for name, df in sheets.items():
            _style_table(wb[name], df)

        # Findings: status dropdown, severity colours, overdue highlight.
        ws, n = wb["Findings"], len(reg) + 1
        if len(reg):
            dv = DataValidation(type="list", formula1='"' + ",".join(STATUSES) + '"', allow_blank=False)
            ws.add_data_validation(dv)
            dv.add(f"{_col(reg, 'status')}2:{_col(reg, 'status')}{n}")
            sev = _col(reg, "severity")
            for s in ("Critical", "Major", "Minor"):
                ws.conditional_formatting.add(f"{sev}2:{sev}{n}", CellIsRule(operator="equal", formula=[f'"{s}"'], fill=FILLS[s]))
            due, st = _col(reg, "due_date"), _col(reg, "status")
            from openpyxl.formatting.rule import FormulaRule
            ws.conditional_formatting.add(
                f"{due}2:{due}{n}",
                FormulaRule(formula=[f'AND({due}2<TODAY(),OR(${st}2="Open",${st}2="Under review"))'],
                            fill=PatternFill("solid", fgColor="FCA5A5")))

        # Vessel scores: colour scale on DQ score, RAG fill.
        ws, n = wb["Vessel scores"], len(scores) + 1
        if len(scores):
            dq = _col(scores, "dq_score")
            ws.conditional_formatting.add(f"{dq}2:{dq}{n}", ColorScaleRule(
                start_type="num", start_value=60, start_color="F87171", mid_type="num", mid_value=85,
                mid_color="FDE68A", end_type="num", end_value=100, end_color="86EFAC"))
            rag = _col(scores, "planning_readiness")
            for s in ("Red", "Amber", "Green"):
                ws.conditional_formatting.add(f"{rag}2:{rag}{n}", CellIsRule(operator="equal", formula=[f'"{s}"'], fill=FILLS[s]))

        # Summary: live formulas over the Findings sheet, so it updates as statuses change.
        ws = wb["Summary"]
        ws["A1"] = "Vessel Static Data Assurance: audit workbook"
        ws["A1"].font = Font(size=14, bold=True, color=NAVY)
        ws["A2"] = (f"Audit date {as_of}. Synthetic demonstration data. Update 'status' in the Findings sheet; "
                    "the tables below recalculate.")
        ws["A2"].font = Font(italic=True, color="64748B")
        sev, st = _col(reg, "severity"), _col(reg, "status")
        ws["A4"] = "Severity"
        for j, s in enumerate(STATUSES + ["Total"], start=2):
            ws.cell(row=4, column=j, value=s)
        for i, s in enumerate(["Critical", "Major", "Minor", "Total"], start=5):
            ws.cell(row=i, column=1, value=s)
            for j, status in enumerate(STATUSES + ["Total"], start=2):
                if s == "Total" and status == "Total":
                    f = f"=COUNTA(Findings!{sev}:{sev})-1"
                elif s == "Total":
                    f = f'=COUNTIF(Findings!{st}:{st},"{status}")'
                elif status == "Total":
                    f = f'=COUNTIF(Findings!{sev}:{sev},"{s}")'
                else:
                    f = f'=COUNTIFS(Findings!{sev}:{sev},"{s}",Findings!{st}:{st},"{status}")'
                ws.cell(row=i, column=j, value=f)
        for c in ws[4]:
            c.fill, c.font = HEADER_FILL, HEADER_FONT
        ws["A11"] = "Planning readiness"
        ws["A11"].font = Font(bold=True)
        rag = _col(scores, "planning_readiness")
        for i, s in enumerate(["Red", "Amber", "Green"], start=12):
            ws.cell(row=i, column=1, value=s).fill = FILLS[s]
            ws.cell(row=i, column=2, value=f"=COUNTIF('Vessel scores'!{rag}:{rag},\"{s}\")")
        ws["A16"] = "Average DQ score"
        ws["B16"] = f"=ROUND(AVERAGE('Vessel scores'!{_col(scores, 'dq_score')}:{_col(scores, 'dq_score')}),1)"
        ws["A17"] = "Overdue open findings"
        due = _col(reg, "due_date")
        ws["B17"] = (f'=COUNTIFS(Findings!{due}:{due},"<"&TODAY(),Findings!{st}:{st},"Open")'
                     f'+COUNTIFS(Findings!{due}:{due},"<"&TODAY(),Findings!{st}:{st},"Under review")')
        ws.column_dimensions["A"].width = 24
        for j in range(2, 9):
            ws.column_dimensions[get_column_letter(j)].width = 15
    return path


def powerbi_star(out_dir: Path, vessels: pd.DataFrame, scores: pd.DataFrame, register: pd.DataFrame,
                 catalogue: pd.DataFrame, trail: pd.DataFrame) -> list[Path]:
    """Write a star schema of CSVs for Power BI (relationships documented in docs/07)."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    dim_vessel = vessels.merge(scores.drop_duplicates("vessel_id", keep="last")[["vessel_id", "size_class"]],
                               on="vessel_id", how="left")
    dim_rule = catalogue.rename(columns={"Rule": "rule_id"})
    fact_finding = register.copy()
    fact_score = scores.drop(columns=["imo_no", "vessel_name", "operator", "source_channel", "size_class"])
    dates = pd.to_datetime(pd.concat([register["detected_date"], register["due_date"],
                                      register["closed_date"]]).dropna())
    if len(dates):
        cal = pd.DataFrame({"date": pd.date_range(dates.min(), dates.max(), freq="D")})
        cal["year"], cal["month"] = cal["date"].dt.year, cal["date"].dt.strftime("%Y-%m")
        cal["week"] = cal["date"].dt.isocalendar().week.astype(int)
    else:
        cal = pd.DataFrame(columns=["date", "year", "month", "week"])
    files = {"dim_vessel.csv": dim_vessel, "dim_rule.csv": dim_rule, "dim_date.csv": cal,
             "fact_finding.csv": fact_finding, "fact_vessel_score.csv": fact_score, "fact_audit_trail.csv": trail}
    paths = []
    for name, df in files.items():
        p = out / name
        df.to_csv(p, index=False)
        paths.append(p)
    return paths
