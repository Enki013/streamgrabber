from streamgrabber.resolver import extract_imdb_id, normalize_input_url, parse_vidora_url, vidora_url


def test_extract_imdb_id_from_bare_id():
    assert extract_imdb_id("tt0096895") == "tt0096895"


def test_extract_imdb_id_from_imdb_title_url():
    assert extract_imdb_id("https://www.imdb.com/title/tt0096895/?ref_=fn_all_ttl_1") == "tt0096895"


def test_vidora_url_builder_handles_movies_and_tv():
    assert vidora_url(268) == "https://vidora.ac/movie/268"
    assert vidora_url(60059, "tv", 1, 2) == "https://vidora.ac/tv/60059/1/2"


def test_normalize_numeric_tmdb_id_to_vidora_movie_url():
    assert normalize_input_url("1623160") == "https://vidora.ac/movie/1623160"


def test_normalize_tmdb_movie_page_to_vidora():
    assert normalize_input_url("https://www.themoviedb.org/movie/268-batman") == "https://vidora.ac/movie/268"


def test_normalize_tmdb_tv_page_uses_requested_episode():
    assert normalize_input_url(
        "https://www.themoviedb.org/tv/60059-better-call-saul", season=1, episode=2
    ) == "https://vidora.ac/tv/60059/1/2"


def test_normalize_imdb_id_through_tmdb_find_result():
    resolve = lambda imdb_id: ("movie", 268)
    assert normalize_input_url("tt0096895", tmdb_match_resolver=resolve) == "https://vidora.ac/movie/268"


def test_normalize_imdb_tv_id_through_tmdb_find_result():
    resolve = lambda imdb_id: ("tv", 60059)
    assert normalize_input_url(
        "https://www.imdb.com/title/tt3032476", season=1, episode=2, tmdb_match_resolver=resolve
    ) == "https://vidora.ac/tv/60059/1/2"


def test_normalize_legacy_streamimdb_url_to_vidora():
    resolve = lambda imdb_id: ("tv", 60059)
    assert normalize_input_url(
        "https://streamimdb.ru/embed/tv/tt3032476", tmdb_match_resolver=resolve
    ) == "https://vidora.ac/tv/60059/1/1"


def test_normalize_existing_vidora_tv_url_and_override_episode():
    assert normalize_input_url(
        "https://vidora.ac/tv/60059/1/1", season=2, episode=5
    ) == "https://vidora.ac/tv/60059/2/5"


def test_parse_vidora_urls():
    assert parse_vidora_url("https://vidora.ac/movie/1623160") == ("movie", 1623160, None, None)
    assert parse_vidora_url("https://vidora.ac/tv/60059/1/2") == ("tv", 60059, 1, 2)
    assert parse_vidora_url("https://example.com/movie/1") is None
