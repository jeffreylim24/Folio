import sys
from pathlib import Path

from dotenv import load_dotenv
from prompt_toolkit import PromptSession
from prompt_toolkit.key_binding import KeyBindings, KeyPressEvent

from folio.agent import Chat, ChatError
from folio.kb import FolioState, create_folio, folio_home, folio_state, kb_path

YES = ("y", "yes")
NO = ("n", "no")
# A value set in the shell wins over .env, so point at both.
SET_FOLIO_PARENT = "Set FOLIO_PARENT in .env or your shell"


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


def make_session() -> PromptSession[str]:
    """A prompt where Enter sends and these keys insert a newline, in any
    terminal without setup: \\ then Enter, Ctrl+J, Esc then Enter.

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
        multiline=True, key_bindings=bindings, prompt_continuation="  "
    )


def main() -> None:
    # Finds .env by walking up from this file, so the repo's .env is used
    # wherever folio is run from. Variables already set are not replaced.
    load_dotenv()

    setup_kb()

    try:
        chat = Chat()
    except ChatError as e:
        sys.exit(f"folio: {e}")

    session = make_session()

    while True:
        try:
            text = session.prompt("> ")
        except KeyboardInterrupt:
            continue  # Ctrl-C drops the current line
        except EOFError:
            break  # Ctrl-D quits

        if not text.strip():
            continue

        try:
            for chunk in chat.send(text):
                print(chunk, end="", flush=True)
        except KeyboardInterrupt:
            print("\n[interrupted]", end="")  # Ctrl-C stops the reply
        except ChatError as e:
            print(f"\n[error] {e}", end="")
        print("\n")
