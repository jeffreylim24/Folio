import zipfile
from pathlib import Path

import docx
import pytest
from pypdf import PdfReader, PdfWriter

from folio.sources import SourceError, extract_text

# A hand-written one-page PDF with a text layer: "Alex Doe" over
# "Data Analyst at Example Co". No metadata, synthetic persona only.
CV_PDF = Path(__file__).parent / "fixtures" / "cv.pdf"


@pytest.mark.parametrize("name", ["notes.txt", "notes.md", "CV.TXT"])
def test_reads_plain_text_files(tmp_path, name):
    path = tmp_path / name
    path.write_text("Alex Doe\nData Analyst at Example Co\n", encoding="utf-8")

    assert extract_text(path) == "Alex Doe\nData Analyst at Example Co\n"


def test_missing_file_is_refused(tmp_path):
    with pytest.raises(SourceError, match="nowhere.txt"):
        extract_text(tmp_path / "nowhere.txt")


def test_folder_is_refused(tmp_path):
    folder = tmp_path / "notes.md"
    folder.mkdir()

    with pytest.raises(SourceError, match="notes.md"):
        extract_text(folder)


@pytest.mark.parametrize(
    ("name", "kind"), [("notes.rtf", r"\.rtf"), ("notes", "files without a suffix")]
)
def test_unsupported_type_is_refused(tmp_path, name, kind):
    path = tmp_path / name
    path.write_text("Alex Doe", encoding="utf-8")

    with pytest.raises(SourceError, match=f"can't read {kind}"):
        extract_text(path)


def test_text_that_is_not_utf8_is_refused(tmp_path):
    path = tmp_path / "old.txt"
    path.write_bytes("Café".encode("latin-1"))

    with pytest.raises(SourceError, match="old.txt"):
        extract_text(path)


def test_reads_paragraphs_from_docx(tmp_path):
    document = docx.Document()
    document.add_paragraph("Alex Doe")
    document.add_paragraph("Data Analyst at Example Co")
    path = tmp_path / "cv.docx"
    document.save(path)

    assert extract_text(path) == "Alex Doe\nData Analyst at Example Co"


def test_reads_docx_tables_in_document_order(tmp_path):
    document = docx.Document()
    document.add_paragraph("Experience")
    table = document.add_table(rows=2, cols=2)
    table.cell(0, 0).text = "2021-2023"
    table.cell(0, 1).text = "Analyst, Example Co"
    table.cell(1, 0).text = "2019-2021"
    table.cell(1, 1).text = "Intern, Sample Ltd"
    document.add_paragraph("Education")
    path = tmp_path / "cv.docx"
    document.save(path)

    assert extract_text(path) == (
        "Experience\n"
        "2021-2023 | Analyst, Example Co\n"
        "2019-2021 | Intern, Sample Ltd\n"
        "Education"
    )


def _not_a_zip(path):
    path.write_text("Alex Doe", encoding="utf-8")


def _zip_but_not_word(path):
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("hello.txt", "Alex Doe")


@pytest.mark.parametrize("make_file", [_not_a_zip, _zip_but_not_word])
def test_file_that_is_not_really_docx_is_refused(tmp_path, make_file):
    path = tmp_path / "fake.docx"
    make_file(path)

    with pytest.raises(SourceError, match="fake.docx isn't a readable Word file"):
        extract_text(path)


def test_reads_text_from_pdf():
    assert extract_text(CV_PDF) == "Alex Doe\nData Analyst at Example Co"


def test_joins_pdf_pages_with_a_newline(tmp_path):
    writer = PdfWriter(clone_from=CV_PDF)
    writer.add_page(PdfReader(CV_PDF).pages[0])
    path = tmp_path / "two-pages.pdf"
    writer.write(path)

    page = "Alex Doe\nData Analyst at Example Co"
    assert extract_text(path) == f"{page}\n{page}"


def test_pdf_with_no_text_layer_is_refused(tmp_path):
    # Two blank pages, like a scan: the joined text is "\n", only whitespace.
    writer = PdfWriter()
    writer.add_blank_page(612, 792)
    writer.add_blank_page(612, 792)
    path = tmp_path / "scan.pdf"
    writer.write(path)

    with pytest.raises(SourceError, match="scan.pdf has no text layer"):
        extract_text(path)


def test_password_protected_pdf_is_refused(tmp_path):
    # It has real text, so the refusal is about the password, not emptiness.
    writer = PdfWriter(clone_from=CV_PDF)
    writer.encrypt("secret")
    path = tmp_path / "locked.pdf"
    writer.write(path)

    with pytest.raises(SourceError, match="locked.pdf is password-protected"):
        extract_text(path)


@pytest.mark.parametrize("content", [b"Alex Doe", b""], ids=["text", "empty"])
def test_file_that_is_not_really_pdf_is_refused(tmp_path, content):
    path = tmp_path / "fake.pdf"
    path.write_bytes(content)

    with pytest.raises(SourceError, match="fake.pdf isn't a readable PDF"):
        extract_text(path)


def test_reads_pdf_locked_only_against_editing(tmp_path):
    # AES with an empty user password: anyone can open it, but pypdf needs
    # the cryptography package (the pypdf[crypto] extra) to decrypt it.
    writer = PdfWriter(clone_from=CV_PDF)
    writer.encrypt(user_password="", owner_password="owner", algorithm="AES-128")
    path = tmp_path / "no-editing.pdf"
    writer.write(path)

    assert extract_text(path) == "Alex Doe\nData Analyst at Example Co"
