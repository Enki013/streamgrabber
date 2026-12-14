import json

from streamgrabber import tmdb


class FakeResponse:
    def __init__(self, payload):
        self.payload = json.dumps(payload).encode()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self):
        return self.payload


def test_find_tmdb_title_uses_read_access_token(monkeypatch):
    seen = {}

    def fake_urlopen(request, timeout):
        seen["url"] = request.full_url
        seen["authorization"] = request.get_header("Authorization")
        seen["timeout"] = timeout
        return FakeResponse({"movie_results": [{"id": 268}], "tv_results": []})

    monkeypatch.setenv("TMDB_API_READ_ACCESS_TOKEN", "test-token")
    monkeypatch.delenv("TMDB_API_KEY", raising=False)
    monkeypatch.setattr(tmdb, "urlopen", fake_urlopen)

    assert tmdb.find_tmdb_title("tt0096895") == ("movie", 268)
    assert seen["url"] == "https://api.themoviedb.org/3/find/tt0096895?external_source=imdb_id"
    assert seen["authorization"] == "Bearer test-token"


def test_find_tmdb_title_uses_tv_result(monkeypatch):
    monkeypatch.setenv("TMDB_API_READ_ACCESS_TOKEN", "test-token")
    monkeypatch.setattr(
        tmdb,
        "urlopen",
        lambda request, timeout: FakeResponse({"movie_results": [], "tv_results": [{"id": 60059}]}),
    )
    assert tmdb.find_tmdb_title("tt3032476") == ("tv", 60059)


def test_tmdb_key_is_required(monkeypatch):
    monkeypatch.delenv("TMDB_API_READ_ACCESS_TOKEN", raising=False)
    monkeypatch.delenv("TMDB_API_KEY", raising=False)
    try:
        tmdb.find_tmdb_title("tt0096895")
    except RuntimeError as exc:
        assert "TMDB_API_READ_ACCESS_TOKEN" in str(exc)
    else:
        raise AssertionError("expected a missing credential error")


def test_tv_seasons_and_episodes_reads_each_season(monkeypatch):
    responses = {
        "tv/60059": {"seasons": [{"season_number": 0}, {"season_number": 1}]},
        "tv/60059/season/0": {"episodes": [{"episode_number": 1}]},
        "tv/60059/season/1": {"episodes": [{"episode_number": 2}, {"episode_number": 1}]},
    }
    monkeypatch.setattr(tmdb, "tmdb_get", lambda path, params=None: responses[path])
    assert tmdb.tv_seasons_and_episodes(60059) == {"0": [1], "1": [1, 2]}
