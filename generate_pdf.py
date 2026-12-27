"""
Regenerate REPORT.pdf cleanly from REPORT.md using fpdf2's pdf.table()
so all Markdown tables render as formatted PDF tables with clean pagination,
no stranded headings, no mid-number wrapping, and a dedicated Landscape page
for M2 Unit Economics.

Run: python generate_pdf.py
"""

from pathlib import Path
import re
from fpdf import FPDF
from fpdf.fonts import FontFace

ROOT = Path(__file__).resolve().parent
MD_PATH = ROOT / "REPORT.md"
PDF_PATH = ROOT / "REPORT.pdf"

UNICODE_REPL = {
    "₹": "INR ",
    "—": "--",
    "–": "-",
    "→": "->",
    "≥": ">=",
    "≤": "<=",
    "×": "x",
    "·": "|",
    "’": "'",
    "“": '"',
    "”": '"',
}


def clean_text(s: str) -> str:
    for k, v in UNICODE_REPL.items():
        s = s.replace(k, v)
    s = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", s)
    s = re.sub(r"\*\*(.*?)\*\*", r"\1", s)
    s = re.sub(r"\*(.*?)\*", r"\1", s)
    s = s.replace("`", "")
    return s.encode("latin-1", "replace").decode("latin-1")


class ReportPDF(FPDF):
    def footer(self):
        self.set_y(-11)
        self.set_font("Helvetica", "I", 8)
        self.set_text_color(100, 116, 139)
        self.cell(0, 7, f"Zippto Night Owl -- Round 2 Report | Page {self.page_no()}/{{nb}}", align="C")


def is_table_sep(line: str) -> bool:
    s = line.strip()
    return s.startswith("|") and set(s.replace("|", "").replace("-", "").replace(":", "").strip()) == set()


def parse_table_row(line: str) -> list[str]:
    return [clean_text(c.strip()) for c in line.strip().strip("|").split("|")]


def compute_col_widths(pdf: ReportPDF, norm_rows: list[list[str]], font_size: float, padding: float) -> list[float]:
    """Compute column widths from actual rendered string widths so %, numbers, and headers never wrap awkwardly."""
    ncols = len(norm_rows[0])
    usable_w = pdf.w - pdf.l_margin - pdf.r_margin
    pad_total = padding * 2 + 2.0

    pdf.set_font("Helvetica", "B", font_size)
    min_req = []
    pref_req = []
    for c in range(ncols):
        # Minimum width: longest single token in header + longest short numeric/pct cell
        header_tokens = norm_rows[0][c].split() or [""]
        h_token_w = max(pdf.get_string_width(t) for t in header_tokens) + pad_total
        # Keep short cells (<= 14 chars, e.g. "+14.85%", "INR -24.36", "0.377 (NS)") on 1 line
        short_cell_w = max(
            (pdf.get_string_width(r[c]) + pad_total for r in norm_rows[1:] if len(r[c]) <= 14),
            default=0.0,
        )
        min_req.append(max(h_token_w, short_cell_w, 12.0))
        max_cell_w = max(pdf.get_string_width(r[c]) + pad_total for r in norm_rows)
        pref_req.append(max(min(max_cell_w, usable_w * 0.45), min_req[-1]))

    sum_min = sum(min_req)
    if sum_min >= usable_w:
        scale = usable_w / sum_min
        return [w * scale for w in min_req]

    extra_avail = usable_w - sum_min
    extra_needed = [max(p - m, 0.0) for p, m in zip(pref_req, min_req)]
    sum_extra = sum(extra_needed)
    if sum_extra <= 0:
        return [m + extra_avail / ncols for m in min_req]
    return [m + extra_avail * (e / sum_extra) for m, e in zip(min_req, extra_needed)]


def render_table(pdf: ReportPDF, rows: list[list[str]]):
    if not rows:
        return
    ncols = max(len(r) for r in rows)
    norm_rows = [r + [""] * (ncols - len(r)) for r in rows]

    if ncols >= 10:
        font_size, line_h, pad = 7.6, 4.4, 1.3
    elif ncols >= 6:
        font_size, line_h, pad = 7.8, 4.4, 1.3
    else:
        font_size, line_h, pad = 8.4, 4.5, 1.4

    col_widths = compute_col_widths(pdf, norm_rows, font_size, pad)

    pdf.ln(1.5)
    pdf.set_font("Helvetica", size=font_size)
    pdf.set_text_color(15, 23, 42)
    headings_style = FontFace(emphasis="BOLD", color=(255, 255, 255), fill_color=(30, 41, 59))

    with pdf.table(
        col_widths=col_widths,
        headings_style=headings_style,
        line_height=line_h,
        padding=pad,
        repeat_headings=1,
        borders_layout="HORIZONTAL_LINES",
        cell_fill_color=(248, 250, 252),
        cell_fill_mode="ROWS",
    ) as table:
        for r in norm_rows:
            row = table.row()
            for cell in r:
                row.cell(cell)
    pdf.ln(2.5)


def build_pdf():
    raw = MD_PATH.read_text(encoding="utf-8")
    lines = raw.splitlines()

    pdf = ReportPDF(orientation="P", unit="mm", format="A4")
    pdf.alias_nb_pages()
    pdf.set_margins(12, 11, 12)
    pdf.set_auto_page_break(auto=True, margin=13)
    pdf.add_page()
    usable_w = pdf.w - pdf.l_margin - pdf.r_margin
    in_m2 = False

    i = 0
    while i < len(lines):
        s = lines[i].strip()

        # Detect Markdown table block
        if s.startswith("|") and i + 1 < len(lines) and is_table_sep(lines[i + 1]):
            table_rows = [parse_table_row(s)]
            i += 2
            while i < len(lines) and lines[i].strip().startswith("|"):
                table_rows.append(parse_table_row(lines[i]))
                i += 1
            render_table(pdf, table_rows)
            continue

        # Section-level pagination rules to prevent split tables & stranded headings
        if s.startswith("## M1:"):
            # Keep M6 CFO Memo cleanly on Page 1; start M1 + its table together on Page 2
            pdf.add_page(orientation="P")
            usable_w = pdf.w - pdf.l_margin - pdf.r_margin
        elif s.startswith("## M2:"):
            # Put entire M2 Unit Economics (both wide tables) on dedicated Landscape Page 3
            in_m2 = True
            pdf.add_page(orientation="L")
            usable_w = pdf.w - pdf.l_margin - pdf.r_margin
        elif s.startswith("## M3:"):
            # Switch back to Portrait for M3, M4, M7, Bonus
            in_m2 = False
            pdf.add_page(orientation="P")
            usable_w = pdf.w - pdf.l_margin - pdf.r_margin
        elif s.startswith("## ") or s.startswith("### "):
            # Prevent stranded heading at bottom of page
            if pdf.get_y() > (pdf.h - 40):
                pdf.add_page(orientation="L" if in_m2 else "P")
                usable_w = pdf.w - pdf.l_margin - pdf.r_margin

        pdf.set_x(pdf.l_margin)
        pdf.set_text_color(15, 23, 42)

        if s.startswith("# "):
            pdf.set_font("Helvetica", "B", 15)
            pdf.multi_cell(usable_w, 7, clean_text(s[2:]))
            pdf.ln(1)
        elif s.startswith("## "):
            pdf.ln(1.5)
            pdf.set_font("Helvetica", "B", 12)
            pdf.set_text_color(30, 58, 138)
            pdf.multi_cell(usable_w, 6, clean_text(s[3:]))
            pdf.ln(0.8)
        elif s.startswith("### "):
            pdf.ln(1.2)
            pdf.set_font("Helvetica", "B", 10)
            pdf.multi_cell(usable_w, 5, clean_text(s[4:]))
        elif s == "---":
            if not (i + 2 < len(lines) and (lines[i + 2].strip().startswith("## M1:") or lines[i + 2].strip().startswith("## M2:") or lines[i + 2].strip().startswith("## M3:"))):
                pdf.ln(1)
                y = pdf.get_y()
                pdf.set_draw_color(203, 213, 225)
                pdf.line(pdf.l_margin, y, pdf.w - pdf.r_margin, y)
                pdf.ln(1.5)
        elif s.startswith("- "):
            pdf.set_font("Helvetica", size=9)
            pdf.multi_cell(usable_w, 4.4, f"  * {clean_text(s[2:])}")
        elif s:
            pdf.set_font("Helvetica", size=9)
            pdf.multi_cell(usable_w, 4.4, clean_text(s))
        else:
            pdf.ln(1.2)

        i += 1

    pdf.output(str(PDF_PATH))
    print(f"Successfully generated {PDF_PATH} ({pdf.page_no()} pages, {PDF_PATH.stat().st_size} bytes)")


if __name__ == "__main__":
    build_pdf()
