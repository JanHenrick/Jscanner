"""
Conversion engine: every supported conversion lives here as a function
that takes an input file path and writes the result to an output path.
"""
import os
import subprocess
import tempfile

import cv2
import numpy as np
import pytesseract
import img2pdf
from PIL import Image

from docx import Document
from docx.shared import Inches

import openpyxl
from openpyxl.utils import get_column_letter

import pdfplumber
from pdf2docx import Converter as PDF2DocxConverter


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _ocr_image_to_text(image_path):
    img = Image.open(image_path)
    return pytesseract.image_to_string(img)


def _ocr_image_to_lines(image_path):
    """
    Group OCR word boxes into lines (by vertical position), then into
    rows of 'cells' (by horizontal gaps), to approximate a table.
    Returns: list[list[str]]
    """
    img = Image.open(image_path)
    data = pytesseract.image_to_data(img, output_type=pytesseract.Output.DICT)

    words = []
    n = len(data["text"])
    for i in range(n):
        text = data["text"][i].strip()
        if not text:
            continue
        words.append({
            "text": text,
            "left": data["left"][i],
            "top": data["top"][i],
            "width": data["width"][i],
            "height": data["height"][i],
        })

    if not words:
        return []

    words.sort(key=lambda w: w["top"])

    # group into lines by top-position proximity
    lines = []
    current_line = [words[0]]
    line_thresh = max(10, words[0]["height"] // 2)
    for w in words[1:]:
        if abs(w["top"] - current_line[-1]["top"]) <= line_thresh:
            current_line.append(w)
        else:
            lines.append(current_line)
            current_line = [w]
            line_thresh = max(10, w["height"] // 2)
    lines.append(current_line)

    rows = []
    for line in lines:
        line.sort(key=lambda w: w["left"])
        # split into "cells" when horizontal gap is large (approximate columns)
        cells = []
        current_cell = [line[0]]
        for w in line[1:]:
            prev = current_cell[-1]
            gap = w["left"] - (prev["left"] + prev["width"])
            if gap > prev["height"] * 1.5:  # big gap -> new column
                cells.append(" ".join(c["text"] for c in current_cell))
                current_cell = [w]
            else:
                current_cell.append(w)
        cells.append(" ".join(c["text"] for c in current_cell))
        rows.append(cells)

    return rows


def _pdf_page_to_rows(page):
    """
    Approximate a table from a PDF page that has no ruled grid lines
    (e.g. a spreadsheet exported to PDF without borders), by clustering
    words into lines and then into columns based on horizontal gaps.
    Returns: list[list[str]]
    """
    words = page.extract_words()
    if not words:
        return []

    words = sorted(words, key=lambda w: w["top"])

    lines = []
    current_line = [words[0]]
    line_thresh = max(3, (words[0]["bottom"] - words[0]["top"]) * 0.6)
    for w in words[1:]:
        if abs(w["top"] - current_line[-1]["top"]) <= line_thresh:
            current_line.append(w)
        else:
            lines.append(current_line)
            current_line = [w]
            line_thresh = max(3, (w["bottom"] - w["top"]) * 0.6)
    lines.append(current_line)

    rows = []
    for line in lines:
        line.sort(key=lambda w: w["x0"])
        cells = []
        current_cell = [line[0]]
        for w in line[1:]:
            prev = current_cell[-1]
            gap = w["x0"] - prev["x1"]
            char_w = (prev["x1"] - prev["x0"]) / max(1, len(prev["text"]))
            if gap > char_w * 2.2:  # gap wider than ~2 characters -> new column
                cells.append(" ".join(c["text"] for c in current_cell))
                current_cell = [w]
            else:
                current_cell.append(w)
        cells.append(" ".join(c["text"] for c in current_cell))
        rows.append(cells)

    return rows


def _libreoffice_convert(input_path, output_dir, target_filter):
    """
    Use headless LibreOffice to convert between office formats / pdf.
    target_filter examples: 'pdf', 'docx', 'xlsx'
    """
    cmd = [
        "soffice", "--headless", "--norestore",
        "--convert-to", target_filter,
        "--outdir", output_dir,
        input_path,
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    if result.returncode != 0:
        raise RuntimeError(f"LibreOffice conversion failed: {result.stderr}")


# ---------------------------------------------------------------------------
# IMAGE -> *
# ---------------------------------------------------------------------------

def image_to_pdf(input_path, output_path):
    img = Image.open(input_path).convert("RGB")
    tmp_jpg = output_path + ".tmp.jpg"
    img.save(tmp_jpg, "JPEG", quality=95)
    with open(output_path, "wb") as f:
        f.write(img2pdf.convert(tmp_jpg))
    os.remove(tmp_jpg)


def image_to_word(input_path, output_path):
    text = _ocr_image_to_text(input_path)
    doc = Document()
    doc.add_heading("Scanned Document", level=1)
    for para in text.split("\n"):
        if para.strip():
            doc.add_paragraph(para)
    doc.add_page_break()
    doc.add_heading("Original Image", level=2)
    try:
        doc.add_picture(input_path, width=Inches(6))
    except Exception:
        pass
    doc.save(output_path)


def image_to_excel(input_path, output_path):
    rows = _ocr_image_to_lines(input_path)
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Scanned Data"
    if not rows:
        ws["A1"] = "(No text detected)"
    else:
        for r_idx, row in enumerate(rows, start=1):
            for c_idx, val in enumerate(row, start=1):
                ws.cell(row=r_idx, column=c_idx, value=val)
        for col in range(1, max(len(r) for r in rows) + 1):
            ws.column_dimensions[get_column_letter(col)].width = 22
    wb.save(output_path)


# ---------------------------------------------------------------------------
# WORD -> *
# ---------------------------------------------------------------------------

def word_to_pdf(input_path, output_path):
    out_dir = os.path.dirname(output_path)
    _libreoffice_convert(input_path, out_dir, "pdf")
    produced = os.path.join(
        out_dir, os.path.splitext(os.path.basename(input_path))[0] + ".pdf"
    )
    if produced != output_path and os.path.exists(produced):
        os.replace(produced, output_path)


def word_to_excel(input_path, output_path):
    doc = Document(input_path)
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Document Text"

    row_idx = 1
    for para in doc.paragraphs:
        if para.text.strip():
            ws.cell(row=row_idx, column=1, value=para.text)
            row_idx += 1

    for t_idx, table in enumerate(doc.tables, start=1):
        ws2 = wb.create_sheet(title=f"Table {t_idx}")
        for r_idx, row in enumerate(table.rows, start=1):
            for c_idx, cell in enumerate(row.cells, start=1):
                ws2.cell(row=r_idx, column=c_idx, value=cell.text)

    ws.column_dimensions["A"].width = 80
    wb.save(output_path)


# ---------------------------------------------------------------------------
# EXCEL -> *
# ---------------------------------------------------------------------------

def excel_to_pdf(input_path, output_path):
    out_dir = os.path.dirname(output_path)
    _libreoffice_convert(input_path, out_dir, "pdf")
    produced = os.path.join(
        out_dir, os.path.splitext(os.path.basename(input_path))[0] + ".pdf"
    )
    if produced != output_path and os.path.exists(produced):
        os.replace(produced, output_path)


def excel_to_word(input_path, output_path):
    wb = openpyxl.load_workbook(input_path, data_only=True)
    doc = Document()
    doc.add_heading("Spreadsheet Export", level=1)

    for sheet_name in wb.sheetnames:
        ws = wb[sheet_name]
        doc.add_heading(sheet_name, level=2)
        rows = list(ws.iter_rows(values_only=True))
        if not rows:
            continue
        n_cols = max(len(r) for r in rows)
        table = doc.add_table(rows=len(rows), cols=n_cols)
        table.style = "Light Grid Accent 1"
        for r_idx, row in enumerate(rows):
            for c_idx in range(n_cols):
                val = row[c_idx] if c_idx < len(row) and row[c_idx] is not None else ""
                table.cell(r_idx, c_idx).text = str(val)
        doc.add_paragraph("")

    doc.save(output_path)


# ---------------------------------------------------------------------------
# PDF -> *
# ---------------------------------------------------------------------------

def pdf_to_word(input_path, output_path):
    cv = PDF2DocxConverter(input_path)
    cv.convert(output_path)
    cv.close()


def pdf_to_excel(input_path, output_path):
    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    found_any = False

    with pdfplumber.open(input_path) as pdf:
        for p_idx, page in enumerate(pdf.pages, start=1):
            tables = page.extract_tables()
            if tables:
                for t_idx, table in enumerate(tables, start=1):
                    found_any = True
                    ws = wb.create_sheet(title=f"Page{p_idx}_Table{t_idx}"[:31])
                    for r_idx, row in enumerate(table, start=1):
                        for c_idx, val in enumerate(row, start=1):
                            ws.cell(row=r_idx, column=c_idx, value=val)
            else:
                rows = _pdf_page_to_rows(page)
                if rows:
                    found_any = True
                    ws = wb.create_sheet(title=f"Page{p_idx}"[:31])
                    for r_idx, row in enumerate(rows, start=1):
                        for c_idx, val in enumerate(row, start=1):
                            ws.cell(row=r_idx, column=c_idx, value=val)

    if not found_any:
        ws = wb.create_sheet(title="Sheet1")
        ws["A1"] = "(No extractable text or tables found)"

    wb.save(output_path)


# ---------------------------------------------------------------------------
# Dispatcher
# ---------------------------------------------------------------------------

CONVERSIONS = {
    ("image", "pdf"): image_to_pdf,
    ("image", "word"): image_to_word,
    ("image", "excel"): image_to_excel,
    ("word", "pdf"): word_to_pdf,
    ("word", "excel"): word_to_excel,
    ("excel", "word"): excel_to_word,
    ("excel", "pdf"): excel_to_pdf,
    ("pdf", "word"): pdf_to_word,
    ("pdf", "excel"): pdf_to_excel,
}

EXT_TO_KIND = {
    ".jpg": "image", ".jpeg": "image", ".png": "image",
    ".bmp": "image", ".webp": "image",
    ".doc": "word", ".docx": "word",
    ".xls": "excel", ".xlsx": "excel",
    ".pdf": "pdf",
}

KIND_TO_EXT = {
    "image": ".jpg",
    "word": ".docx",
    "excel": ".xlsx",
    "pdf": ".pdf",
}


def convert_file(input_path, target_kind):
    ext = os.path.splitext(input_path)[1].lower()
    source_kind = EXT_TO_KIND.get(ext)
    if source_kind is None:
        raise ValueError(f"Unsupported input file type: {ext}")
    if source_kind == target_kind:
        raise ValueError("Source and target format are the same")

    func = CONVERSIONS.get((source_kind, target_kind))
    if func is None:
        raise ValueError(f"Conversion {source_kind} -> {target_kind} is not supported")

    out_dir = tempfile.mkdtemp()
    out_name = os.path.splitext(os.path.basename(input_path))[0] + KIND_TO_EXT[target_kind]
    output_path = os.path.join(out_dir, out_name)
    func(input_path, output_path)
    return output_path
