#!/usr/bin/env python3
"""
VODU UI + Subtitles + MovieBox Global Streaming Server
Runs on http://127.0.0.1:8788 (auto-fallback if busy)
- Catalog, Categories, Search, Seasons, Episodes & Arabic .webvtt Subtitles from VODU (movie.vodu.me)
- Global Video Playback from MovieBox (pulsar-moviebox-api.onrender.com) with Range-capable /api/mp4-proxy
"""

import html as html_lib
import json
import os
import re
import time
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PORT = int(os.environ.get("PORT", "8788"))
BASE = "https://movie.vodu.me"
MOVIEBOX_RESOLVE = "https://pulsar-moviebox-api.onrender.com/api/moviebox/resolve"
UA = (
    "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/122.0.0.0 Mobile Safari/537.36"
)

CATEGORIES = [
    {"id": "home", "name": "الرئيسية", "path": "/"},
    {"id": "0", "name": "أفلام أجنبية", "path": "/category/0"},
    {"id": "1", "name": "مسلسلات أجنبية", "path": "/category/1"},
    {"id": "7", "name": "أفلام عربية", "path": "/category/7"},
    {"id": "4", "name": "مسلسلات عربية", "path": "/category/4"},
    {"id": "21", "name": "أفلام مدبلجة", "path": "/category/21"},
    {"id": "20", "name": "مسلسلات مدبلجة", "path": "/category/20"},
    {"id": "16", "name": "أفلام كرتون", "path": "/category/16"},
    {"id": "17", "name": "مسلسلات كرتون", "path": "/category/17"},
    {"id": "9", "name": "أفلام أنمي", "path": "/category/9"},
    {"id": "2", "name": "مسلسلات أنمي", "path": "/category/2"},
    {"id": "1022", "name": "أنمي عربي", "path": "/category/1022"},
    {"id": "1029", "name": "أنمي مدبلج إنجليزي", "path": "/category/1029"},
    {"id": "14", "name": "أفلام تركية", "path": "/category/14"},
    {"id": "15", "name": "مسلسلات تركية", "path": "/category/15"},
    {"id": "6", "name": "أفلام آسيوية", "path": "/category/6"},
    {"id": "5", "name": "مسلسلات آسيوية", "path": "/category/5"},
    {"id": "3", "name": "أفلام هندية", "path": "/category/3"},
    {"id": "8", "name": "مسلسلات هندية", "path": "/category/8"},
    {"id": "18", "name": "أفلام عالمية", "path": "/category/18"},
]

_CACHE: dict[str, tuple[float, str]] = {}
CACHE_TTL = 180.0


def http_get(url: str, extra_headers: dict | None = None) -> bytes:
    headers = {
        "User-Agent": UA,
        "Referer": BASE + "/",
        "Accept-Language": "ar,en-US;q=0.9,en;q=0.8",
        "Connection": "close",
    }
    if extra_headers:
        headers.update(extra_headers)
    last_err = None
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=20) as resp:
                return resp.read()
        except Exception as e:
            last_err = e
            time.sleep(0.35 * (attempt + 1))
    raise last_err


def http_get_text(url: str, use_cache: bool = True) -> str:
    now = time.time()
    if use_cache and url in _CACHE:
        exp, val = _CACHE[url]
        if now < exp:
            return val
    txt = http_get(url).decode("utf-8", errors="replace")
    if use_cache and txt:
        _CACHE[url] = (now + CACHE_TTL, txt)
    return txt


def strip_tags(s: str) -> str:
    return html_lib.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", s))).strip()


def parse_cards(page_html: str) -> list[dict]:
    items = []
    seen = set()
    for m in re.finditer(
        r'<a[^>]+href=["\'](https?://movie\.vodu\.me/item/(\d+))["\'][^>]*>(.*?)</a>',
        page_html,
        re.S | re.I,
    ):
        url, item_id, inner = m.group(1), m.group(2), m.group(3)
        if "<img" not in inner or item_id in seen:
            continue
        img_m = re.search(r'<img[^>]+src=["\']([^"\']+)["\']', inner, re.I)
        poster = html_lib.unescape(img_m.group(1)) if img_m else ""
        p_m = re.search(r"<p[^>]*>(.*?)</p>", inner, re.S | re.I)
        alt_m = re.search(r'alt=["\']([^"\']+)["\']', inner, re.I)
        title = strip_tags(p_m.group(1)) if p_m else (html_lib.unescape(alt_m.group(1)) if alt_m else f"Item #{item_id}")
        if not title:
            continue
        seen.add(item_id)
        items.append({
            "id": item_id,
            "title": title,
            "url": url,
            "poster": poster,
        })
    return items


def parse_home(page_html: str) -> dict:
    hero = None
    link_m = re.search(r'href=["\'](https?://movie\.vodu\.me/item/(\d+))["\']', page_html)
    if link_m:
        h_url, h_id = link_m.group(1), link_m.group(2)
        h_title_m = re.search(r'<h1[^>]*>(.*?)</h1>', page_html, re.S | re.I)
        h_img_m = re.search(r'<img[^>]+src=["\'](https://movie\.vodu\.me/s3/images/[^"\']+)["\']', page_html, re.I)
        hero = {
            "id": h_id,
            "title": strip_tags(h_title_m.group(1)) if h_title_m else "",
            "url": h_url,
            "poster": html_lib.unescape(h_img_m.group(1)) if h_img_m else "",
        }

    sections = []
    cat_headers = list(re.finditer(
        r'<a[^>]+href=["\'](https?://movie\.vodu\.me/category/(\d+))["\'][^>]*>(.*?)</a>',
        page_html,
        re.S | re.I,
    ))
    for idx, m in enumerate(cat_headers):
        _, cat_id, inner = m.group(1), m.group(2), m.group(3)
        cat_name = strip_tags(inner)
        if not cat_name or len(cat_name) > 40 or "View All" in cat_name or "عرض" in cat_name:
            continue
        start = m.end()
        end = cat_headers[idx + 1].start() if idx + 1 < len(cat_headers) else len(page_html)
        cards = parse_cards(page_html[start:end])
        if cards:
            sections.append({"title": cat_name, "path": f"/category/{cat_id}", "items": cards[:18]})

    if not sections:
        sections.append({"title": "أحدث الإضافات", "path": "/category/0", "items": parse_cards(page_html)[:36]})

    return {"hero": hero, "sections": sections}


def parse_detail(item_url: str) -> dict:
    raw = http_get_text(item_url)
    h1_m = re.search(r"<h1[^>]*>(.*?)</h1>", raw, re.S | re.I)
    og_t_m = re.search(r'<meta[^>]+property=["\']og:title["\'][^>]+content=["\']([^"\']+)["\']', raw, re.I)
    title = strip_tags(h1_m.group(1)) if h1_m else (html_lib.unescape(og_t_m.group(1)) if og_t_m else "")

    og_i_m = re.search(r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)["\']', raw, re.I)
    poster = html_lib.unescape(og_i_m.group(1)) if og_i_m else ""
    if not poster:
        im = re.search(r'<img[^>]+src=["\'](https://movie\.vodu\.me/s3/images/[^"\']+)["\']', raw, re.I)
        if im:
            poster = html_lib.unescape(im.group(1))

    og_d_m = re.search(r'<meta[^>]+property=["\']og:description["\'][^>]+content=["\']([^"\']+)["\']', raw, re.I)
    story = html_lib.unescape(og_d_m.group(1)) if og_d_m else ""

    movie_play_m = re.search(r'https?://movie\.vodu\.me/play/(?:movie/)?\d+', raw)
    movie_play_url = movie_play_m.group(0) if movie_play_m else ""
    if not movie_play_url:
        rel_m = re.search(r'href=["\'](/play/(?:movie/)?\d+)["\']', raw)
        if rel_m:
            movie_play_url = BASE + rel_m.group(1)

    seasons = []
    season_tabs = re.findall(r'<button[^>]+data-season-tab=["\'](\d+)["\'][^>]*>(.*?)</button>', raw, re.S | re.I)
    if season_tabs:
        for idx, (sid, label_html) in enumerate(season_tabs):
            sname = strip_tags(label_html) or f"الموسم {idx + 1}"
            panel_m = re.search(
                rf'id=["\']seasonPanel_{sid}["\'][^>]*>(.*?)(?=id=["\']seasonPanel_|<footer|</main>)',
                raw,
                re.S | re.I,
            )
            eps = []
            if panel_m:
                for ep_m in re.finditer(
                    r'<a[^>]+href=["\']((?:https?://movie\.vodu\.me)?/play/episode/\d+)["\'][^>]*>(.*?)</a>',
                    panel_m.group(1),
                    re.S | re.I,
                ):
                    eu = urllib.parse.urljoin(BASE + "/", ep_m.group(1))
                    eps.append({"url": eu, "title": strip_tags(ep_m.group(2)) or "حلقة"})
            if eps:
                seasons.append({"id": sid, "name": sname, "episodes": eps})

    if not seasons:
        eps = []
        seen_ep = set()
        for ep_m in re.finditer(
            r'<a[^>]+href=["\']((?:https?://movie\.vodu\.me)?/play/episode/\d+)["\'][^>]*>(.*?)</a>',
            raw,
            re.S | re.I,
        ):
            eu = urllib.parse.urljoin(BASE + "/", ep_m.group(1))
            if eu in seen_ep:
                continue
            seen_ep.add(eu)
            eps.append({"url": eu, "title": strip_tags(ep_m.group(2)) or "حلقة"})
        if eps:
            seasons.append({"id": "1", "name": "الحلقات", "episodes": eps})

    return {
        "title": title,
        "url": item_url,
        "poster": poster,
        "story": story,
        "movie_play_url": movie_play_url,
        "seasons": seasons,
    }


def resolve_moviebox(title: str, media_type: str, season: int, episode: int, quality: str = "720p") -> dict:
    clean_title = re.sub(r"\(\d{4}\)", "", title).strip()
    payload = json.dumps({
        "title": clean_title,
        "query": clean_title,
        "type": media_type,  # "movie" or "tv"
        "season": season,
        "episode": episode,
        "quality": quality,
    }).encode("utf-8")
    req = urllib.request.Request(
        MOVIEBOX_RESOLVE,
        data=payload,
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": UA,
        },
    )
    with urllib.request.urlopen(req, timeout=25) as resp:
        return json.loads(resp.read().decode("utf-8", errors="replace"))


def parse_play_sources(play_url: str, title: str, media_type: str, season: int, episode: int, quality: str) -> dict:
    # 1. Fetch VODU subtitles (+ optional VODU direct MP4)
    vodu_qualities = []
    subtitles = []
    if play_url:
        try:
            raw = http_get_text(play_url, use_cache=False)
            m = re.search(r"const\s+qualitiesRaw\s*=\s*(\{.*?\});", raw, re.S)
            if m:
                q_obj = json.loads(m.group(1))
                for k, v in q_obj.items():
                    u = v.get("url", "")
                    if u:
                        vodu_qualities.append({"label": f"VODU {k}p", "url": u})
                vodu_qualities.sort(key=lambda x: int(re.sub(r"\D", "", x["label"]) or "0"), reverse=True)

            for tm in re.finditer(r'<track[^>]+src=["\']([^"\']+)["\'][^>]*>', raw, re.I):
                tag = tm.group(0)
                src = html_lib.unescape(tm.group(1))
                lbl_m = re.search(r'label=["\']([^"\']+)["\']', tag, re.I)
                lang_m = re.search(r'srclang=["\']([^"\']+)["\']', tag, re.I)
                subtitles.append({
                    "src": src,
                    "label": lbl_m.group(1) if lbl_m else "Arabic",
                    "srclang": lang_m.group(1) if lang_m else "ar",
                })
        except Exception:
            pass

    # 2. Resolve Global MovieBox MP4
    mb_url = ""
    mb_headers = {}
    mb_quality = quality
    mb_error = ""
    if title:
        try:
            mb = resolve_moviebox(title, media_type, season, episode, quality)
            if mb.get("success") and mb.get("url"):
                mb_url = mb["url"]
                mb_headers = mb.get("headers") or {}
                mb_quality = mb.get("quality") or quality
            else:
                mb_error = mb.get("message") or "Not found on MovieBox"
        except Exception as e:
            mb_error = str(e)

    return {
        "moviebox_url": mb_url,
        "moviebox_referer": mb_headers.get("Referer", "https://movieboxapp.in/"),
        "moviebox_ua": mb_headers.get("User-Agent", UA),
        "moviebox_quality": mb_quality,
        "moviebox_error": mb_error,
        "vodu_qualities": vodu_qualities,
        "subtitles": subtitles,
    }


INDEX_HTML = r"""<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>VODU × MovieBox • مشاهدة عالمية مع ترجمة فودو</title>
<style>
  :root {
    --bg: #0b0f19;
    --surface: #111827;
    --surface2: #1e293b;
    --accent: #ef4444;
    --sky: #38bdf8;
    --text: #f8fafc;
    --muted: #94a3b8;
    --border: rgba(255,255,255,0.08);
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body { background: var(--bg); color: var(--text); font-family: system-ui, -apple-system, sans-serif; min-height: 100vh; }
  header {
    position: sticky; top: 0; z-index: 40;
    background: rgba(11,15,25,0.94); backdrop-filter: blur(14px);
    border-bottom: 1px solid var(--border); padding: 12px 18px;
    display: flex; flex-wrap: wrap; gap: 12px; align-items: center; justify-content: space-between;
  }
  .brand { font-size: 21px; font-weight: 900; color: var(--accent); cursor: pointer; }
  .brand span { color: var(--sky); font-size: 14px; font-weight: 700; }
  .search-box { display: flex; gap: 8px; flex: 1; max-width: 440px; }
  .search-box input {
    flex: 1; background: var(--surface2); border: 1px solid var(--border); color: var(--text);
    padding: 9px 14px; border-radius: 10px; outline: none; font-size: 14px;
  }
  .search-box input:focus { border-color: var(--accent); }
  .btn { background: var(--accent); color: #fff; border: none; padding: 9px 16px; border-radius: 10px; font-weight: 700; cursor: pointer; font-size: 13px; }
  .btn-ghost { background: var(--surface2); color: var(--text); border: 1px solid var(--border); padding: 8px 14px; border-radius: 10px; cursor: pointer; font-size: 13px; white-space: nowrap; }
  .btn-ghost.active { background: var(--accent); color: #fff; border-color: var(--accent); font-weight: 700; }
  nav { display: flex; gap: 8px; overflow-x: auto; padding: 10px 18px; background: var(--surface); border-bottom: 1px solid var(--border); }
  nav::-webkit-scrollbar { display: none; }
  main { max-width: 1320px; margin: 0 auto; padding: 18px; }
  .hero {
    position: relative; border-radius: 18px; overflow: hidden; min-height: 220px;
    background: linear-gradient(135deg, #1e293b, #0f172a); border: 1px solid var(--border);
    margin-bottom: 24px; display: flex; align-items: flex-end; padding: 22px; cursor: pointer;
  }
  .hero img { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; opacity: 0.38; }
  .hero-content { position: relative; z-index: 2; max-width: 600px; }
  .hero-content h1 { font-size: 24px; font-weight: 800; margin-bottom: 10px; }
  .row-section { margin-bottom: 26px; }
  .section-title { font-size: 17px; font-weight: 800; margin-bottom: 12px; display: flex; justify-content: space-between; align-items: center; }
  .h-scroll { display: flex; gap: 12px; overflow-x: auto; padding-bottom: 8px; }
  .h-scroll .card { min-width: 140px; max-width: 140px; flex-shrink: 0; }
  .grid { display: grid; gap: 14px; grid-template-columns: repeat(auto-fill, minmax(145px, 1fr)); }
  .card { background: var(--surface); border: 1px solid var(--border); border-radius: 12px; overflow: hidden; cursor: pointer; transition: transform .16s ease, border-color .16s ease; }
  .card:hover { transform: translateY(-3px); border-color: var(--accent); }
  .card img { width: 100%; aspect-ratio: 2/3; object-fit: cover; display: block; background: #0f172a; }
  .card .title { padding: 9px; font-size: 12.5px; font-weight: 600; line-height: 1.35; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; text-align: center; }
  .pager { display: flex; justify-content: center; gap: 12px; margin-top: 22px; }
  .detail-wrap { display: flex; flex-direction: column; gap: 18px; }
  .player-box { width: 100%; background: #000; border-radius: 16px; overflow: hidden; border: 1px solid var(--border); aspect-ratio: 16/9; }
  video { width: 100%; height: 100%; background: #000; }
  .info-card { background: var(--surface); border: 1px solid var(--border); border-radius: 16px; padding: 16px; display: flex; gap: 16px; flex-wrap: wrap; }
  .info-card img { width: 110px; border-radius: 12px; object-fit: cover; aspect-ratio: 2/3; }
  .chips { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 8px; }
  .ep-grid { display: grid; gap: 8px; grid-template-columns: repeat(auto-fill, minmax(130px, 1fr)); }
  .ep-btn { background: var(--surface2); border: 1px solid var(--border); color: var(--text); padding: 10px; border-radius: 10px; cursor: pointer; text-align: center; font-size: 13px; font-weight: 600; }
  .ep-btn.active { background: var(--accent); border-color: var(--accent); color: #fff; }
  .loading { text-align: center; padding: 40px; color: var(--muted); }
</style>
</head>
<body>
<header>
  <div class="brand" onclick="loadHome()">VODU <span>× MovieBox</span></div>
  <div class="search-box">
    <input id="q" type="text" placeholder="ابحث عن فيلم أو مسلسل..." onkeydown="if(event.key==='Enter') doSearch(1)">
    <button class="btn" onclick="doSearch(1)">بحث</button>
  </div>
</header>
<nav id="nav"></nav>
<main id="app"><div class="loading">جاري التحميل...</div></main>

<script>
const CATEGORIES = __CATEGORIES__;
let currentPath = '/';
let currentPage = 1;
let currentSearch = '';
let currentSeasons = [];
let currentDetailTitle = '';
let currentSeasonNum = 1;
let currentEpisodeNum = 1;
let currentMediaType = 'movie';
let currentPlayUrl = '';

function renderNav() {
  document.getElementById('nav').innerHTML = CATEGORIES.map(c =>
    `<button class="btn-ghost ${!currentSearch && currentPath===c.path?'active':''}" onclick="cClick('${c.path}')">${c.name}</button>`
  ).join('');
}

function cClick(path) {
  if (path === '/') loadHome();
  else loadCategory(path, 1);
}

async function loadHome() {
  currentPath = '/'; currentPage = 1; currentSearch = '';
  renderNav();
  const app = document.getElementById('app');
  app.innerHTML = '<div class="loading">جاري تحميل الصفحة الرئيسية...</div>';
  try {
    const res = await fetch('/api/home');
    const data = await res.json();
    let html = '';
    if (data.hero && data.hero.title) {
      html += `
        <div class="hero" onclick="openDetail('${encodeURIComponent(data.hero.url)}')">
          ${data.hero.poster ? `<img src="${data.hero.poster}" alt="">` : ''}
          <div class="hero-content">
            <h1>${data.hero.title}</h1>
            <button class="btn">▶ مشاهدة الآن</button>
          </div>
        </div>
      `;
    }
    (data.sections || []).forEach(sec => {
      const cards = sec.items.map(it => `
        <div class="card" onclick="openDetail('${encodeURIComponent(it.url)}')">
          <img src="${it.poster}" loading="lazy" alt="">
          <div class="title">${it.title}</div>
        </div>
      `).join('');
      html += `
        <div class="row-section">
          <div class="section-title">
            <span>${sec.title}</span>
            <button class="btn-ghost" onclick="loadCategory('${sec.path}', 1)">عرض الكل</button>
          </div>
          <div class="h-scroll">${cards}</div>
        </div>
      `;
    });
    app.innerHTML = html || '<div class="loading">لا يوجد محتوى حالياً.</div>';
  } catch (e) {
    app.innerHTML = `<div class="loading">تعذر تحميل الرئيسية: ${e.message}</div>`;
  }
}

async function loadCategory(path, page=1) {
  currentPath = path; currentPage = page; currentSearch = '';
  renderNav();
  const app = document.getElementById('app');
  app.innerHTML = '<div class="loading">جاري جلب القسم...</div>';
  try {
    const res = await fetch(`/api/category?path=${encodeURIComponent(path)}&page=${page}`);
    const data = await res.json();
    if (data.error) throw new Error(data.error);
    const catName = (CATEGORIES.find(c => c.path === path) || {}).name || 'المحتوى';
    renderGrid(catName, data.items || [], page);
  } catch (e) {
    app.innerHTML = `<div class="loading">تعذر جلب القسم: ${e.message}</div>`;
  }
}

async function doSearch(page=1) {
  const q = document.getElementById('q').value.trim();
  if (!q) return;
  currentSearch = q; currentPage = page;
  renderNav();
  const app = document.getElementById('app');
  app.innerHTML = `<div class="loading">جاري البحث عن "${q}"...</div>`;
  try {
    const res = await fetch(`/api/search?q=${encodeURIComponent(q)}&page=${page}`);
    const data = await res.json();
    renderGrid(`نتائج البحث: ${q}`, data.items || [], page);
  } catch (e) {
    app.innerHTML = `<div class="loading">تعذر البحث: ${e.message}</div>`;
  }
}

function renderGrid(title, items, page) {
  const app = document.getElementById('app');
  if (!items.length) { app.innerHTML = '<div class="loading">لا توجد نتائج.</div>'; return; }
  const cards = items.map(it => `
    <div class="card" onclick="openDetail('${encodeURIComponent(it.url)}')">
      <img src="${it.poster}" loading="lazy" alt="">
      <div class="title">${it.title}</div>
    </div>
  `).join('');
  app.innerHTML = `
    <div class="section-title"><span>${title}</span><span style="color:var(--muted);font-size:13px">صفحة ${page}</span></div>
    <div class="grid">${cards}</div>
    <div class="pager">
      ${page > 1 ? `<button class="btn-ghost" onclick="${currentSearch ? `doSearch(${page-1})` : `loadCategory('${currentPath}', ${page-1})`}">السابق</button>` : ''}
      <button class="btn-ghost" onclick="${currentSearch ? `doSearch(${page+1})` : `loadCategory('${currentPath}', ${page+1})`}">التالي</button>
    </div>
  `;
}

async function openDetail(encodedUrl) {
  const url = decodeURIComponent(encodedUrl);
  const app = document.getElementById('app');
  app.innerHTML = '<div class="loading">جاري تحميل التفاصيل...</div>';
  try {
    const res = await fetch(`/api/detail?url=${encodeURIComponent(url)}`);
    const d = await res.json();
    currentSeasons = d.seasons || [];
    currentDetailTitle = d.title || '';

    const seasonsHtml = currentSeasons.length > 1 ? `
      <div>
        <div style="font-weight:700;margin-bottom:8px">المواسم (${currentSeasons.length}):</div>
        <div class="chips" id="seasons-box">
          ${currentSeasons.map((s, idx) => `<button class="btn-ghost ${idx===0?'active':''}" onclick="selectSeason(${idx}, this)">${s.name}</button>`).join('')}
        </div>
      </div>
    ` : '';

    const firstEps = currentSeasons.length ? currentSeasons[0].episodes : [];
    const episodesHtml = firstEps.length ? `
      <div>
        <div style="font-weight:700;margin-bottom:8px">الحلقات:</div>
        <div class="ep-grid" id="episodes-box"></div>
      </div>
    ` : '';

    app.innerHTML = `
      <div class="detail-wrap">
        <div><button class="btn-ghost" onclick="currentSearch ? doSearch(${currentPage}) : (currentPath==='/' ? loadHome() : loadCategory('${currentPath}', ${currentPage}))">⬅ رجوع</button></div>
        <div class="player-box"><video id="video" controls playsinline></video></div>
        <div class="chips" id="quality-box"></div>
        <div id="player-status" style="color:var(--sky);font-size:13px"></div>
        <div class="info-card">
          ${d.poster ? `<img src="${d.poster}">` : ''}
          <div style="flex:1;min-width:220px">
            <h2 style="font-size:19px;margin-bottom:8px">${d.title}</h2>
            <p style="color:var(--muted);font-size:13px;line-height:1.6">${d.story || ''}</p>
          </div>
        </div>
        ${seasonsHtml}
        ${episodesHtml}
      </div>
    `;

    if (currentSeasons.length) {
      currentMediaType = 'tv';
      currentSeasonNum = 1;
      renderEpisodes(0);
      if (firstEps.length) playItem(firstEps[0].url, 1, 1, '720p', document.querySelector('#episodes-box .ep-btn'));
    } else if (d.movie_play_url) {
      currentMediaType = 'movie';
      playItem(d.movie_play_url, 1, 1, '720p', null);
    } else {
      document.getElementById('player-status').textContent = 'لم يتم العثور على رابط تشغيل لهذا العنصر.';
    }
  } catch (e) {
    app.innerHTML = `<div class="loading">تعذر تحميل التفاصيل: ${e.message}</div>`;
  }
}

function selectSeason(idx, btn) {
  document.querySelectorAll('#seasons-box .btn-ghost').forEach(b => b.classList.remove('active'));
  btn.classList.add('active');
  currentSeasonNum = idx + 1;
  renderEpisodes(idx);
}

function renderEpisodes(seasonIdx) {
  const box = document.getElementById('episodes-box');
  if (!box) return;
  const eps = (currentSeasons[seasonIdx] || {}).episodes || [];
  box.innerHTML = eps.map((e, i) =>
    `<button class="ep-btn" onclick="playItem('${e.url}', ${seasonIdx + 1}, ${i + 1}, '720p', this)">${e.title || ('الحلقة ' + (i+1))}</button>`
  ).join('');
}

async function playItem(playUrl, seasonNum, epNum, quality, btn) {
  currentPlayUrl = playUrl;
  currentSeasonNum = seasonNum;
  currentEpisodeNum = epNum;
  if (btn) {
    document.querySelectorAll('#episodes-box .ep-btn').forEach(b => b.classList.remove('active'));
    btn.classList.add('active');
  }
  const status = document.getElementById('player-status');
  const qBox = document.getElementById('quality-box');
  status.textContent = `جاري جلب البث العالمي (MovieBox ${quality}) وترجمة فودو...`;
  try {
    const apiUrl = `/api/play?url=${encodeURIComponent(playUrl)}&title=${encodeURIComponent(currentDetailTitle)}&type=${currentMediaType}&season=${seasonNum}&episode=${epNum}&quality=${quality}`;
    const res = await fetch(apiUrl);
    const data = await res.json();

    const buttons = [];
    if (data.moviebox_url) {
      const proxiedMb = `/api/mp4-proxy?url=${encodeURIComponent(data.moviebox_url)}&ref=${encodeURIComponent(data.moviebox_referer || 'https://movieboxapp.in/')}&ua=${encodeURIComponent(data.moviebox_ua || '')}`;
      ['1080p', '720p', '480p', '360p'].forEach(q => {
        buttons.push(`<button class="btn-ghost ${q===quality?'active':''}" onclick="playItem('${playUrl}', ${seasonNum}, ${epNum}, '${q}', null)">🌍 MovieBox ${q}</button>`);
      });
      (data.vodu_qualities || []).forEach(vq => {
        buttons.push(`<button class="btn-ghost" onclick="switchDirect('${vq.url}', this)">🇮🇶 ${vq.label}</button>`);
      });
      qBox.innerHTML = buttons.join('');
      loadVideoSource(proxiedMb, data.subtitles || []);
      const subTxt = (data.subtitles && data.subtitles.length) ? ` • ترجمة فودو العربية (${data.subtitles.length})` : '';
      status.textContent = `يعمل الآن على سيرفر MovieBox العالمي (${data.moviebox_quality})${subTxt}`;
    } else if (data.vodu_qualities && data.vodu_qualities.length) {
      (data.vodu_qualities || []).forEach((vq, idx) => {
        buttons.push(`<button class="btn-ghost ${idx===0?'active':''}" onclick="switchDirect('${vq.url}', this)">🇮🇶 ${vq.label}</button>`);
      });
      qBox.innerHTML = buttons.join('');
      loadVideoSource(data.vodu_qualities[0].url, data.subtitles || []);
      status.textContent = `لم يتوفر في MovieBox (${data.moviebox_error}) — يعمل عبر سيرفر فودو`;
    } else {
      status.textContent = `تعذر التشغيل: ${data.moviebox_error || 'لا توجد روابط'}`;
    }
  } catch (e) {
    status.textContent = `خطأ في التشغيل: ${e.message}`;
  }
}

function switchDirect(url, btn) {
  document.querySelectorAll('#quality-box .btn-ghost').forEach(b => b.classList.remove('active'));
  btn.classList.add('active');
  const video = document.getElementById('video');
  const t = video.currentTime || 0;
  video.src = url;
  video.currentTime = t;
  video.play().catch(()=>{});
}

function loadVideoSource(url, subtitles) {
  const video = document.getElementById('video');
  video.innerHTML = '';
  video.src = url;
  subtitles.forEach((s, i) => {
    const tr = document.createElement('track');
    tr.kind = 'captions';
    tr.label = s.label;
    tr.srclang = s.srclang;
    tr.src = `/api/vtt?url=${encodeURIComponent(s.src)}`;
    if (i === 0) tr.default = true;
    video.appendChild(tr);
  });
  video.play().catch(()=>{});
}

loadHome();
</script>
</body>
</html>
""".replace("__CATEGORIES__", json.dumps(CATEGORIES, ensure_ascii=False))


class ReusableThreadingHTTPServer(ThreadingHTTPServer):
    allow_reuse_address = True


class Handler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def _send_json(self, obj, code=200):
        try:
            body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _send_html(self, content: str):
        body = content.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        qs = urllib.parse.parse_qs(parsed.query)
        try:
            if parsed.path == "/":
                return self._send_html(INDEX_HTML)

            if parsed.path == "/api/home":
                return self._send_json(parse_home(http_get_text(BASE + "/")))

            if parsed.path == "/api/category":
                path = qs.get("path", ["/"])[0]
                page = int(qs.get("page", ["1"])[0])
                target = urllib.parse.urljoin(BASE + "/", path.lstrip("/"))
                if page > 1:
                    sep = "&" if "?" in target else "?"
                    target = f"{target}{sep}page={page}"
                return self._send_json({"items": parse_cards(http_get_text(target)), "page": page})

            if parsed.path == "/api/search":
                q = qs.get("q", [""])[0]
                page = int(qs.get("page", ["1"])[0])
                target = f"{BASE}/search?q={urllib.parse.quote_plus(q)}"
                if page > 1:
                    target += f"&page={page}"
                return self._send_json({"items": parse_cards(http_get_text(target)), "page": page})

            if parsed.path == "/api/detail":
                url = qs.get("url", [""])[0]
                return self._send_json(parse_detail(url))

            if parsed.path == "/api/play":
                url = qs.get("url", [""])[0]
                title = qs.get("title", [""])[0]
                mtype = qs.get("type", ["movie"])[0]
                season = int(qs.get("season", ["1"])[0])
                episode = int(qs.get("episode", ["1"])[0])
                quality = qs.get("quality", ["720p"])[0]
                return self._send_json(parse_play_sources(url, title, mtype, season, episode, quality))

            if parsed.path == "/api/vtt":
                url = qs.get("url", [""])[0]
                vtt = http_get(url)
                self.send_response(200)
                self.send_header("Content-Type", "text/vtt; charset=utf-8")
                self.send_header("Access-Control-Allow-Origin", "*")
                self.send_header("Content-Length", str(len(vtt)))
                self.end_headers()
                self.wfile.write(vtt)
                return

            if parsed.path == "/api/mp4-proxy":
                target = qs.get("url", [""])[0]
                ref = qs.get("ref", ["https://movieboxapp.in/"])[0]
                ua = qs.get("ua", [UA])[0] or UA
                req_headers = {
                    "User-Agent": ua,
                    "Referer": ref,
                    "Accept": "*/*",
                }
                rng = self.headers.get("Range")
                if rng:
                    req_headers["Range"] = rng
                req = urllib.request.Request(target, headers=req_headers)
                with urllib.request.urlopen(req, timeout=30) as resp:
                    self.send_response(resp.status)
                    for hname in ("Content-Type", "Content-Length", "Content-Range", "Accept-Ranges"):
                        val = resp.headers.get(hname)
                        if val:
                            self.send_header(hname, val)
                    if not resp.headers.get("Accept-Ranges"):
                        self.send_header("Accept-Ranges", "bytes")
                    self.send_header("Access-Control-Allow-Origin", "*")
                    self.end_headers()
                    while True:
                        chunk = resp.read(65536)
                        if not chunk:
                            break
                        self.wfile.write(chunk)
                return

            self.send_error(404)
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception as e:
            self._send_json({"error": str(e)}, code=500)


if __name__ == "__main__":
    server = None
    chosen_port = PORT
    for candidate in range(PORT, PORT + 20):
        try:
            server = ReusableThreadingHTTPServer(("127.0.0.1", candidate), Handler)
            chosen_port = candidate
            break
        except OSError:
            continue
    if server is None:
        server = ReusableThreadingHTTPServer(("127.0.0.1", 0), Handler)
        chosen_port = server.server_address[1]
    print(f"VODU x MovieBox Server running on http://127.0.0.1:{chosen_port}/", flush=True)
    server.serve_forever()
