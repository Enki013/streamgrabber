import subprocess
import pytest

from streamgrabber.exceptions import MissingDependencyError
from streamgrabber.manifest import parse_master_playlist, choose_variant
from streamgrabber.downloader import (
    as_streamlink_hls_url,
    build_ytdlp_command,
    build_streamlink_command,
    run_command,
    run_command_with_retries,
)
from streamgrabber.muxer import build_ffmpeg_mux_command, mux
from streamgrabber.models import Capture
from streamgrabber.cli import select_hls


def test_parse_master_playlist_extracts_variants():
    text = """#EXTM3U
#EXT-X-STREAM-INF:BANDWIDTH=760650,RESOLUTION=640x360
low/index.m3u8
#EXT-X-STREAM-INF:BANDWIDTH=2548703,RESOLUTION=1280x720
https://cdn.example/high/index.m3u8
"""
    variants = parse_master_playlist(text, "https://cdn.example/master.m3u8")
    assert [(v.height, v.resolution, v.bandwidth, v.url) for v in variants] == [
        (360, "640x360", 760650, "https://cdn.example/low/index.m3u8"),
        (720, "1280x720", 2548703, "https://cdn.example/high/index.m3u8"),
    ]


def test_choose_variant_best_or_requested_height():
    variants = parse_master_playlist(
        """#EXTM3U
#EXT-X-STREAM-INF:BANDWIDTH=1,RESOLUTION=640x360
360.m3u8
#EXT-X-STREAM-INF:BANDWIDTH=2,RESOLUTION=1280x720
720.m3u8
""",
        "https://cdn.example/master.m3u8",
    )
    assert choose_variant(variants, "best").height == 720
    assert choose_variant(variants, "360").height == 360
    assert choose_variant(variants, "480").height == 360


def test_ytdlp_command_preserves_headers_and_merges_to_mkv():
    cmd = build_ytdlp_command(
        url="https://cdn.example/master.m3u8",
        output="out.mkv",
        user_agent="UA X",
        referer="https://site.example/",
    )
    joined = " ".join(cmd)
    assert cmd[0] == "yt-dlp"
    assert "--user-agent" in cmd
    assert "UA X" in cmd
    assert "--add-header" in cmd
    assert "Referer:https://site.example/" in cmd
    assert "--merge-output-format" in cmd
    assert "mkv" in cmd
    assert "https://cdn.example/master.m3u8" in joined


def test_streamlink_command_preserves_headers_and_duration():
    cmd = build_streamlink_command(
        url="https://cdn.example/master.m3u8",
        quality="720p",
        output="video.ts",
        user_agent="UA X",
        referer="https://site.example/",
        duration="00:00:10",
    )
    assert cmd == [
        "streamlink",
        "--http-header",
        "User-Agent=UA X",
        "--http-header",
        "Referer=https://site.example/",
        "--stream-segmented-duration",
        "00:00:10",
        "-o",
        "video.ts",
        "https://cdn.example/master.m3u8",
        "720p",
    ]


def test_as_streamlink_hls_url_forces_hls_protocol():
    assert as_streamlink_hls_url("https://cdn.example/video.m3u8?sig=abc") == (
        "hls://https://cdn.example/video.m3u8?sig=abc"
    )


def test_select_hls_prefers_successful_vidora_tv_fallback_manifest():
    initial = Capture(
        url="https://totallyacdn.fun/cdn/hls/show.m3u8?sign=abc",
        kind="hls",
        response_headers={"content-type": "application/vnd.apple.mpegurl"},
        response_status=200,
    )
    fallback = Capture(
        url="https://route.transcode.cfd/m3u8-proxy.m3u8?token=abc",
        kind="hls",
        response_headers={"content-type": "application/vnd.apple.mpegurl"},
        response_status=200,
        manifest_text="#EXTM3U\n#EXT-X-STREAM-INF:BANDWIDTH=100,RESOLUTION=1280x720\nvideo.m3u8\n",
    )
    audio_child = Capture(
        url="https://route.transcode.cfd/index-v1-a1.m3u8?token=abc",
        kind="hls",
        response_headers={"content-type": "application/vnd.apple.mpegurl"},
        response_status=200,
        manifest_text="#EXTM3U\n#EXTINF:6.0,\nseg-a1.ts\n",
    )
    assert select_hls([initial, fallback, audio_child], "https://vidora.ac/tv/60059/1/1") is fallback
    assert select_hls([initial, fallback, audio_child], "https://vidora.ac/movie/1623160") is initial
    assert as_streamlink_hls_url("hls://https://cdn.example/video.m3u8") == (
        "hls://https://cdn.example/video.m3u8"
    )


def test_ffmpeg_mux_embeds_webvtt_when_subtitle_exists():
    assert build_ffmpeg_mux_command("video.ts", "sub.vtt", "out.mkv") == [
        "ffmpeg",
        "-y",
        "-i",
        "video.ts",
        "-i",
        "sub.vtt",
        "-c",
        "copy",
        "-c:s",
        "webvtt",
        "out.mkv",
    ]


def test_run_command_with_retries_rebuilds_command_and_succeeds(monkeypatch):
    calls: list[list[str]] = []

    def fake_run(cmd, check):
        calls.append(cmd)
        if len(calls) == 1:
            raise subprocess.CalledProcessError(1, cmd)
        return subprocess.CompletedProcess(cmd, 0)

    monkeypatch.setattr("streamgrabber.downloader.subprocess.run", fake_run)
    monkeypatch.setattr("streamgrabber.downloader.time.sleep", lambda _: None)

    run_command_with_retries(lambda attempt: ["streamlink", f"url-{attempt}"], attempts=2)

    assert calls == [["streamlink", "url-1"], ["streamlink", "url-2"]]


def test_run_command_with_retries_calls_before_retry(monkeypatch):
    retries: list[int] = []

    def fake_run(cmd, check):
        if not retries:
            raise subprocess.CalledProcessError(1, cmd)
        return subprocess.CompletedProcess(cmd, 0)

    monkeypatch.setattr("streamgrabber.downloader.subprocess.run", fake_run)
    monkeypatch.setattr("streamgrabber.downloader.time.sleep", lambda _: None)

    run_command_with_retries(lambda attempt: ["cmd", str(attempt)], attempts=2, before_retry=lambda attempt, exc: retries.append(attempt))

    assert retries == [1]


def test_run_command_raises_missing_dependency_error(monkeypatch):
    def fake_run(cmd, check):
        raise FileNotFoundError(2, "No such file or directory", cmd[0])

    monkeypatch.setattr("streamgrabber.downloader.subprocess.run", fake_run)

    with pytest.raises(MissingDependencyError) as exc_info:
        run_command(["streamlink", "arg1"])
    assert exc_info.value.binary == "streamlink"


def test_run_command_with_retries_raises_missing_dependency_error_immediately(monkeypatch):
    calls = []

    def fake_run(cmd, check):
        calls.append(cmd)
        raise FileNotFoundError(2, "No such file or directory", cmd[0])

    monkeypatch.setattr("streamgrabber.downloader.subprocess.run", fake_run)

    with pytest.raises(MissingDependencyError) as exc_info:
        run_command_with_retries(lambda attempt: ["streamlink", str(attempt)], attempts=5)

    assert exc_info.value.binary == "streamlink"
    assert len(calls) == 1  # Did not waste retries when executable is missing


def test_mux_raises_missing_dependency_error_on_file_not_found(monkeypatch, tmp_path):
    def fake_run(cmd, check):
        raise FileNotFoundError(2, "No such file or directory", cmd[0])

    monkeypatch.setattr("streamgrabber.muxer.subprocess.run", fake_run)

    out_file = tmp_path / "out.mkv"
    with pytest.raises(MissingDependencyError) as exc_info:
        mux("in.ts", None, str(out_file))

    assert exc_info.value.binary == "ffmpeg"
