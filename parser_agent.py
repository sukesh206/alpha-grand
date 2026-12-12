"""Resume and job-description readers with a guarded OCR fallback."""
from __future__ import annotations

import os
from pathlib import Path


class ParserAgent:
    def __init__(self, ocr_enabled: bool = True):
        self.ocr_enabled = ocr_enabled

    def parse(self, path: str | Path) -> str:
        source = Path(path)
        suffix = source.suffix.casefold()
        if suffix == ".txt":
            text = source.read_text(encoding="utf-8-sig", errors="replace")
        elif suffix == ".docx":
            try:
                from docx import Document
            except ImportError as exc:
                raise RuntimeError("DOCX support requires python-docx; install requirements.txt") from exc
            document = Document(str(source))
            paragraphs = [p.text for p in document.paragraphs if p.text.strip()]
            for table in document.tables:
                paragraphs.extend(" | ".join(cell.text for cell in row.cells) for row in table.rows)
            text = "\n".join(paragraphs)
        elif suffix == ".pdf":
            try:
                import pdfplumber
            except ImportError as exc:
                raise RuntimeError("PDF support requires pdfplumber; install requirements.txt") from exc
            with pdfplumber.open(str(source)) as pdf:
                text = "\n".join(page.extract_text() or "" for page in pdf.pages)
            if not text.strip() and self.ocr_enabled:
                text = self._ocr_pdf(source)
        else:
            raise ValueError(f"Unsupported resume type {suffix!r}: {source}")
        return self.clean(text)

    def _ocr_pdf(self, source: Path) -> str:
        try:
            import pdf2image
            import pytesseract
        except ImportError as exc:
            raise RuntimeError(
                "Scanned PDF needs OCR dependencies: install pdf2image and pytesseract, "
                "plus the Tesseract and Poppler executables"
            ) from exc
        images = pdf2image.convert_from_path(str(source))
        return "\n".join(pytesseract.image_to_string(image) for image in images)

    @staticmethod
    def clean(text: str) -> str:
        text = text.replace("\x00", " ").replace("\r\n", "\n").replace("\r", "\n")
        lines = [" ".join(line.split()) for line in text.splitlines()]
        return "\n".join(line for line in lines if line).strip()
