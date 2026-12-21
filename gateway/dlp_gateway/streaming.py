# SPDX-License-Identifier: AGPL-3.0-or-later
"""Restauration des jetons dans les réponses en streaming (SSE).

Difficulté : un jeton peut arriver coupé entre deux fragments (« [PERSO » puis
« NNE_1] »). Chaque flux de texte garde en réserve un début de jeton incomplet
jusqu'au fragment suivant, puis le restaure en entier.
"""

from __future__ import annotations

import json
import re
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from typing import Any

from dlp_engine import RedactionSession

from .inspection import restore_json as restore_strings

# Début possible d'un jeton ou d'une variante ([Téléph, [TELEPHONE 1, [ RIB_) : gardé en réserve.
_PARTIAL_TOKEN = re.compile(r"\[\s?(?:[A-Za-zÀ-ÿ]+(?:[_\s-][A-Za-zÀ-ÿ]*)*(?:[_\s-]?\d*)?\s?)?")
MAX_TOKEN_LEN = 32


class StreamRestorer:
    def __init__(self, session: RedactionSession):
        self.session = session
        self.buffer = ""

    def push(self, chunk: str) -> str:
        self.buffer += chunk
        hold_from = len(self.buffer)
        start = self.buffer.rfind("[")
        if start != -1:
            tail = self.buffer[start:]
            if len(tail) <= MAX_TOKEN_LEN and _PARTIAL_TOKEN.fullmatch(tail):
                hold_from = start
        ready, self.buffer = self.buffer[:hold_from], self.buffer[hold_from:]
        return self.session.restore(ready)

    def flush(self) -> str:
        out, self.buffer = self.session.restore(self.buffer), ""
        return out


# ------------------------------- SSE ---------------------------------------- #

@dataclass
class SSEEvent:
    event: str | None = None
    data: str | None = None
    extra: list[str] = field(default_factory=list)  # id:, retry:, commentaires

    def json(self) -> Any:
        try:
            return json.loads(self.data) if self.data else None
        except json.JSONDecodeError:
            return None

    def with_json(self, payload: Any) -> "SSEEvent":
        return SSEEvent(event=self.event, data=json.dumps(payload, ensure_ascii=False), extra=self.extra)

    def encode(self) -> bytes:
        lines = list(self.extra)
        if self.event is not None:
            lines.append(f"event: {self.event}")
        if self.data is not None:
            lines.extend(f"data: {line}" for line in self.data.split("\n"))
        return ("\n".join(lines) + "\n\n").encode("utf-8")


async def parse_sse(lines: AsyncIterator[str]) -> AsyncIterator[SSEEvent]:
    current = SSEEvent()
    data_lines: list[str] = []
    async for raw in lines:
        line = raw.rstrip("\r")
        if line == "":
            if data_lines or current.event is not None or current.extra:
                current.data = "\n".join(data_lines) if data_lines else None
                yield current
            current, data_lines = SSEEvent(), []
            continue
        if line.startswith("data:"):
            data_lines.append(line[5:].lstrip(" ") if line[5:6] == " " else line[5:])
        elif line.startswith("event:"):
            current.event = line[6:].strip()
        else:
            current.extra.append(line)
    if data_lines or current.event is not None:
        current.data = "\n".join(data_lines) if data_lines else None
        yield current


# ------------------------- Adaptateurs par format --------------------------- #

class OpenAIChatStream:
    """Chat Completions : choices[].delta.content et delta.tool_calls[].function.arguments."""

    def __init__(self, session: RedactionSession):
        self.session = session
        self.restorers: dict[tuple, StreamRestorer] = {}
        self.last_payload: dict | None = None

    def _r(self, key: tuple) -> StreamRestorer:
        return self.restorers.setdefault(key, StreamRestorer(self.session))

    def process(self, ev: SSEEvent) -> list[SSEEvent]:
        if ev.data is not None and ev.data.strip() == "[DONE]":
            return [*self._flush_all(), ev]
        payload = ev.json()
        if not isinstance(payload, dict):
            return [ev]
        self.last_payload = payload
        for choice in payload.get("choices") or []:
            idx = choice.get("index", 0)
            delta = choice.get("delta") or {}
            if isinstance(delta.get("content"), str):
                delta["content"] = self._r(("content", idx)).push(delta["content"])
            for call in delta.get("tool_calls") or []:
                fn = call.get("function") or {}
                if isinstance(fn.get("arguments"), str):
                    fn["arguments"] = self._r(("tool", idx, call.get("index", 0))).push(fn["arguments"])
            if choice.get("finish_reason"):
                self._flush_choice(idx, choice)
        return [ev.with_json(payload)]

    def _flush_choice(self, idx: int, choice: dict) -> None:
        delta = choice.setdefault("delta", {})
        for key, restorer in list(self.restorers.items()):
            if key[1] != idx or not restorer.buffer:
                continue
            rest = restorer.flush()
            if key[0] == "content":
                delta["content"] = (delta.get("content") or "") + rest
            else:
                delta.setdefault("tool_calls", []).append({"index": key[2], "function": {"arguments": rest}})

    def _flush_all(self) -> list[SSEEvent]:
        pending = {k: r for k, r in self.restorers.items() if r.buffer}
        if not pending or self.last_payload is None:
            return []
        choices: dict[int, dict] = {}
        for key, restorer in pending.items():
            choice = choices.setdefault(key[1], {"index": key[1], "delta": {}, "finish_reason": None})
            rest = restorer.flush()
            if key[0] == "content":
                choice["delta"]["content"] = choice["delta"].get("content", "") + rest
            else:
                choice["delta"].setdefault("tool_calls", []).append({"index": key[2], "function": {"arguments": rest}})
        synthetic = {k: v for k, v in self.last_payload.items() if k not in ("choices", "usage")}
        synthetic["choices"] = list(choices.values())
        return [SSEEvent(data=json.dumps(synthetic, ensure_ascii=False))]


class AnthropicStream:
    """Messages API : content_block_delta (text_delta / input_json_delta)."""

    FIELDS = {"text_delta": "text", "input_json_delta": "partial_json", "thinking_delta": "thinking"}

    def __init__(self, session: RedactionSession):
        self.session = session
        self.restorers: dict[int, tuple[str, StreamRestorer]] = {}

    def process(self, ev: SSEEvent) -> list[SSEEvent]:
        payload = ev.json()
        if not isinstance(payload, dict):
            return [ev]
        kind = payload.get("type")
        if kind == "content_block_delta":
            delta = payload.get("delta") or {}
            field_name = self.FIELDS.get(delta.get("type", ""))
            if field_name and isinstance(delta.get(field_name), str):
                idx = payload.get("index", 0)
                _, restorer = self.restorers.setdefault(idx, (delta["type"], StreamRestorer(self.session)))
                delta[field_name] = restorer.push(delta[field_name])
            return [ev.with_json(payload)]
        if kind == "content_block_stop":
            out = self._flush(payload.get("index", 0))
            return [*out, ev]
        if kind == "message_stop":
            out = []
            for idx in list(self.restorers):
                out.extend(self._flush(idx))
            return [*out, ev]
        return [ev.with_json(restore_strings(payload, self.session))]

    def _flush(self, idx: int) -> list[SSEEvent]:
        entry = self.restorers.pop(idx, None)
        if entry is None or not entry[1].buffer:
            return []
        delta_type, restorer = entry
        payload = {"type": "content_block_delta", "index": idx,
                   "delta": {"type": delta_type, self.FIELDS[delta_type]: restorer.flush()}}
        return [SSEEvent(event="content_block_delta", data=json.dumps(payload, ensure_ascii=False))]


class OpenAIResponsesStream:
    """Responses API : événements « *.delta » (champ delta) terminés par « *.done »."""

    def __init__(self, session: RedactionSession):
        self.session = session
        self.restorers: dict[tuple, StreamRestorer] = {}

    @staticmethod
    def _key(payload: dict) -> tuple:
        base = payload.get("type", "").rsplit(".", 1)[0]
        return base, payload.get("item_id"), payload.get("output_index"), payload.get("content_index")

    def process(self, ev: SSEEvent) -> list[SSEEvent]:
        payload = ev.json()
        if not isinstance(payload, dict):
            return [ev]
        kind = payload.get("type", "")
        if kind.endswith(".delta") and isinstance(payload.get("delta"), str):
            restorer = self.restorers.setdefault(self._key(payload), StreamRestorer(self.session))
            payload["delta"] = restorer.push(payload["delta"])
            return [ev.with_json(payload)]
        out: list[SSEEvent] = []
        if kind.endswith(".done"):
            restorer = self.restorers.pop(self._key(payload), None)
            if restorer is not None and restorer.buffer:
                base, item_id, output_index, content_index = self._key(payload)
                synthetic = {"type": f"{base}.delta", "item_id": item_id, "output_index": output_index,
                             "content_index": content_index, "delta": restorer.flush()}
                out.append(SSEEvent(event=f"{base}.delta", data=json.dumps(synthetic, ensure_ascii=False)))
        out.append(ev.with_json(restore_strings(payload, self.session)))
        return out

