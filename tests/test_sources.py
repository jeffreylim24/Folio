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
