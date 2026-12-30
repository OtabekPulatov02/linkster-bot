"""Turn model output into real files: Markdown, Word, PDF, Excel, CSV, HTML, TXT.

Text documents arrive as Markdown (the model writes it); tables arrive as sheets of rows.
"""
import csv, io, os, re

FONTS = os.path.join(os.path.dirname(__file__), "fonts")


def safe_name(title, ext):
    base = re.sub(r"[^\w\- ]+", "", title or "", flags=re.U).strip().replace(" ", "_")[:60] or "file"
    return f"{base}.{ext}"


# ---------- tiny Markdown reader shared by docx/pdf ----------
def blocks(md):
    """Yield (kind, data): h1..h6, p, ul, ol, quote, code, table, hr."""
    lines = (md or "").replace("\r\n", "\n").split("\n")
    i = 0
    while i < len(lines):
        ln = lines[i]
        s = ln.strip()
        if not s:
            i += 1; continue
        if s.startswith("```"):
            buf = []; i += 1
            while i < len(lines) and not lines[i].strip().startswith("```"):
                buf.append(lines[i]); i += 1
            i += 1; yield ("code", "\n".join(buf)); continue
        m = re.match(r"^(#{1,6})\s+(.*)", s)
        if m:
            yield ("h%d" % len(m[1]), m[2].strip()); i += 1; continue
        if re.match(r"^(-{3,}|\*{3,}|_{3,})$", s):
            yield ("hr", None); i += 1; continue
        if s.startswith("|") and i + 1 < len(lines) and re.match(r"^\|?\s*:?-{2,}", lines[i + 1].strip()):
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                r = lines[i].strip().strip("|")
                if not re.match(r"^\s*:?-{2,}", r):
                    rows.append([c.strip() for c in r.split("|")])
                i += 1
            yield ("table", rows); continue
        if re.match(r"^[-*+]\s+", s):
            items = []
            while i < len(lines) and re.match(r"^\s*[-*+]\s+", lines[i]):
                items.append(re.sub(r"^\s*[-*+]\s+", "", lines[i])); i += 1
            yield ("ul", items); continue
        if re.match(r"^\d+[.)]\s+", s):
            items = []
            while i < len(lines) and re.match(r"^\s*\d+[.)]\s+", lines[i]):
                items.append(re.sub(r"^\s*\d+[.)]\s+", "", lines[i])); i += 1
            yield ("ol", items); continue
        if s.startswith(">"):
            buf = []
            while i < len(lines) and lines[i].strip().startswith(">"):
                buf.append(lines[i].strip()[1:].strip()); i += 1
            yield ("quote", " ".join(buf)); continue
        buf = []
        while i < len(lines) and lines[i].strip() and not re.match(r"^(#{1,6}\s|[-*+]\s|\d+[.)]\s|```|>|\|)", lines[i].strip()):
            buf.append(lines[i].strip()); i += 1
        if not buf:
            buf.append(s); i += 1
        yield ("p", " ".join(buf))


INLINE = re.compile(r"(\*\*[^*]+\*\*|__[^_]+__|\*[^*]+\*|_[^_\s][^_]*_|`[^`]+`)")


def runs(text):
    """Split inline Markdown into (text, bold, italic, code)."""
    out = []
    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r"\1 (\2)", text or "")
    for part in INLINE.split(text):
        if not part:
            continue
        if part.startswith(("**", "__")) and len(part) > 4:
            out.append((part[2:-2], True, False, False))
        elif part.startswith("`"):
            out.append((part[1:-1], False, False, True))
        elif part[0] in "*_" and part[-1] == part[0] and len(part) > 2:
            out.append((part[1:-1], False, True, False))
        else:
            out.append((part, False, False, False))
    return out


def plain(text):
    return "".join(r[0] for r in runs(text))


# ---------- Word ----------
def to_docx(md, title):
    from docx import Document
    from docx.shared import Pt, RGBColor
    d = Document()
    st = d.styles["Normal"]; st.font.name = "Calibri"; st.font.size = Pt(11)

    def para(text, style=None):
        p = d.add_paragraph(style=style)
        for t, b, it, code in runs(text):
            r = p.add_run(t); r.bold = b; r.italic = it
            if code:
                r.font.name = "Consolas"
        return p

    for kind, data in blocks(md):
        if kind.startswith("h"):
            d.add_heading(plain(data), level=min(int(kind[1]), 4) - (0 if kind != "h1" else 0))
        elif kind == "p":
            para(data)
        elif kind == "ul":
            for x in data:
                para(x, "List Bullet")
        elif kind == "ol":
            for x in data:
                para(x, "List Number")
        elif kind == "quote":
            p = para(data); p.paragraph_format.left_indent = Pt(18)
            for r in p.runs:
                r.italic = True; r.font.color.rgb = RGBColor(0x55, 0x55, 0x66)
        elif kind == "code":
            p = d.add_paragraph(); r = p.add_run(data); r.font.name = "Consolas"; r.font.size = Pt(9.5)
        elif kind == "table" and data:
            n = max(len(r) for r in data)
            t = d.add_table(rows=0, cols=n); t.style = "Table Grid"
            for ri, row in enumerate(data):
                cells = t.add_row().cells
                for ci in range(n):
                    cells[ci].text = plain(row[ci]) if ci < len(row) else ""
                    if ri == 0:
                        for r in cells[ci].paragraphs[0].runs:
                            r.bold = True
        elif kind == "hr":
            d.add_paragraph("―" * 30)
    if not d.paragraphs and title:
        d.add_heading(title, 1)
    b = io.BytesIO(); d.save(b); return b.getvalue()


# ---------- PDF ----------
def to_pdf(md, title):
    from fpdf import FPDF
    pdf = FPDF(format="A4")
    pdf.set_margins(18, 16, 18)
    pdf.set_auto_page_break(True, 16)
    for style, f in (("", "DejaVuSans.ttf"), ("B", "DejaVuSans-Bold.ttf"), ("I", "DejaVuSans-Oblique.ttf"), ("BI", "DejaVuSans-BoldOblique.ttf")):
        pdf.add_font("DV", style, os.path.join(FONTS, f))
    pdf.set_title(title or "document")
    pdf.add_page()
    W = pdf.w - pdf.l_margin - pdf.r_margin

    def mdline(text):
        return "".join(f"**{t}**" if b else f"__{t}__" if it else t for t, b, it, _ in runs(text))

    for kind, data in blocks(md):
        if kind.startswith("h"):
            size = {1: 20, 2: 16, 3: 13.5}.get(int(kind[1]), 12)
            pdf.ln(2); pdf.set_font("DV", "B", size)
            pdf.multi_cell(W, size * 0.5, plain(data)); pdf.ln(1.5)
        elif kind == "p":
            pdf.set_font("DV", "", 11); pdf.multi_cell(W, 5.8, mdline(data), markdown=True); pdf.ln(2)
        elif kind in ("ul", "ol"):
            pdf.set_font("DV", "", 11)
            for n, x in enumerate(data, 1):
                mark = "•" if kind == "ul" else f"{n}."
                pdf.set_x(pdf.l_margin + 3); pdf.cell(7, 5.8, mark)
                pdf.multi_cell(W - 10, 5.8, mdline(x), markdown=True)
            pdf.ln(2)
        elif kind == "quote":
            pdf.set_font("DV", "I", 11); pdf.set_text_color(90, 90, 110)
            pdf.set_x(pdf.l_margin + 6); pdf.multi_cell(W - 6, 5.8, plain(data)); pdf.set_text_color(0); pdf.ln(2)
        elif kind == "code":
            pdf.set_font("DV", "", 9); pdf.set_fill_color(242, 242, 246)
            pdf.multi_cell(W, 4.8, data, fill=True); pdf.ln(2)
        elif kind == "table" and data:
            pdf.set_font("DV", "", 9.5)
            n = max(len(r) for r in data)
            rows = [[plain(r[i]) if i < len(r) else "" for i in range(n)] for r in data]
            with pdf.table(width=W, text_align="LEFT", line_height=5.2, first_row_as_headings=True) as t:
                for r in rows:
                    tr = t.row()
                    for c in r:
                        tr.cell(c)
            pdf.ln(3)
        elif kind == "hr":
            y = pdf.get_y() + 2; pdf.line(pdf.l_margin, y, pdf.w - pdf.r_margin, y); pdf.ln(5)
    return bytes(pdf.output())


# ---------- Excel / CSV ----------
def _num(v):
    if isinstance(v, (int, float)) or v is None:
        return v
    s = str(v).strip()
    if s.startswith("="):
        return s
    t = s.replace("\u00a0", "").replace(" ", "")
    if re.fullmatch(r"-?\d+([.,]\d+)?", t):
        return float(t.replace(",", ".")) if re.search(r"[.,]", t) else int(t)
    return s


def to_xlsx(sheets, title):
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment
    from openpyxl.utils import get_column_letter
    wb = Workbook(); wb.remove(wb.active)
    for sh in sheets or [{"name": "Sheet1", "rows": [[title or ""]]}]:
        ws = wb.create_sheet((re.sub(r"[\[\]:*?/\\]", "", str(sh.get("name") or "Sheet")) or "Sheet")[:31])
        rows = sh.get("rows") or []
        for r in rows:
            ws.append([_num(c) for c in (r if isinstance(r, list) else [r])])
        if rows:
            for c in ws[1]:
                c.font = Font(bold=True, color="FFFFFF"); c.fill = PatternFill("solid", fgColor="4F46E5")
                c.alignment = Alignment(vertical="center")
            ws.freeze_panes = "A2"
            for ci in range(1, ws.max_column + 1):
                w = max((len(str(ws.cell(r, ci).value or "")) for r in range(1, min(ws.max_row, 200) + 1)), default=8)
                ws.column_dimensions[get_column_letter(ci)].width = min(max(10, w + 2), 60)
    b = io.BytesIO(); wb.save(b); return b.getvalue()


def to_csv(sheets):
    b = io.StringIO(); w = csv.writer(b)
    for r in ((sheets or [{}])[0].get("rows") or []):
        w.writerow(r if isinstance(r, list) else [r])
    return ("\ufeff" + b.getvalue()).encode()


def to_html(md, title):
    import markdown as M
    body = M.markdown(md or "", extensions=["tables", "fenced_code"])
    return (f"<!doctype html><html><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
            f"<title>{title or ''}</title><style>body{{font:16px/1.6 system-ui,sans-serif;max-width:820px;margin:40px auto;padding:0 18px;color:#1d1d24}}"
            f"table{{border-collapse:collapse}}td,th{{border:1px solid #ccd;padding:6px 10px}}th{{background:#eef}}code,pre{{background:#f3f3f7;border-radius:6px}}"
            f"pre{{padding:12px;overflow:auto}}</style></head><body>{body}</body></html>").encode()


FORMATS = ("md", "docx", "pdf", "xlsx", "csv", "html", "txt")


def make(fmt, title, content=None, sheets=None):
    """-> (filename, bytes)."""
    fmt = (fmt or "md").lower().lstrip(".")
    if fmt in ("doc", "word"): fmt = "docx"
    if fmt in ("xls", "excel"): fmt = "xlsx"
    if fmt == "markdown": fmt = "md"
    if fmt not in FORMATS: fmt = "md"
    if fmt in ("xlsx", "csv") and not sheets and content:
        sheets = [{"name": "Sheet1", "rows": [r for k, r in blocks(content) if k == "table"][0] if any(k == "table" for k, _ in blocks(content)) else [[l] for l in content.splitlines() if l.strip()]}]
    if fmt == "docx": data = to_docx(content, title)
    elif fmt == "pdf": data = to_pdf(content, title)
    elif fmt == "xlsx": data = to_xlsx(sheets, title)
    elif fmt == "csv": data = to_csv(sheets)
    elif fmt == "html": data = to_html(content, title)
    else: data = (content or "").encode()
    return safe_name(title, fmt), data
