import logging
import re
import sys
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv
from prompt_toolkit import PromptSession
from prompt_toolkit.completion import (
    CompleteEvent,
    Completer,
    Completion,
    PathCompleter,
)
from prompt_toolkit.document import Document
from prompt_toolkit.key_binding import KeyBindings, KeyPressEvent

from folio.agent import Chat, ChatError
from folio.kb import FolioState, create_folio, folio_home, folio_state, kb_path
from folio.sources import Attachment, SourceError, read_files, with_files, words

YES = ("y", "yes")
NO = ("n", "no")
# A value set in the shell wins over .env, so point at both.
SET_FOLIO_PARENT = "Set FOLIO_PARENT in .env or your shell"


@dataclass(frozen=True)
class Say:
    """A chat message for the model."""

    text: str


@dataclass(frozen=True)
class Read:
    """/read: the rest of the line, naming the files to read."""

    paths: str


@dataclass(frozen=True)
class Invalid:
    """A line folio refuses, with the message to show instead."""

    message: str


Line = Say | Read | Invalid

READ_USAGE = "to read a file, use /read <path>"


def parse_line(line: str) -> Line:
    """What a line typed at the prompt means. A line whose first word
    starts with / is a command, never chat."""
    if not line.lstrip().startswith("/"):
        return Say(line)
    command, *rest = line.split(maxsplit=1)
    if command != "/read":
        return Invalid(f"unknown command {command}; {READ_USAGE}")
    paths = words(rest[0]) if rest else []
    if not paths or "" in paths:  # also '' or a lone backslash
        return Invalid(f"/read needs a path; {READ_USAGE}")
    return Read(rest[0])


def hold_files(paths: str, waiting: list[Attachment]) -> None:
    """Read the files named in paths and add them to waiting, saying so for
    each. If any can't be read, show why and add none of them. Then list
    everything waiting, so earlier /reads aren't forgotten."""
    try:
        files = read_files(paths)
    except SourceError as e:
        print(f"[error] {e}")
    else:
        waiting += files
        for f in files:
            print(f"Read {f.name} ({len(f.text):,} characters).")
    if waiting:
        names = ", ".join(f.name for f in waiting)
        print(f"Waiting for your next message: {names}")


def send_message(chat: Chat, message: str, waiting: list[Attachment]) -> None:
    """Send the message with the waiting files and print the reply as it
    streams in. The files go with this turn unless it fails: a failed turn
    isn't kept in the history, so they wait for the next message."""
    try:
        for chunk in chat.send(with_files(message, waiting)):
            print(chunk, end="", flush=True)
        waiting.clear()
    except KeyboardInterrupt:
        waiting.clear()
        print("\n[interrupted]", end="")  # Ctrl-C stops the reply
    except ChatError as e:
        print(f"\n[error] {e}", end="")
    print("\n")


# A /read line up to the cursor: /read, then paths made of escaped or
# non-space characters, ending in the path being typed (empty after a space).
# A trailing lone backslash doesn't match: the escape isn't finished.
_READ_LINE = re.compile(
    r"\s*/read(?:\s+(?:\\.|[^\s\\])+)*\s+(?P<word>(?:\\.|[^\s\\])*)"
)


class ReadCompleter(Completer):
    """Completes file paths after /read, written the way /read reads them:
    ~ expanded, spaces escaped with a backslash. Completes nothing else."""

    def __init__(self) -> None:
        self._paths = PathCompleter(expanduser=True)

    def get_completions(
        self, document: Document, complete_event: CompleteEvent
    ) -> Iterable[Completion]:
        line = _READ_LINE.fullmatch(document.text_before_cursor)
        if line is None:
            return
        # PathCompleter reads its whole document as one plain path.
        word = re.sub(r"\\(.)", r"\1", line["word"])
        for c in self._paths.get_completions(Document(word), complete_event):
            yield Completion(
                re.sub(r"([\s\\])", r"\\\1", c.text),
                start_position=c.start_position,
                display=c.display,
            )


def confirm(question: str) -> bool:
    """Ask a yes/no question until the answer is y, yes, n or no (any case,
    surrounding spaces ignored). Ctrl-C and Ctrl-D mean no."""
    while True:
        try:
            reply = input(f"{question} [y/n] ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            print()  # so the shell prompt starts on a new line
            return False
        if reply in YES:
            return True
        if reply in NO:
            return False
        print("Please answer y or n.")


def setup_kb() -> Path:
    """Find the Folio folder and the KB inside it, creating them if the
    user agrees. Exits if they decline, if the folder is not Folio's, if
    folio can't look in or create it, or if FOLIO_PARENT is unusable."""
    try:
        home = folio_home()
    except ValueError as e:
        sys.exit(f"folio: {e}.")
    try:
        state = folio_state(home)
    except OSError as e:
        sys.exit(
            f"folio: can't look in {home}: {e.strerror}. Check its"
            f" permissions. {SET_FOLIO_PARENT} to use another folder."
        )
    match state:
        case FolioState.READY:
            pass
        case FolioState.MISSING:
            if not confirm(f"Create Folio at {home}?"):
                sys.exit(0)
            try:
                create_folio(home)
            except OSError as e:
                sys.exit(
                    f"folio: can't create {home}: {e.strerror}."
                    f" {SET_FOLIO_PARENT} to a folder you can write to."
                )
        case FolioState.NOT_FOLIO:
            sys.exit(
                f"folio: {home} already exists and is not a Folio folder"
                f" (no kb/.folio/ inside). {SET_FOLIO_PARENT} to another"
                " folder; folio creates Folio/ inside it."
            )
    kb = kb_path()
    print(f"Knowledge base: {kb}")
    return kb


def make_session(completer: Completer) -> PromptSession[str]:
    """A prompt where Enter sends and these keys insert a newline, in any
    terminal without setup: \\ then Enter, Ctrl+J, Esc then Enter. Tab
    and typing offer the completer's suggestions.

    Shift+Enter sends the same byte as Enter in most terminals, so it
    cannot be told apart without terminal configuration.
    """
    bindings = KeyBindings()

    @bindings.add("enter")
    def _send_or_continue(event: KeyPressEvent) -> None:
        buffer = event.current_buffer
        if buffer.document.text_before_cursor.endswith("\\"):
            buffer.delete_before_cursor(1)
            buffer.insert_text("\n")
        else:
            buffer.validate_and_handle()

    @bindings.add("c-j")
    @bindings.add("escape", "enter")
    def _newline(event: KeyPressEvent) -> None:
        event.current_buffer.insert_text("\n")

    # multiline lets the buffer hold and edit several lines; the bindings
    # above restore Enter as send.
    return PromptSession(
        multiline=True,
        key_bindings=bindings,
        prompt_continuation="  ",
        completer=completer,
    )


def main() -> None:
    # Finds .env by walking up from this file, so the repo's .env is used
    # wherever folio is run from. Variables already set are not replaced.
    load_dotenv()
    # pypdf logs harmless warnings about malformed PDFs ("Ignoring wrong
    # pointing object") to stderr; show only real errors.
    logging.getLogger("pypdf").setLevel(logging.ERROR)

    setup_kb()

    try:
        chat = Chat()
    except ChatError as e:
        sys.exit(f"folio: {e}")

    session = make_session(ReadCompleter())
    waiting: list[Attachment] = []  # files from /read, sent with the next message

    while True:
        try:
            text = session.prompt("> ")
        except KeyboardInterrupt:
            continue  # Ctrl-C drops the current line
        except EOFError:
            break  # Ctrl-D quits

        if not text.strip():
            continue

        match parse_line(text):
            case Invalid(message):
                print(f"[error] {message}\n")
            case Read(paths):
                hold_files(paths, waiting)
                print()
            case Say(message):
                send_message(chat, message, waiting)
