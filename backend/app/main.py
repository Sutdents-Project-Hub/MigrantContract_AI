import asyncio
import os
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from time import monotonic
from typing import Any
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import Field, ValidationError
from starlette.concurrency import run_in_threadpool
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from .engine import analyze
from .example import example_request
from .ingest import ingest_pair
from .local_extract import extract_local
from .models import (
    MAX_PAYLOAD_BYTES,
    CompareRequest,
    CompareResponse,
    Document,
    ErrorResponse,
    Extraction,
    PreviewResponse,
    StrictModel,
    Topic,
)
from .providers import FixtureProvider, OpenAIProvider, ProviderConfig, ProviderError

MESSAGES: dict[str, tuple[int, str, bool]] = {
    "invalid_input": (
        422,
        "Enter two valid plain-text documents and check the selected options.",
        False,
    ),
    "scope_not_confirmed": (
        422,
        "Confirm that both documents refer to the same job.",
        False,
    ),
    "cloud_consent_required": (
        422,
        "Confirm that the selected text may be sent to the model provider.",
        False,
    ),
    "too_large": (413, "Each document can contain at most 12,000 characters.", False),
    "invalid_content_type": (415, "Send this request as JSON.", False),
    "rate_limited": (
        429,
        "The analysis limit was reached. Try again later or use local rules.",
        True,
    ),
    "provider_invalid": (
        502,
        "The model output could not be verified. You can use local rules.",
        True,
    ),
    "provider_incomplete": (
        502,
        "The model returned an incomplete response. You can use local rules.",
        True,
    ),
    "provider_refused": (
        502,
        "The model did not return a comparison. You can use local rules.",
        False,
    ),
    "provider_unavailable": (
        503,
        "OpenAI comparison is unavailable. You can use local rules.",
        True,
    ),
    "fixture_unavailable": (
        503,
        "No saved result is available for these inputs.",
        False,
    ),
    "timeout": (504, "The model took too long. You can use local rules.", True),
    "internal_error": (500, "The comparison could not be completed.", True),
}
POST_ROUTES = {"/api/v1/compare", "/api/v1/preview"}


class APIError(Exception):
    def __init__(self, code: str):
        self.code = code


def error(code: str) -> JSONResponse:
    status, message, retryable = MESSAGES[code]
    body = ErrorResponse(
        code=code, message=message, retryable=retryable, trace_id=str(uuid4())
    )
    return JSONResponse(
        body.model_dump(), status_code=status, headers={"Cache-Control": "no-store"}
    )


class DocumentRequestLimit:
    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if (
            scope["type"] != "http"
            or scope["method"] != "POST"
            or scope["path"] not in POST_ROUTES
        ):
            await self.app(scope, receive, send)
            return
        headers = dict(scope.get("headers", []))
        content_type = (
            headers.get(b"content-type", b"").split(b";", 1)[0].strip().lower()
        )
        if content_type != b"application/json":
            await error("invalid_content_type")(scope, receive, send)
            return
        length = headers.get(b"content-length", b"")
        if length.isdigit() and int(length) > MAX_PAYLOAD_BYTES:
            await error("too_large")(scope, receive, send)
            return
        body = bytearray()
        try:
            async with asyncio.timeout(10):
                while True:
                    item = await receive()
                    if item["type"] == "http.disconnect":
                        return
                    part = item.get("body", b"")
                    if len(body) + len(part) > MAX_PAYLOAD_BYTES:
                        await error("too_large")(scope, receive, send)
                        return
                    body.extend(part)
                    if not item.get("more_body", False):
                        break
        except TimeoutError:
            await error("invalid_input")(scope, receive, send)
            return

        read = False

        async def limited_receive() -> Message:
            nonlocal read
            if read:
                return await receive()
            read = True
            return {"type": "http.request", "body": bytes(body), "more_body": False}

        await self.app(scope, limited_receive, send)


class ReplayBundle(StrictModel):
    document_hashes: list[str] = Field(min_length=2, max_length=2)
    topics: list[Topic]
    extraction: Extraction


@dataclass
class CloudQuota:
    max_requests: int
    day: str = ""
    used: int = 0
    in_use: bool = False

    def reserve(self, attempts: int) -> None:
        today = datetime.now(UTC).date().isoformat()
        if today != self.day:
            self.day, self.used = today, 0
        if self.in_use or self.used + attempts > self.max_requests:
            raise APIError("rate_limited")
        self.used += attempts
        self.in_use = True


def create_app(
    provider: OpenAIProvider | None = None,
    replay: ReplayBundle | None = None,
    daily_requests: int | None = None,
) -> FastAPI:
    config = provider.config if provider else ProviderConfig.from_env()
    provider = provider or OpenAIProvider(config)
    available = config.provider == "openai" and bool(
        config.model and os.getenv("OPENAI_API_KEY")
    )
    file_path = os.getenv("MIGRANT_REPLAY_FILE")
    if file_path and replay is None:
        replay = ReplayBundle.model_validate_json(Path(file_path).read_bytes())
    daily_requests = (
        daily_requests
        if daily_requests is not None
        else int(os.getenv("MIGRANT_OPENAI_DAILY_REQUESTS", "20"))
    )
    if daily_requests < 1 or daily_requests > 500:
        raise ValueError("MIGRANT_OPENAI_DAILY_REQUESTS must be 1–500")
    quota = CloudQuota(daily_requests)
    app = FastAPI(
        title="MigrantContract",
        version="1.0.0",
        telemetry={
            "auto_configure": False,
            "tracing": False,
            "metrics": False,
            "logs": False,
            "operation_spans": False,
        },
    )
    app.add_middleware(DocumentRequestLimit)

    @app.middleware("http")
    async def no_cache(request: Request, call_next: Any) -> Any:
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    @app.exception_handler(APIError)
    async def handle_api_error(_request: Request, exc: APIError) -> JSONResponse:
        return error(exc.code)

    @app.exception_handler(RequestValidationError)
    async def handle_validation(
        _request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        code = (
            "too_large"
            if any(
                item.get("type") == "string_too_long"
                and item.get("loc", ())[-1:] == ("text",)
                for item in exc.errors()
            )
            else "invalid_input"
        )
        return error(code)

    @app.exception_handler(ValidationError)
    async def handle_processing_validation(
        _request: Request, _exc: ValidationError
    ) -> JSONResponse:
        return error("provider_invalid")

    @app.exception_handler(Exception)
    async def handle_unexpected(_request: Request, _exc: Exception) -> JSONResponse:
        return error("internal_error")

    @app.get("/healthz")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/api/v1/options")
    async def options() -> dict[str, bool]:
        return {"model_available": available}

    @app.get("/api/v1/example")
    async def example() -> CompareRequest:
        return example_request()

    error_responses: dict[int | str, dict[str, Any]] = {
        status: {"model": ErrorResponse} for status, _, _ in MESSAGES.values()
    }

    @app.post("/api/v1/preview", responses=error_responses)
    async def preview(payload: CompareRequest) -> PreviewResponse:
        if not payload.same_job:
            raise APIError("scope_not_confirmed")
        return PreviewResponse(documents=ingest_pair(payload))

    @app.post("/api/v1/compare", responses=error_responses)
    async def compare(payload: CompareRequest) -> CompareResponse:
        if not payload.same_job:
            raise APIError("scope_not_confirmed")
        started = monotonic()
        documents = ingest_pair(payload)
        if payload.mode == "local":
            result = await run_in_threadpool(compare_local, payload, documents)
        else:
            if payload.mode == "live":
                if not payload.cloud_consent:
                    raise APIError("cloud_consent_required")
                if not available:
                    raise APIError("provider_unavailable")
                quota.reserve(config.format_retries + 1)
                try:
                    extracted = await provider.extract(payload, documents)
                except ProviderError as exc:
                    raise APIError(
                        exc.code if exc.code in MESSAGES else "provider_invalid"
                    ) from None
                finally:
                    quota.in_use = False
            else:
                if (
                    replay is None
                    or replay.document_hashes != [doc.sha256 for doc in documents]
                    or (replay.topics != payload.topics)
                ):
                    raise APIError("fixture_unavailable")
                extracted = await FixtureProvider(replay.extraction).extract(
                    payload, documents
                )
            result = await run_in_threadpool(
                analyze,
                payload,
                documents,
                extracted.extraction,
                mode=payload.mode,
                model_id=extracted.metadata.actual_model or extracted.metadata.model_id,
                prompt_version=extracted.metadata.prompt_version,
            )
        result.timing_ms = round((monotonic() - started) * 1000)
        return result

    return app


def compare_local(
    payload: CompareRequest, documents: list[Document]
) -> CompareResponse:
    extraction = extract_local(payload, documents)
    return analyze(payload, documents, extraction)


app = create_app()
