"""Run the prebuilt workbench on loopback with cloud access switched off."""

import argparse
import hashlib
import os
import shutil
import signal
import socket
import subprocess
import sys
import time
from pathlib import Path

import httpx

BACKEND = Path(__file__).resolve().parent
WEB = BACKEND.parent / "web"
HOST = "127.0.0.1"
# Only the three approved fictional captures. No discovery of private files.
CAPTURES = {
    "standard-v2": "6e31d8731885fdeb0700a2ae0263d0825826ff5523c436363e138cd6e6b53dfa",
    "phased-v1": "0c1dc9c58e879f3b3c487bbc9c19ba9378adfe9370e213b580b3c3ab8c129189",
    "defensive-v1": "c9df279d9bad25e11e5ed5b3c831fec1d1bea37e03120c527e260f3764383b19",
}


def captures(directory: Path) -> list[str]:
    paths = []
    for name, digest in CAPTURES.items():
        path = directory / f"saved-ai-replay-{name}-20261130.json"
        try:
            with path.open("rb") as file:
                if hashlib.sha256(file.read(100_000)).hexdigest() == digest:
                    paths.append(str(path))
        except OSError:
            continue
    return paths


def wait_ready(
    client: httpx.Client, endpoint: str, processes: list[subprocess.Popen]
) -> dict:
    deadline = time.monotonic() + 25
    while time.monotonic() < deadline:
        if any(p.poll() is not None for p in processes):
            raise SystemExit("展示服務已停止。請確認 Node.js、Python 依賴與連接埠。")
        try:
            response = client.get(endpoint)
            if response.is_success:
                return response.json()
        except httpx.TransportError:
            pass
        time.sleep(0.25)
    raise SystemExit("展示服務啟動逾時，請先確認本機建置。")


def check_demo(
    client: httpx.Client, options: dict, count: int, codex: str | None = None
) -> None:
    if (
        options["model_available"] is not bool(codex)
        or options["replay_warning"]
        or len(options["replays"]) != count
    ):
        raise SystemExit("離線模式或回放設定有誤，請檢查封存，或使用 --local-only。")
    example = client.get("/api/example").raise_for_status().json()
    example["mode"] = "local"
    result = client.post("/api/compare", json=example).raise_for_status().json()
    if (
        result["mode"] != "local"
        or result["units"][0]["calculation"]["result"] != "-1000"
    ):
        raise SystemExit("標準範例未通過，請檢查引擎版本。")
    for replay in options["replays"]:
        request = (
            client.get("/api/replay-example", params={"id": replay["id"]})
            .raise_for_status()
            .json()
        )
        request.update(mode="fixture_replay", direct_baseline=True)
        saved = client.post("/api/compare", json=request).raise_for_status().json()
        if (
            saved["mode"] != "fixture_replay"
            or saved["direct_baseline"]["source"] != "saved_replay"
        ):
            raise SystemExit("封存無法回放，請使用 --local-only。")
    cloud = f"雲端改用本機 Codex CLI（{codex}）" if codex else "雲端關閉"
    print(
        f"離線自檢通過 · {result['rules_version']} · 本機比對可用 · AI 回放 {count}/3 · {cloud}",
        flush=True,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--local-only", action="store_true", help="只用本機規則，不讀封存"
    )
    parser.add_argument("--check", action="store_true", help="完成自檢後關閉")
    parser.add_argument(
        "--codex",
        action="store_true",
        help="雲端模式改用本機已登入的 Codex CLI（只限虛構範例，錄影用）",
    )
    args = parser.parse_args()
    codex = os.environ.get("CODEX_MODEL", "gpt-6.2-sol") if args.codex else None
    if codex and not shutil.which("codex"):
        raise SystemExit("找不到 codex 指令，請先安裝並登入 Codex CLI。")
    build = WEB / ".next/BUILD_ID"
    if not build.is_file() or any(
        p.is_file() and p.stat().st_mtime > build.stat().st_mtime
        for p in (WEB / "src").rglob("*")
    ):
        raise SystemExit("請先在 web 目錄執行 pnpm build，再啟動展示。")
    for port in (8177, 3177):
        with socket.socket() as sock:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                sock.bind((HOST, port))
            except OSError:
                raise SystemExit(
                    f"連接埠 {port} 無法使用，請先確認是否已開啟展示。"
                ) from None

    paths = [] if args.local_only else captures(BACKEND.parent / "private/eval")
    env = {
        k: os.environ[k]
        for k in ("PATH", "HOME", "LANG", "TMPDIR", "SystemRoot")
        if k in os.environ
    }
    env["NEXT_TELEMETRY_DISABLED"] = "1"
    backend = f"http://{HOST}:8177"
    web = f"http://{HOST}:3177"
    services: list[subprocess.Popen] = []
    try:
        services.append(
            subprocess.Popen(
                [
                    sys.executable,
                    "-m",
                    "uvicorn",
                    "app.main:app",
                    "--host",
                    HOST,
                    "--port",
                    "8177",
                    "--no-access-log",
                    "--log-level",
                    "warning",
                ],
                cwd=BACKEND,
                env={
                    **env,
                    "MIGRANT_PROVIDER": "codex_cli" if codex else "disabled",
                    "MIGRANT_REPLAY_FILES": os.pathsep.join(paths),
                    **(
                        {
                            "CODEX_MODEL": codex,
                            "CODEX_REASONING_EFFORT": os.environ.get(
                                "CODEX_REASONING_EFFORT", "medium"
                            ),
                            "MIGRANT_PROVIDER_TIMEOUT_SECONDS": "240",
                        }
                        if codex
                        else {}
                    ),
                },
            )
        )
        with httpx.Client(base_url=web, trust_env=False, timeout=5) as client:
            wait_ready(client, backend + "/healthz", services)
            services.append(
                subprocess.Popen(
                    [
                        "node",
                        "node_modules/next/dist/bin/next",
                        "start",
                        "--hostname",
                        HOST,
                        "--port",
                        "3177",
                    ],
                    cwd=WEB,
                    env={
                        **env,
                        "BACKEND_BASE_URL": backend,
                        **({"MIGRANT_PROXY_TIMEOUT_SECONDS": "270"} if codex else {}),
                    },
                )
            )
            options = wait_ready(client, "/api/options", services)
            check_demo(client, options, len(paths), codex)
        if args.check:
            return
        print(f"開啟 {web} ，按 Ctrl+C 關閉。", flush=True)
        while all(p.poll() is None for p in services):
            time.sleep(1)
        raise SystemExit("展示服務意外停止，請重新啟動。")
    except KeyboardInterrupt:
        pass
    except (OSError, httpx.HTTPError, KeyError, IndexError, TypeError, ValueError):
        raise SystemExit(
            "自檢失敗，請確認安裝和建置，或加 --local-only 排除封存問題。"
        ) from None
    finally:
        for process in reversed(services):
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    main()
