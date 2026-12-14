from prompt_toolkit import PromptSession


def main() -> None:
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

        print(text)
