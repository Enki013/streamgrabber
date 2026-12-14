from __future__ import annotations

import json
import os
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

TMDB_API = "https://api.themoviedb.org/3"


def tmdb_get(path: str, *, params: dict[str, str] | None = None) -> dict:
    """Call the TMDB v3 API using the user's read token or v3 API key."""
    token = os.getenv("TMDB_API_READ_ACCESS_TOKEN", "").strip()
    api_key = os.getenv("TMDB_API_KEY", "").strip()
    query = dict(params or {})
    headers = {"Accept": "application/json", "User-Agent": "streamgrabber/0.1.1"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    elif api_key:
        query["api_key"] = api_key
    else:
        raise RuntimeError(
            "TMDB metadata lookup needs a TMDB credential. Set "
            "TMDB_API_READ_ACCESS_TOKEN (recommended) or TMDB_API_KEY."
        )

    url = f"{TMDB_API}/{path.lstrip('/')}"
    if query:
        url += "?" + urlencode(query)
    request = Request(url, headers=headers)
    try:
        with urlopen(request, timeout=20) as response:
            payload = json.loads(response.read().decode("utf-8", "replace"))
    except HTTPError as exc:
        raise RuntimeError(f"TMDB API returned HTTP {exc.code} for {path}.") from exc
    except URLError as exc:
        raise RuntimeError(f"Could not reach the TMDB API: {exc.reason}") from exc
    except json.JSONDecodeError as exc:
        raise RuntimeError("TMDB returned an invalid JSON response.") from exc
    if not isinstance(payload, dict):
        raise RuntimeError("TMDB returned an unexpected response.")
    return payload


def find_tmdb_title(imdb_id: str) -> tuple[str, int]:
    payload = tmdb_get(f"find/{imdb_id}", params={"external_source": "imdb_id"})
    for result_type, key in (("movie", "movie_results"), ("tv", "tv_results")):
        results = payload.get(key) or []
        if results:
            try:
                return result_type, int(results[0]["id"])
            except (KeyError, TypeError, ValueError) as exc:
                raise RuntimeError("TMDB returned a title without a valid ID.") from exc
    raise RuntimeError(f"TMDB could not find a movie or TV show for IMDb ID {imdb_id}.")


def tv_seasons_and_episodes(tmdb_id: int) -> dict[str, list[int]]:
    show = tmdb_get(f"tv/{tmdb_id}")
    episodes: dict[str, list[int]] = {}
    for season in show.get("seasons") or []:
        season_number = int(season.get("season_number", -1))
        if season_number < 0:
            continue
        details = tmdb_get(f"tv/{tmdb_id}/season/{season_number}")
        numbers = []
        for episode in details.get("episodes") or []:
            try:
                numbers.append(int(episode["episode_number"]))
            except (KeyError, TypeError, ValueError):
                continue
        episodes[str(season_number)] = sorted(set(numbers))
    return episodes
