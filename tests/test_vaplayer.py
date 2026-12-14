import json
from urllib.error import HTTPError

import pytest

from streamgrabber.exceptions import StreamUnavailableError
from streamgrabber.vaplayer import (
    EpisodeInfo,
    build_streamdata_url,
    episode_info,
    episode_output_name,
    movie_output_name,
    parse_media_id_from_url,
    require_stream_url,
)


def test_parse_media_id_from_streamimdb_embed_url():
    media_type, media_id = parse_media_id_from_url('https://streamimdb.ru/embed/tv/tt3032476')
    assert media_type == 'tv'
    assert media_id == 'tt3032476'


def test_parse_media_id_from_movie_embed_url():
    media_type, media_id = parse_media_id_from_url('https://streamimdb.ru/embed/movie/tt0096895')
    assert media_type == 'movie'
    assert media_id == 'tt0096895'


def test_build_streamdata_url_for_episode():
    assert build_streamdata_url('tt3032476', 'tv', season=1, episode=2) == (
        'https://streamdata.vaplayer.ru/api.php?imdb=tt3032476&type=tv&season=1&episode=2'
    )


def test_episode_output_name_uses_file_name_season_episode():
    assert episode_output_name(
        title='Better Call Saul 2015',
        season=1,
        episode=2,
        file_name='Better.Call.Saul.S01.1080p.BluRay.x264-Scene/better.call.saul.s01e02.1080p.bluray.x264.mkv',
    ) == 'Better Call Saul 2015 S01E02.mkv'


def test_movie_output_name_uses_clean_api_title():
    assert movie_output_name('Batman 1989', 'Batman (1989) [1080p]/Batman.1989.1080p.BluRay.x264.YIFY.mp4') == 'Batman 1989.mkv'


def test_require_stream_url_returns_first_url():
    info = EpisodeInfo(
        season=1,
        episode=1,
        title='Batman 1989',
        file_name='',
        stream_urls=['https://cdn.example/master.m3u8'],
        eps={},
        default_subs=[],
    )
    assert require_stream_url(info) == 'https://cdn.example/master.m3u8'


def test_require_stream_url_raises_stream_unavailable_when_empty():
    info = EpisodeInfo(
        season=1,
        episode=1,
        title='Batman 1989',
        file_name='',
        stream_urls=[],
        eps={},
        default_subs=[],
    )
    with pytest.raises(StreamUnavailableError) as exc_info:
        require_stream_url(info)
    assert 'Batman 1989' in str(exc_info.value)


def test_episode_info_raises_stream_unavailable_on_http_error(monkeypatch):
    def fake_urlopen(req, timeout=30):
        raise HTTPError(req.full_url, 502, 'Bad Gateway', hdrs=None, fp=None)

    monkeypatch.setattr('streamgrabber.vaplayer.urlopen', fake_urlopen)
    with pytest.raises(StreamUnavailableError):
        episode_info('tt0096895', 'movie')


def test_episode_info_handles_cast_urls_without_stream_urls_gracefully(monkeypatch):
    payload = {
        'status_code': '200',
        'data': {
            'title': 'Batman 1989',
            'cast_urls': ['https://cdn.example/master.m3u8'],
        },
        'default_subs': [],
    }

    class FakeResponse:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self):
            return json.dumps(payload).encode('utf-8')

    monkeypatch.setattr('streamgrabber.vaplayer.urlopen', lambda req, timeout=30: FakeResponse())
    info = episode_info('tt0096895', 'movie')
    assert info.stream_urls == []
    with pytest.raises(StreamUnavailableError):
        require_stream_url(info)
