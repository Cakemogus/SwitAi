"""
PHOTOMODE.PY — РЕЖИМ «ОБЩЕНИЕ ТОЛЬКО ФОТКАМИ»
============================================
Пишешь боту слово/фразу — он отвечает фоткой по этому запросу из Википедии
(потом из Wikimedia Commons). Например: «привет» -> фотка «привет».

Нейросети не используются: только публичные API Wikipedia / Commons, ключи не нужны.
"""

import logging
import re

import httpx

import llm

log = logging.getLogger(__name__)

HEADERS = {"User-Agent": "SwitAI/2.0 (Telegram bot; https://t.me/cakemogus)"}
OK_MIME = ("image/jpeg", "image/png", "image/webp")
MAX_BYTES = 9 * 1024 * 1024          # лимит Telegram на фото — 10 МБ
THUMB_WIDTH = 900
WIKI_LANGS = ("ru", "en")            # сначала русская Википедия, потом английская

_CLEAN_RE = re.compile(r"[^\w\s-]", re.UNICODE)


def make_query(text: str) -> str:
    """Убираем «свит», знаки препинания, лишние пробелы."""
    text = re.sub(r"(?<!\w)свит(?!\w)", " ", text or "", flags=re.IGNORECASE)
    text = _CLEAN_RE.sub(" ", text)
    return re.sub(r"\s+", " ", text).strip()[:100]


def _variants(query: str):
    """Полная фраза, затем самое длинное слово (если фраза из нескольких слов)."""
    out = [query]
    words = sorted(set(query.split()), key=len, reverse=True)
    if len(query.split()) > 1 and words and len(words[0]) >= 3:
        out.append(words[0])
    return out


async def _get_json(url: str, params: dict):
    try:
        resp = await llm.client().get(url, params=params, headers=HEADERS, timeout=httpx.Timeout(15.0, connect=8.0))
        if resp.status_code == 200:
            return resp.json()
        log.warning("Wiki API статус %s", resp.status_code)
    except (httpx.HTTPError, ValueError) as e:
        log.warning("Wiki API ошибка: %s", str(e)[:80])
    return None


async def _from_wikipedia(lang: str, query: str):
    """(url картинки, подпись, ссылка на статью) или None."""
    data = await _get_json(f"https://{lang}.wikipedia.org/w/api.php", {
        "action": "query", "format": "json", "generator": "search",
        "gsrsearch": query, "gsrlimit": 10,
        "prop": "pageimages|info", "piprop": "thumbnail", "pithumbsize": THUMB_WIDTH,
        "pilimit": 10, "inprop": "url",
    })
    pages = ((data or {}).get("query") or {}).get("pages") or {}
    for page in sorted(pages.values(), key=lambda p: p.get("index", 999)):
        thumb = (page.get("thumbnail") or {}).get("source")
        if thumb:
            return thumb, page.get("title", query), page.get("fullurl", "")
    return None


async def _from_commons(query: str):
    data = await _get_json("https://commons.wikimedia.org/w/api.php", {
        "action": "query", "format": "json", "generator": "search",
        "gsrsearch": query, "gsrnamespace": 6, "gsrlimit": 10,
        "prop": "imageinfo", "iiprop": "url|mime", "iiurlwidth": THUMB_WIDTH,
    })
    pages = ((data or {}).get("query") or {}).get("pages") or {}
    for page in sorted(pages.values(), key=lambda p: p.get("index", 999)):
        info = (page.get("imageinfo") or [{}])[0]
        if info.get("mime") in OK_MIME and info.get("thumburl"):
            title = re.sub(r"^File:|\.\w+$", "", page.get("title", query))
            return info["thumburl"], title, info.get("descriptionurl", "")
    return None


async def _download(url: str):
    try:
        resp = await llm.client().get(url, headers=HEADERS, timeout=httpx.Timeout(30.0, connect=8.0))
        ctype = resp.headers.get("content-type", "")
        if resp.status_code == 200 and ctype.startswith("image") and len(resp.content) <= MAX_BYTES:
            return resp.content
        log.warning("Картинка не скачалась: %s %s", resp.status_code, ctype)
    except httpx.HTTPError as e:
        log.warning("Ошибка скачивания: %s", str(e)[:80])
    return None


async def find_photo(text: str):
    """
    Возвращает (bytes, подпись) или None, если ничего не нашлось.
    Порядок: Википедия (ru, en) -> Commons, для полной фразы, потом для самого длинного слова.
    """
    query = make_query(text)
    if not query:
        return None
    for q in _variants(query):
        candidates = [lambda lang=lang: _from_wikipedia(lang, q) for lang in WIKI_LANGS]
        candidates.append(lambda: _from_commons(q))
        for make in candidates:
            found = await make()
            if not found:
                continue
            url, title, page_url = found
            data = await _download(url)
            if data:
                caption = f"📷 {title}" + (f"\n{page_url}" if page_url else "")
                return data, caption[:1000]
    return None
