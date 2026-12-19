"""The chat core. The only module that imports pydantic_ai."""

import os
from collections.abc import Iterator

from pydantic_ai.direct import model_request_stream_sync
from pydantic_ai.exceptions import (
    ModelAPIError,
    ModelAuthenticationError,
    ModelConnectionError,
    ModelContextWindowExceededError,
    ModelQuotaExceededError,
    ModelRateLimitError,
    ModelUnavailableError,
    UserError,
)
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

# Haiku for now: manual runs don't need Sonnet, and Haiku is cheaper. Back
# to anthropic:claude-sonnet-5-5 when the ingest needs the model to do
# real work.
DEFAULT_MODEL = "anthropic:claude-haiku-5-5"

# What to tell the user for each kind of failed request. The first
# matching type wins; anything unlisted falls back to the raw message.
_FRIENDLY_ERRORS: list[tuple[type[ModelAPIError], str]] = [
    (
        ModelAuthenticationError,
        "Anthropic rejected the API key. Check ANTHROPIC_API_KEY.",
    ),
    (
        ModelQuotaExceededError,
        "Your Anthropic account is out of credits or quota."
        " Check billing in the Anthropic Console.",
    ),
    (
        ModelRateLimitError,
        "Rate limited by Anthropic. Wait a moment and try again.",
    ),
    (
        ModelUnavailableError,
        "Anthropic is temporarily unavailable. Try again shortly.",
    ),
    (
        ModelConnectionError,
        "Couldn't reach Anthropic. Check your internet connection.",
    ),
    (
        ModelContextWindowExceededError,
        "The conversation is too long for the model. Restart folio to begin a new one.",
    ),
]


class ChatError(Exception):
    """The chat could not start or a turn could not be completed.

    Callers catch this instead of pydantic_ai's errors, so they never
    need to import pydantic_ai.
    """


class Chat:
    """An ongoing conversation with a model."""

    def __init__(self, model: Model | str = DEFAULT_MODEL) -> None:
        # pydantic_ai reports a missing key as a generic UserError, so check
        # for it here to give a clear message.
        is_anthropic = isinstance(model, str) and model.startswith("anthropic:")
        if is_anthropic and not os.environ.get("ANTHROPIC_API_KEY"):
            raise ChatError(
                "No Anthropic API key found."
                " Set ANTHROPIC_API_KEY in .env or your shell."
            )
        try:
            # Resolving the model now means setup problems fail at
            # startup, not on the first message.
            self._model = infer_model(model)
        except UserError as e:
            raise ChatError(str(e)) from e
        self._history: list[ModelMessage] = []

    def send(self, text: str) -> Iterator[str]:
        """Send a user message and yield the reply as it streams in.

        The turn is added to the history only when it ends, so a failed
        turn is simply never added. If the caller interrupts the reply
        (Ctrl-C, or stops reading), the text already shown is kept as an
        interrupted response.
        """
        request = ModelRequest.user_text_prompt(text)
        shown: list[str] = []
        try:
            messages = [*self._history, request]
            with model_request_stream_sync(self._model, messages) as stream:
                for event in stream:
                    chunk = _text_in(event)
                    if chunk:
                        shown.append(chunk)
                        yield chunk
                # The response is only readable while the stream is open.
                response = stream.response
        except (KeyboardInterrupt, GeneratorExit):
            # Keep what the user saw, so a follow-up like "make it shorter"
            # makes sense. The stream is closed, so build the response from
            # the chunks. Whitespace alone is dropped: Anthropic rejects a
            # whitespace-only message, which would fail every later turn.
            shown_text = "".join(shown)
            if shown_text.strip():
                partial = ModelResponse(
                    parts=[TextPart(shown_text)], state="interrupted"
                )
                self._history += [request, partial]
            raise
        except ModelAPIError as e:
            raise ChatError(_friendly(e)) from e
        self._history += [request, response]


def _friendly(error: ModelAPIError) -> str:
    """A message for the user about a failed model request."""
    for error_type, message in _FRIENDLY_ERRORS:
        if isinstance(error, error_type):
            return message
    return f"The model request failed: {error}"


def _text_in(event: ModelResponseStreamEvent) -> str | None:
    """The new reply text a stream event carries, if any."""
    # The first chunk of text arrives with the part itself; later chunks
    # arrive as deltas.
    if isinstance(event, PartStartEvent) and isinstance(event.part, TextPart):
        return event.part.content
    if isinstance(event, PartDeltaEvent) and isinstance(event.delta, TextPartDelta):
        return event.delta.content_delta
    return None
