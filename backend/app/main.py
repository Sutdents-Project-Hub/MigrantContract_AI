import asyncio
import json
import math
import os
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from time import monotonic
from typing import Any
from uuid import uuid4

from fastapi import FastAPI, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import ValidationError
from starlette.concurrency import run_in_threadpool
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from .baseline import build_direct_baseline, failed_baseline
from .desktop_session import DESKTOP_MODELS, SESSION_PATH, DesktopSession
from .engine import analyze
from .example import example_request, example_scenarios
from .ingest import ingest_pair
from .local_extract import extract_local
from .models import (
    MAX_PAYLOAD_BYTES,
    CompareRequest,
    CompareResponse,
    DirectBaseline,
    Document,
    ErrorResponse,
    PreviewResponse,
    Topic,
)
from .providers import (
    FixtureProvider,
    JudgmentResult,
    OpenAIProvider,
    ProviderConfig,
    ProviderError,
)
from .providers.base import DIRECT_PROMPT_VERSION
from .replay import (
    REPLAY_ID_PATTERN,
    REPLAY_WARNING,
    ReplayBundle,
    load_replays,
    public_replays,
)
from .replay import ReplayDirectBaseline as ReplayDirectBaseline
from .replay import ReplayProvenance as ReplayProvenance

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


def live_direct_baseline(
    direct: JudgmentResult | BaseException,
    documents: list[Document],
    topics: list[Topic],
    config: ProviderConfig,
) -> DirectBaseline:
    try:
        if isinstance(direct, BaseException):
            raise direct
        meta = direct.metadata
        return build_direct_baseline(
            direct.judgment,
            documents,
            topics,
            source="live",
            provider=meta.provider,
            model_id=meta.model_id,
            actual_model=meta.actual_model,
            prompt_version=meta.prompt_version,
            latency_ms=meta.latency_ms,
        )
    except ProviderError as exc:
        code = exc.code if exc.code in MESSAGES else "provider_invalid"
    except ValidationError:
        code = "provider_invalid"
    except Exception:
        code = "internal_error"
    return failed_baseline(
        "live", config.provider, config.model, DIRECT_PROMPT_VERSION, code
    )


def evaluation_summary(*, desktop: bool = False) -> dict[str, Any]:
    """Read only explicit formal scorer output; expose only validated aggregate counters."""
    unavailable = {"available": False, "scoring_status": "unavailable", "variants": {}}
    path = None if desktop else os.getenv("MIGRANT_EVAL_SUMMARY_FILE")
    if not path:
        return unavailable
    try:
        raw = Path(path).read_bytes()
        if len(raw) > 5_000_000:
            return unavailable
        report = json.loads(raw)
        if not isinstance(report, dict):
            return unavailable
        if (
            report.get("scoring_status") != "human_adjudicated_primary"
            or not isinstance(report.get("run_id"), str)
            or not isinstance(report.get("gold_sha256"), str)
            or len(report["gold_sha256"]) != 64
            or any(c not in "0123456789abcdef" for c in report["gold_sha256"])
        ):
            return unavailable
        variants = {}
        names = (
            "accuracy",
            "comparable_difference_precision",
            "comparable_difference_recall",
            "important_difference_miss_rate",
            "important_difference_false_reassurance_rate",
            "citation_location_presence",
        )
        for variant in ("v0", "v1", "v2"):
            metrics = report["variants"][variant]["metrics"]
            validated = {}
            for name in names:
                if name not in metrics:
                    continue
                metric = metrics[name]
                n, d, value = (
                    metric["numerator"],
                    metric["denominator"],
                    metric["value"],
                )
                if type(n) is not int or type(d) is not int or not 0 <= n <= d:
                    return unavailable
                if (d == 0 and value is not None) or (
                    d > 0
                    and (
                        not isinstance(value, (int, float))
                        or isinstance(value, bool)
                        or not math.isfinite(value)
                        or abs(value - n / d) > 1e-9
                    )
                ):
                    return unavailable
                validated[name] = {"numerator": n, "denominator": d, "value": value}
            if "accuracy" not in validated:
                return unavailable
            variants[variant.upper()] = validated
        return {
            "available": True,
            "scoring_status": "human_adjudicated_primary",
            "variants": variants,
        }
    except (OSError, ValueError, KeyError, TypeError):
        return unavailable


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


def local_codex_provider() -> OpenAIProvider | None:
    """Local-only Codex CLI provider for fictional examples (never hosted)."""
    if os.getenv("MIGRANT_PROVIDER", "").strip() != "codex_cli":
        return None
    import shutil

    from .providers.codex_cli import CodexCLIProvider

    if not shutil.which("codex"):
        return None
    return CodexCLIProvider(
        synthetic_only=True,
        config=ProviderConfig(
            provider="codex_cli",
            model=os.getenv("CODEX_MODEL", "gpt-6.2-sol"),
            timeout_seconds=float(os.getenv("MIGRANT_PROVIDER_TIMEOUT_SECONDS", "110")),
        ),
    )


def create_app(
    provider: OpenAIProvider | None = None,
    replay: ReplayBundle | None = None,
    daily_requests: int | None = None,
    *,
    hosted: bool = False,
    desktop: bool = False,
    cloud_limits: bool = True,
    desktop_replays: list[ReplayBundle] | None = None,
) -> FastAPI:
    session = DesktopSession() if desktop else None
    web_provider = None
    if desktop:
        replays, replay_warning = desktop_replays or [], None
    else:
        if provider is None and not hosted:
            provider = local_codex_provider()
        provider = provider or OpenAIProvider()
        config = provider.config
        if config.provider == "openai" and config.model and os.getenv("OPENAI_API_KEY"):
            web_provider = provider
        elif config.provider == "codex_cli" and config.model and not hosted:
            from .providers.codex_cli import CodexCLIProvider

            if isinstance(provider, CodexCLIProvider):
                web_provider = provider
        if hosted and os.getenv("MIGRANT_REPLAY_FILES", "teaching") == "teaching":
            # These public excerpts need their evidence rebuilt from app.example.
            from portable_replays import teaching_replays

            try:
                replays, replay_warning = teaching_replays(), None
            except (OSError, ValueError, KeyError, TypeError):
                replays, replay_warning = [], REPLAY_WARNING
        else:
            replays, replay_warning = (
                load_replays() if replay is None else ([replay], None)
            )
    offered_replays = public_replays(replays)
    first_replay = next(iter(offered_replays.values()), None)
    scenarios = {scenario["id"]: scenario for scenario in example_scenarios()}
    if daily_requests is None:
        daily_requests = (
            20 if desktop else int(os.getenv("MIGRANT_OPENAI_DAILY_REQUESTS", "20"))
        )
    if daily_requests < 1 or daily_requests > 500:
        raise ValueError("MIGRANT_OPENAI_DAILY_REQUESTS must be 1–500")
    # The hosted site sits behind the site password and the teacher's OpenAI
    # spending cap, so it may run without the per-process daily/serial limit.
    quota = CloudQuota(daily_requests) if cloud_limits else None
    app = FastAPI(
        title="MigrantContract",
        version="1.0.0",
        redirect_slashes=not desktop,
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

    if session is not None:

        @app.post(SESSION_PATH, include_in_schema=False)
        async def configure_session(request: Request) -> dict[str, str]:
            result = await session.configure(request)
            if result is None:
                raise APIError("provider_unavailable")
            return result

        @app.delete(SESSION_PATH, include_in_schema=False, status_code=204)
        async def revoke_session(request: Request) -> Response:
            if not await session.revoke(request):
                raise APIError("provider_unavailable")
            return Response(status_code=204)

    @app.get("/api/v1/options")
    async def options() -> dict[str, Any]:
        replay_options = []
        first_metadata = None
        for index, (replay_id, bundle) in enumerate(offered_replays.items(), start=1):
            provenance = bundle.provenance
            assert provenance is not None
            metadata = {
                "provider": provenance.provider,
                "model_id": provenance.model_id,
                "actual_model": provenance.actual_model,
                "prompt_version": provenance.prompt_version,
                "source_kind": provenance.source_kind,
            }
            if index == 1:
                first_metadata = metadata
            scenario = scenarios.get(bundle.scenario_id)
            replay_options.append(
                {
                    "id": replay_id,
                    "scenario_id": bundle.scenario_id,
                    "name_en": scenario["name_en"]
                    if scenario
                    else f"Saved AI replay {index}",
                    "name_zh": scenario["name_zh"]
                    if scenario
                    else f"已封存 AI 回放 {index}",
                    "has_baseline": bundle.direct_baseline is not None,
                    **metadata,
                }
            )
        return {
            "model_available": web_provider is not None,
            **({"hosted": True} if hosted else {}),
            **({"desktop_models": DESKTOP_MODELS} if desktop else {}),
            "replay_available": first_replay is not None,
            "replay_has_baseline": bool(first_replay and first_replay.direct_baseline),
            "replay_warning": replay_warning,
            "replay_metadata": first_metadata,
            "replays": replay_options,
        }

    @app.get("/api/v1/evaluation-summary")
    async def eval_summary() -> dict[str, Any]:
        return evaluation_summary(desktop=desktop)

    @app.get("/api/v1/examples")
    async def examples() -> list[dict]:
        return example_scenarios()

    @app.get("/api/v1/replay-example")
    async def replay_example(
        replay_id: str | None = Query(
            default=None, alias="id", pattern=REPLAY_ID_PATTERN
        ),
    ) -> CompareRequest:
        bundle = first_replay if replay_id is None else offered_replays.get(replay_id)
        if bundle is None or bundle.documents is None:
            raise APIError("fixture_unavailable")
        return CompareRequest(
            same_job=True,
            topics=bundle.topics,
            documents=bundle.documents,
            mode="fixture_replay",
        )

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
    async def compare(payload: CompareRequest, request: Request) -> CompareResponse:
        if payload.mode == "local" and payload.direct_baseline:
            raise APIError("invalid_input")
        if not payload.same_job:
            raise APIError("scope_not_confirmed")
        started = monotonic()
        documents = ingest_pair(payload)
        baseline = None
        replay_provenance = None
        if payload.mode == "local":
            result = await run_in_threadpool(compare_local, payload, documents)
        else:
            if payload.mode == "live":
                if not payload.cloud_consent:
                    raise APIError("cloud_consent_required")
                provider = session.resolve(request) if session else web_provider
                if provider is None:
                    raise APIError("provider_unavailable")
                config = provider.config
                calls = 2 if payload.direct_baseline else 1
                if quota:
                    quota.reserve(calls * (config.format_retries + 1))
                try:
                    if payload.direct_baseline:
                        extraction_result, direct = await asyncio.gather(
                            provider.extract(payload, documents),
                            provider.direct_compare(payload, documents),
                            return_exceptions=True,
                        )
                        if isinstance(extraction_result, BaseException):
                            raise extraction_result
                        extracted = extraction_result
                        baseline = live_direct_baseline(
                            direct, documents, payload.topics, config
                        )
                    else:
                        extracted = await provider.extract(payload, documents)
                except ProviderError as exc:
                    raise APIError(
                        exc.code if exc.code in MESSAGES else "provider_invalid"
                    ) from None
                finally:
                    if quota:
                        quota.in_use = False
            else:
                hashes = [doc.sha256 for doc in documents]
                bound_request = (hashes, payload.topics, payload.documents)
                legacy_request = (hashes, payload.topics, None)
                bundle = next(
                    (
                        candidate
                        for candidate in replays
                        if candidate.binding() == bound_request
                        # Hash-only fixtures are supported for an explicitly injected bundle.
                        or (
                            not desktop
                            and candidate is replay
                            and candidate.binding() == legacy_request
                        )
                    ),
                    None,
                )
                if bundle is None:
                    raise APIError("fixture_unavailable")
                replay_provenance = bundle.provenance
                extracted = await FixtureProvider(bundle.extraction).extract(
                    payload, documents
                )
                if payload.direct_baseline and bundle.direct_baseline:
                    saved = bundle.direct_baseline
                    baseline = build_direct_baseline(
                        saved.judgment,
                        documents,
                        payload.topics,
                        source="saved_replay",
                        provider=saved.provider,
                        model_id=saved.model_id,
                        actual_model=saved.actual_model,
                        prompt_version=saved.prompt_version,
                        latency_ms=saved.latency_ms,
                    )
            result = await run_in_threadpool(
                analyze,
                payload,
                documents,
                extracted.extraction,
                mode=payload.mode,
                model_id=(
                    replay_provenance.model_id
                    if replay_provenance
                    else extracted.metadata.actual_model or extracted.metadata.model_id
                ),
                prompt_version=(
                    replay_provenance.prompt_version
                    if replay_provenance
                    else extracted.metadata.prompt_version
                ),
            )
        if replay_provenance:
            result.actual_model = replay_provenance.actual_model
            result.replay_source_kind = replay_provenance.source_kind
        elif payload.mode == "live":
            result.actual_model = extracted.metadata.actual_model
        result.direct_baseline = baseline
        result.timing_ms = round((monotonic() - started) * 1000)
        return result

    return app


def compare_local(
    payload: CompareRequest, documents: list[Document]
) -> CompareResponse:
    extraction = extract_local(payload, documents)
    return analyze(payload, documents, extraction)


app = create_app()
