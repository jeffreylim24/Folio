import pytest

from folio.cli import setup_kb
from folio.kb import FolioState, create_folio, folio_state


@pytest.fixture
def home(monkeypatch, tmp_path):
    """The Folio folder setup_kb will find, via FOLIO_PARENT."""
    monkeypatch.setenv("FOLIO_PARENT", str(tmp_path))
    return tmp_path / "Folio"


def answer(monkeypatch, reply):
    """Fake input(): reply to every question, and record the questions."""
    questions = []

    def fake_input(question=""):
        questions.append(question)
        return reply

    monkeypatch.setattr("builtins.input", fake_input)
    return questions


def press(monkeypatch, error):
    """Fake input(): the user presses Ctrl-C or Ctrl-D."""

    def fake_input(question=""):
        raise error

    monkeypatch.setattr("builtins.input", fake_input)


def no_prompt(monkeypatch):
    """Fake input() that fails the test if setup_kb asks anything."""

    def fake_input(question=""):
        raise AssertionError(f"unexpected prompt: {question!r}")

    monkeypatch.setattr("builtins.input", fake_input)


def test_ready_folio_is_used_without_asking(monkeypatch, capsys, home):
    create_folio(home)
    no_prompt(monkeypatch)

    assert setup_kb() == home / "kb"
    assert f"Knowledge base: {home / 'kb'}" in capsys.readouterr().out


@pytest.mark.parametrize("reply", ["", "y", " YES "])
def test_missing_folio_is_created_when_user_agrees(monkeypatch, home, reply):
    questions = answer(monkeypatch, reply)

    assert setup_kb() == home / "kb"
    assert folio_state(home) == FolioState.READY
    assert str(home) in questions[0]


@pytest.mark.parametrize("reply", ["n", "nope"])
def test_missing_folio_is_not_created_when_user_declines(monkeypatch, home, reply):
    answer(monkeypatch, reply)

    with pytest.raises(SystemExit) as excinfo:
        setup_kb()

    assert excinfo.value.code == 0
    assert folio_state(home) == FolioState.MISSING


@pytest.mark.parametrize("error", [EOFError, KeyboardInterrupt])
def test_ctrl_d_or_ctrl_c_at_the_prompt_exits(monkeypatch, home, error):
    press(monkeypatch, error)

    with pytest.raises(SystemExit) as excinfo:
        setup_kb()

    assert excinfo.value.code == 0
    assert folio_state(home) == FolioState.MISSING


def test_empty_folder_is_refused(monkeypatch, home):
    home.mkdir()
    no_prompt(monkeypatch)

    with pytest.raises(SystemExit) as excinfo:
        setup_kb()

    assert "FOLIO_PARENT" in excinfo.value.code
    assert list(home.iterdir()) == []


def test_folder_that_is_not_folio_is_refused(monkeypatch, home):
    home.mkdir()
    (home / "notes.md").write_text("")
    no_prompt(monkeypatch)

    with pytest.raises(SystemExit) as excinfo:
        setup_kb()

    assert "FOLIO_PARENT" in excinfo.value.code
    assert folio_state(home) == FolioState.NOT_FOLIO
