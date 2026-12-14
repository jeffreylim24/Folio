"""The chat core. The only module that imports pydantic_ai."""

from collections.abc import Iterator

from pydantic_ai.direct import model_request_stream_sync
from pydantic_ai.exceptions import ModelAPIError, UserError
from pydantic_ai.messages import (
    ModelMessage,
    ModelRequest,
    ModelResponse,
    ModelResponseStreamEvent,
    PartDeltaEvent,
    PartStartEvent,
    TextPart,
    TextPartDelta,
)
from pydantic_ai.models import Model, infer_model

DEFAULT_MODEL = "anthropic:claude-sonnet-5-5"


class ChatError(Exception):
    """The chat could not start or a turn could not be completed.

    Callers catch this instead of pydantic_ai's errors, so they never
    need to import pydantic_ai.
    """


class Chat:
    """An ongoing conversation with a model."""

    def __init__(self, model: Model | str = DEFAULT_MODEL) -> None:
        try:
            # Resolving the model now means a missing API key fails at
            # startup, not on the first message.
            self._model = infer_model(model)
        except UserError as e:
            raise ChatError(str(e)) from e
        self._history: list[ModelMessage] = []

    def send(self, text: str) -> Iterator[str]:
        """Send a user message and yield the reply as it streams in.

        If the caller interrupts the reply (Ctrl-C, or stops reading),
        the text already shown stays in the history as an interrupted
        response. On any other failure the whole turn is dropped.
        """
        turn_start = len(self._history)
        self._history.append(ModelRequest.user_text_prompt(text))
        shown: list[str] = []
        try:
            with model_request_stream_sync(self._model, self._history) as stream:
                for event in stream:
                    chunk = _text_in(event)
                    if chunk:
                        shown.append(chunk)
                        yield chunk
                # The response is only readable while the stream is open.
                self._history.append(stream.response)
        except (KeyboardInterrupt, GeneratorExit):
            # Keep what the user saw, so a follow-up like "make it shorter"
            # makes sense. The stream is closed, so build the response from
            # the chunks.
            del self._history[turn_start + 1 :]
            if shown:
                self._history.append(
                    ModelResponse(parts=[TextPart("".join(shown))], state="interrupted")
                )
            else:
                del self._history[turn_start:]
            raise
        except BaseException as e:
            # Drop the whole turn so the history never ends on an
            # unanswered message.
            del self._history[turn_start:]
            if isinstance(e, ModelAPIError):
                raise ChatError(f"{type(e).__name__}: {e}") from e
            raise


def _text_in(event: ModelResponseStreamEvent) -> str | None:
    """The new reply text a stream event carries, if any."""
    # The first chunk of text arrives with the part itself; later chunks
    # arrive as deltas.
    if isinstance(event, PartStartEvent) and isinstance(event.part, TextPart):
        return event.part.content
    if isinstance(event, PartDeltaEvent) and isinstance(event.delta, TextPartDelta):
        return event.delta.content_delta
    return None
