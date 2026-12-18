import os
from pathlib import Path

import pytest
from prompt_toolkit.completion import CompleteEvent
from prompt_toolkit.document import Document

from folio.agent import ChatError
from folio.cli import (
    Invalid,
    Read,
    ReadCompleter,
    Say,
    hold_files,
    make_session,
    parse_line,
    send_message,
    setup_kb,
)
from folio.kb import FolioState, create_folio, folio_state
from folio.sources import Attachment, with_files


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


# parse_line: what a line typed at the chat prompt means.


@pytest.mark.parametrize(
    "line",
    [
        "what stands out to you?",
        "and/or, @ me if it's unclear",  # chat is never scanned for paths
    ],
)
def test_ordinary_text_is_said_unchanged(line):
    assert parse_line(line) == Say(line)


def test_read_holds_the_rest_of_the_line():
    assert parse_line("/read ~/a.pdf") == Read("~/a.pdf")


def test_read_keeps_escapes_and_several_paths_as_typed():
    rest = r"/x/My\ CV.pdf '/y/b c.txt'"

    assert parse_line(f"/read {rest}") == Read(rest)


def test_leading_spaces_before_a_command_are_ignored():
    assert parse_line("  /read ~/a.pdf") == Read("~/a.pdf")


@pytest.mark.parametrize(
    "line",
    ["/read", "/read   ", "/read\n"]  # no word
    + ["/read ''", '/read ""', "/read \\", "/read a.md ''"],  # an empty word
    ids=repr,
)
def test_read_without_a_path_is_invalid(line):
    assert parse_line(line) == Invalid(
        "/read needs a path; to read a file, use /read <path>"
    )


@pytest.mark.parametrize(
    ("line", "word"),
    [
        ("/raed ~/a.pdf", "/raed"),
        ("/reading ~/a.pdf", "/reading"),
        ("/READ ~/a.pdf", "/READ"),
        ("/", "/"),
    ],
)
def test_unknown_command_is_invalid_and_named(line, word):
    result = parse_line(line)

    assert isinstance(result, Invalid)
    assert f"unknown command {word};" in result.message
    assert "/read <path>" in result.message


def test_dragged_path_without_read_is_not_sent_as_chat():
    result = parse_line("/Users/me/cv.pdf what do you think?")

    assert isinstance(result, Invalid)
    assert "unknown command /Users/me/cv.pdf;" in result.message


# hold_files: what /read does with the files it names.

EARLIER = Attachment(Path("/docs/earlier.txt"), "kept")  # from an earlier /read


def test_hold_files_holds_each_file_and_says_so(capsys, tmp_path):
    (tmp_path / "a.txt").write_text("x" * 1234)
    (tmp_path / "b.md").write_text("hi")
    waiting = [EARLIER]

    hold_files(f"{tmp_path / 'a.txt'} {tmp_path / 'b.md'}", waiting)

    assert waiting == [
        EARLIER,
        Attachment(tmp_path / "a.txt", "x" * 1234),
        Attachment(tmp_path / "b.md", "hi"),
    ]
    assert capsys.readouterr().out == (
        "Read a.txt (1,234 characters).\n"
        "Read b.md (2 characters).\n"
        "Waiting for your next message: earlier.txt, a.txt, b.md\n"
    )


def test_hold_files_shows_the_error_and_holds_nothing(capsys, tmp_path):
    (tmp_path / "a.txt").write_text("fine")
    waiting = [EARLIER]

    hold_files(f"{tmp_path / 'a.txt'} {tmp_path / 'missing.pdf'}", waiting)

    assert waiting == [EARLIER]
    out = capsys.readouterr().out
    assert out.startswith("[error] No file at ")
    assert "missing.pdf" in out
    assert "Read a.txt" not in out
    assert out.endswith("\nWaiting for your next message: earlier.txt\n")


def test_hold_files_shows_no_list_when_nothing_waits(capsys, tmp_path):
    waiting = []

    hold_files(str(tmp_path / "missing.pdf"), waiting)

    assert waiting == []
    assert "Waiting" not in capsys.readouterr().out


# send_message: one chat turn, with the files waiting from /read.

CV = Attachment(Path("/docs/cv.txt"), "Alex Doe")


class FakeChat:
    """Stands in for Chat: records what was sent, then yields each reply
    chunk in turn. A chunk that is an exception is raised instead."""

    def __init__(self, *chunks):
        self.chunks = chunks
        self.sent = []

    def send(self, text):
        self.sent.append(text)
        for chunk in self.chunks:
            if isinstance(chunk, BaseException):
                raise chunk
            yield chunk


def test_send_message_sends_the_files_and_clears_them(capsys):
    chat = FakeChat("Hello", " there")
    waiting = [CV]

    send_message(chat, "what stands out?", waiting)

    assert chat.sent == [with_files("what stands out?", [CV])]
    assert waiting == []
    assert capsys.readouterr().out == "Hello there\n\n"


def test_send_message_keeps_the_files_when_the_turn_fails(capsys):
    chat = FakeChat(ChatError("the model is unavailable"))
    waiting = [CV]

    send_message(chat, "what stands out?", waiting)

    assert waiting == [CV]
    assert capsys.readouterr().out == "\n[error] the model is unavailable\n\n"


def test_send_message_clears_the_files_when_interrupted(capsys):
    chat = FakeChat("Hel", KeyboardInterrupt())
    waiting = [CV]

    send_message(chat, "what stands out?", waiting)

    assert waiting == []
    assert capsys.readouterr().out == "Hel\n[interrupted]\n\n"


# ReadCompleter: file paths offered while typing a /read line.


@pytest.fixture
def docs(monkeypatch, tmp_path):
    """A folder of files to complete, which is also the working folder and
    the home folder, so relative and ~ paths land in it."""
    (tmp_path / "notes.md").write_text("")
    (tmp_path / "My CV.pdf").write_text("")
    (tmp_path / "Job Hunt").mkdir()
    (tmp_path / "Job Hunt" / "cv.docx").write_text("")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("HOME", str(tmp_path))
    return tmp_path


def completions(text):
    """What would be inserted at the end of text, one entry per choice."""
    found = ReadCompleter().get_completions(Document(text), CompleteEvent())
    return [c.text for c in found]


def test_read_completes_the_rest_of_a_file_name(docs):
    assert completions(f"/read {docs}/no") == ["tes.md"]


@pytest.mark.parametrize(
    "text",
    [
        "no",  # chat is never completed
        "/read",  # no space yet, so no path has started
        "/reading no",
        "/raed no",
        "tell me about /read no",
    ],
)
def test_nothing_is_completed_outside_a_read_line(docs, text):
    assert completions(text) == []


def test_read_completes_relative_to_the_working_folder(docs):
    assert completions("/read no") == ["tes.md"]


def test_read_completes_the_last_of_several_paths(docs):
    assert completions(f"/read {docs}/notes.md {docs}/Job") == [r"\ Hunt"]


def test_completed_spaces_are_escaped(docs):
    assert completions(f"/read {docs}/My") == [r"\ CV.pdf"]


def test_read_completes_inside_a_folder_typed_with_escaped_spaces(docs):
    assert completions(rf"/read {docs}/Job\ Hunt/c") == ["v.docx"]


def test_nothing_is_completed_halfway_through_an_escape(docs):
    (docs / "My\\x.txt").write_text("")  # would match a half-typed My\

    assert completions("/read My\\") == []


def test_read_completes_under_the_home_folder(docs):
    assert completions("/read ~/no") == ["tes.md"]


@pytest.mark.parametrize("text", ["/read ", "/read notes.md "])
def test_a_new_path_lists_the_working_folder(docs, text):
    assert completions(text) == [r"Job\ Hunt", r"My\ CV.pdf", "notes.md"]


def test_leading_spaces_before_read_are_ignored(docs):
    assert completions("  /read no") == ["tes.md"]


def test_only_the_text_before_the_cursor_is_completed(docs):
    document = Document("/read no ~/Job", cursor_position=len("/read no"))

    found = ReadCompleter().get_completions(document, CompleteEvent())

    assert [c.text for c in found] == ["tes.md"]


def test_the_session_completes_with_the_completer_it_is_given():
    completer = ReadCompleter()

    assert make_session(completer).completer is completer
