import pytest

from folio.kb import FolioState, create_folio, folio_home, folio_state, kb_path


def test_folio_is_inside_folio_parent(monkeypatch, tmp_path):
    monkeypatch.setenv("FOLIO_PARENT", str(tmp_path))

    assert folio_home() == tmp_path / "Folio"


def test_folio_parent_defaults_to_home_folder(monkeypatch, tmp_path):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("FOLIO_PARENT", raising=False)

    assert folio_home() == tmp_path / "Folio"


def test_tilde_in_folio_parent_means_home_folder(monkeypatch, tmp_path):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("FOLIO_PARENT", "~/Documents")

    assert folio_home() == tmp_path / "Documents" / "Folio"


def test_empty_folio_parent_counts_as_unset(monkeypatch, tmp_path):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("FOLIO_PARENT", "")

    assert folio_home() == tmp_path / "Folio"


@pytest.mark.parametrize("parent", ["Documents", ".", "../elsewhere"])
def test_relative_folio_parent_is_refused(monkeypatch, parent):
    monkeypatch.setenv("FOLIO_PARENT", parent)

    with pytest.raises(ValueError, match="FOLIO_PARENT"):
        folio_home()


def test_unknown_user_in_folio_parent_is_refused(monkeypatch):
    monkeypatch.setenv("FOLIO_PARENT", "~no-such-user-for-folio/Documents")

    with pytest.raises(ValueError, match="FOLIO_PARENT"):
        folio_home()


def test_kb_is_inside_folio(monkeypatch, tmp_path):
    monkeypatch.setenv("FOLIO_PARENT", str(tmp_path))

    assert kb_path() == tmp_path / "Folio" / "kb"


def test_nothing_at_the_path_is_missing(tmp_path):
    assert folio_state(tmp_path / "Folio") == FolioState.MISSING


def test_folder_with_marked_kb_is_ready(tmp_path):
    home = tmp_path / "Folio"
    (home / "kb" / ".folio").mkdir(parents=True)

    assert folio_state(home) == FolioState.READY


def test_empty_folder_is_not_folio(tmp_path):
    home = tmp_path / "Folio"
    home.mkdir()

    assert folio_state(home) == FolioState.NOT_FOLIO


def test_folder_without_kb_is_not_folio(tmp_path):
    home = tmp_path / "Folio"
    home.mkdir()
    (home / "notes.md").write_text("")

    assert folio_state(home) == FolioState.NOT_FOLIO


def test_kb_without_marker_is_not_folio(tmp_path):
    home = tmp_path / "Folio"
    (home / "kb").mkdir(parents=True)

    assert folio_state(home) == FolioState.NOT_FOLIO


def test_file_at_the_path_is_not_folio(tmp_path):
    home = tmp_path / "Folio"
    home.write_text("")

    assert folio_state(home) == FolioState.NOT_FOLIO


def test_create_makes_missing_parents(tmp_path):
    home = tmp_path / "a" / "b" / "Folio"

    create_folio(home)

    assert folio_state(home) == FolioState.READY


def test_create_twice_leaves_folio_ready(tmp_path):
    home = tmp_path / "Folio"

    create_folio(home)
    create_folio(home)

    assert folio_state(home) == FolioState.READY


def test_create_refuses_an_empty_folder(tmp_path):
    home = tmp_path / "Folio"
    home.mkdir()

    with pytest.raises(ValueError):
        create_folio(home)

    assert list(home.iterdir()) == []


def test_create_refuses_a_folder_that_is_not_folio(tmp_path):
    home = tmp_path / "Folio"
    home.mkdir()
    (home / "notes.md").write_text("")

    with pytest.raises(ValueError):
        create_folio(home)

    assert folio_state(home) == FolioState.NOT_FOLIO
