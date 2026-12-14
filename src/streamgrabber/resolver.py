from __future__ import annotations

import re
from collections.abc import Callable
from urllib.parse import urlparse

from .tmdb import find_tmdb_title

VIDORA_BASE = "https://vidora.ac"
IMDB_ID_RE = re.compile(r"tt\d{7,10}", re.I)
VIDORA_MOVIE_RE = re.compile(r"^/movie/(\d+)/?$")
VIDORA_TV_RE = re.compile(r"^/tv/(\d+)(?:/(\d+)/(\d+))?/?$")


def extract_imdb_id(value: str) -> str | None:
    match = IMDB_ID_RE.search(value.strip())
    return match.group(0).lower() if match else None


def vidora_url(tmdb_id: int | str, media_type: str = "movie", season: int = 1, episode: int = 1) -> str:
    if media_type == "tv":
        return f"{VIDORA_BASE}/tv/{tmdb_id}/{season}/{episode}"
    return f"{VIDORA_BASE}/movie/{tmdb_id}"


def parse_vidora_url(url: str) -> tuple[str, int, int | None, int | None] | None:
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    if host != "vidora.ac" and not host.endswith(".vidora.ac"):
        return None
    movie = VIDORA_MOVIE_RE.fullmatch(parsed.path)
    if movie:
        return "movie", int(movie.group(1)), None, None
    tv = VIDORA_TV_RE.fullmatch(parsed.path)
    if tv:
        tmdb_id, season, episode = tv.groups()
        return "tv", int(tmdb_id), int(season or 1), int(episode or 1)
    return None


def _normalize_vidora_url(url: str, season: int | None, episode: int | None) -> str | None:
    path = urlparse(url).path
    movie = VIDORA_MOVIE_RE.fullmatch(path)
    if movie:
        return vidora_url(movie.group(1))
    tv = VIDORA_TV_RE.fullmatch(path)
    if tv:
        tmdb_id, path_season, path_episode = tv.groups()
        return vidora_url(
            tmdb_id,
            "tv",
            season if season is not None else int(path_season or 1),
            episode if episode is not None else int(path_episode or 1),
        )
    return None


def _normalize_tmdb_web_url(url: str, season: int | None, episode: int | None) -> str | None:
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    if host != "themoviedb.org" and not host.endswith(".themoviedb.org"):
        return None
    parts = [part for part in parsed.path.split("/") if part]
    if len(parts) >= 2 and parts[0] in {"movie", "tv"}:
        id_match = re.match(r"^(\d+)(?:-|$)", parts[1])
        if not id_match:
            return None
        tmdb_id = id_match.group(1)
        if parts[0] == "movie":
            return vidora_url(tmdb_id)
        return vidora_url(
            tmdb_id,
            "tv",
            season if season is not None else 1,
            episode if episode is not None else 1,
        )
    return None


def normalize_input_url(
    value: str,
    *,
    season: int | None = None,
    episode: int | None = None,
    tmdb_match_resolver: Callable[[str], tuple[str, int]] = find_tmdb_title,
) -> str:
    raw = value.strip()
    parsed = urlparse(raw)
    host = (parsed.hostname or "").lower()

    if host == "vidora.ac" or host.endswith(".vidora.ac"):
        normalized = _normalize_vidora_url(raw, season, episode)
        return normalized or raw

    normalized_tmdb = _normalize_tmdb_web_url(raw, season, episode)
    if normalized_tmdb:
        return normalized_tmdb

    if raw.isdigit():
        return vidora_url(raw)

    imdb_id = extract_imdb_id(raw)
    legacy_streamimdb = host == "streamimdb.ru" or host.endswith(".streamimdb.ru")
    is_imdb_input = (
        not parsed.scheme
        or host == "imdb.com"
        or host.endswith(".imdb.com")
        or host == "playimdb.com"
        or host.endswith(".playimdb.com")
        or legacy_streamimdb
    )
    if imdb_id and is_imdb_input:
        media_type, tmdb_id = tmdb_match_resolver(imdb_id)
        return vidora_url(tmdb_id, media_type, season or 1, episode or 1)
    return raw
