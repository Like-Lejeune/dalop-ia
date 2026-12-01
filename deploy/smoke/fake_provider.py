# SPDX-License-Identifier: AGPL-3.0-or-later
"""Fournisseur d'IA simulé pour les tests locaux : aucune clé, aucun coût, aucun appel externe.

Imite les formats OpenAI (Chat Completions) et Anthropic (Messages), avec ou sans
streaming. Il répond « Reçu : <dernier message> » en découpant le streaming en petits
morceaux, pour vérifier que la passerelle restaure bien les jetons coupés.

Endpoints de contrôle (pour les tests de fumée) :
  GET  /_received  -> corps des requêtes reçues (ce que le fournisseur a VRAIMENT vu)
  POST /_reset     -> vide l'historique
"""

from __future__ import annotations

import json
import time

from fastapi import FastAPI, Request
from fastapi.responses import StreamingResponse

app = FastAPI(title="Fournisseur IA simulé")
RECEIVED: list[dict] = []


def _last_user_text(body: dict) -> str:
    content = body.get("messages", [{}])[-1].get("content", "")
    if isinstance(content, list):
        content = "".join(part.get("text", "") for part in content if isinstance(part, dict))
    return str(content)


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "service": "fake-provider"}


@app.get("/_received")
def received() -> list[dict]:
    return RECEIVED


@app.post("/_reset")
def reset() -> dict:
    RECEIVED.clear()
    return {"status": "ok"}


@app.get("/v1/models")
def models() -> dict:
    return {"object": "list", "data": [{"id": "fake-model", "object": "model"}]}


@app.post("/v1/chat/completions")
async def chat_completions(request: Request):
    body = await request.json()
    RECEIVED.append(body)
    reply = "Reçu : " + _last_user_text(body)
    model = body.get("model", "fake-model")
    if not body.get("stream"):
        return {
            "id": "chatcmpl-fake", "object": "chat.completion", "created": int(time.time()), "model": model,
            "choices": [{"index": 0, "message": {"role": "assistant", "content": reply}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2},
        }

    def stream():
        base = {"id": "chatcmpl-fake", "object": "chat.completion.chunk", "created": int(time.time()), "model": model}
        for i in range(0, len(reply), 5):
            chunk = {**base, "choices": [{"index": 0, "delta": {"content": reply[i : i + 5]}, "finish_reason": None}]}
            yield f"data: {json.dumps(chunk)}\n\n"
        yield f"data: {json.dumps({**base, 'choices': [{'index': 0, 'delta': {}, 'finish_reason': 'stop'}]})}\n\n"
        yield "data: [DONE]\n\n"

    return StreamingResponse(stream(), media_type="text/event-stream")


@app.post("/v1/messages")
async def messages(request: Request):
    body = await request.json()
    RECEIVED.append(body)
    reply = "Reçu : " + _last_user_text(body)
    message = {
        "id": "msg_fake", "type": "message", "role": "assistant", "model": body.get("model", "fake-model"),
        "stop_reason": "end_turn", "stop_sequence": None, "usage": {"input_tokens": 1, "output_tokens": 1},
    }
    if not body.get("stream"):
        return {**message, "content": [{"type": "text", "text": reply}]}

    def event(name: str, data: dict) -> str:
        return f"event: {name}\ndata: {json.dumps(data)}\n\n"

    def stream():
        yield event("message_start", {"type": "message_start", "message": {**message, "content": [], "stop_reason": None}})
        yield event("content_block_start", {"type": "content_block_start", "index": 0,
                                            "content_block": {"type": "text", "text": ""}})
        for i in range(0, len(reply), 4):
            yield event("content_block_delta", {"type": "content_block_delta", "index": 0,
                                                "delta": {"type": "text_delta", "text": reply[i : i + 4]}})
        yield event("content_block_stop", {"type": "content_block_stop", "index": 0})
        yield event("message_delta", {"type": "message_delta", "delta": {"stop_reason": "end_turn", "stop_sequence": None},
                                      "usage": {"output_tokens": 5}})
        yield event("message_stop", {"type": "message_stop"})

    return StreamingResponse(stream(), media_type="text/event-stream")
