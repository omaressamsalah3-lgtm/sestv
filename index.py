#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
NOVA CINEMA — Nova AI
=====================
خادم الموقع (Flask) الجاهز للنشر على Vercel.

- واجهة واحدة لكل نقاط الـ API:  /api/index?route=<route>
- كاش ذكي داخل الذاكرة + إعادة محاولة تلقائية
- بروكسي للصور + بروكسي ذكي لملفات HLS (m3u8 / مفاتيح تشفير / مقاطع)
- بدون أي مكتبات خارج Flask (مكتبة بايثون القياسية لباقي الأشياء)

المطور: Nova AI — https://youtube.com/Nova AI
"""

from __future__ import annotations

import gzip
import json
import os
import re
import ssl
import subprocess
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Iterable

try:  # Pillow is optional: only used to squeeze posters for a lighter page
    from PIL import Image  # type: ignore
    import io as _io
    HAS_PIL = True
except Exception:  # noqa: BLE001
    HAS_PIL = False

from flask import (
    Flask,
    Response,
    abort,
    jsonify,
    render_template,
    request,
    send_from_directory,
    stream_with_context,
)

# ---------------------------------------------------------------------------
# Paths & constants
# ---------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent.parent
PUBLIC_DIR = BASE_DIR / "public"
TEMPLATE_DIR = BASE_DIR / "templates"

SITE_NAME = "NOVA CINEMA"
SITE_TAGLINE_AR = "أساطير الشاشة، بين يديك"
SITE_VERSION = "1.0.0"

API_BASE = os.environ.get("NOVA_API_BASE", "https://wecima.bar/api.php")
UPSTREAM_REFERER = os.environ.get("NOVA_API_REFERER", "https://wecima.bar/")

API_HEADERS = {
    "User-Agent": "okhttp/4.12.0",
    "X-App-Key": "sv_x9k2m7p4q8n3r6t1w5y0z",
    "X-App-Sig": "0de08ec6cd0526dcc699041ed8e6dfb3",
    "X-App-Chk": "cebe2159",
    "X-Device-ID": "3b29c9ef4e872d8a",
    "X-Device-Name": "Samsung SM-S901B",
}

SSL_CTX = ssl.create_default_context()
SSL_CTX.check_hostname = False
SSL_CTX.verify_mode = ssl.CERT_NONE

APP_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
)

MAX_PROXY_BYTES = 12 * 1024 * 1024  # safety cap for proxied payloads

# ---------------------------------------------------------------------------
# MySeed integration constants
# ---------------------------------------------------------------------------
BASE_URL = "https://m.myseed.tv"
GATEWAY_REFERER = "https://d.myseed.tv/"
WEB_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
)

SSL_CTX = ssl.create_default_context()
SSL_CTX.check_hostname = False
SSL_CTX.verify_mode = ssl.CERT_NONE

MOVIE_CATEGORIES = [
    {"slug": "arabic-movies/", "label": "أفلام عربية"},
    {"slug": "foreign-movies/", "label": "أفلام أجنبية"},
    {"slug": "turkish-movies/", "label": "أفلام تركية"},
    {"slug": "indian-movies/", "label": "أفلام هندية"},
    {"slug": "asian-movies/", "label": "أفلام آسيوية"},
    {"slug": "netflix/netflix-movies/", "label": "أفلام نتفليكس"},
    {"slug": "animation-movies/", "label": "أفلام أنيميشن"},
    {"slug": "dubbed-movies/", "label": "أفلام مدبلجة"},
    {"slug": "افلام-كلاسيكيه/", "label": "أفلام كلاسيكية"},
    {"slug": "مسرحيات-عربي/", "label": "مسرحيات عربية"},
]

SERIES_CATEGORIES = [
    {"slug": "arabic-series/", "label": "مسلسلات عربية"},
    {"slug": "foreign-series/", "label": "مسلسلات أجنبية"},
    {"slug": "turkish-series/", "label": "مسلسلات تركية"},
    {"slug": "مسلسلات-مصريه/", "label": "مسلسلات مصرية"},
    {"slug": "مسلسلات-كوريه/", "label": "مسلسلات كورية"},
    {"slug": "مسلسلات-هندية/", "label": "مسلسلات هندية"},
    {"slug": "netflix/netflix-series/", "label": "مسلسلات نتفليكس"},
    {"slug": "cartoon-series/", "label": "مسلسلات كرتون"},
    {"slug": "dubbed-series/", "label": "مسلسلات مدبلجة"},
    {"slug": "مسلسلات-رمضان/ramadan-series-2026/", "label": "رمضان 2026"},
    {"slug": "مسلسلات-رمضان/ramadan-series-2025/", "label": "رمضان 2025"},
    {"slug": "مسلسلات-رمضان/ramadan-series-2024/", "label": "رمضان 2024"},
    {"slug": "مسلسلات-رمضان/ramadan-series-2023/", "label": "رمضان 2023"},
    {"slug": "برامج-تلفزيونية/", "label": "برامج تلفزيونية"},
    {"slug": "wwe-shows/", "label": "مصارعة"},
]


def http_get(url: str, referer: str = BASE_URL, timeout: int = 30, cookie_file: str | None = None) -> str:
    safe_url = urllib.parse.quote(url, safe=":/?&=%#")
    cmd = [
        "curl", "-sSL", "--compressed", "--http1.1", "--max-time", str(timeout),
        "-A", WEB_UA,
        "-H", "Accept-Language: ar,en;q=0.9",
        "-e", referer,
    ]
    if cookie_file:
        cmd.extend(["-c", cookie_file, "-b", cookie_file])
    cmd.append(safe_url)
    last_err = None
    for _ in range(2):
        try:
            out = subprocess.check_output(cmd, timeout=timeout + 3)
            return out.decode("utf-8", errors="ignore")
        except FileNotFoundError:
            req = urllib.request.Request(
                safe_url,
                headers={"User-Agent": WEB_UA, "Referer": referer, "Accept-Language": "ar,en;q=0.9"},
            )
            with urllib.request.urlopen(req, timeout=timeout, context=SSL_CTX) as resp:
                return resp.read().decode("utf-8", errors="ignore")
        except Exception as e:
            last_err = e
    raise last_err


def parse_catalog_cards(raw_html: str, is_series: bool) -> list[dict]:
    if not raw_html:
        return []
    card_rx = re.compile(
        rf"""<a[^>]+href=["']({re.escape(BASE_URL)}/[^"'<>]+/)["'][^>]*title=["']([^"']+)["'][^>]*class=["'][^"']*movie__block[^"']*["'][^>]*>(.*?)</a>""",
        re.IGNORECASE | re.DOTALL,
    )
    data_src_rx = re.compile(r"""data-src=["']([^"']+)["']""", re.IGNORECASE)
    src_rx = re.compile(r"""src=["'](https?://[^"']+)["']""", re.IGNORECASE)
    year_rx = re.compile(r"""\b(19\d{2}|20\d{2})\b""")

    seen = set()
    items = []
    for m in card_rx.finditer(raw_html):
        url = m.group(1).strip()
        if "/category/" in url or "/find/" in url or url in seen:
            continue
        seen.add(url)
        title = __import__("html").unescape(m.group(2).strip())
        inner = m.group(3)
        pm = data_src_rx.search(inner) or src_rx.search(inner)
        poster = pm.group(1).strip() if pm else ""
        ym = year_rx.search(title)
        items.append({
            "id": url,
            "title": title,
            "poster": poster,
            "year": ym.group(1) if ym else "",
            "type": "series" if is_series else "movie",
        })
    return items


def load_list(is_series: bool, cat_slug: str, page: int) -> list[dict]:
    slug = cat_slug.strip().lstrip("/")
    if not slug:
        cats = (
            ["arabic-series/", "foreign-series/", "turkish-series/", "مسلسلات-كوريه/", "مسلسلات-رمضان/ramadan-series-2026/"]
            if is_series
            else ["arabic-movies/", "foreign-movies/", "turkish-movies/", "indian-movies/", "asian-movies/"]
        )
        def fetch_one(s: str) -> list[dict]:
            u = f"{BASE_URL}/category/{s}" if page <= 1 else f"{BASE_URL}/category/{s}page/{page}/"
            try:
                return parse_catalog_cards(http_get(u), is_series)
            except Exception:
                return []
        from concurrent.futures import ThreadPoolExecutor as _TPE
        with _TPE(max_workers=5) as ex:
            chunks = list(ex.map(fetch_one, cats))
        merged, seen = [], set()
        max_len = max((len(c) for c in chunks), default=0)
        for i in range(max_len):
            for c in chunks:
                if i < len(c) and c[i]["id"] not in seen:
                    seen.add(c[i]["id"])
                    merged.append(c[i])
        return merged

    if not slug.endswith("/"):
        slug += "/"
    u = f"{BASE_URL}/category/{slug}" if page <= 1 else f"{BASE_URL}/category/{slug}page/{page}/"
    return parse_catalog_cards(http_get(u), is_series)


def extract_meta(raw_html: str, prop: str) -> str:
    rx = re.compile(
        rf"""<meta[^>]+(?:property|name)=["']{re.escape(prop)}["'][^>]+content=["']([^"']+)["']""",
        re.IGNORECASE,
    )
    m = rx.search(raw_html)
    return __import__("html").unescape(m.group(1).strip()) if m else ""


def get_series_detail(url: str) -> dict:
    clean = url.rstrip("/")
    raw = http_get(f"{clean}/")
    plot = extract_meta(raw, "og:description") or "لا يوجد وصف متاح"
    thumb = extract_meta(raw, "og:image")
    title = extract_meta(raw, "og:title")

    m_prefix = re.search(rf"{re.escape(BASE_URL)}/(.+?)-s\d+-eps\d+", f"{clean}/", re.I)
    slug_prefix = m_prefix.group(1) if m_prefix else None

    def parse_eps(season_html: str) -> list[dict]:
        seen = set()
        eps = []
        cont = re.search(r"episodes__list[^>]*>(.*?)</ul>", season_html, re.I | re.S)
        if cont:
            for m in re.finditer(rf"""<a[^>]+href=["']({re.escape(BASE_URL)}/[^"'<>]+)["'][^>]*>(.*?)</a>""", cont.group(1), re.I | re.S):
                ep_url = m.group(1).strip().rstrip("/")
                if ep_url.endswith("/watch") or ep_url.endswith("/download") or ep_url in seen:
                    continue
                seen.add(ep_url)
                inner = m.group(2)
                nm = re.search(r"epi__num[^>]*>.*?(\d+)", inner, re.I | re.S) or re.search(r"(?:eps|episode|الحلقة)-?(\d+)", ep_url, re.I)
                ep_num = int(nm.group(1)) if nm else (len(eps) + 1)
                eps.append({"num": ep_num, "title": f"الحلقة {ep_num}", "id": f"{ep_url}/watch/"})
        if not eps:
            for m in re.finditer(rf"""<a[^>]+href=["']({re.escape(BASE_URL)}/[^"'<>]+eps\d+/?)["'][^>]*>""", season_html, re.I):
                ep_url = m.group(1).strip().rstrip("/")
                if ep_url.endswith("/watch") or ep_url.endswith("/download") or ep_url in seen:
                    continue
                if slug_prefix and slug_prefix.lower() not in ep_url.lower():
                    continue
                seen.add(ep_url)
                nm = re.search(r"eps(\d+)", ep_url, re.I)
                ep_num = int(nm.group(1)) if nm else (len(eps) + 1)
                eps.append({"num": ep_num, "title": f"الحلقة {ep_num}", "id": f"{ep_url}/watch/"})
        eps.sort(key=lambda x: x["num"])
        return eps

    season_urls = list(dict.fromkeys(re.findall(rf"""data-url=["']({re.escape(BASE_URL)}/selary/[^"']+)["']""", raw, re.I)))
    seasons = {}
    if len(season_urls) > 1:
        from concurrent.futures import ThreadPoolExecutor as _TPE
        fetched = list(_TPE(max_workers=4).map(lambda u: (u, http_get(u)), season_urls))
        for idx, (_, s_html) in enumerate(fetched, 1):
            eps = parse_eps(s_html)
            if eps:
                seasons[str(idx)] = eps
    if not seasons:
        eps = parse_eps(raw)
        seasons["1"] = eps if eps else [{"num": 1, "title": "الحلقة 1", "id": f"{clean}/watch/"}]

    return {"title": title, "plot": plot, "poster": thumb, "seasons": seasons}


def resolve_stream(watch_or_post_url: str) -> dict:
    clean = watch_or_post_url.strip().rstrip("/")
    watch_url = f"{clean}/" if clean.endswith("/watch") else f"{clean}/watch/"
    import tempfile, os
    fd, cfile = tempfile.mkstemp(prefix="ms_c_", suffix=".txt")
    os.close(fd)
    try:
        watch_html = http_get(watch_url, cookie_file=cfile)
        vm = re.search(r"(/vids\.php\?t=[a-f0-9]+)", watch_html, re.I)
        if not vm:
            return {"ok": False, "error": "لم يتم العثور على vids.php"}
        vids_html = http_get(f"{BASE_URL}{vm.group(1)}", referer=watch_url, cookie_file=cfile)
        gm = re.search(r"""(https://d\.myseed\.tv/player-gateway\.php[^"'<> ]+)""", vids_html, re.I)
        if not gm:
            return {"ok": False, "error": "لم يتم العثور على player-gateway"}
        gateway_url = gm.group(1).replace("&amp;", "&")
        gateway_html = http_get(gateway_url, referer=f"{BASE_URL}/", cookie_file=cfile)
        sm = re.search(r"""<source[^>]+src=["']([^"']+)["']""", gateway_html, re.I) or re.search(
            r"""(https?://[^\s"'<>]+\.(?:mp4|m3u8)[^\s"'<>]*)""", gateway_html, re.I
        )
        if not sm:
            return {"ok": False, "error": "لم يتم العثور على رابط الفيديو داخل المشغل"}
        stream_url = sm.group(1).strip()
        is_hls = ".m3u8" in stream_url.lower()
        return {
            "ok": True,
            "url": stream_url,
            "type": "hls" if is_hls else "mp4",
            "referer": GATEWAY_REFERER,
        }
    finally:
        try:
            os.remove(cfile)
        except OSError:
            pass


# ---------------------------------------------------------------------------
# Tiny TTL cache (thread safe, LRU-ish)
# ---------------------------------------------------------------------------
class TTLCache:
    def __init__(self, max_items: int = 1200) -> None:
        self._data: OrderedDict[str, tuple[Any, float, float]] = OrderedDict()
        self._lock = threading.Lock()
        self._max = max_items

    def get(self, key: str) -> Any | None:
        now = time.time()
        with self._lock:
            entry = self._data.get(key)
            if entry is None:
                return None
            value, expires, _ = entry
            if now > expires:
                self._data.pop(key, None)
                return None
            self._data.move_to_end(key)
            return value

    def set(self, key: str, value: Any, ttl: float) -> None:
        with self._lock:
            self._data[key] = (value, time.time() + ttl, ttl)
            self._data.move_to_end(key)
            while len(self._data) > self._max:
                self._data.popitem(last=False)


JSON_CACHE = TTLCache(1500)
IMAGE_CACHE = TTLCache(220)
CATEGORIES_TTL = 6 * 60 * 60


# ---------------------------------------------------------------------------
# Upstream helpers
# ---------------------------------------------------------------------------
def _fetch(url: str, headers: dict[str, str], timeout: float = 18.0,
           retries: int = 2) -> bytes:
    last_error: Exception | None = None
    for attempt in range(retries + 1):
        try:
            req = urllib.request.Request(url, headers=headers, method="GET")
            with urllib.request.urlopen(req, timeout=timeout, context=SSL_CTX) as resp:
                return resp.read()
        except Exception as exc:  # noqa: BLE001
            last_error = exc
            if attempt < retries:
                time.sleep(0.25 * (attempt + 1))
    raise RuntimeError(str(last_error) if last_error else "upstream error")


def api_get(params: dict[str, Any], cache_ttl: float = 300.0,
            use_cache: bool = True) -> Any:
    clean = {k: str(v) for k, v in params.items() if v not in (None, "")}
    query = urllib.parse.urlencode(clean)
    cache_key = "api:" + query
    if use_cache:
        cached = JSON_CACHE.get(cache_key)
        if cached is not None:
            return cached

    url = f"{API_BASE}?{query}"
    raw = _fetch(url, API_HEADERS, timeout=18.0, retries=2)
    try:
        data = json.loads(raw.decode("utf-8", errors="ignore"))
    except json.JSONDecodeError as exc:
        raise RuntimeError("invalid upstream response") from exc
    if use_cache:
        JSON_CACHE.set(cache_key, data, cache_ttl)
    return data


# ---------------------------------------------------------------------------
# Normalization
# ---------------------------------------------------------------------------
_ARABIC_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
_JUNK_PREFIX = re.compile(r"^\s*(?:فيلم|مسلسل|مسلسلات|برنامج|عرض)\s+", re.I)
_JUNK_SUFFIX = re.compile(
    r"\s*(?:مترجم(?:ة)?|مدبلج(?:ة)?|اون\s*لاين|أون\s*لاين|online|full\s*hd|hd)\s*$",
    re.I,
)


def clean_title(raw: str) -> str:
    title = (raw or "").translate(_ARABIC_DIGITS).strip()
    title = re.sub(r"\s+", " ", title)
    title = _JUNK_PREFIX.sub("", title)
    for _ in range(3):
        new_title = _JUNK_SUFFIX.sub("", title).strip(" -–|:")
        if new_title == title:
            break
        title = new_title
    title = re.sub(r"\s*[\[(]?\s*(?:19|20)\d{2}\s*[\])]?\s*$", "", title).strip()
    return title or (raw or "").strip()


def _term_names(terms: dict[str, Any], key: str, limit: int = 4) -> list[str]:
    values = terms.get(key) or []
    if not isinstance(values, list):
        return []
    out: list[str] = []
    for item in values:
        name = ""
        if isinstance(item, dict):
            name = (item.get("name") or "").strip()
        elif isinstance(item, str):
            name = item.strip()
        if name and name not in out:
            out.append(name)
        if len(out) >= limit:
            break
    return out


def _num(value: Any) -> float | None:
    if value is None:
        return None
    text = str(value).replace("٬", "").replace(",", ".").strip()
    match = re.search(r"\d+(?:\.\d+)?", text)
    if not match:
        return None
    try:
        return float(match.group(0))
    except ValueError:
        return None


def normalize_post(post: dict[str, Any], *, detail: bool = False) -> dict[str, Any]:
    meta = post.get("meta") or {}
    terms = post.get("terms") or {}
    series_info = post.get("series_info") or {}
    season_info = post.get("season_info") or {}

    raw_title = post.get("title") or season_info.get("name") or ""
    series_slug = post.get("series_slug") or post.get("serienameslug") or ""
    season_slug = post.get("season_slug") or ""
    is_series = bool(series_slug or season_slug or series_info)

    poster = (
        post.get("thumbnail")
        or (series_info.get("thumbnail") if isinstance(series_info, dict) else "")
        or meta.get("poster")
        or ""
    )
    if poster.startswith("//"):
        poster = "https:" + poster
    elif poster.startswith("/"):
        poster = "https://wecima.bar" + poster

    year = ""
    years = _term_names(terms, "release-year", 1)
    if years:
        year = years[0]
    else:
        found = re.search(r"(19|20)\d{2}", raw_title.translate(_ARABIC_DIGITS))
        if found:
            year = found.group(0)

    rating = _num(meta.get("imdbRating"))
    if rating is not None and not (0 < rating <= 10):
        rating = None

    story = (meta.get("story") or "").strip()
    story = re.sub(r"\s+", " ", story)[:900]

    quality = ""
    qualities = _term_names(terms, "quality", 1)
    if qualities:
        quality = qualities[0]

    duration = (meta.get("duration") or "").strip()
    if not duration:
        runtimes = _term_names(terms, "runtime", 1)
        if runtimes:
            duration = runtimes[0]

    item: dict[str, Any] = {
        "id": str(post.get("id") or ""),
        "realid": str(post.get("realid") or post.get("id") or ""),
        "title": clean_title(raw_title),
        "rawTitle": raw_title,
        "poster": poster,
        "year": year,
        "rating": rating,
        "genres": _term_names(terms, "genre", 4),
        "quality": quality,
        "type": "series" if is_series else "movie",
        "story": story,
        "duration": duration,
        "isNew": False,
        "episodeNumber": (str(meta.get("number") or "").strip()),
    }
    if is_series:
        item["seriesSlug"] = series_slug
        item["seasonSlug"] = season_slug
        item["seriesName"] = clean_title(series_info.get("name") or raw_title)
        item["seasonName"] = clean_title(season_info.get("name") or "")
    if detail:
        item["actors"] = _term_names(terms, "actor", 12)
        item["director"] = _term_names(terms, "director", 4)
        item["country"] = _term_names(terms, "country", 3)
        item["language"] = _term_names(terms, "language", 3)
        item["categories"] = _term_names(terms, "category", 4)
    return item


def mark_fresh(items: list[dict[str, Any]], limit: int = 12) -> None:
    for idx, item in enumerate(items):
        if idx < limit:
            item["isNew"] = True


def dedupe(items: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    seen: set[str] = set()
    out: list[dict[str, Any]] = []
    for item in items:
        key = (
            f"s:{item.get('seriesSlug')}"
            if item.get("type") == "series" and item.get("seriesSlug")
            else f"i:{item.get('id')}"
        )
        if key in seen:
            continue
        seen.add(key)
        out.append(item)
    return out


# ---------------------------------------------------------------------------
# Listing logic
# ---------------------------------------------------------------------------
def _is_series_category(name: str) -> bool:
    decoded = urllib.parse.unquote_plus(name or "")
    return any(k in decoded for k in ("مسلسلات", "رمضان", "برامج", "عروض"))


def normalise_category(name: str) -> str:
    return urllib.parse.unquote_plus(name or "").strip()


def _post_query(media_type: str, category: str, search: str, page: int,
                per_page: int = 48) -> dict[str, Any]:
    params: dict[str, Any] = {
        "action": "posts",
        "page": page,
        "per_page": per_page,
    }
    if search:
        params["search"] = search
        return params
    cat = normalise_category(category)
    if cat:
        params["category"] = cat
        if _is_series_category(cat):
            params["type"] = "series"
    elif media_type == "movie":
        params["type"] = "movies"
    elif media_type == "series":
        params["type"] = "series"
    return params


def fetch_listing(media_type: str, category: str, search: str, page: int) -> dict[str, Any]:
    """One UI page = one (or two merged) upstream pages."""
    page = max(1, int(page or 1))
    cache_key = f"list:{media_type}:{category}:{search}:{page}"
    cached = JSON_CACHE.get(cache_key)
    if cached is not None:
        return cached

    if search:
        # One upstream call covers movies + series: fastest possible answer.
        res = api_get(
            {"action": "posts", "search": search, "page": 1, "per_page": 48},
            cache_ttl=600,
        )
        items = dedupe(normalize_post(p) for p in (res.get("posts") or []))
        mark_fresh(items, 6)
        needle = search.lower()
        items.sort(key=lambda item: (
            0 if str(item.get("title", "")).lower().startswith(needle) else
            1 if needle in str(item.get("title", "")).lower() else 2,
            -(item.get("rating") or 0),
        ))
        result = {
            "items": items,
            "page": 1,
            "total": int(res.get("total") or len(items)),
            "hasMore": int(res.get("total_pages") or 1) > 1,
            "source": "search",
        }
        JSON_CACHE.set(cache_key, result, 600)
        return result

    if media_type == "all" and not normalise_category(category):
        with ThreadPoolExecutor(max_workers=2) as pool:
            f_movies = pool.submit(api_get, _post_query("movie", "", "", page, 40))
            f_series = pool.submit(api_get, _post_query("series", "", "", page, 40))
            movies = f_movies.result()
            series = f_series.result()
        m_items = [normalize_post(p) for p in (movies.get("posts") or [])]
        s_items = [normalize_post(p) for p in (series.get("posts") or [])]
        merged: list[dict[str, Any]] = []
        for idx in range(max(len(m_items), len(s_items))):
            if idx < len(m_items):
                merged.append(m_items[idx])
            if idx < len(s_items):
                merged.append(s_items[idx])
        items = dedupe(merged)
        mark_fresh(items, 8)
        total_pages = max(
            int(movies.get("total_pages") or 1),
            int(series.get("total_pages") or 1),
        )
        result = {
            "items": items,
            "page": page,
            "total": int(movies.get("total") or 0) + int(series.get("total") or 0),
            "hasMore": page < total_pages,
            "source": "all",
        }
        JSON_CACHE.set(cache_key, result, 120)
        return result

    data = api_get(_post_query(media_type, category, "", page, 48))
    items = dedupe(normalize_post(p) for p in (data.get("posts") or []))
    if page == 1:
        mark_fresh(items, 8)
    total_pages = int(data.get("total_pages") or 1)
    result = {
        "items": items,
        "page": page,
        "total": int(data.get("total") or 0),
        "hasMore": page < total_pages,
        "source": media_type,
    }
    JSON_CACHE.set(cache_key, result, 120)
    return result


def fetch_categories() -> list[dict[str, str]]:
    cached = JSON_CACHE.get("categories")
    if cached is not None:
        return cached
    raw = api_get({"action": "categories"}, cache_ttl=CATEGORIES_TTL)
    out: list[dict[str, str]] = []
    if isinstance(raw, list):
        for entry in raw:
            if not isinstance(entry, dict):
                continue
            name = (entry.get("name") or "").strip()
            if not name:
                continue
            out.append({
                "name": name,
                "slug": entry.get("slug") or urllib.parse.quote_plus(name),
                "type": "series" if _is_series_category(name) else "movie",
            })
    JSON_CACHE.set("categories", out, CATEGORIES_TTL)
    return out


def _find_category(keyword: str) -> str:
    try:
        for cat in fetch_categories():
            if keyword in cat["name"]:
                return cat["name"]
    except Exception:  # noqa: BLE001
        pass
    return ""


def fetch_detail(post_id: str) -> dict[str, Any]:
    if not post_id:
        raise ValueError("missing id")
    cache_key = f"detail:{post_id}"
    cached = JSON_CACHE.get(cache_key)
    if cached is not None:
        return cached

    data = api_get({"action": "posts", "id": post_id}, cache_ttl=600)
    posts = data.get("posts") or []
    if not posts:
        raise LookupError("not found")
    post = normalize_post(posts[0], detail=True)

    seasons: list[dict[str, Any]] = []
    slug = post.get("seriesSlug") or ""
    if slug:
        try:
            raw_seasons = api_get({"action": "seasons", "series_slug": slug}, cache_ttl=600)
            if isinstance(raw_seasons, list):
                for idx, season in enumerate(raw_seasons, start=1):
                    if not isinstance(season, dict):
                        continue
                    season_slug = season.get("slug") or season.get("season_slug") or ""
                    name = clean_title(
                        season.get("name") or season.get("title") or f"الموسم {idx}"
                    )
                    if not name:
                        name = f"الموسم {idx}"
                    seasons.append({
                        "index": idx,
                        "name": name,
                        "slug": season_slug,
                        "poster": season.get("thumbnail") or post.get("poster") or "",
                    })
        except Exception:  # noqa: BLE001
            seasons = []

    result = {"post": post, "seasons": seasons}
    JSON_CACHE.set(cache_key, result, 600)
    return result


def fetch_episodes(season_slug: str) -> list[dict[str, Any]]:
    if not season_slug:
        return []
    cache_key = f"eps:{season_slug}"
    cached = JSON_CACHE.get(cache_key)
    if cached is not None:
        return cached

    first = api_get(
        {"action": "posts", "season_slug": season_slug, "page": 1, "per_page": 100},
        cache_ttl=300,
    )
    raw = list(first.get("posts") or [])
    total_pages = int(first.get("total_pages") or 1)
    if total_pages > 1:
        with ThreadPoolExecutor(max_workers=4) as pool:
            rest = list(pool.map(
                lambda p: api_get(
                    {"action": "posts", "season_slug": season_slug,
                     "page": p, "per_page": 100},
                    cache_ttl=300,
                ),
                range(2, min(total_pages + 1, 8)),
            ))
        for chunk in rest:
            raw.extend(chunk.get("posts") or [])

    episodes: list[dict[str, Any]] = []
    seen: set[str] = set()
    for entry in raw:
        ep = normalize_post(entry)
        if not ep["id"] or ep["id"] in seen:
            continue
        seen.add(ep["id"])
        episodes.append(ep)

    def ep_key(item: dict[str, Any]) -> int:
        value = item.get("episodeNumber") or ""
        match = re.search(r"\d+", str(value))
        return int(match.group(0)) if match else 0

    episodes.sort(key=ep_key)
    for idx, ep in enumerate(episodes, start=1):
        if not ep.get("episodeNumber"):
            ep["episodeNumber"] = str(idx)
    JSON_CACHE.set(cache_key, episodes, 300)
    return episodes


def fetch_home() -> dict[str, Any]:
    cached = JSON_CACHE.get("home:v1")
    if cached is not None:
        return cached

    ramadan = _find_category("رمضان 2026") or _find_category("رمضان 2025")
    anime = _find_category("انمي")

    jobs: dict[str, Any] = {}
    with ThreadPoolExecutor(max_workers=7) as pool:
        futures = {
            "categories": pool.submit(fetch_categories),
            "latest": pool.submit(fetch_listing, "all", "", "", 1),
            "movies": pool.submit(fetch_listing, "movie", "", "", 1),
            "series": pool.submit(fetch_listing, "series", "", "", 1),
        }
        if ramadan:
            futures["ramadan"] = pool.submit(fetch_listing, "series", ramadan, "", 1)
        if anime:
            futures["anime"] = pool.submit(fetch_listing, "movie", anime, "", 1)

        for key, future in futures.items():
            try:
                jobs[key] = future.result()
            except Exception:  # noqa: BLE001
                jobs[key] = [] if key == "categories" else {"items": []}

    def items_of(key: str, limit: int = 16) -> list[dict[str, Any]]:
        value = jobs.get(key) or {}
        rows = value if isinstance(value, list) else (value.get("items") or [])
        trimmed = []
        for item in rows[:limit]:
            lite = dict(item)
            lite.pop("story", None)  # detail endpoint brings the full synopsis
            trimmed.append(lite)
        return trimmed

    def hero_items(limit: int = 6) -> list[dict[str, Any]]:
        value = jobs.get("latest") or {}
        rows = value.get("items") or [] if isinstance(value, dict) else value
        return [item for item in rows if item.get("poster")][:limit]

    latest = items_of("latest", 16)
    movies_pick = items_of("movies", 20)
    hero = hero_items(6)

    rows: list[dict[str, Any]] = [
        {"id": "latest", "title": "أحدث الإضافات", "subtitle": "طازج من السينما",
         "icon": "sparkles", "items": latest[:16], "type": "all"},
        {"id": "movies", "title": "أفلام مختارة", "subtitle": "سينما بلا حدود",
         "icon": "film", "items": movies_pick[:16], "type": "movie"},
        {"id": "series", "title": "مسلسلات تستحق المتابعة", "subtitle": "حلقات وحكايات",
         "icon": "tv", "items": items_of("series"), "type": "series"},
    ]
    if ramadan:
        rows.append({
            "id": "ramadan", "title": "دراما رمضان", "subtitle": "أجواء الشهر الكريم",
            "icon": "moon", "items": items_of("ramadan"), "type": "series",
            "category": ramadan,
        })
    if anime:
        rows.append({
            "id": "anime", "title": "عالم الأنمي", "subtitle": "لكل عاشق للخيال",
            "icon": "star", "items": items_of("anime"), "type": "movie",
            "category": anime,
        })
    editor_pick = list(reversed(movies_pick))[:16]
    if editor_pick:
        rows.append({
            "id": "top", "title": "اختيارات المحررين", "subtitle": "تحف سينمائية لا تفوّت",
            "icon": "flame", "items": editor_pick, "type": "movie",
        })

    categories = jobs.get("categories") or []
    payload = {
        "site": {"name": SITE_NAME, "tagline": SITE_TAGLINE_AR},
        "hero": hero,
        "rows": [row for row in rows if row["items"]],
        "categories": categories if isinstance(categories, list) else [],
        "featuredCategory": ramadan or "",
        "generatedAt": int(time.time()),
    }
    JSON_CACHE.set("home:v1", payload, 180)
    return payload


# ---------------------------------------------------------------------------
# Streaming / proxy helpers
# ---------------------------------------------------------------------------
def _proxy_url(target: str, ua: str = "") -> str:
    return (
        "/api/index?route=proxy"
        f"&u={urllib.parse.quote(target, safe='')}"
        f"&ua={urllib.parse.quote(ua, safe='')}"
    )


_RE_URI_ATTR = re.compile(r'(URI=")([^"]+)"')


def rewrite_playlist(text: str, base_url: str, ua: str) -> str:
    def attr_repl(match: re.Match[str]) -> str:
        absolute = urllib.parse.urljoin(base_url, match.group(2))
        return f'{match.group(1)}{_proxy_url(absolute, ua)}"'

    out: list[str] = []
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            out.append(line)
        elif stripped.startswith("#"):
            out.append(_RE_URI_ATTR.sub(attr_repl, line))
        else:
            absolute = urllib.parse.urljoin(base_url, stripped)
            out.append(_proxy_url(absolute, ua))
    return "\n".join(out)


def stream_lookup(realid: str) -> dict[str, Any]:
    if not realid:
        raise ValueError("missing realid")
    data = api_get({"action": "stream", "realid": realid}, use_cache=False)
    url = data.get("url") or ""
    ua = data.get("user_agent") or API_HEADERS["User-Agent"]
    out = {
        "url": url,
        "userAgent": ua,
        "proxied": _proxy_url(url, ua) if url else "",
        "isPremium": bool(data.get("is_premium")),
    }
    return out


def _remote_request(target: str, ua: str, extra_headers: dict[str, str] | None = None):
    headers = {
        "User-Agent": ua or APP_UA,
        "Accept": "*/*",
        "Referer": UPSTREAM_REFERER,
    }
    if extra_headers:
        headers.update(extra_headers)
    req = urllib.request.Request(target, headers=headers, method="GET")
    return urllib.request.urlopen(req, timeout=25, context=SSL_CTX)


# ---------------------------------------------------------------------------
# Flask app
# ---------------------------------------------------------------------------
app = Flask(
    __name__,
    template_folder=str(TEMPLATE_DIR),
    static_folder=str(PUBLIC_DIR / "assets"),
    static_url_path="/assets",
)
app.config["JSON_AS_ASCII"] = False
app.config["SEND_FILE_MAX_AGE_DEFAULT"] = 31536000
app.json.ensure_ascii = False


def _maybe_gzip(response: Response) -> Response:
    """Compress text payloads when the client supports it (Vercel also does this)."""
    try:
        accepts = request.headers.get("Accept-Encoding", "")
        if "gzip" not in accepts.lower():
            return response
        if response.headers.get("Content-Encoding"):
            return response
        if response.direct_passthrough:
            return response
        body = response.get_data()
        if len(body) < 1200 or response.mimetype not in ("application/json", "text/html"):
            return response
        compressed = gzip.compress(body, compresslevel=6)
        if len(compressed) >= len(body):
            return response
        response.set_data(compressed)
        response.headers["Content-Encoding"] = "gzip"
        response.headers["Content-Length"] = str(len(compressed))
        response.headers.add("Vary", "Accept-Encoding")
    except Exception:  # noqa: BLE001
        pass
    return response


def _json(payload: Any, status: int = 200, cache: str | None = None) -> Response:
    response = jsonify(payload)
    response.status_code = status
    response.headers["Access-Control-Allow-Origin"] = "*"
    response.headers["X-Content-Type-Options"] = "nosniff"
    if cache:
        response.headers["Cache-Control"] = cache
    return response


def _public_file(filename: str) -> Response:
    safe = filename.replace("\\", "/").lstrip("/")
    if not safe or ".." in safe:
        abort(404)
    target = PUBLIC_DIR / safe
    if not target.is_file():
        abort(404)
    return send_from_directory(PUBLIC_DIR, safe, max_age=31536000)


@app.get("/favicon.ico")
@app.get("/favicon.svg")
def favicon() -> Response:
    return _public_file("assets/img/favicon.svg")


@app.get("/robots.txt")
def robots() -> Response:
    return _public_file("robots.txt")


@app.get("/manifest.webmanifest")
def manifest() -> Response:
    return _public_file("manifest.webmanifest")


@app.get("/")
@app.get("/index.html")
def index_page() -> str:
    return render_template(
        "index.html",
        site_name=SITE_NAME,
        site_tagline=SITE_TAGLINE_AR,
        version=SITE_VERSION,
        year=time.gmtime().tm_year,
    )


SCRIPTS_ITEMS: list[dict] = []


def _respond(route: str) -> Response:
    route = (route or "home").lower().strip("/")

    if route == "image":
        return serve_image()
    if route == "proxy":
        return proxy_stream()

    if route in ("", "home", "index", "start"):
        return _json(fetch_home(), cache="public, max-age=60, s-maxage=300, stale-while-revalidate=900")

    if route == "categories":
        return _json({"categories": fetch_categories()},
                     cache="public, max-age=600, s-maxage=21600, stale-while-revalidate=86400")

    if route == "posts":
        page = request.args.get("page", "1")
        media_type = request.args.get("type", "all")
        category = request.args.get("category", "")
        search = request.args.get("search", "").strip()
        try:
            page_num = max(1, min(int(page), 500))
        except (TypeError, ValueError):
            page_num = 1
        if media_type not in ("all", "movie", "series"):
            media_type = "all"
        payload = fetch_listing(media_type, category, search, page_num)
        payload.update({
            "page": page_num,
            "query": {"type": media_type, "category": category, "search": search},
        })
        cache = "public, max-age=30, s-maxage=120, stale-while-revalidate=600"
        return _json(payload, cache=cache)

    if route == "detail":
        post_id = request.args.get("id", "").strip()
        if not post_id:
            return _json({"error": "معرّف غير صالح"}, 400)
        try:
            return _json(fetch_detail(post_id), cache="public, max-age=120, s-maxage=600")
        except LookupError:
            return _json({"error": "لم يتم العثور على العمل"}, 404)

    if route == "episodes":
        return _json({"episodes": fetch_episodes(request.args.get("season_slug", ""))},
                     cache="public, max-age=120, s-maxage=600")

    if route == "stream":
        try:
            payload = stream_lookup(request.args.get("realid", ""))
        except Exception as exc:  # noqa: BLE001
            return _json({"error": f"تعذر جلب السيرفر: {exc}"}, 502)
        if not payload.get("url"):
            return _json({"error": "لا يوجد سيرفر متاح لهذا العمل"}, 404)
        return _json(payload, cache="no-store")

    if route == "search":
        query = request.args.get("q", "").strip()[:80]
        if not query:
            return _json({"items": [], "total": 0})
        try:
            payload = fetch_listing("all", "", query, 1)
        except Exception:  # noqa: BLE001
            return _json({"items": [], "total": 0, "degraded": True},
                         cache="no-store")
        return _json(payload, cache="public, max-age=120, s-maxage=600, stale-while-revalidate=1800")

    if route == "myseed-categories":
        t = request.args.get("type", "movie")
        return _json(SERIES_CATEGORIES if t == "series" else MOVIE_CATEGORIES)

    if route == "myseed-list":
        t = request.args.get("type", "movie")
        cat = request.args.get("cat", "")
        page = int(request.args.get("page", "1") or "1")
        return _json(load_list(t == "series", cat, page))

    if route == "myseed-search":
        t = request.args.get("type", "movie")
        q = request.args.get("q", "").strip()
        st = "series" if t == "series" else "movies"
        raw = http_get(f"{BASE_URL}/find/?word={urllib.parse.quote(q)}&type={st}")
        return _json(parse_catalog_cards(raw, t == "series"))

    if route == "myseed-series":
        return _json(get_series_detail(request.args.get("url", "")))

    if route == "myseed-resolve":
        return _json(resolve_stream(request.args.get("url", "")))

    if route == "myseed-proxy":
        target = request.args.get("url", "")
        ref = request.args.get("ref", GATEWAY_REFERER) or GATEWAY_REFERER
        if not target.startswith("http"):
            return _json({"error": "رابط غير صالح"}, 400)
        headers = {"User-Agent": WEB_UA, "Referer": ref}
        if "Range" in request.headers:
            headers["Range"] = request.headers["Range"]
        req = urllib.request.Request(target, headers=headers)
        with urllib.request.urlopen(req, timeout=25, context=SSL_CTX) as resp:
            ctype = resp.headers.get("Content-Type", "application/octet-stream")
            if "mpegurl" in ctype.lower() or ".m3u8" in target.lower():
                text = resp.read().decode("utf-8", errors="ignore")
                rewritten = []
                for line in text.splitlines():
                    s = line.strip()
                    if s and not s.startswith("#"):
                        abs_u = urllib.parse.urljoin(target, s)
                        rewritten.append(
                            f"/myseed-proxy?url={urllib.parse.quote(abs_u, safe='')}&ref={urllib.parse.quote(ref, safe='')}"
                        )
                    else:
                        rewritten.append(line)
                out = "\n".join(rewritten).encode("utf-8")
                return Response(out, headers={"Content-Type": "application/vnd.apple.mpegurl"})
            return Response(resp.read(), headers={"Content-Type": ctype})

    if route == "scripts-data":
        return _json({"items": SCRIPTS_ITEMS})

    if route == "health":
        return _json({
            "ok": True,
            "site": SITE_NAME,
            "version": SITE_VERSION,
            "time": int(time.time()),
        })

    return _json({"error": "مسار غير معروف"}, 404)


@app.get("/api")
@app.get("/api/")
@app.get("/api/index")
@app.get("/api/<path:route>")
def api_entry(route: str = "") -> Response:
    desired = request.args.get("route", "")
    if desired:
        return _respond(desired)
    if route in ("", "index", "index.py"):
        return _respond("home")
    return _respond(route)


@app.get("/<path:filename>")
def static_fallback(filename: str) -> Response:
    if filename.startswith("api/"):
        abort(404)
    return _public_file(filename)


@app.get("/api/index/image")
def image_entry() -> Response:
    return serve_image()


def _optimise_image(data: bytes, width: int, fmt: str) -> tuple[str, bytes]:
    """Resize + convert a poster to a tiny WebP. Falls back to the original bytes."""
    if not HAS_PIL or width < 64:
        return "", data
    try:
        image = Image.open(_io.BytesIO(data))
        image.load()
        if image.mode not in ("RGB", "RGBA"):
            image = image.convert("RGB")
        if image.width > width:
            ratio = width / float(image.width)
            height = max(1, int(image.height * ratio))
            image = image.resize((width, height), Image.LANCZOS)
        out = _io.BytesIO()
        if fmt == "webp":
            if image.mode == "RGBA":
                background = Image.new("RGB", image.size, (8, 10, 18))
                background.paste(image, mask=image.split()[-1])
                image = background
            image.save(out, "WEBP", quality=76, method=4)
            return "image/webp", out.getvalue()
        image.save(out, "JPEG", quality=78, optimize=True)
        return "image/jpeg", out.getvalue()
    except Exception:  # noqa: BLE001
        return "", data


def serve_image() -> Response:
    target = request.args.get("u") or request.args.get("url") or ""
    if not target.startswith(("http://", "https://")):
        return _json({"error": "رابط غير صالح"}, 400)
    try:
        width = int(request.args.get("w", "0") or 0)
    except ValueError:
        width = 0
    width = max(0, min(width, 1800))
    cache_key = f"img:{width}:{target}"
    cached = IMAGE_CACHE.get(cache_key)
    if cached is not None:
        content_type, data = cached
        return _image_response(content_type, data)

    try:
        with _remote_request(target, request.args.get("ua", "") or APP_UA) as resp:
            content_type = resp.headers.get("Content-Type", "image/jpeg")
            if "text" in content_type or "html" in content_type:
                content_type = "image/jpeg"
            data = resp.read(6 * 1024 * 1024)
    except Exception:  # noqa: BLE001
        return Response(status=404)

    if width:
        optimised_type, optimised = _optimise_image(
            data, width, "webp" if "image/webp" in request.headers.get("Accept", "") else "jpeg"
        )
        if optimised and optimised is not data:
            content_type, data = optimised_type or "image/jpeg", optimised

    if len(data) < 6 * 1024 * 1024:
        IMAGE_CACHE.set(cache_key, (content_type, data), 60 * 60 * 12)
    return _image_response(content_type, data)


def _image_response(content_type: str, data: bytes) -> Response:
    response = Response(data, mimetype=content_type)
    response.headers["Cache-Control"] = "public, max-age=604800, s-maxage=2592000, immutable"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@app.get("/api/index/proxy")
def proxy_entry() -> Response:
    route = request.args.get("route", "")
    if route == "proxy":
        return proxy_stream()
    if route == "image":
        return serve_image()
    return _respond(route or "home")


def proxy_stream() -> Response:
    target = request.args.get("u") or request.args.get("url") or ""
    if not target.startswith(("http://", "https://")):
        return _json({"error": "رابط غير صالح"}, 400)
    ua = request.args.get("ua", "") or APP_UA

    extra: dict[str, str] = {}
    range_header = request.headers.get("Range")
    if range_header:
        extra["Range"] = range_header

    try:
        upstream = _remote_request(target, ua, extra)
    except urllib.error.HTTPError as exc:
        return Response(status=exc.code)
    except Exception:  # noqa: BLE001
        return Response(status=502)

    content_type = upstream.headers.get("Content-Type", "application/octet-stream")
    lowered = content_type.lower()
    is_playlist = (
        "mpegurl" in lowered
        or target.lower().split("?")[0].endswith(".m3u8")
    )

    if is_playlist:
        try:
            body = upstream.read().decode("utf-8", errors="ignore")
        finally:
            upstream.close()
        rewritten = rewrite_playlist(body, target, ua)
        headers = {
            "Content-Type": "application/vnd.apple.mpegurl",
            "Cache-Control": "no-store",
            "Access-Control-Allow-Origin": "*",
        }
        return Response(rewritten, headers=headers)

    status = getattr(upstream, "status", 200)
    headers = {"Content-Type": content_type, "Access-Control-Allow-Origin": "*"}
    for header in ("Content-Length", "Content-Range", "Accept-Ranges", "Content-Encoding"):
        value = upstream.headers.get(header)
        if value:
            headers[header] = value
    if not is_playlist:
        headers.setdefault("Cache-Control", "public, max-age=3600")

    def generate():
        try:
            while True:
                chunk = upstream.read(64 * 1024)
                if not chunk:
                    break
                yield chunk
        finally:
            upstream.close()

    return Response(stream_with_context(generate()), status=status, headers=headers)


# Fallback routes so /api/index/image and /api/index/proxy keep working
# even when the routing strip removes the second segment.
@app.get("/api/image")
def legacy_image() -> Response:
    return serve_image()


@app.get("/api/proxy")
def legacy_proxy() -> Response:
    return proxy_stream()


@app.after_request
def compress_and_secure(response: Response) -> Response:
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
    response.headers.setdefault(
        "Permissions-Policy", "camera=(), microphone=(), geolocation=()"
    )
    return _maybe_gzip(response)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8080"))
    app.run(host="0.0.0.0", port=port, debug=True)
