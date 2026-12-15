import pytest

from folio.kb import KbState, create_kb, kb_path, kb_state


def test_kb_is_inside_folio_home(monkeypatch, tmp_path):
    monkeypatch.setenv("FOLIO_HOME", str(tmp_path / "Folio"))

    assert kb_path() == tmp_path / "Folio" / "kb"


def test_folio_home_defaults_to_folio_in_home_folder(monkeypatch, tmp_path):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("FOLIO_HOME", raising=False)

    assert kb_path() == tmp_path / "Folio" / "kb"


def test_tilde_in_folio_home_means_home_folder(monkeypatch, tmp_path):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("FOLIO_HOME", "~/Documents/Folio")

    assert kb_path() == tmp_path / "Documents" / "Folio" / "kb"


def test_empty_folio_home_counts_as_unset(monkeypatch, tmp_path):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("FOLIO_HOME", "")

    assert kb_path() == tmp_path / "Folio" / "kb"


def test_nothing_at_the_path_is_missing(tmp_path):
    assert kb_state(tmp_path / "kb") == KbState.MISSING


def test_folder_with_no_entries_is_empty(tmp_path):
    kb = tmp_path / "kb"
    kb.mkdir()

    assert kb_state(kb) == KbState.EMPTY


def test_folder_with_marker_is_ready(tmp_path):
    kb = tmp_path / "kb"
    (kb / ".folio").mkdir(parents=True)

    assert kb_state(kb) == KbState.READY


def test_folder_with_content_but_no_marker_is_not_a_kb(tmp_path):
    kb = tmp_path / "kb"
    kb.mkdir()
    (kb / "notes.md").write_text("")

    assert kb_state(kb) == KbState.NOT_A_KB


def test_file_at_the_path_is_not_a_kb(tmp_path):
    kb = tmp_path / "kb"
    kb.write_text("")

    assert kb_state(kb) == KbState.NOT_A_KB


def test_create_makes_missing_parents(tmp_path):
    kb = tmp_path / "a" / "b" / "kb"

    create_kb(kb)

    assert kb_state(kb) == KbState.READY


def test_create_adopts_an_empty_folder(tmp_path):
    kb = tmp_path / "kb"
    kb.mkdir()

    create_kb(kb)

    assert kb_state(kb) == KbState.READY


def test_create_twice_leaves_the_kb_ready(tmp_path):
    kb = tmp_path / "kb"

    create_kb(kb)
    create_kb(kb)

    assert kb_state(kb) == KbState.READY


def test_create_refuses_a_folder_that_is_not_a_kb(tmp_path):
    kb = tmp_path / "kb"
    kb.mkdir()
    (kb / "notes.md").write_text("")

    with pytest.raises(ValueError):
        create_kb(kb)

    assert kb_state(kb) == KbState.NOT_A_KB
