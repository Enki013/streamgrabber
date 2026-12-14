from __future__ import annotations

import subprocess
import time
from pathlib import Path
from typing import Callable

from .exceptions import MissingDependencyError
from .models import DEFAULT_USER_AGENT


def build_ytdlp_command(
    *,
    url: str,
    output: str,
    user_agent: str = DEFAULT_USER_AGENT,
    referer: str | None = None,
    subtitle: str | None = None,
) -> list[str]:
    cmd = [
        "yt-dlp",
        "--no-part",
        "--restrict-filenames",
        "--user-agent",
        user_agent,
        "--merge-output-format",
        "mkv",
        "-o",
        output,
    ]
    if referer:
        cmd += ["--add-header", f"Referer:{referer}"]
    if subtitle:
        cmd += ["--add-header", f"X-Streamgrabber-Subtitle:{subtitle}"]
    cmd.append(url)
    return cmd


def build_streamlink_command(
    *,
    url: str,
    quality: str = "best",
    output: str,
    user_agent: str = DEFAULT_USER_AGENT,
    referer: str | None = None,
    duration: str | None = None,
) -> list[str]:
    cmd = ["streamlink", "--http-header", f"User-Agent={user_agent}"]
    if referer:
        cmd += ["--http-header", f"Referer={referer}"]
    if duration:
        cmd += ["--stream-segmented-duration", duration]
    cmd += ["-o", output, url, quality]
    return cmd


def as_streamlink_hls_url(url: str) -> str:
    """Tell Streamlink to use its HLS protocol handler for a captured playlist."""
    return url if url.startswith("hls://") else f"hls://{url}"


def run_command(cmd: list[str]) -> None:
    if not cmd:
        return
    try:
        subprocess.run(cmd, check=True)
    except FileNotFoundError as exc:
        raise MissingDependencyError(cmd[0]) from exc


def run_command_with_retries(
    command_factory: Callable[[int], list[str]],
    *,
    attempts: int = 3,
    retry_delay_seconds: float = 2.0,
    before_retry: Callable[[int, BaseException], None] | None = None,
) -> None:
    """Run a command with retries. command_factory receives the 1-based attempt number."""
    last_exc: BaseException | None = None
    for attempt in range(1, attempts + 1):
        cmd = command_factory(attempt)
        try:
            subprocess.run(cmd, check=True)
            return
        except FileNotFoundError as exc:
            exe = cmd[0] if cmd else "unknown"
            raise MissingDependencyError(exe) from exc
        except subprocess.CalledProcessError as exc:
            last_exc = exc
            if attempt >= attempts:
                raise
            if before_retry:
                before_retry(attempt, exc)
            time.sleep(retry_delay_seconds * attempt)
    if last_exc:  # pragma: no cover - defensive only
        raise last_exc


def ensure_parent(path: str | Path) -> None:
    Path(path).expanduser().resolve().parent.mkdir(parents=True, exist_ok=True)
