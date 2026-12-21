# SPDX-License-Identifier: AGPL-3.0-or-later
import asyncio
import json

from dlp_engine import RedactionSession
from dlp_gateway.streaming import (
    AnthropicStream,
    OpenAIChatStream,
    OpenAIResponsesStream,
    SSEEvent,
    StreamRestorer,
    parse_sse,
)


def session() -> RedactionSession:
    s = RedactionSession()
    s.mapping = {"[PERSONNE_1]": "Jean Mbarga", "[TELEPHONE_1]": "699123456"}
    return s


def test_restorer_holds_partial_token():
    r = StreamRestorer(session())
    out = [r.push("Appelez [PERSO"), r.push("NNE_1] au [TELE"), r.push("PHONE_1]."), r.flush()]
    assert out == ["Appelez ", "Jean Mbarga au ", "699123456.", ""]


def test_restorer_releases_ordinary_brackets():
    r = StreamRestorer(session())
    assert r.push("liste [a, b] et [") == "liste [a, b] et "
    assert r.push("note]") == "[note]"
    assert r.push("tableau [1") == "tableau [1"  # « [1 » ne peut pas commencer un jeton


def test_restorer_holds_split_variant_token():
    r = StreamRestorer(session())
    out = [r.push("Appelez le [Télé"), r.push("phone 1] demain."), r.flush()]
    assert "".join(out) == "Appelez le 699123456 demain."


def test_restorer_flush_returns_incomplete_tail():
    r = StreamRestorer(session())
    assert r.push("fin [PER") == "fin "
    assert r.flush() == "[PER"


def collect(adapter, events):
    out = []
    for ev in events:
        out.extend(adapter.process(ev))
    return out


def test_openai_chat_split_token_and_flush_on_finish():
    adapter = OpenAIChatStream(session())
    def chunk(content, finish=None):
        return SSEEvent(data=json.dumps({"id": "c1", "choices": [
            {"index": 0, "delta": {"content": content} if content is not None else {}, "finish_reason": finish}]}))
    out = collect(adapter, [chunk("Bonjour [PERS"), chunk("ONNE_1], votre num"), chunk("éro est [TELEPH"),
                            chunk(None, "stop"), SSEEvent(data="[DONE]")])
    text = "".join((e.json() or {}).get("choices", [{}])[0].get("delta", {}).get("content", "")
                   for e in out if e.data != "[DONE]")
    assert text == "Bonjour Jean Mbarga, votre numéro est [TELEPH"  # jeton jamais terminé : rendu tel quel
    assert out[-1].data == "[DONE]"


def test_anthropic_split_token_flushed_before_block_stop():
    adapter = AnthropicStream(session())
    def delta(text):
        return SSEEvent(event="content_block_delta", data=json.dumps(
            {"type": "content_block_delta", "index": 0, "delta": {"type": "text_delta", "text": text}}))
    stop = SSEEvent(event="content_block_stop", data=json.dumps({"type": "content_block_stop", "index": 0}))
    out = collect(adapter, [delta("Client : [PERSONNE"), delta("_1"), stop])
    texts = [e.json()["delta"]["text"] for e in out if e.event == "content_block_delta"]
    assert "".join(texts) == "Client : [PERSONNE_1"  # incomplet : rendu tel quel à la fin du bloc
    assert out[-1].event == "content_block_stop"

    adapter = AnthropicStream(session())
    out = collect(adapter, [delta("Client : [PERSONNE"), delta("_1]"), stop])
    assert "".join(e.json()["delta"]["text"] for e in out if e.event == "content_block_delta") == "Client : Jean Mbarga"


def test_responses_api_stream():
    adapter = OpenAIResponsesStream(session())
    def ev(kind, **kw):
        return SSEEvent(event=kind, data=json.dumps({"type": kind, "item_id": "m1", "output_index": 0,
                                                    "content_index": 0, **kw}))
    out = collect(adapter, [ev("response.output_text.delta", delta="Appeler [TELEPHONE"),
                            ev("response.output_text.delta", delta="_1]"),
                            ev("response.output_text.done", text="Appeler [TELEPHONE_1]")])
    deltas = "".join(e.json()["delta"] for e in out if e.event.endswith(".delta"))
    assert deltas == "Appeler 699123456"
    assert out[-1].json()["text"] == "Appeler 699123456"


def test_parse_sse_roundtrip():
    raw = "event: message_start\ndata: {\"a\": 1}\n\n: commentaire\ndata: [DONE]\n\n"

    async def lines():
        for line in raw.split("\n"):
            yield line

    async def run():
        return [e async for e in parse_sse(lines())]

    events = asyncio.run(run())
    assert events[0].event == "message_start" and events[0].json() == {"a": 1}
    assert events[1].data == "[DONE]" and events[1].extra == [": commentaire"]
    assert events[0].encode() == b'event: message_start\ndata: {"a": 1}\n\n'
