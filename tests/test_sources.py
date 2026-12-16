import zipfile

import docx
import pytest

from folio.sources import SourceError, extract_text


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
