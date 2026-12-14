import pytest
from pydantic_ai.models.function import FunctionModel

from folio.agent import Chat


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
