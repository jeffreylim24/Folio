from folio.kb import kb_path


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
