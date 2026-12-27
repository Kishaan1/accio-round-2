"""
Regenerate REPORT.pdf cleanly from REPORT.md using fpdf2's pdf.table()
so all Markdown tables render as formatted PDF tables with repeating headers
and page numbers.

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
    s = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", s)  # strip markdown links
    s = re.sub(r"\*\*(.*?)\*\*", r"\1", s)
    s = re.sub(r"\*(.*?)\*", r"\1", s)
    s = s.replace("`", "")
    return s.encode("latin-1", "replace").decode("latin-1")


class ReportPDF(FPDF):
    def footer(self):
        self.set_y(-12)
        self.set_font("Helvetica", "I", 8)
        self.set_text_color(100, 116, 139)
        self.cell(0, 8, f"Zippto Night Owl -- Round 2 Report | Page {self.page_no()}/{{nb}}", align="C")


def is_table_sep(line: str) -> bool:
    s = line.strip()
    return s.startswith("|") and set(s.replace("|", "").replace("-", "").replace(":", "").strip()) == set()


def parse_table_row(line: str) -> list[str]:
    cells = [clean_text(c.strip()) for c in line.strip().strip("|").split("|")]
    return cells


def render_table(pdf: ReportPDF, rows: list[list[str]]):
    if not rows:
        return
    ncols = max(len(r) for r in rows)
    norm_rows = [r + [""] * (ncols - len(r)) for r in rows]

    # Compute proportional column widths based on max text length & longest header word
    usable_w = pdf.w - pdf.l_margin - pdf.r_margin
    max_lens = []
    for c in range(ncols):
        col_max = max(len(r[c]) for r in norm_rows)
        header_longest_word = max((len(w) for w in norm_rows[0][c].split()), default=4)
        min_w = max(header_longest_word + 2, 7)
        max_lens.append(max(min(col_max, 45), min_w))
    total_len = sum(max_lens)
    col_widths = [usable_w * (w / total_len) for w in max_lens]

    # Use crisp readable font; landscape wide tables fit comfortably at 7pt
    font_size = 7.0 if ncols >= 10 else (7.5 if ncols >= 6 else 8.5)
    line_h = 4.2 if ncols >= 10 else 4.5

    pdf.ln(2)
    pdf.set_font("Helvetica", size=font_size)
    pdf.set_text_color(15, 23, 42)
    headings_style = FontFace(emphasis="BOLD", color=(255, 255, 255), fill_color=(30, 41, 59))

    with pdf.table(
        col_widths=col_widths,
        headings_style=headings_style,
        line_height=line_h,
        padding=1.5,
        repeat_headings=1,
        borders_layout="HORIZONTAL_LINES",
        cell_fill_color=(248, 250, 252),
        cell_fill_mode="ROWS",
    ) as table:
        for r in norm_rows:
            row = table.row()
            for cell in r:
                row.cell(cell)
    pdf.ln(3)


def build_pdf():
    raw = MD_PATH.read_text(encoding="utf-8")
    lines = raw.splitlines()

    pdf = ReportPDF(orientation="P", unit="mm", format="A4")
    pdf.alias_nb_pages()
    pdf.set_margins(12, 11, 12)
    pdf.set_auto_page_break(auto=True, margin=13)
    pdf.add_page()
    usable_w = pdf.w - pdf.l_margin - pdf.r_margin

    i = 0
    while i < len(lines):
        s = lines[i].strip()

        # Detect Markdown table block
        if s.startswith("|") and i + 1 < len(lines) and is_table_sep(lines[i + 1]):
            table_rows = [parse_table_row(s)]
            i += 2  # skip header + separator
            while i < len(lines) and lines[i].strip().startswith("|"):
                table_rows.append(parse_table_row(lines[i]))
                i += 1
            is_wide = len(table_rows[0]) >= 10
            if is_wide and pdf.cur_orientation != "L":
                pdf.add_page(orientation="L")
                usable_w = pdf.w - pdf.l_margin - pdf.r_margin
                pdf.set_font("Helvetica", "B", 10)
                pdf.set_text_color(30, 58, 138)
                pdf.multi_cell(usable_w, 5.5, "By Hour Band (Since Launch) -- Landscape View")
            render_table(pdf, table_rows)
            if is_wide:
                pdf.add_page(orientation="P")
                usable_w = pdf.w - pdf.l_margin - pdf.r_margin
            continue

        pdf.set_x(pdf.l_margin)
        pdf.set_text_color(15, 23, 42)

        if s.startswith("# "):
            pdf.set_font("Helvetica", "B", 15)
            pdf.multi_cell(usable_w, 7, clean_text(s[2:]))
            pdf.ln(1.5)
        elif s.startswith("## "):
            pdf.ln(2.5)
            pdf.set_font("Helvetica", "B", 12)
            pdf.set_text_color(30, 58, 138)
            pdf.multi_cell(usable_w, 6, clean_text(s[3:]))
            pdf.ln(1)
        elif s.startswith("### "):
            pdf.ln(1.5)
            pdf.set_font("Helvetica", "B", 10)
            pdf.multi_cell(usable_w, 5.5, clean_text(s[4:]))
        elif s == "---":
            pdf.ln(1.5)
            y = pdf.get_y()
            pdf.set_draw_color(203, 213, 225)
            pdf.line(pdf.l_margin, y, pdf.w - pdf.r_margin, y)
            pdf.ln(2)
        elif s.startswith("- "):
            pdf.set_font("Helvetica", size=9)
            pdf.multi_cell(usable_w, 4.5, f"  * {clean_text(s[2:])}")
        elif s:
            pdf.set_font("Helvetica", size=9)
            pdf.multi_cell(usable_w, 4.5, clean_text(s))
        else:
            pdf.ln(1.5)

        i += 1

    pdf.output(str(PDF_PATH))
    print(f"Successfully generated {PDF_PATH} ({pdf.page_no()} pages, {PDF_PATH.stat().st_size} bytes)")


if __name__ == "__main__":
    build_pdf()
