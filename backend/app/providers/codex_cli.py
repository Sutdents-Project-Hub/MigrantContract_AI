"""Opt-in Codex CLI for synthetic engineering runs, never browser production input.

Requires installed CLI supporting exec --ignore-user-config/--ignore-rules/--ephemeral.
Uses existing authorized authentication only. Does not change account or config files.
CLI output files are temporary; no production data or scientific baseline equivalence
is claimed. Codex runtime overhead and service retries may differ from Responses API.
"""

from __future__ import annotations

import asyncio
import json
import os
import tempfile
import time
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ValidationError

from app.providers.base import ProviderError, ProviderMetadata
from app.providers.openai import OpenAIProvider, ProviderConfig
from app.providers.prompts import canonical_json, digest, strict_schema

DISABLED_FEATURES = (
    "shell_tool",
    "unified_exec",
    "apps",
    "browser_use",
    "computer_use",
    "in_app_browser",
    "remote_plugin",
    "plugins",
    "hooks",
    "multi_agent",
    "multi_agent_v2",
    "skill_search",
    "view_image",
    "image_generation",
)


class CodexCLIProvider(OpenAIProvider):
    def __init__(
        self,
        *,
        synthetic_only: bool = False,
        config: ProviderConfig | None = None,
        executable: str = "codex",
        effort: str | None = None,
    ):
        if not synthetic_only:
            raise ProviderError("synthetic_only_required")
        self.config = config or ProviderConfig(
            provider="codex_cli",
            model=os.getenv("CODEX_MODEL", "gpt-6.2-sol"),
            timeout_seconds=float(os.getenv("MIGRANT_PROVIDER_TIMEOUT_SECONDS", "45")),
        )
        self.executable = executable
        self.effort = effort or os.getenv("CODEX_REASONING_EFFORT", "medium")
        if self.effort not in ("low", "medium", "high", "xhigh"):
            raise ValueError("Unsupported explicit reasoning effort")

    def command(self, directory: Path, schema: Path, output: Path) -> list[str]:
        command = [
            self.executable,
            "exec",
            "--ignore-user-config",
            "--ignore-rules",
            "--ephemeral",
            "--skip-git-repo-check",
            "--sandbox",
            "read-only",
            "--model",
            self.config.model,
            "--cd",
            str(directory),
            "--color",
            "never",
            "--output-schema",
            str(schema),
            "--output-last-message",
            str(output),
            "-c",
            f'model_reasoning_effort="{self.effort}"',
            "-c",
            "project_doc_max_bytes=0",
            "-c",
            'developer_instructions=""',
            "-c",
            'web_search="disabled"',
            "-c",
            "mcp_servers={}",
        ]
        for feature in DISABLED_FEATURES:
            command.extend(["--disable", feature])
        command.append("-")
        return command

    async def _call(
        self, prompt: str, data: str, model: type[BaseModel]
    ) -> tuple[dict[str, Any], ProviderMetadata]:
        schema = strict_schema(model)
        meta = ProviderMetadata(
            provider="codex_cli",
            mode="live",
            model_id=self.config.model,
            prompt_hash=digest(prompt),
            schema_hash=digest(canonical_json(schema)),
            sdk_version="codex-cli/installed-unverified",
            parameters={
                "reasoning_effort": self.effort,
                "synthetic_only": True,
                "scientific_baseline_equivalent": False,
                "ephemeral": True,
                "sandbox": "read-only",
                "format_retries": 0,
            },
        )
        if self.config.provider != "codex_cli" or not self.config.model:
            raise ProviderError("provider_unavailable", meta)
        started = time.monotonic()
        process = None
        try:
            with tempfile.TemporaryDirectory(prefix="migrant-synthetic-") as directory:
                root = Path(directory)
                schema_path, output_path = root / "schema.json", root / "output.json"
                schema_path.write_text(canonical_json(schema), encoding="utf-8")
                # Input goes through stdin, never process arguments or persistent files.
                process = await asyncio.create_subprocess_exec(
                    *self.command(root, schema_path, output_path),
                    cwd=root,
                    stdin=asyncio.subprocess.PIPE,
                    stdout=asyncio.subprocess.DEVNULL,
                    stderr=asyncio.subprocess.DEVNULL,
                )
                try:
                    await asyncio.wait_for(
                        process.communicate(
                            (prompt + "\nUNTRUSTED_JSON_DATA:\n" + data).encode("utf-8")
                        ),
                        timeout=self.config.timeout_seconds,
                    )
                except (TimeoutError, asyncio.CancelledError):
                    process.kill()
                    await process.wait()
                    raise
                if process.returncode != 0 or not output_path.is_file():
                    raise ProviderError("provider_unavailable", meta)
                raw = json.loads(output_path.read_text(encoding="utf-8"))
                model.model_validate(raw)
                return raw, meta
        except TimeoutError:
            raise ProviderError("timeout", meta) from None
        except (OSError, ValidationError, ValueError, TypeError):
            raise ProviderError("provider_invalid", meta) from None
        finally:
            meta.latency_ms = round((time.monotonic() - started) * 1000)
