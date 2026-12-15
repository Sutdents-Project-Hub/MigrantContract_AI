"""Single in-memory OpenAI session for the loopback desktop application."""

import asyncio
import json
import re
import secrets

from fastapi import Request
from starlette.requests import ClientDisconnect

from .providers import OpenAIProvider, ProviderConfig

DESKTOP_MODELS = ("gpt-5.4-mini", "gpt-5.4", "gpt-6.2-sol")
SESSION_PATH = "/api/v1/desktop-session"


def _same_origin(request: Request) -> bool:
    hosts = request.headers.getlist("host")
    if len(hosts) != 1 or request.scope["scheme"] != "http":
        return False
    match = re.fullmatch(r"127\.0\.0\.1:([1-9][0-9]{0,4})", hosts[0])
    return (
        match is not None
        and int(match[1]) <= 65535
        and request.headers.getlist("origin") == [f"http://{hosts[0]}"]
    )


async def _read_body(request: Request, limit: int) -> bytes | None:
    body = bytearray()
    try:
        async with asyncio.timeout(10):
            async for chunk in request.stream():
                if len(body) + len(chunk) > limit:
                    return None
                body.extend(chunk)
    except (TimeoutError, ClientDisconnect):
        return None
    return bytes(body)


def _unique_fields(pairs: list[tuple[str, object]]) -> dict[str, object]:
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError("Duplicate field")
    return fields


class DesktopSession:
    def __init__(self) -> None:
        self._current: tuple[str, OpenAIProvider] | None = None

    async def configure(self, request: Request) -> dict[str, str] | None:
        # Keep credentials out of OpenAPI, model validation and error details.
        types = request.headers.getlist("content-type")
        if (
            not _same_origin(request)
            or request.scope["query_string"]
            or len(types) != 1
            or types[0].partition(";")[0].strip().lower() != "application/json"
        ):
            return None
        raw = await _read_body(request, 4096)
        if not raw:
            return None
        try:
            data = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_fields)
        except (ValueError, RecursionError):
            return None
        if not isinstance(data, dict) or data.keys() != {"api_key", "model"}:
            return None
        key, model = data["api_key"], data["model"]
        if (
            not isinstance(key, str)
            or not re.fullmatch(r"sk-[A-Za-z0-9_-]{17,509}", key)
            or model not in DESKTOP_MODELS
        ):
            return None
        provider = OpenAIProvider(
            ProviderConfig(
                provider="openai",
                model=model,
                timeout_seconds=100,
                reasoning_effort="medium",
            ),
            api_key=key,
        )
        token = secrets.token_urlsafe(32)
        self._current = (token, provider)
        return {"token": token, "model": model}

    def resolve(self, request: Request) -> OpenAIProvider | None:
        current = self._current
        tokens = request.headers.getlist("x-migrant-session")
        if (
            current is None
            or not _same_origin(request)
            or len(tokens) != 1
            or not tokens[0].isascii()
            or not secrets.compare_digest(tokens[0], current[0])
        ):
            return None
        return current[1]

    async def revoke(self, request: Request) -> bool:
        if request.scope["query_string"] or await _read_body(request, 0) != b"":
            return False
        # Check after reading so a slow DELETE cannot revoke a replacement.
        if self.resolve(request) is None:
            return False
        self._current = None
        return True
