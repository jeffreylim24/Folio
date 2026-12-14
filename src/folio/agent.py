"""The chat core. The only module that imports pydantic_ai."""

from collections.abc import Iterator

from pydantic_ai.direct import model_request_stream_sync
from pydantic_ai.messages import (
    ModelMessage,
    ModelRequest,
    PartDeltaEvent,
    PartStartEvent,
    TextPart,
    TextPartDelta,
)
from pydantic_ai.models import Model

DEFAULT_MODEL = "anthropic:claude-sonnet-5-5"


class Chat:
    """An ongoing conversation with a model."""

    def __init__(self, model: Model | str = DEFAULT_MODEL) -> None:
        self._model = model
        self._history: list[ModelMessage] = []

    def send(self, text: str) -> Iterator[str]:
        """Send a user message and yield the reply as it streams in."""
        turn_start = len(self._history)
        self._history.append(ModelRequest.user_text_prompt(text))
        try:
            with model_request_stream_sync(self._model, self._history) as stream:
                for event in stream:
                    # The first chunk of text arrives with the part itself;
                    # later chunks arrive as deltas.
                    if isinstance(event, PartStartEvent) and isinstance(
                        event.part, TextPart
                    ):
                        yield event.part.content
                    elif isinstance(event, PartDeltaEvent) and isinstance(
                        event.delta, TextPartDelta
                    ):
                        yield event.delta.content_delta
                # The response is only readable while the stream is open.
                self._history.append(stream.response)
        except BaseException:
            # Drop the whole turn so the history never ends on an
            # unanswered message.
            del self._history[turn_start:]
            raise
