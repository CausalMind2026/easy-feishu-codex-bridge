"""Run with the optional document dependencies installed."""
import importlib.util
from pathlib import Path
import tempfile
import unittest

import worker


@unittest.skipUnless(all(importlib.util.find_spec(name) for name in ("pypdf", "docx", "openpyxl", "pptx")),
                     "Install requirements-documents.txt for document integration tests")
class DocumentTests(unittest.TestCase):
    def test_real_documents_without_filename_extensions(self):
        from docx import Document
        from openpyxl import Workbook
        from pptx import Presentation
        from pypdf import PdfWriter
        from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            doc = Document()
            doc.add_paragraph("DOCX 中文")
            doc.save(root / "word")
            book = Workbook()
            book.active["A1"] = "XLSX 中文"
            book.save(root / "sheet")
            slides = Presentation()
            slides.slides.add_slide(slides.slide_layouts[0]).shapes.title.text = "PPTX 中文"
            slides.save(root / "slides")
            pdf = PdfWriter()
            page = pdf.add_blank_page(width=300, height=200)
            font = DictionaryObject({
                NameObject("/Type"): NameObject("/Font"),
                NameObject("/Subtype"): NameObject("/Type1"),
                NameObject("/BaseFont"): NameObject("/Helvetica"),
            })
            page[NameObject("/Resources")] = DictionaryObject({
                NameObject("/Font"): DictionaryObject({NameObject("/F"): font})
            })
            stream = DecodedStreamObject()
            stream.set_data(b"BT /F 14 Tf 10 80 Td (PDF text) Tj ET")
            page[NameObject("/Contents")] = stream
            pdf.write(root / "pdf")
            for filename, expected in [("word", "DOCX 中文"), ("sheet", "XLSX 中文"),
                                       ("slides", "PPTX 中文"), ("pdf", "PDF text")]:
                with self.subTest(filename=filename):
                    self.assertIn(expected, worker.document_excerpt(root / filename, 500))
