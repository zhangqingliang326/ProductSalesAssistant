"""
File parsing - extract text from PDF, Word, Excel, PPT files
"""
import io
import fitz  # PyMuPDF
from docx import Document as DocxDocument
from openpyxl import load_workbook
from pptx import Presentation


def parse_file(file_bytes: bytes, filename: str) -> tuple[str, str]:
    """
    Parse uploaded file and return (text_content, file_type)
    Supported: .pdf, .docx, .doc, .xlsx, .xls, .pptx, .ppt, .txt
    """
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""

    parsers = {
        "pdf": _parse_pdf,
        "docx": _parse_docx,
        "doc": _parse_docx,  # python-docx handles some .doc too
        "xlsx": _parse_excel,
        "xls": _parse_excel,
        "pptx": _parse_pptx,
        "ppt": _parse_pptx,
        "txt": _parse_txt,
        "md": _parse_txt,
    }

    parser = parsers.get(ext, _parse_txt)
    try:
        return parser(file_bytes)
    except Exception as e:
        return f"[文件解析错误: {str(e)}]", ext


def _parse_pdf(data: bytes) -> tuple[str, str]:
    """Parse PDF using PyMuPDF"""
    doc = fitz.open(stream=data, filetype="pdf")
    text_parts = []
    for page in doc:
        text_parts.append(page.get_text())
    doc.close()
    text = "\n\n".join(text_parts)
    return text[:20000], "pdf"  # Limit content size


def _parse_docx(data: bytes) -> tuple[str, str]:
    """Parse Word document"""
    doc = DocxDocument(io.BytesIO(data))
    text_parts = []
    for para in doc.paragraphs:
        if para.text.strip():
            text_parts.append(para.text)
    # Also extract tables
    for table in doc.tables:
        for row in table.rows:
            cells = [cell.text.strip() for cell in row.cells]
            text_parts.append(" | ".join(cells))
    return "\n".join(text_parts)[:20000], "docx"


def _parse_excel(data: bytes) -> tuple[str, str]:
    """Parse Excel file"""
    wb = load_workbook(io.BytesIO(data), read_only=True)
    text_parts = []
    for sheet_name in wb.sheetnames:
        ws = wb[sheet_name]
        text_parts.append(f"=== Sheet: {sheet_name} ===")
        for row in ws.iter_rows(values_only=True):
            cells = [str(c) if c is not None else "" for c in row]
            row_text = " | ".join(cells)
            if row_text.strip(" |"):
                text_parts.append(row_text)
    wb.close()
    return "\n".join(text_parts)[:20000], "excel"


def _parse_pptx(data: bytes) -> tuple[str, str]:
    """Parse PowerPoint file"""
    prs = Presentation(io.BytesIO(data))
    text_parts = []
    for i, slide in enumerate(prs.slides):
        text_parts.append(f"--- Slide {i+1} ---")
        for shape in slide.shapes:
            if shape.has_text_frame:
                for para in shape.text_frame.paragraphs:
                    text = para.text.strip()
                    if text:
                        text_parts.append(text)
            elif shape.has_table:
                for row in shape.table.rows:
                    cells = [cell.text.strip() for cell in row.cells]
                    text_parts.append(" | ".join(cells))
    prs.close()
    return "\n".join(text_parts)[:20000], "pptx"


def _parse_txt(data: bytes) -> tuple[str, str]:
    """Parse plain text file"""
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        text = data.decode("gbk", errors="ignore")
    return text[:20000], "txt"
