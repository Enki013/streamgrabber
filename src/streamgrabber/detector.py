from __future__ import annotations

import asyncio
import re

from playwright.async_api import async_playwright, Request, Response, Page, Browser, Frame

from .models import Capture
from .resolver import parse_vidora_url
from .source_name import choose_source_name

MEDIA_RE = re.compile(r"\.(m3u8|mpd|vtt|srt)(?:\?|$)", re.I)
WEAK_TITLES = {"player", "embed", "video", ""}


def classify_url(url: str, content_type: str = "") -> str | None:
    lower = url.lower()
    ct = content_type.lower()
    if ".vtt" in lower or "text/vtt" in ct:
        return "vtt"
    if ".srt" in lower or "subrip" in ct:
        return "srt"
    if ".mpd" in lower or "dash+xml" in ct:
        return "dash"
    if ".m3u8" in lower or "mpegurl" in ct:
        return "hls"
    return None


async def _click_play_candidates(scope: Page | Frame) -> None:
    selectors = [
        "button:has-text('Play')",
        "[aria-label*='Play' i]",
        "button",
    ]
    for selector in selectors:
        try:
            loc = scope.locator(selector).first
            if await loc.count():
                await loc.evaluate("el => el.click()")
                return
        except Exception:
            pass


async def _frame_source_name(frame: Frame) -> str:
    titles: list[str] = []
    visible_text = ""
    try:
        title = await frame.evaluate("document.title || ''")
        if title:
            titles.append(str(title))
    except Exception:
        pass
    try:
        visible_text = str(await frame.evaluate("document.body ? document.body.innerText : ''") or "")
    except Exception:
        pass
    return choose_source_name(titles=titles, visible_text=visible_text)


async def _best_source_name(page: Page) -> str:
    titles: list[str] = []
    visible_texts: list[str] = []
    for frame in page.frames:
        try:
            title = await frame.evaluate("document.title || ''")
            text = str(title).strip()
            if text:
                titles.append(text)
        except Exception:
            pass
        try:
            body_text = await frame.evaluate("document.body ? document.body.innerText : ''")
            if body_text:
                visible_texts.append(str(body_text))
        except Exception:
            pass
    try:
        title = (await page.title()).strip()
        if title:
            titles.append(title)
    except Exception:
        pass

    return choose_source_name(titles=titles, visible_text="\n".join(visible_texts))


async def _source_name_for_url(page: Page, source_url: str | None) -> str:
    if not source_url:
        return ""
    for frame in page.frames:
        if frame.url == source_url:
            return await _frame_source_name(frame)
    return ""


_VIDORA_LANGUAGES = {
    "tur": "Turkish", "eng": "English", "ara": "Arabic", "deu": "German",
    "fra": "French", "spa": "Spanish", "ita": "Italian", "por": "Portuguese",
    "rus": "Russian", "jpn": "Japanese", "kor": "Korean", "zho": "Chinese",
    "nld": "Dutch", "pol": "Polish", "swe": "Swedish", "ukr": "Ukrainian",
}


async def _select_vidora_subtitle(page: Page, language: str) -> None:
    """Use Vidora's own captions menu so its selected subtitle request is captured."""
    normalized = language.strip().lower()
    aliases = {"tr": "tur", "en": "eng", "de": "deu", "fr": "fra", "es": "spa", "pt": "por", "zh": "zho"}
    normalized = aliases.get(normalized, normalized)
    label = _VIDORA_LANGUAGES.get(normalized, language.strip().title())

    # Vidora's video surface intercepts mouse clicks; DOM clicks activate the same UI handlers.
    try:
        is_paused = await page.locator("video").first.evaluate("el => el.paused")
    except Exception:
        is_paused = True
    selectors = ("[aria-label='Play']", "button[aria-label*='Play' i]") if is_paused else ()
    for selector in selectors:
        try:
            play = page.locator(selector).first
            if await play.count():
                await play.evaluate("el => el.click()")
                break
        except Exception:
            pass
    captions = page.locator("[aria-label='Captions']").first
    if not await captions.count():
        captions = page.locator("[aria-label*='caption' i]").first
    if not await captions.count():
        return
    await captions.evaluate("el => el.click()")
    await page.wait_for_timeout(300)

    language_item = page.get_by_text(label, exact=True).last
    if not await language_item.count():
        return
    await language_item.evaluate("el => el.click()")
    await page.wait_for_timeout(400)

    # Prefer VTT, then SRT. Pick a compact interactive row for the requested language.
    clicked = await page.evaluate("""({label}) => {
      const visible = el => !!(el.offsetWidth || el.offsetHeight || el.getClientRects().length);
      const nodes = [...document.querySelectorAll('button,[role="button"],[tabindex]')]
        .filter(el => visible(el) && el.innerText && el.innerText.length < 180);
      const match = kind => nodes
        .filter(el => el.innerText.toLowerCase().includes(label.toLowerCase()) &&
                      el.innerText.toLowerCase().includes(kind))
        .sort((a,b) => a.innerText.length - b.innerText.length)[0];
      const candidate = match('vtt') || match('srt');
      if (!candidate) return false;
      candidate.click();
      return true;
    }""", {"label": label})
    if clicked:
        await page.wait_for_timeout(700)


async def capture_streams(
    url: str,
    *,
    timeout_ms: int = 15000,
    headless: bool = True,
    user_agent: str | None = None,
    subtitle_lang: str | None = None,
) -> list[Capture]:
    found: dict[str, Capture] = {}
    request_headers: dict[str, dict[str, str]] = {}
    page_title: str | None = None

    def remember_request(request: Request) -> None:
        request_headers[request.url] = dict(request.headers)
        kind = classify_url(request.url)
        if kind:
            found[request.url] = Capture(
                url=request.url,
                kind=kind,
                headers=dict(request.headers),
                source_url=request.frame.url if request.frame else url,
                page_title=page_title,
            )

    async def remember_response(response: Response) -> None:
        headers = dict(response.headers)
        content_type = headers.get("content-type", "")
        kind = classify_url(response.url, content_type)
        if kind:
            manifest_text = None
            if kind == "hls" and response.status < 400:
                try:
                    body = await response.text()
                    if body.lstrip().startswith("#EXTM3U"):
                        manifest_text = body
                except Exception:
                    pass
            found[response.url] = Capture(
                url=response.url,
                kind=kind,
                headers=request_headers.get(response.url, {}),
                response_headers=headers,
                response_status=response.status,
                manifest_text=manifest_text,
                source_url=response.request.frame.url if response.request.frame else url,
                page_title=page_title,
            )

    async with async_playwright() as p:
        browser: Browser = await p.chromium.launch(headless=headless)
        context = await browser.new_context(user_agent=user_agent) if user_agent else await browser.new_context()
        page = await context.new_page()
        context.on("request", remember_request)
        context.on("response", lambda response: asyncio.create_task(remember_response(response)))
        await page.goto(url, wait_until="domcontentloaded", timeout=timeout_ms)
        page_title = await _best_source_name(page)
        vidora_info = parse_vidora_url(url)
        is_vidora_tv = bool(vidora_info and vidora_info[0] == "tv")
        # Vidora TV can take around 20 seconds to abandon its first HLS host and
        # request a working fallback manifest. Keep the browser alive for that.
        wait_ms = max(timeout_ms, 35000) if is_vidora_tv else timeout_ms
        for frame in page.frames:
            if frame != page.main_frame:
                await _click_play_candidates(frame)
        await _click_play_candidates(page)
        deadline = asyncio.get_event_loop().time() + wait_ms / 1000
        while asyncio.get_event_loop().time() < deadline:
            page_title = await _best_source_name(page) or page_title
            successful_hls = [
                c for c in found.values()
                if c.kind == "hls" and c.response_status and c.response_status < 400
                and "mpegurl" in c.response_headers.get("content-type", "").lower()
            ]
            if successful_hls and not is_vidora_tv:
                await page.wait_for_timeout(1800)
                if subtitle_lang and "vidora.ac" in (page.url or ""):
                    try:
                        await _select_vidora_subtitle(page, subtitle_lang)
                    except Exception:
                        pass
                break
            if is_vidora_tv:
                fallback_hls = any(
                    c.kind == "hls"
                    and c.response_status and c.response_status < 400
                    and "mpegurl" in c.response_headers.get("content-type", "").lower()
                    and "totallyacdn.fun" not in c.url.lower()
                    for c in found.values()
                )
                try:
                    playing = await page.locator("video").evaluate_all(
                        "vs => vs.some(v => v.readyState >= 2 && v.currentTime >= 1)"
                    )
                except Exception:
                    playing = False
                if fallback_hls and playing:
                    await page.wait_for_timeout(1000)
                    if subtitle_lang:
                        try:
                            await _select_vidora_subtitle(page, subtitle_lang)
                        except Exception:
                            pass
                    break
            await page.wait_for_timeout(500)
        page_title = await _best_source_name(page) or page_title
        for capture in found.values():
            source_name = await _source_name_for_url(page, capture.source_url)
            if source_name:
                capture.page_title = source_name
            elif not capture.page_title or capture.page_title.lower() in WEAK_TITLES:
                capture.page_title = page_title
        await browser.close()
    return list(found.values())
