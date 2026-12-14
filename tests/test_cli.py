from typer.testing import CliRunner

from streamgrabber.cli import app
from streamgrabber.models import Capture
from streamgrabber.vaplayer import EpisodeInfo

runner = CliRunner()


def test_movie_without_stream_urls_exits_gracefully_without_index_error(monkeypatch):
    monkeypatch.setattr("streamgrabber.cli.normalize_input_url", lambda value, **kwargs: value)
    monkeypatch.setattr(
        "streamgrabber.cli.episode_info",
        lambda media_id, media_type, season=None, episode=None: EpisodeInfo(
            season=1,
            episode=1,
            title="Batman 1989",
            file_name="Batman.1989.mp4",
            stream_urls=[],
            eps={},
            default_subs=[],
        ),
    )

    result = runner.invoke(app, ["https://streamimdb.ru/embed/movie/tt0096895"])
    assert result.exit_code == 1
    assert "Stream unavailable:" in result.output
    assert "IndexError" not in result.output


def test_tv_embed_without_episode_options_does_not_invoke_playwright(monkeypatch):
    monkeypatch.setattr("streamgrabber.cli.normalize_input_url", lambda value, **kwargs: value)
    called = False

    async def fake_capture(*args, **kwargs):
        nonlocal called
        called = True
        return []

    monkeypatch.setattr("streamgrabber.cli.capture_streams", fake_capture)

    result = runner.invoke(app, ["https://streamimdb.ru/embed/tv/tt3032476"])
    assert result.exit_code == 2
    assert called is False
    assert "--episodes" in result.output
    assert "--season N --episode N" in result.output


def test_tv_embed_with_list_and_no_season_prints_episodes(monkeypatch):
    monkeypatch.setattr("streamgrabber.cli.normalize_input_url", lambda value, **kwargs: value)
    monkeypatch.setattr(
        "streamgrabber.cli.episode_info",
        lambda media_id, media_type, season=None, episode=None: EpisodeInfo(
            season=1,
            episode=1,
            title="Better Call Saul 2015",
            file_name="",
            stream_urls=[],
            eps={"1": ["1", "2"]},
            default_subs=[],
        ),
    )

    result = runner.invoke(app, ["https://streamimdb.ru/embed/tv/tt3032476", "--list"])
    assert result.exit_code == 0
    assert "Better Call Saul 2015" in result.output
    assert '"episodes"' in result.output


def test_tv_episode_without_stream_urls_exits_gracefully_without_index_error(monkeypatch):
    monkeypatch.setattr("streamgrabber.cli.normalize_input_url", lambda value, **kwargs: value)
    monkeypatch.setattr(
        "streamgrabber.cli.episode_info",
        lambda media_id, media_type, season=None, episode=None: EpisodeInfo(
            season=1,
            episode=1,
            title="Better Call Saul 2015",
            file_name="",
            stream_urls=[],
            eps={"1": ["1"]},
            default_subs=[],
        ),
    )

    result = runner.invoke(
        app,
        ["https://streamimdb.ru/embed/tv/tt3032476", "--season", "1", "--episode", "1"],
    )
    assert result.exit_code == 1
    assert "Stream unavailable:" in result.output
    assert "IndexError" not in result.output


def test_invalid_imdb_option_exits_with_code_2():
    result = runner.invoke(app, ["https://example.com/video", "--imdb", "not-an-imdb-id"])
    assert result.exit_code == 2
    assert "Invalid IMDb ID" in result.output


def test_generic_url_mode_prints_imdb_subtitle_search_comment(monkeypatch):
    async def fake_capture(*args, **kwargs):
        return [
            Capture(
                url="https://cdn.example/master.m3u8",
                kind="hls",
                headers={"referer": "https://example.com/"},
                page_title="Example Video",
            )
        ]

    monkeypatch.setattr("streamgrabber.cli.capture_streams", fake_capture)
    monkeypatch.setattr(
        "streamgrabber.cli.fetch_text",
        lambda url, user_agent, referer: "#EXTM3U\n#EXT-X-STREAM-INF:BANDWIDTH=1000,RESOLUTION=1280x720\n720.m3u8\n",
    )

    result = runner.invoke(
        app,
        [
            "https://example.com/watch",
            "--imdb",
            "tt0096895",
            "--subtitle-lang",
            "tr",
            "--print-command",
        ],
    )
    assert result.exit_code == 0
    assert "# subtitle search: imdb=tt0096895 lang=tur" in result.output
