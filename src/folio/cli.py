import sys

from dotenv import load_dotenv
from prompt_toolkit import PromptSession

from folio.agent import Chat, ChatError


def main() -> None:
    # Finds .env by walking up from this file, so the repo's .env is used
    # wherever folio is run from. Variables already set are not replaced.
    load_dotenv()

    try:
        chat = Chat()
    except ChatError as e:
        sys.exit(f"folio: {e}")

    session = PromptSession()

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
