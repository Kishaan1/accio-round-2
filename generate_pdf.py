"""
Regenerate REPORT.pdf cleanly from REPORT.md + outputs/zippto.duckdb using
fpdf2's pdf.table(). Both M2 tables are built directly from DuckDB dataframe
records with explicit column-to-value mapping, and a verification dump is
printed on export.

Run: python generate_pdf.py
"""

from pathlib import Path
import re
import duckdb
from fpdf import FPDF
from fpdf.fonts import FontFace

ROOT = Path(__file__).resolve().parent
MD_PATH = ROOT / "REPORT.md"
PDF_PATH = ROOT / "REPORT.pdf"
DB_PATH = ROOT / "outputs" / "zippto.duckdb"

UNICODE_REPL = {
    "₹": "INR ",
    "—": "--",
    "–": "-",
    "→": " to ",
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
    s = s.replace("->", " to ")
    s = re.sub(r"\$([^$]+)\$", r"\1", s)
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


def get_m2_tables_from_db():
    """Build M2 Hour Band and City Night tables directly from DuckDB dataframe records."""
    con = duckdb.connect(str(DB_PATH), read_only=True)
    sl = con.execute("SELECT * FROM delivered_clean WHERE since_launch").fetchdf()
    con.close()

    band_order = [
        "00-04 Night",
        "04-08 Early Morning",
        "08-12 Morning",
        "12-17 Afternoon",
        "17-22 Evening",
        "22-24 Late Evening",
    ]
    hb = (
        sl.groupby("hour_band", as_index=False)
        .agg(
            orders=("order_id", "count"),
            gmv=("gmv", "mean"),
            net_gmv=("net_gmv", "mean"),
            discount=("discount", "mean"),
            gross_margin=("gross_margin_goods", "mean"),
            delivery_fee=("delivery_fee", "mean"),
            net_revenue=("net_revenue", "mean"),
            rider=("rider_cost_per_order", "mean"),
            packaging=("packaging_cost", "mean"),
            cm_pre=("cm_pre_store", "mean"),
        )
    )
    hb["hour_band"] = hb["hour_band"].astype(str)
    hb = hb.set_index("hour_band").loc[band_order].reset_index()
    hb["night_store_cost"] = 0.0
    night_orders_total = int(hb.loc[hb["hour_band"] == "00-04 Night", "orders"].iloc[0])
    total_store_cost = 16 * 56 * 2300.0
    hb.loc[hb["hour_band"] == "00-04 Night", "night_store_cost"] = total_store_cost / night_orders_total
    hb["cm_per_order"] = hb["cm_pre"] - hb["night_store_cost"]

    hb_records = hb.to_dict(orient="records")
    hb_table = [
        [
            "Hour Band", "Orders", "Avg GMV", "Net GMV", "Discount",
            "Gross Margin (22%)", "Delivery Fee", "Net Revenue", "Rider Cost",
            "Packaging", "Pre-Store CM", "Night Store Cost", "CM/Order",
        ]
    ]
    for r in hb_records:
        hb_table.append([
            r["hour_band"],
            f"{int(r['orders']):,}",
            f"INR {r['gmv']:.2f}",
            f"INR {r['net_gmv']:.2f}",
            f"INR {r['discount']:.2f}",
            f"INR {r['gross_margin']:.2f}",
            f"INR {r['delivery_fee']:.2f}",
            f"INR {r['net_revenue']:.2f}",
            f"INR {r['rider']:.2f}",
            f"INR {r['packaging']:.2f}",
            f"INR {r['cm_pre']:.2f}",
            f"INR {r['night_store_cost']:.2f}",
            f"INR {r['cm_per_order']:+.2f}",
        ])

    night = sl[sl["is_night"]]
    nc = (
        night.groupby("city_clean", as_index=False)
        .agg(
            orders=("order_id", "count"),
            net_rev=("net_revenue", "mean"),
            cm_pre=("cm_pre_store", "mean"),
            cm_pre_sum=("cm_pre_store", "sum"),
        )
    )
    city_store_cost = 4 * 56 * 2300.0
    nc["orders_per_sn"] = nc["orders"] / (4 * 56)
    nc["store_cost_ord"] = city_store_cost / nc["orders"]
    nc["total_cm"] = nc["cm_pre_sum"] - city_store_cost
    nc["cm_ord"] = nc["total_cm"] / nc["orders"]
    nc = nc.sort_values("cm_ord", ascending=False).reset_index(drop=True)

    nc_records = nc.to_dict(orient="records")
    city_table = [
        [
            "City", "Night Orders", "Orders / Store-Night", "Net Revenue / Order",
            "Pre-Store CM / Order", "Store Cost / Order", "Night CM / Order", "Total Night CM (8 Wks)",
        ]
    ]
    for r in nc_records:
        city_table.append([
            r["city_clean"],
            f"{int(r['orders']):,}",
            f"{r['orders_per_sn']:.1f}",
            f"INR {r['net_rev']:.2f}",
            f"INR {r['cm_pre']:.2f}",
            f"INR {r['store_cost_ord']:.2f}",
            f"INR {r['cm_ord']:.2f}",
            f"INR {r['total_cm']:,.0f}",
        ])

    tot_orders = int(night["order_id"].count())
    tot_cm = float(night["cm_pre_store"].sum()) - total_store_cost
    city_table.append([
        "Total / Overall",
        f"{tot_orders:,}",
        f"{tot_orders / (16 * 56):.1f}",
        f"INR {night['net_revenue'].mean():.2f}",
        f"INR {night['cm_pre_store'].mean():.2f}",
        f"INR {total_store_cost / tot_orders:.2f}",
        f"INR {tot_cm / tot_orders:.2f}",
        f"INR {tot_cm:,.0f}",
    ])

    return hb_table, city_table


def is_table_sep(line: str) -> bool:
    s = line.strip()
    return s.startswith("|") and set(s.replace("|", "").replace("-", "").replace(":", "").strip()) == set()


def parse_table_row(line: str) -> list[str]:
    return [clean_text(c.strip()) for c in line.strip().strip("|").split("|")]


def compute_col_widths(pdf: ReportPDF, norm_rows: list[list[str]], font_size: float, padding: float) -> list[float]:
    ncols = len(norm_rows[0])
    usable_w = pdf.w - pdf.l_margin - pdf.r_margin
    pad_total = padding * 2 + 2.2

    pdf.set_font("Helvetica", "B", font_size)
    min_req = []
    pref_req = []
    for c in range(ncols):
        header_tokens = norm_rows[0][c].split() or [""]
        h_token_w = max(pdf.get_string_width(t) for t in header_tokens) + pad_total
        short_cell_w = max(
            (pdf.get_string_width(r[c]) + pad_total for r in norm_rows[1:] if len(r[c]) <= 16),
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
        font_size, line_h, pad = 7.6, 4.3, 1.1
    elif ncols >= 6:
        font_size, line_h, pad = 7.8, 4.3, 1.1
    else:
        font_size, line_h, pad = 8.4, 4.4, 1.2

    col_widths = compute_col_widths(pdf, norm_rows, font_size, pad)

    pdf.ln(1.5)
    pdf.set_font("Helvetica", size=font_size)
    pdf.set_text_color(15, 23, 42)
    headings_style = FontFace(emphasis="BOLD", color=(255, 255, 255), fill_color=(30, 41, 59))

    with pdf.table(
        col_widths=col_widths,
        headings_style=headings_style,
        text_align="LEFT",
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
    hb_table, city_table = get_m2_tables_from_db()
    raw = MD_PATH.read_text(encoding="utf-8")
    lines = raw.splitlines()

    pdf = ReportPDF(orientation="P", unit="mm", format="A4")
    pdf.alias_nb_pages()
    pdf.set_margins(12.7, 10.5, 12.7)
    pdf.set_auto_page_break(auto=True, margin=12)
    pdf.add_page()
    usable_w = pdf.w - pdf.l_margin - pdf.r_margin
    in_m2 = False
    m2_table_idx = 0

    i = 0
    while i < len(lines):
        s = lines[i].strip()

        if s.startswith("|") and i + 1 < len(lines) and is_table_sep(lines[i + 1]):
            table_rows = [parse_table_row(s)]
            i += 2
            while i < len(lines) and lines[i].strip().startswith("|"):
                table_rows.append(parse_table_row(lines[i]))
                i += 1
            if in_m2:
                table_rows = hb_table if m2_table_idx == 0 else city_table
                m2_table_idx += 1
            render_table(pdf, table_rows)
            continue

        if s.startswith("## M1:"):
            pdf.add_page(orientation="P")
            usable_w = pdf.w - pdf.l_margin - pdf.r_margin
        elif s.startswith("## M2:"):
            in_m2 = True
            pdf.add_page(orientation="L")
            usable_w = pdf.w - pdf.l_margin - pdf.r_margin
        elif s.startswith("## M3:"):
            in_m2 = False
            pdf.add_page(orientation="P")
            usable_w = pdf.w - pdf.l_margin - pdf.r_margin
        elif s.startswith("## ") or s.startswith("### "):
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
    print("\n=== M2 HOUR BAND VERIFICATION DUMP ===")
    for row in hb_table:
        print(" | ".join(row))
    print("\n=== M2 CITY NIGHT VERIFICATION DUMP ===")
    for row in city_table:
        print(" | ".join(row))


if __name__ == "__main__":
    build_pdf()
