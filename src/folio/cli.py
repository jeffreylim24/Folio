import sys

from dotenv import load_dotenv
from prompt_toolkit import PromptSession
from prompt_toolkit.key_binding import KeyBindings, KeyPressEvent

from folio.agent import Chat, ChatError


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
