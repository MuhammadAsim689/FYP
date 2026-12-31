"""Reading uploaded .xlsx / .csv files and writing the downloadable templates."""

import csv
import io
import re

from fastapi import HTTPException, Response, UploadFile
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font

MAX_UPLOAD_BYTES = 2 * 1024 * 1024
XLSX_MIME = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def normal_header(header: str) -> str:
    """'Student ID' -> 'studentid', so small differences in typing do not matter."""
    return re.sub(r"[^a-z0-9]", "", header.lower())


def _cell_text(value, number_format: str | None = None) -> str:
    if value is None:
        return ""
    if isinstance(value, (int, float)) and not isinstance(value, bool) and "%" in (number_format or ""):
        value = round(value * 100, 4)  # a cell formatted as a percentage stores 0.85 for 85%
    if isinstance(value, float) and value.is_integer():  # Excel stores 2021001 as 2021001.0
        value = int(value)
    return str(value).strip()


def read_rows(filename: str, data: bytes, sheet_name: str | None = None) -> list[list[str]]:
    """Every row as text. In a workbook, the sheet called `sheet_name` is used when there is one."""
    name = (filename or "").lower()
    try:
        if name.endswith(".xlsx"):
            workbook = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
            sheet = workbook[sheet_name] if sheet_name in workbook.sheetnames else workbook.active
            rows = [[_cell_text(c.value, getattr(c, "number_format", None)) for c in row] for row in sheet.iter_rows()]
        elif name.endswith(".csv"):
            try:
                text = data.decode("utf-8-sig")
            except UnicodeDecodeError:
                text = data.decode("latin-1")
            rows = [[c.strip() for c in row] for row in csv.reader(io.StringIO(text))]
        else:
            raise HTTPException(400, "Upload an Excel (.xlsx) or CSV (.csv) file. Older .xls files must be re-saved as .xlsx.")
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(400, "That file could not be read. Make sure it is a valid .xlsx or .csv file.")
    return rows


def read_upload(file: UploadFile, max_rows: int, sheet_name: str | None = None) -> list[tuple[int, list[str]]]:
    """(row number as shown in Excel, cells) for the header and every non-empty row after it."""
    data = file.file.read(MAX_UPLOAD_BYTES + 1)
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "The file is larger than 2 MB.")
    rows = [(n, r) for n, r in enumerate(read_rows(file.filename, data, sheet_name), start=1) if any(r)]
    if not rows:
        raise HTTPException(400, "The file is empty.")
    if len(rows) > max_rows + 1:
        raise HTTPException(400, f"The file has more than {max_rows} students. Split it into smaller files.")
    return rows


def add_sheet(workbook: Workbook, title: str, header: list[str], rows: list[list] = (), widths: list[int] = ()):
    """A sheet with a bold, frozen header row. The first call re-uses the new workbook's empty sheet."""
    sheet = workbook.active
    if sheet.title != "Sheet":  # already taken by an earlier call (a new workbook's sheet is called "Sheet")
        sheet = workbook.create_sheet()
    sheet.title = title
    sheet.append(header)
    for cell in sheet[1]:
        cell.font = Font(bold=True)
    for row in rows:
        sheet.append(row)
        for cell in sheet[sheet.max_row]:
            if isinstance(cell.value, str) and cell.value.startswith("="):
                cell.data_type = "s"  # names are text, never formulas
    for index, width in enumerate(widths):
        sheet.column_dimensions[sheet.cell(1, index + 1).column_letter].width = width
    sheet.freeze_panes = "A2"
    return sheet


def download(workbook: Workbook, filename: str) -> Response:
    out = io.BytesIO()
    workbook.save(out)
    safe = re.sub(r"[^A-Za-z0-9_.-]", "_", filename)
    return Response(out.getvalue(), media_type=XLSX_MIME,
                    headers={"Content-Disposition": f'attachment; filename="{safe}"'})
