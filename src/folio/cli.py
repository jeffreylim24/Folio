import sys
from pathlib import Path

from dotenv import load_dotenv
from prompt_toolkit import PromptSession
from prompt_toolkit.key_binding import KeyBindings, KeyPressEvent

from folio.agent import Chat, ChatError
from folio.kb import FolioState, create_folio, folio_home, folio_state, kb_path


def confirm(question: str) -> bool:
    """Ask a yes/no question where Enter means yes. Any other answer than
    y or yes, Ctrl-C and Ctrl-D all mean no."""
    try:
        reply = input(question)
    except (EOFError, KeyboardInterrupt):
        print()  # so the shell prompt starts on a new line
        return False
    return reply.strip().lower() in ("", "y", "yes")


def setup_kb() -> Path:
    """Find the Folio folder and the KB inside it, creating them if the
    user agrees. Exits if they decline or if the folder is not Folio's."""
    home = folio_home()
    match folio_state(home):
        case FolioState.READY:
            pass
        case FolioState.MISSING:
            if not confirm(f"Create Folio at {home}? [Y/n] "):
                sys.exit(0)
            create_folio(home)
        case FolioState.NOT_FOLIO:
            sys.exit(
                f"folio: {home} already exists and is not a Folio folder"
                " (no kb/.folio/ inside). Set FOLIO_PARENT in .env to another"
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
