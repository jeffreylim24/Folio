import pytest
from pydantic_ai.exceptions import (
    ModelAPIError,
    ModelAuthenticationError,
    ModelConnectionError,
    ModelContextWindowExceededError,
    ModelOverloadedError,
    ModelQuotaExceededError,
    ModelRateLimitError,
)
from pydantic_ai.messages import ModelResponse
from pydantic_ai.models.function import FunctionModel

from folio.agent import Chat, ChatError


def fake_model(*chunks: str) -> tuple[FunctionModel, list[int]]:
    """A model that streams the given chunks and records how many
    messages each request carried."""
    message_counts: list[int] = []

    async def stream(messages, info):
        message_counts.append(len(messages))
        for chunk in chunks:
            yield chunk

    return FunctionModel(stream_function=stream), message_counts


def test_send_streams_the_whole_reply():
    model, _ = fake_model("Hel", "lo ", "there")
    chat = Chat(model)

    assert "".join(chat.send("hi")) == "Hello there"


def test_each_request_carries_the_earlier_turns():
    model, message_counts = fake_model("ok")
    chat = Chat(model)

    list(chat.send("first"))
    list(chat.send("second"))

    # first: [request]; second: [request, response, request]
    assert message_counts == [1, 3]


def test_reply_left_open_does_not_corrupt_later_turns():
    requests = []

    async def stream(messages, info):
        requests.append(
            [
                m.text if isinstance(m, ModelResponse) else m.parts[0].content
                for m in messages
            ]
        )
        yield "reply"

    chat = Chat(FunctionModel(stream_function=stream))

    first = chat.send("one")
    next(first)  # "one" is mid-reply
    "".join(chat.send("two"))
    first.close()
    list(chat.send("three"))

    # "two" went out without the unanswered "one" in front of it...
    assert requests[1] == ["two"]
    # ...and closing "one" later did not wipe out the "two" turn.
    assert requests[-1][:2] == ["two", "reply"]


def test_failed_turn_is_dropped_from_history():
    calls = 0

    async def fails_once(messages, info):
        nonlocal calls
        calls += 1
        if calls == 1:
            raise RuntimeError("connection lost")
        assert len(messages) == 1  # the failed turn left nothing behind
        yield "ok"

    chat = Chat(FunctionModel(stream_function=fails_once))

    with pytest.raises(RuntimeError):
        list(chat.send("first"))

    assert "".join(chat.send("again")) == "ok"


def test_missing_api_key_fails_at_startup(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)

    with pytest.raises(ChatError, match="No Anthropic API key found"):
        Chat("anthropic:claude-sonnet-5-5")


def test_unknown_model_fails_at_startup():
    with pytest.raises(ChatError, match="Unknown model"):
        Chat("nope:model")


def test_api_error_becomes_chat_error_and_drops_the_turn():
    calls = 0

    async def fails_once(messages, info):
        nonlocal calls
        calls += 1
        if calls == 1:
            raise ModelAPIError(model_name="fake", message="Connection error.")
        assert len(messages) == 1  # the failed turn left nothing behind
        yield "ok"

    chat = Chat(FunctionModel(stream_function=fails_once))

    with pytest.raises(ChatError, match="request failed: Connection error"):
        list(chat.send("first"))

    assert "".join(chat.send("again")) == "ok"


def test_interrupted_reply_keeps_what_was_shown():
    requests = []

    async def stream(messages, info):
        requests.append(list(messages))
        for chunk in ("Once ", "upon ", "a time"):
            yield chunk

    chat = Chat(FunctionModel(stream_function=stream))

    reply = chat.send("tell me a story")
    next(reply)
    next(reply)
    reply.close()  # stop reading, as Ctrl-C does
    list(chat.send("what happened to the story?"))

    question, partial, follow_up = requests[-1]
    assert isinstance(partial, ModelResponse)
    assert partial.state == "interrupted"
    assert partial.text == "Once upon "


@pytest.mark.parametrize(
    ("error_type", "message"),
    [
        (ModelAuthenticationError, "rejected the API key"),
        (ModelQuotaExceededError, "out of credits"),
        (ModelRateLimitError, "Rate limited"),
        (ModelOverloadedError, "temporarily unavailable"),
        (ModelConnectionError, "Couldn't reach Anthropic"),
        (ModelContextWindowExceededError, "conversation is too long"),
    ],
)
def test_api_errors_get_friendly_messages(error_type, message):
    async def fails(messages, info):
        raise error_type(model_name="fake", message="raw provider text")
        yield  # makes this an async generator

    chat = Chat(FunctionModel(stream_function=fails))

    with pytest.raises(ChatError, match=message):
        list(chat.send("hi"))


def test_ctrl_c_mid_reply_keeps_what_was_shown():
    requests = []

    async def stream(messages, info):
        requests.append(list(messages))
        if len(requests) == 1:
            yield "Once "
            raise KeyboardInterrupt  # what Ctrl-C raises mid-stream
        yield "ok"

    chat = Chat(FunctionModel(stream_function=stream))

    with pytest.raises(KeyboardInterrupt):
        list(chat.send("tell me a story"))
    list(chat.send("what happened to the story?"))

    question, partial, follow_up = requests[-1]
    assert isinstance(partial, ModelResponse)
    assert partial.state == "interrupted"
    assert partial.text == "Once "


def test_ctrl_c_before_any_text_drops_the_turn():
    message_counts = []

    async def stream(messages, info):
        message_counts.append(len(messages))
        if len(message_counts) == 1:
            raise KeyboardInterrupt
        yield "ok"

    chat = Chat(FunctionModel(stream_function=stream))

    with pytest.raises(KeyboardInterrupt):
        list(chat.send("first"))
    list(chat.send("again"))

    assert message_counts == [1, 1]  # nothing of "first" was kept


def test_ctrl_c_after_only_whitespace_drops_the_turn():
    message_counts = []

    async def stream(messages, info):
        message_counts.append(len(messages))
        if len(message_counts) == 1:
            yield "\n\n"
            raise KeyboardInterrupt
        yield "ok"

    chat = Chat(FunctionModel(stream_function=stream))

    with pytest.raises(KeyboardInterrupt):
        list(chat.send("first"))
    list(chat.send("again"))

    # Anthropic rejects a whitespace-only message (400), so keeping it
    # would fail every later turn.
    assert message_counts == [1, 1]
