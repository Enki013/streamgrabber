# Streamgrabber — TMDB/Vidora HLS/M3U8 Video Downloader

`streamgrabber` is a Python CLI stream downloader for movies and TV shows. It opens Vidora movie or episode pages, captures their HLS streams, and can download them to MKV with `ffmpeg`.

It uses a browser to detect HLS requests from Vidora's player and keeps the player request headers when downloading.

If Streamgrabber saves you time, consider giving the repo a star ⭐

[![PyPI version](https://img.shields.io/pypi/v/streamgrabber.svg)](https://pypi.org/project/streamgrabber/)
[![Python](https://img.shields.io/pypi/pyversions/streamgrabber.svg)](https://pypi.org/project/streamgrabber/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

## Installation

```bash
pipx install streamgrabber
```

> `pipx` is the recommended way to install CLI tools — it isolates dependencies automatically.
> Install pipx with `brew install pipx` (macOS) or `pip install pipx`.

Alternatively with pip:

```bash
pip install streamgrabber
```

After installation, verify it works:

```bash
streamgrabber --help
```

## TMDB setup

Vidora requires a numeric TMDB ID. Direct Vidora URLs and numeric TMDB IDs work without a TMDB API credential. IMDb IDs and season listing use TMDB's API, so configure a TMDB Read Access Token:

```bash
export TMDB_API_READ_ACCESS_TOKEN='your-read-access-token'
```

You can also set `TMDB_API_KEY` to a TMDB v3 API key. Do not commit either credential to the repository.
TMDB explains where to create these credentials in its [application authentication guide](https://developer.themoviedb.org/docs/authentication-application).

## Quick examples

```bash
streamgrabber 'https://vidora.ac/movie/1623160' --list
streamgrabber 'https://vidora.ac/tv/60059/1/1' --list
streamgrabber 'https://www.imdb.com/title/tt3032476' --season 1 --episode 1 --list
```

## What Streamgrabber does

- Vidora video downloader for movies and TV episodes.
- HLS/M3U8 stream downloader with browser header preservation.
- Can list and download TV seasons using TMDB metadata.
- Selects a subtitle language in Vidora's player, captures the requested subtitle file, and muxes it into MKV.
- Can synchronize the selected subtitle to the downloaded audio with `ffsubsync`.
- CLI workflow powered by Playwright, streamlink, yt-dlp, ffmpeg, and ffsubsync.

## Features

- Captures `.m3u8`, `.mpd`, `.vtt`, `.srt` requests from dynamic web/player pages.
- Preserves important request headers such as `User-Agent` and `Referer`.
- Uses `streamlink` by default for HLS downloads.
- Supports `yt-dlp` as an alternate downloader.
- Uses `ffmpeg` to mux output to `.mkv`.
- Automatically selects **best quality** if you do not pass `--quality`.
- Automatically generates the output filename if you do not pass `--output`.
- Accepts Vidora URLs, TMDB movie/TV pages, numeric TMDB IDs, and IMDb IDs. IMDb conversion needs the TMDB token described above.
- Builds Vidora TV URLs from the TMDB ID and `--season` / `--episode` options.

## How It Works

Streamgrabber automates the entire video extraction and processing pipeline by acting as a headless browser to sniff out hidden stream URLs and subtitles.

```mermaid
graph TD
    A["Vidora URL\n(TMDb ID / Episode)"] --> B["Playwright Chromium\n(Network Interceptor)"]
    B --> C{"Captures Data"}
    
    C -- "HLS / M3U8" --> D["Video Downloader\n(streamlink / yt-dlp)"]
    C -- "VTT / SRT" --> E["Subtitle Processor"]
    C -- "TMDB episodes" --> F["Series Tracker\n(Navigates episodes)"]
    
    F -.->|"Next Episode URL"| B
    
    D --> G["ffsubsync\n(Audio Sync)"]
    E --> G
    
    D --> H["ffmpeg\n(MKV Muxer)"]
    G --> H
    
    H --> I["Final Output\n(.mkv)"]

    classDef input fill:#3498db,stroke:#2980b9,stroke-width:2px,color:#fff
    classDef browser fill:#9b59b6,stroke:#8e44ad,stroke-width:2px,color:#fff
    classDef extract fill:#e67e22,stroke:#d35400,stroke-width:2px,color:#fff
    classDef tool fill:#2ecc71,stroke:#27ae60,stroke-width:2px,color:#fff
    classDef output fill:#1abc9c,stroke:#16a085,stroke-width:2px,color:#fff

    class A input
    class B browser
    class C,F extract
    class D,E,G,H tool
    class I output
```

## Requirements

- Python 3.11+
- Playwright Chromium
- `streamlink` (used by default for HLS stream downloading)
- `ffmpeg` / `ffprobe` (used for muxing into MKV)
- `yt-dlp` (optional alternate downloader)
- `ffsubsync` (optional, for automatic subtitle synchronization)

### Installing external tools

**macOS (Homebrew):**
```bash
brew install ffmpeg streamlink yt-dlp
pip install ffsubsync
```

**Windows (winget / pip):**
```powershell
winget install Streamlink.Streamlink Gyan.FFmpeg yt-dlp
pip install ffsubsync
```
*(Alternatively, install `streamlink` with `pip install streamlink`)*

**Linux (Debian / Ubuntu):**
```bash
sudo apt install ffmpeg streamlink yt-dlp
pip install ffsubsync
```

Check the local setup:

```bash
streamgrabber doctor
```

Expected checks:

```text
ffmpeg              OK
ffprobe             OK
streamlink          OK
yt-dlp              OK
ffsubsync           OK
playwright chromium OK
```

If Playwright Chromium is missing:

```bash
python -m playwright install chromium
```

## Command name

Use the primary command:

```bash
streamgrabber
```

Installations from this repository expose `streamgrabber`. If your shell still runs an older Node prototype, remove or overwrite that old executable from your `PATH`.

## Basic usage

### Supported input forms

You can pass a direct embed URL:

```bash
streamgrabber 'https://vidora.ac/movie/268'
streamgrabber 'https://vidora.ac/tv/60059/1/1'
```

You can also pass a numeric TMDB ID or TMDB title URL:

```bash
streamgrabber 1623160
streamgrabber 'https://www.themoviedb.org/movie/1623160'
```

For a TV show, provide a Vidora episode URL:

```bash
streamgrabber 'https://vidora.ac/tv/60059/1/2'
```

Or pass a TMDB TV page with the episode options:

```bash
streamgrabber 'https://www.themoviedb.org/tv/60059' --season 1 --episode 2
```

IMDb inputs resolve through TMDB's `/find` endpoint and need the token described in [TMDB setup](#tmdb-setup).

### TMDB movie example

List streams for a movie by TMDB ID:

```bash
streamgrabber 'https://vidora.ac/movie/1623160' --list
```

Download it with defaults:

```bash
streamgrabber 'https://vidora.ac/movie/1623160'
```

Defaults still apply:

- quality: `best`
- output filename: automatic

Example automatic output:

```text
Batman 1989.mkv
```

### List detected streams

```bash
streamgrabber 'https://vidora.ac/tv/60059/1/1' --list
```

This prints the captured HLS URL, available quality variants, any subtitle requests seen, and the planned output path.

### Download without specifying quality or filename

```bash
streamgrabber 'https://vidora.ac/tv/60059/1/1'
```

Defaults:

- quality: `best`
- output: automatically generated from the detected source/title
- container: `.mkv`

Example automatic output name:

```text
Better Call Saul 2015 1-1.mkv
```

For season downloads, filenames include the TMDB show ID and season/episode:

```text
Better Call Saul 2015 S01E02.mkv
```

### Download best quality explicitly

This is equivalent to omitting `--quality`:

```bash
streamgrabber 'https://vidora.ac/tv/60059/1/1' --quality best
```

### Download a specific quality

```bash
streamgrabber 'https://vidora.ac/tv/60059/1/1' --quality 720
```

or:

```bash
streamgrabber 'https://vidora.ac/tv/60059/1/1' --quality 360
```

### Manually choose output filename

```bash
streamgrabber 'https://vidora.ac/tv/60059/1/1' --quality 720 --output 'Better Call Saul S01E01.mkv'
```

Short options also work:

```bash
streamgrabber 'https://vidora.ac/tv/60059/1/1' -q 720 -o 'Better Call Saul S01E01.mkv'
```

### Short test download

Useful before downloading a full episode:

```bash
streamgrabber 'https://vidora.ac/tv/60059/1/1' --quality 360 --duration 00:00:10 --output sample.mkv
```

### Print commands without downloading

```bash
streamgrabber 'https://vidora.ac/tv/60059/1/1' --print-command
```

or:

```bash
streamgrabber 'https://vidora.ac/tv/60059/1/1' --commands
```

## TV season / episode mode

Vidora's TV URL includes the TMDB show ID, season, and episode:

```text
https://vidora.ac/tv/60059/1/1
```

`--season` and `--episode` can set or override those path values. The `--episodes` and `--all-episodes` options query TMDB and need a TMDB API credential.

### List all available seasons and episodes

```bash
streamgrabber 'https://vidora.ac/tv/60059/1/1' --episodes
```

Example result:

```json
{
  "tmdb_id": 60059,
  "episodes": {
    "1": [1, 2, 3, 4, 5, 6, 7, 8, 9, 10],
    "2": [1, 2, 3, 4, 5, 6, 7, 8, 9, 10],
    "6": [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13]
  }
}
```

### List one season

```bash
streamgrabber 'https://vidora.ac/tv/60059/1/1' --season 1 --all-episodes --list
```

Example:

```json
{
  "season": 1,
  "episodes": [1,2,3,4,5,6,7,8,9,10]
}
```

### Download one episode

```bash
streamgrabber 'https://vidora.ac/tv/60059/1/1' --season 1 --episode 2
```

The episode is requested from the Vidora URL built with these values. Without `--output`, its filename uses the title text reported by the player when available.

### Download one episode with quality

```bash
streamgrabber 'https://vidora.ac/tv/60059/1/1' --season 1 --episode 2 --quality 720
```

### Download an entire season

```bash
streamgrabber 'https://vidora.ac/tv/60059/1/1' --season 1 --all-episodes
```

The tool opens a separate Vidora URL for each episode so the player can request a fresh stream.
`--download-retries N` retries failed episodes, and `--stop-on-error` stops after the first failure.

This downloads every episode in S01 sequentially, generating filenames like:

```text
tmdb-60059-S01E01.mkv
tmdb-60059-S01E02.mkv
tmdb-60059-S01E03.mkv
...
tmdb-60059-S01E10.mkv
```

### Download an entire season at 720p

```bash
streamgrabber 'https://vidora.ac/tv/60059/1/1' --season 1 --all-episodes --quality 720
```

### Download an entire season into a directory

```bash
mkdir -p downloads/better-call-saul-s01

streamgrabber 'https://vidora.ac/tv/60059/1/1' --season 1 --all-episodes --quality best --output downloads/better-call-saul-s01
```

When `--output` is a directory path in season mode, every episode is saved there with an automatic filename.

## Subtitles

For Vidora URLs, `--subtitle-lang` chooses a language in the player's Captions menu and captures the subtitle file requested by that selection. For example:

```bash
streamgrabber 'https://vidora.ac/tv/60059/1/1' --subtitle-lang tr --list
streamgrabber 'https://vidora.ac/tv/60059/1/1' --subtitle-lang tr
```

Language aliases such as `tr`, `tur`, and `turkish` are accepted. When downloading, the subtitle is synchronized to the video audio with `ffsubsync` by default; use `--no-sync-subtitles` to skip synchronization. `--subtitle-offset` applies an additional timing adjustment.

## Downloader options

Default downloader:

```text
streamlink
```

Use `yt-dlp` instead:

```bash
streamgrabber 'https://vidora.ac/tv/60059/1/1' --downloader yt-dlp --output video.mkv
```

For most captured HLS streams, `streamlink` is the recommended default.

## Browser behavior

The tool starts with a headless Playwright browser.

If headless mode does not capture a stream, it automatically retries with an automated visible browser window.

Disable the fallback:

```bash
streamgrabber 'URL' --no-fallback
```

Force visible browser mode:

```bash
streamgrabber 'URL' --headed --list
```

## Output naming

If you do not pass `--output`, `streamgrabber` tries to generate a useful `.mkv` filename automatically.

Normal capture mode:

1. Finds the iframe/frame that emitted the HLS/DASH request.
2. Reads visible source/player text from that frame.
3. Filters noise like `Player`, `S01`, `E01`, `S01E01`, timestamps, ad labels, and control labels.
4. Uses the best source name it finds.
5. Falls back to useful title text if needed.

Season downloads:

- Use `tmdb-{id}-SxxExx.mkv` filenames.

Example:

```text
tmdb-60059-S01E02.mkv
```

## Verified sample

The URL below was verified during development:

```text
https://vidora.ac/tv/60059/1/1
```

Verified behavior: the movie and TV player flows both captured HLS. TV capture now waits for Vidora's delayed fallback, selects its master playlist rather than the trailing audio-only playlist, and can capture a selected VTT subtitle. A short TV download produced H.264 video, AAC audio, and a WebVTT subtitle stream; full-length downloads and automatic subtitle sync were not part of this check.

## Development

Run tests:

```bash
cd streamgrabber
source .venv/bin/activate
pytest -q
```

Expected at the time of writing:

```text
56 passed
```

## Notes

- This product uses the TMDB API but is not endorsed or certified by TMDB. See TMDB's [find by external ID guide](https://developer.themoviedb.org/docs/finding-data).
- Signed stream URLs can expire, so run the capture again to obtain a fresh URL before downloading.
- DRM-protected streams are not supported.
- Use this tool only for content you are authorized to access and download.
