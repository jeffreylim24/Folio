import os

import pytest

from folio.cli import setup_kb
from folio.kb import FolioState, create_folio, folio_state


@pytest.fixture
def home(monkeypatch, tmp_path):
    """The Folio folder setup_kb will find, via FOLIO_PARENT."""
    monkeypatch.setenv("FOLIO_PARENT", str(tmp_path))
    return tmp_path / "Folio"


def answer(monkeypatch, *replies):
    """Fake input(): give each reply in turn, and record the questions.
    A reply that is an exception (EOFError for Ctrl-D, KeyboardInterrupt
    for Ctrl-C) is raised instead. Fails the test if asked once too often,
    so a prompt that keeps asking can't loop forever."""
    remaining = list(replies)
    questions = []

    def fake_input(question=""):
        questions.append(question)
        if not remaining:
            raise AssertionError(f"asked again after the last reply: {question!r}")
        reply = remaining.pop(0)
        if isinstance(reply, type) and issubclass(reply, BaseException):
            raise reply
        return reply

    monkeypatch.setattr("builtins.input", fake_input)
    return questions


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


@pytest.mark.parametrize("reply", ["y", "Y", "yes", "Yes", " YES "])
def test_missing_folio_is_created_when_user_agrees(monkeypatch, home, reply):
    questions = answer(monkeypatch, reply)

    assert setup_kb() == home / "kb"
    assert folio_state(home) == FolioState.READY
    assert str(home) in questions[0]
    assert "[y/n]" in questions[0]


@pytest.mark.parametrize("reply", ["n", "N", "no", "NO"])
def test_missing_folio_is_not_created_when_user_declines(monkeypatch, home, reply):
    answer(monkeypatch, reply)

    with pytest.raises(SystemExit) as excinfo:
        setup_kb()

    assert excinfo.value.code == 0
    assert folio_state(home) == FolioState.MISSING


@pytest.mark.parametrize("error", [EOFError, KeyboardInterrupt])
def test_ctrl_d_or_ctrl_c_at_the_prompt_exits(monkeypatch, home, error):
    answer(monkeypatch, error)

    with pytest.raises(SystemExit) as excinfo:
        setup_kb()

    assert excinfo.value.code == 0
    assert folio_state(home) == FolioState.MISSING


def test_unclear_answers_are_asked_again_until_yes(monkeypatch, capsys, home):
    questions = answer(monkeypatch, "", "x", "yess", "y")

    assert setup_kb() == home / "kb"
    assert folio_state(home) == FolioState.READY
    assert len(questions) == 4
    assert capsys.readouterr().out.count("Please answer y or n.") == 3


def test_unclear_answer_then_no_exits(monkeypatch, home):
    questions = answer(monkeypatch, "maybe", "n")

    with pytest.raises(SystemExit) as excinfo:
        setup_kb()

    assert excinfo.value.code == 0
    assert folio_state(home) == FolioState.MISSING
    assert len(questions) == 2


@pytest.mark.parametrize("error", [EOFError, KeyboardInterrupt])
def test_ctrl_d_or_ctrl_c_after_an_unclear_answer_exits(monkeypatch, home, error):
    answer(monkeypatch, "", error)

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
    assert "in .env or your shell" in excinfo.value.code
    assert list(home.iterdir()) == []


def test_folder_that_is_not_folio_is_refused(monkeypatch, home):
    home.mkdir()
    (home / "notes.md").write_text("")
    no_prompt(monkeypatch)

    with pytest.raises(SystemExit) as excinfo:
        setup_kb()

    assert "FOLIO_PARENT" in excinfo.value.code
    assert "in .env or your shell" in excinfo.value.code
    assert folio_state(home) == FolioState.NOT_FOLIO


def file_in_the_way(tmp_path):
    """A FOLIO_PARENT that is a file, so Folio/ can't be made inside it."""
    parent = tmp_path / "notes.txt"
    parent.write_text("")
    return parent


def read_only_folder(tmp_path):
    """A FOLIO_PARENT folder nobody can write into."""
    parent = tmp_path / "locked"
    parent.mkdir(mode=0o500)
    return parent


@pytest.mark.parametrize(
    "make_parent",
    [
        file_in_the_way,
        pytest.param(
            read_only_folder,
            marks=pytest.mark.skipif(
                os.geteuid() == 0, reason="root can write anywhere"
            ),
        ),
    ],
)
def test_folder_that_cannot_be_created_exits_with_a_message(
    monkeypatch, tmp_path, make_parent
):
    parent = make_parent(tmp_path)
    monkeypatch.setenv("FOLIO_PARENT", str(parent))
    answer(monkeypatch, "y")

    with pytest.raises(SystemExit) as excinfo:
        setup_kb()

    assert str(parent / "Folio") in excinfo.value.code
    assert "FOLIO_PARENT" in excinfo.value.code
    assert "in .env or your shell" in excinfo.value.code
    assert not (parent / "Folio").exists()


def test_relative_folio_parent_is_refused(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("FOLIO_PARENT", "Documents")
    no_prompt(monkeypatch)

    with pytest.raises(SystemExit) as excinfo:
        setup_kb()

    assert "FOLIO_PARENT" in excinfo.value.code
    assert "Documents" in excinfo.value.code
    assert list(tmp_path.iterdir()) == []


def test_unknown_user_in_folio_parent_is_refused(monkeypatch):
    monkeypatch.setenv("FOLIO_PARENT", "~no-such-user-for-folio")
    no_prompt(monkeypatch)

    with pytest.raises(SystemExit) as excinfo:
        setup_kb()

    assert "FOLIO_PARENT" in excinfo.value.code
    assert "~no-such-user-for-folio" in excinfo.value.code


def unsearchable_parent(tmp_path):
    """A FOLIO_PARENT folio can't look into: Folio/ is inside it, but the
    parent has no permissions. Returns (parent, folder to unlock after)."""
    parent = tmp_path / "locked"
    create_folio(parent / "Folio")
    parent.chmod(0o000)
    return parent, parent


def unreadable_kb(tmp_path):
    """A real Folio folder whose kb/ folio can't look into."""
    create_folio(tmp_path / "Folio")
    kb = tmp_path / "Folio" / "kb"
    kb.chmod(0o000)
    return tmp_path, kb


@pytest.mark.skipif(os.geteuid() == 0, reason="root can read anywhere")
@pytest.mark.parametrize("lock", [unsearchable_parent, unreadable_kb])
def test_folder_that_cannot_be_looked_in_exits_with_a_message(
    monkeypatch, tmp_path, lock
):
    parent, locked = lock(tmp_path)
    monkeypatch.setenv("FOLIO_PARENT", str(parent))
    no_prompt(monkeypatch)

    try:
        with pytest.raises(SystemExit) as excinfo:
            setup_kb()
    finally:
        locked.chmod(0o755)

    assert str(parent / "Folio") in excinfo.value.code
    assert "FOLIO_PARENT" in excinfo.value.code
    assert folio_state(parent / "Folio") == FolioState.READY
