import os
import zipfile
from pathlib import Path

import docx
import pytest
from docx.oxml import OxmlElement
from pypdf import PdfReader, PdfWriter

from folio.sources import (
    Attachment,
    SourceError,
    extract_text,
    read_files,
    with_files,
)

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


@pytest.mark.skipif(os.geteuid() == 0, reason="root can read anywhere")
@pytest.mark.parametrize("name", ["locked.txt", "locked.pdf", "locked.docx"])
def test_file_that_cannot_be_opened_is_refused(tmp_path, name):
    path = tmp_path / name
    path.write_bytes(CV_PDF.read_bytes())
    path.chmod(0o000)

    try:
        with pytest.raises(SourceError, match=f"can't open .*{name}: Permission"):
            extract_text(path)
    finally:
        path.chmod(0o644)


@pytest.mark.skipif(os.geteuid() == 0, reason="root can look anywhere")
def test_file_in_a_folder_that_cannot_be_entered_is_refused(tmp_path):
    closed = tmp_path / "closed"
    closed.mkdir()
    path = closed / "notes.txt"
    path.write_text("Alex Doe", encoding="utf-8")
    closed.chmod(0o000)

    try:
        with pytest.raises(SourceError, match="can't open .*notes.txt: Permission"):
            extract_text(path)
    finally:
        closed.chmod(0o755)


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


def test_reads_tables_nested_in_docx_cells(tmp_path):
    document = docx.Document()
    document.add_paragraph("Experience")
    table = document.add_table(rows=2, cols=2)
    table.cell(0, 0).text = "2021-2023"
    cell = table.cell(0, 1)
    cell.text = "Analyst, Example Co"
    # python-docx follows the nested table with an empty paragraph, as Word
    # does; it reads as a blank line.
    nested = cell.add_table(rows=2, cols=2)
    nested.cell(0, 0).text = "Tools"
    nested.cell(0, 1).text = "SQL, Python"
    nested.cell(1, 0).text = "Team"
    nested.cell(1, 1).text = "5 people"
    cell.add_paragraph("Promoted in 2022")
    table.cell(1, 0).text = "2019-2021"
    table.cell(1, 1).text = "Intern, Sample Ltd"
    document.add_paragraph("Education")
    path = tmp_path / "nested.docx"
    document.save(path)

    assert extract_text(path) == (
        "Experience\n"
        "2021-2023 | Analyst, Example Co\n"
        "Tools | SQL, Python\n"
        "Team | 5 people\n"
        "\n"
        "Promoted in 2022\n"
        "2019-2021 | Intern, Sample Ltd\n"
        "Education"
    )


def test_damaged_docx_is_refused(tmp_path):
    # A cell that continues a merge from a row above, in the first row:
    # the file opens, and python-docx fails with a ValueError on its cells.
    document = docx.Document()
    cell = document.add_table(rows=1, cols=1).cell(0, 0)
    cell._tc.get_or_add_tcPr().append(OxmlElement("w:vMerge"))
    path = tmp_path / "damaged.docx"
    document.save(path)

    with pytest.raises(SourceError, match="damaged.docx isn't a readable Word"):
        extract_text(path)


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


def test_damaged_pdf_is_refused(tmp_path):
    # A stream length that isn't a whole number: pypdf fails on it with a
    # TypeError, not one of its own errors.
    path = tmp_path / "damaged.pdf"
    path.write_bytes(CV_PDF.read_bytes().replace(b"/Length 80", b"/Length 8."))

    with pytest.raises(SourceError, match="damaged.pdf isn't a readable PDF"):
        extract_text(path)


def test_reads_pdf_locked_only_against_editing(tmp_path):
    # AES with an empty user password: anyone can open it, but pypdf needs
    # the cryptography package (the pypdf[crypto] extra) to decrypt it.
    writer = PdfWriter(clone_from=CV_PDF)
    writer.encrypt(user_password="", owner_password="owner", algorithm="AES-128")
    path = tmp_path / "no-editing.pdf"
    writer.write(path)

    assert extract_text(path) == "Alex Doe\nData Analyst at Example Co"


def test_reads_file_named_by_absolute_path(tmp_path):
    path = tmp_path / "notes.txt"
    path.write_text("Alex Doe\nData Analyst at Example Co", encoding="utf-8")

    assert read_files(str(path)) == [
        Attachment(path, "Alex Doe\nData Analyst at Example Co")
    ]


def test_reads_path_with_backslash_escaped_spaces(tmp_path):
    path = tmp_path / "My CV.txt"
    path.write_text("Alex Doe", encoding="utf-8")

    assert read_files(str(path).replace(" ", "\\ ")) == [Attachment(path, "Alex Doe")]


@pytest.mark.parametrize("quote", ["'", '"'])
def test_reads_quoted_path(tmp_path, quote):
    path = tmp_path / "My CV.txt"
    path.write_text("Alex Doe", encoding="utf-8")

    assert read_files(f"{quote}{path}{quote}") == [Attachment(path, "Alex Doe")]


def test_apostrophe_inside_a_quoted_path_does_not_end_it(tmp_path):
    notes = tmp_path / "Alex's notes.txt"
    notes.write_text("Alex Doe", encoding="utf-8")
    cv = tmp_path / "cv.txt"
    cv.write_text("Data Analyst at Example Co", encoding="utf-8")

    assert read_files(f"'{notes}' {cv}") == [
        Attachment(notes, "Alex Doe"),
        Attachment(cv, "Data Analyst at Example Co"),
    ]


def test_reads_file_in_home_folder(tmp_path, monkeypatch):
    (tmp_path / "notes.txt").write_text("Alex Doe", encoding="utf-8")
    monkeypatch.setenv("HOME", str(tmp_path))

    assert read_files("~/notes.txt") == [Attachment(tmp_path / "notes.txt", "Alex Doe")]


def test_home_folder_of_an_unknown_user_is_refused():
    with pytest.raises(SourceError, match="No home folder for ~no-such-user/x.txt"):
        read_files("~no-such-user/x.txt")


def test_reads_each_file_in_the_order_named(tmp_path):
    notes = tmp_path / "notes.txt"
    notes.write_text("Alex Doe", encoding="utf-8")
    cv = tmp_path / "cv.txt"
    cv.write_text("Data Analyst at Example Co", encoding="utf-8")

    assert read_files(f"{notes} {cv}") == [
        Attachment(notes, "Alex Doe"),
        Attachment(cv, "Data Analyst at Example Co"),
    ]


def test_word_that_is_not_a_file_is_refused(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    with pytest.raises(SourceError, match="and/or"):
        read_files("and/or")


def test_one_unreadable_file_refuses_them_all(tmp_path):
    notes = tmp_path / "notes.txt"
    notes.write_text("Alex Doe", encoding="utf-8")

    with pytest.raises(SourceError, match="nowhere.txt"):
        read_files(f"{notes} {tmp_path / 'nowhere.txt'}")


def test_message_without_files_is_unchanged():
    assert with_files("What stands out?", []) == "What stands out?"


def test_files_follow_the_message_in_labelled_blocks():
    files = [
        Attachment(Path("/docs/notes.txt"), "Alex Doe"),
        Attachment(Path("/docs/cv.txt"), "Data Analyst at Example Co"),
    ]

    assert with_files("What stands out?", files) == (
        "What stands out?\n\n"
        '<file name="notes.txt">\nAlex Doe\n</file>\n\n'
        '<file name="cv.txt">\nData Analyst at Example Co\n</file>'
    )


def test_a_waiting_file_remembers_its_path_however_it_was_typed(tmp_path, monkeypatch):
    notes = tmp_path / "Job Hunt" / "notes.txt"
    notes.parent.mkdir()
    notes.write_text("Alex Doe", encoding="utf-8")
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.chdir(notes.parent)

    typed = f"'{notes}' ~/Job\\ Hunt/notes.txt ./notes.txt '../Job Hunt/notes.txt'"
    files = read_files(typed)

    assert [f.path for f in files] == [notes] * 4
    assert [f.name for f in files] == ["notes.txt"] * 4
