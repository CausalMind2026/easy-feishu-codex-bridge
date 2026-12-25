"""Extract text from an uploaded document in a short-lived child process."""
import resource
import subprocess
import sys
import zipfile
from pathlib import Path


def slides_text(shapes):
    for shape in shapes:
        if shape.has_text_frame:
            yield shape.text
        elif shape.has_table:
            for row in shape.table.rows:
                yield "\t".join(cell.text for cell in row.cells)
        elif hasattr(shape, "shapes"):
            yield from slides_text(shape.shapes)


def extract(path):
    with path.open("rb") as source:
        header = source.read(8)
    if header.startswith(b"%PDF-"):
        from pypdf import PdfReader
        for page in PdfReader(path).pages:
            yield page.extract_text()
        return

    if header.startswith(b"\xd0\xcf\x11\xe0"):
        import olefile
        with olefile.OleFileIO(str(path)) as container:
            if container.exists("Workbook") or container.exists("Book"):
                import xlrd
                with xlrd.open_workbook(str(path), on_demand=True) as book:
                    for sheet in book.sheets():
                        yield sheet.name
                        for row in sheet.get_rows():
                            yield "\t".join(str(cell.value) for cell in row)
                return
            if container.exists("WordDocument"):
                command = ["antiword", "-m", "UTF-8.txt"]
            elif container.exists("PowerPoint Document"):
                command = ["catppt", "-d", "utf-8"]
            else:
                raise ValueError("Unknown Office format")
            subprocess.run([*command, str(path)], check=True, timeout=15)
        return

    with zipfile.ZipFile(path) as archive:
        if len(archive.filelist) > 8000 or sum(i.file_size for i in archive.filelist) > 128 * 1024**2:
            raise ValueError("Document exceeds extraction budget")
        names = set(archive.namelist())
    if "word/document.xml" in names:
        from docx import Document
        from docx.table import Table
        for block in Document(path).iter_inner_content():
            if isinstance(block, Table):
                for row in block.rows:
                    yield "\t".join(cell.text for cell in row.cells)
            else:
                yield block.text
    elif "ppt/presentation.xml" in names:
        from pptx import Presentation
        for slide in Presentation(path).slides:
            yield from slides_text(slide.shapes)
    elif "xl/workbook.xml" in names:
        from openpyxl import load_workbook
        with path.open("rb") as stream:
            book = load_workbook(stream, read_only=True, keep_links=False)
            try:
                for sheet in book:
                    yield sheet.title
                    for row in sheet.values:
                        yield "\t".join("" if value is None else str(value) for value in row)
            finally:
                book.close()
    else:
        raise ValueError("Unknown document format")


if __name__ == "__main__":
    resource.setrlimit(resource.RLIMIT_CPU, (20, 20))
    resource.setrlimit(resource.RLIMIT_FSIZE, (20 * 1024**2,) * 2)
    if sys.platform.startswith("linux"):
        resource.setrlimit(resource.RLIMIT_AS, (768 * 1024**2,) * 2)
    for paragraph in extract(Path(sys.argv[1])):
        if paragraph and paragraph.strip():
            print(paragraph)
