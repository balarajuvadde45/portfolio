"""
File parser module.
Extracts raw text from uploaded resume files (PDF, DOCX, TXT).
"""

import io
import fitz  # PyMuPDF
from docx import Document


def parse_pdf(file_bytes: bytes) -> str:
    """Extract text from a PDF file using PyMuPDF."""
    text_parts = []
    with fitz.open(stream=file_bytes, filetype="pdf") as doc:
        for page in doc:
            # sort=True helps preserve a more natural reading order in many resumes
            text_parts.append(page.get_text("text", sort=True))
    return "\n".join(text_parts).strip()


def parse_docx(file_bytes: bytes) -> str:
    """Extract text from a DOCX file using python-docx."""
    doc = Document(io.BytesIO(file_bytes))
    text_parts = []
    for paragraph in doc.paragraphs:
        if paragraph.text.strip():
            text_parts.append(paragraph.text.strip())
    # Also extract text from tables (resumes often use tables for layout)
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                if cell.text.strip():
                    text_parts.append(cell.text.strip())
    return "\n".join(text_parts).strip()


def parse_txt(file_bytes: bytes) -> str:
    """Decode text from a TXT file."""
    # Try UTF-8 first, fall back to latin-1
    try:
        return file_bytes.decode("utf-8").strip()
    except UnicodeDecodeError:
        return file_bytes.decode("latin-1").strip()


def parse_file(filename: str, file_bytes: bytes) -> str:
    """
    Route file parsing based on extension.
    
    Args:
        filename: Original filename with extension
        file_bytes: Raw file content as bytes
        
    Returns:
        Extracted text content
        
    Raises:
        ValueError: If file type is not supported
    """
    filename_lower = filename.lower()

    if filename_lower.endswith(".pdf"):
        return parse_pdf(file_bytes)
    elif filename_lower.endswith(".docx"):
        return parse_docx(file_bytes)
    elif filename_lower.endswith(".txt"):
        return parse_txt(file_bytes)
    else:
        raise ValueError(
            f"Unsupported file type: {filename}. "
            "Please upload a PDF, DOCX, or TXT file."
        )
