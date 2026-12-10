#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
NOVA CINEMA — أداة توليد الأصول البصرية (شعار، أيقونة، غلاف، بوستر احتياطي).
تُنتج ملفات SVG خفيفة بلا أي اعتماديات خارجية + صور PNG/JPG عبر Pillow.

التشغيل:  python3 tools/generate_assets.py
"""

from __future__ import annotations

import math
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
IMG = ROOT / "public" / "assets" / "img"
IMG.mkdir(parents=True, exist_ok=True)

GOLD = "#f3c874"
GOLD_2 = "#b3802f"
VIOLET = "#6d5bff"
INK = "#05060c"


def stars(count: int, width: int, height: int, seed: int = 7) -> str:
    rnd = random.Random(seed)
    parts = []
    for _ in range(count):
        x = rnd.uniform(0, width)
        y = rnd.uniform(0, height * 0.72)
        r = rnd.choice([0.6, 0.8, 1.0, 1.2, 1.6, 2.1])
        o = rnd.uniform(0.12, 0.85)
        parts.append(
            f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="#fff" opacity="{o:.2f}"/>'
        )
    return "".join(parts)


def windows(count: int, width: int, height: int, seed: int = 11) -> str:
    rnd = random.Random(seed)
    parts = []
    for _ in range(count):
        x = rnd.randint(0, width - 4)
        y = rnd.randint(int(height * 0.58), height - 8)
        w = rnd.choice([2, 3, 4])
        h = rnd.choice([2, 3, 5])
        color = rnd.choice(["#f3c874", "#ffd9a0", "#7fd7ff", "#ffffff"])
        o = rnd.uniform(0.15, 0.75)
        parts.append(
            f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{color}" opacity="{o:.2f}" rx="0.6"/>'
        )
    return "".join(parts)


def hero_cover() -> str:
    w, h = 1920, 1080
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="NOVA CINEMA cinematic cover">
  <defs>
    <linearGradient id="sky" x1="0" y1="0" x2="0.25" y2="1">
      <stop offset="0" stop-color="#04050b"/>
      <stop offset="0.45" stop-color="#080b1a"/>
      <stop offset="0.72" stop-color="#140f24"/>
      <stop offset="1" stop-color="#05060c"/>
    </linearGradient>
    <radialGradient id="neb1" cx="0.5" cy="0.5" r="0.5">
      <stop offset="0" stop-color="{VIOLET}" stop-opacity="0.85"/>
      <stop offset="0.45" stop-color="#3a2a9e" stop-opacity="0.35"/>
      <stop offset="1" stop-color="#000" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="neb2" cx="0.5" cy="0.5" r="0.5">
      <stop offset="0" stop-color="{GOLD}" stop-opacity="0.6"/>
      <stop offset="0.5" stop-color="#8a5a12" stop-opacity="0.2"/>
      <stop offset="1" stop-color="#000" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="neb3" cx="0.5" cy="0.5" r="0.5">
      <stop offset="0" stop-color="#2ad4ff" stop-opacity="0.35"/>
      <stop offset="1" stop-color="#000" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="beam" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#ffe9b8" stop-opacity="0.30"/>
      <stop offset="1" stop-color="#ffe9b8" stop-opacity="0"/>
    </linearGradient>
    <linearGradient id="goldline" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0" stop-color="{GOLD}" stop-opacity="0"/>
      <stop offset="0.5" stop-color="{GOLD}" stop-opacity="0.95"/>
      <stop offset="1" stop-color="{GOLD}" stop-opacity="0"/>
    </linearGradient>
    <linearGradient id="strip" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#f3c874" stop-opacity="0.16"/>
      <stop offset="0.5" stop-color="#f3c874" stop-opacity="0.05"/>
      <stop offset="1" stop-color="#ffffff" stop-opacity="0.12"/>
    </linearGradient>
    <filter id="soft"><feGaussianBlur stdDeviation="120"/></filter>
    <filter id="soft2"><feGaussianBlur stdDeviation="40"/></filter>
    <filter id="grain">
      <feTurbulence type="fractalNoise" baseFrequency="0.9" numOctaves="3" stitchTiles="stitch"/>
      <feColorMatrix type="saturate" values="0"/>
      <feComponentTransfer><feFuncA type="linear" slope="0.16"/></feComponentTransfer>
    </filter>
    <radialGradient id="vignette" cx="0.5" cy="0.45" r="0.78">
      <stop offset="0.55" stop-color="#000" stop-opacity="0"/>
      <stop offset="1" stop-color="#000" stop-opacity="0.82"/>
    </radialGradient>
  </defs>

  <rect width="{w}" height="{h}" fill="url(#sky)"/>

  <!-- nebulae -->
  <g filter="url(#soft)">
    <ellipse cx="410" cy="330" rx="620" ry="470" fill="url(#neb1)"/>
    <ellipse cx="1540" cy="760" rx="700" ry="480" fill="url(#neb2)"/>
    <ellipse cx="870" cy="1030" rx="720" ry="300" fill="url(#neb3)"/>
  </g>

  <!-- light beams -->
  <g filter="url(#soft2)" opacity="0.85">
    <polygon points="1490,-40 1740,-40 1180,760 900,760" fill="url(#beam)"/>
    <polygon points="1610,-40 1690,-40 1420,700 1330,700" fill="url(#beam)" opacity="0.6"/>
  </g>

  <!-- stars -->
  <g>{stars(190, w, h)}</g>

  <!-- horizon glow -->
  <rect x="0" y="620" width="{w}" height="220" fill="url(#goldline)" opacity="0.18" filter="url(#soft2)"/>

  <!-- city skyline -->
  <path d="M0,820 L70,820 L70,748 L118,748 L118,806 L165,806 L165,712 L206,712 L206,792 L268,792 L268,742 L320,742 L320,810 L372,810 L372,766 L420,766 L420,800 L488,800 L488,724 L540,724 L540,786 L600,786 L600,744 L640,744 L640,812 L700,812 L700,700 L742,700 L742,790 L800,790 L800,752 L848,752 L848,822 L900,822 L900,712 L950,712 L950,778 L1010,778 L1010,736 L1060,736 L1060,806 L1120,806 L1120,690 L1170,690 L1170,762 L1230,762 L1230,730 L1280,730 L1280,812 L1340,812 L1340,744 L1390,744 L1390,798 L1450,798 L1450,716 L1500,716 L1500,786 L1560,786 L1560,742 L1610,742 L1610,818 L1670,818 L1670,724 L1720,724 L1720,800 L1780,800 L1780,756 L1830,756 L1830,824 L1920,824 L1920,1080 L0,1080 Z" fill="#04050a" opacity="0.96"/>
  <path d="M0,870 L120,870 L120,840 L220,840 L220,880 L340,880 L340,846 L470,846 L470,890 L610,890 L610,852 L760,852 L760,900 L920,900 L920,858 L1080,858 L1080,892 L1240,892 L1240,846 L1400,846 L1400,884 L1560,884 L1560,850 L1720,850 L1720,896 L1920,896 L1920,1080 L0,1080 Z" fill="#020307"/>
  <g>{windows(170, w, h)}</g>

  <!-- film strip ribbon -->
  <g transform="translate(960 540) rotate(-17)" opacity="0.38">
    <rect x="-1200" y="-86" width="2400" height="172" rx="18" fill="url(#strip)" stroke="#f3c874" stroke-opacity="0.22" stroke-width="2"/>
    <g fill="#04050a" opacity="0.72">
      {"".join(f'<rect x="{x}" y="-70" width="34" height="24" rx="5"/><rect x="{x}" y="46" width="34" height="24" rx="5"/>' for x in range(-1180, 1180, 78))}
    </g>
  </g>

  <!-- golden ring / reel -->
  <g transform="translate(1560 300)" opacity="0.9">
    <circle r="150" fill="none" stroke="#f3c874" stroke-opacity="0.35" stroke-width="1.6"/>
    <circle r="196" fill="none" stroke="#f3c874" stroke-opacity="0.14" stroke-width="1"/>
    <g fill="#f3c874" opacity="0.28">
      <circle cx="0" cy="-116" r="26"/><circle cx="100" cy="-58" r="26"/>
      <circle cx="100" cy="58" r="26"/><circle cx="0" cy="116" r="26"/>
      <circle cx="-100" cy="58" r="26"/><circle cx="-100" cy="-58" r="26"/>
    </g>
    <circle r="44" fill="none" stroke="#f3c874" stroke-opacity="0.55" stroke-width="1.6"/>
  </g>

  <!-- dust particles -->
  <g fill="#ffe6b0">
    {''.join(f'<circle cx="{random.Random(i).uniform(0,1920):.0f}" cy="{random.Random(i*3).uniform(300,1000):.0f}" r="{random.Random(i*5).choice([1,1.5,2,2.5])}" opacity="{random.Random(i*7).uniform(0.1,0.5):.2f}"/>' for i in range(60))}
  </g>

  <rect width="{w}" height="{h}" fill="url(#vignette)"/>
  <rect width="{w}" height="{h}" filter="url(#grain)" opacity="0.5" style="mix-blend-mode:overlay"/>
</svg>
"""


def no_poster() -> str:
    return """<svg xmlns="http://www.w3.org/2000/svg" width="500" height="750" viewBox="0 0 500 750">
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#0b0e18"/><stop offset="0.55" stop-color="#121529"/><stop offset="1" stop-color="#07080f"/>
    </linearGradient>
    <radialGradient id="glow" cx="0.3" cy="0.2" r="0.8">
      <stop offset="0" stop-color="#6d5bff" stop-opacity="0.38"/><stop offset="1" stop-color="#6d5bff" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="glow2" cx="0.85" cy="0.9" r="0.7">
      <stop offset="0" stop-color="#f3c874" stop-opacity="0.22"/><stop offset="1" stop-color="#f3c874" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="gold" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0" stop-color="#f3c874"/><stop offset="0.5" stop-color="#fff1cf"/><stop offset="1" stop-color="#b3802f"/>
    </linearGradient>
  </defs>
  <rect width="500" height="750" fill="url(#bg)"/>
  <rect width="500" height="750" fill="url(#glow)"/>
  <rect width="500" height="750" fill="url(#glow2)"/>
  <g opacity="0.5" fill="none" stroke="#f3c874" stroke-width="1">
    <rect x="150" y="290" width="200" height="150" rx="14"/>
    <rect x="150" y="290" width="200" height="150" rx="14" transform="rotate(8 250 365)" opacity="0.4"/>
    <rect x="150" y="290" width="200" height="150" rx="14" transform="rotate(-8 250 365)" opacity="0.4"/>
  </g>
  <path d="M232 330 L292 365 L232 400 Z" fill="url(#gold)" opacity="0.9"/>
  <text x="250" y="545" text-anchor="middle" font-family="Arial, Helvetica, sans-serif" font-size="20" letter-spacing="7" fill="#f3c874" opacity="0.85">NOVA CINEMA</text>
  <text x="250" y="585" text-anchor="middle" font-family="Arial, Helvetica, sans-serif" font-size="13" letter-spacing="3" fill="#9aa1b5">POSTER UNAVAILABLE</text>
  <rect x="0.5" y="0.5" width="499" height="749" fill="none" stroke="#f3c874" stroke-opacity="0.18"/>
</svg>
"""


def logo() -> str:
    holes = "".join(
        f'<circle cx="{92 * math.cos(math.radians(a)):.1f}" '
        f'cy="{92 * math.sin(math.radians(a)):.1f}" r="17" fill="#05060c" '
        f'stroke="#f3c874" stroke-opacity="0.45" stroke-width="2"/>'
        for a in range(0, 360, 60)
    )
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="512" height="512" viewBox="0 0 512 512">
  <defs>
    <linearGradient id="g" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#fff1cf"/><stop offset="0.45" stop-color="{GOLD}"/><stop offset="1" stop-color="{GOLD_2}"/>
    </linearGradient>
    <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#14172a"/><stop offset="1" stop-color="#05060c"/>
    </linearGradient>
    <radialGradient id="halo" cx="0.5" cy="0.4" r="0.6">
      <stop offset="0" stop-color="{VIOLET}" stop-opacity="0.55"/><stop offset="1" stop-color="{VIOLET}" stop-opacity="0"/>
    </radialGradient>
    <filter id="soft"><feGaussianBlur stdDeviation="8"/></filter>
  </defs>
  <rect width="512" height="512" rx="128" fill="url(#bg)"/>
  <rect width="512" height="512" rx="128" fill="url(#halo)"/>
  <circle cx="256" cy="256" r="158" fill="none" stroke="url(#g)" stroke-opacity="0.35" stroke-width="2"/>
  <g transform="translate(256 256)">
    <circle r="132" fill="none" stroke="url(#g)" stroke-width="8"/>
    <circle r="150" fill="none" stroke="url(#g)" stroke-width="1.5" stroke-opacity="0.35"/>
    <g>{holes}</g>
    <circle r="56" fill="#05060c" stroke="url(#g)" stroke-width="5"/>
    <path d="M-15 -29 L34 0 L-15 29 Z" fill="url(#g)"/>
  </g>
  <g fill="url(#g)">
    <path d="M392 96 l10 26 26 10 -26 10 -10 26 -10 -26 -26 -10 26 -10 z" opacity="0.9"/>
  </g>
  <rect x="56" y="56" width="400" height="400" rx="88" fill="none" stroke="url(#g)" stroke-opacity="0.22"/>
</svg>
"""


def favicon() -> str:
    return """<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64" viewBox="0 0 64 64">
  <defs>
    <linearGradient id="g" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#fff1cf"/><stop offset="1" stop-color="#b3802f"/>
    </linearGradient>
  </defs>
  <rect width="64" height="64" rx="16" fill="#05060c"/>
  <circle cx="32" cy="32" r="21" fill="none" stroke="url(#g)" stroke-width="4"/>
  <circle cx="32" cy="32" r="6" fill="none" stroke="url(#g)" stroke-width="2.5"/>
  <path d="M29 25 L39 32 L29 39 Z" fill="url(#g)"/>
  <circle cx="32" cy="11" r="3" fill="url(#g)"/>
  <circle cx="32" cy="53" r="3" fill="url(#g)"/>
  <circle cx="11" cy="32" r="3" fill="url(#g)"/>
  <circle cx="53" cy="32" r="3" fill="url(#g)"/>
</svg>
"""


def brand_poster() -> str:
    return """<svg xmlns="http://www.w3.org/2000/svg" width="600" height="900" viewBox="0 0 600 900">
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="0.6" y2="1">
      <stop offset="0" stop-color="#0c0f1e"/><stop offset="0.55" stop-color="#1a1230"/><stop offset="1" stop-color="#05060c"/>
    </linearGradient>
    <radialGradient id="a" cx="0.25" cy="0.2" r="0.8">
      <stop offset="0" stop-color="#6d5bff" stop-opacity="0.65"/><stop offset="1" stop-color="#6d5bff" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="b" cx="0.85" cy="0.75" r="0.7">
      <stop offset="0" stop-color="#f3c874" stop-opacity="0.4"/><stop offset="1" stop-color="#f3c874" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="g" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0" stop-color="#fff1cf"/><stop offset="1" stop-color="#b3802f"/>
    </linearGradient>
    <filter id="soft"><feGaussianBlur stdDeviation="30"/></filter>
  </defs>
  <rect width="600" height="900" fill="url(#bg)"/>
  <rect width="600" height="900" fill="url(#a)"/>
  <rect width="600" height="900" fill="url(#b)"/>
  <g opacity="0.85">
    <circle cx="300" cy="330" r="128" fill="none" stroke="#f3c874" stroke-width="3" stroke-opacity="0.75"/>
    <circle cx="300" cy="330" r="150" fill="none" stroke="#f3c874" stroke-width="1" stroke-opacity="0.3"/>
    <circle cx="300" cy="330" r="62" fill="#05060c" stroke="#f3c874" stroke-width="2" stroke-opacity="0.65"/>
    <path d="M286 300 L330 330 L286 360 Z" fill="url(#g)"/>
    <g fill="#05060c" stroke="#f3c874" stroke-opacity="0.55" stroke-width="1.5">
      <circle cx="300" cy="234" r="17"/><circle cx="384" cy="282" r="17"/><circle cx="384" cy="378" r="17"/>
      <circle cx="300" cy="426" r="17"/><circle cx="216" cy="378" r="17"/><circle cx="216" cy="282" r="17"/>
    </g>
  </g>
  <text x="300" y="600" text-anchor="middle" font-family="Georgia, 'Times New Roman', serif" font-size="58" letter-spacing="10" fill="url(#g)">NOVA</text>
  <text x="300" y="654" text-anchor="middle" font-family="Arial, Helvetica, sans-serif" font-size="23" letter-spacing="14" fill="#e8e9f2" opacity="0.9">CINEMA</text>
  <line x1="210" y1="690" x2="390" y2="690" stroke="#f3c874" stroke-opacity="0.5"/>
  <text x="300" y="730" text-anchor="middle" font-family="Arial, Helvetica, sans-serif" font-size="13" letter-spacing="5" fill="#9aa1b5">WHERE LEGENDS STREAM</text>
  <g fill="#ffe6b0">
    __DUST__
  </g>
  <rect x="0.5" y="0.5" width="599" height="899" fill="none" stroke="#f3c874" stroke-opacity="0.25"/>
</svg>
"""


def find_font(bold: bool = True) -> str:
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold
        else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    ]
    for path in candidates:
        if Path(path).exists():
            return path
    return ""


def og_image() -> None:
    w, h = 1200, 630
    img = Image.new("RGB", (w, h), (5, 6, 12))
    draw = ImageDraw.Draw(img, "RGBA")

    # background gradient
    for y in range(h):
        t = y / h
        r = int(5 + 22 * t)
        g = int(6 + 14 * t)
        b = int(12 + 38 * t)
        draw.line([(0, y), (w, y)], fill=(r, g, b))

    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse([-260, -300, 520, 420], fill=(109, 91, 255, 120))
    gd.ellipse([720, 220, 1500, 900], fill=(243, 200, 116, 70))
    gd.ellipse([300, -200, 1100, 260], fill=(42, 212, 255, 35))
    glow = glow.filter(ImageFilter.GaussianBlur(120))
    img = Image.alpha_composite(img.convert("RGBA"), glow)

    draw = ImageDraw.Draw(img, "RGBA")
    rnd = random.Random(5)
    for _ in range(180):
        x, y = rnd.uniform(0, w), rnd.uniform(0, h * 0.8)
        alpha = int(rnd.uniform(25, 190))
        draw.ellipse([x, y, x + 2, y + 2], fill=(255, 255, 255, alpha))

    # film strip
    draw.rectangle([-100, 410, w + 100, 560], fill=(243, 200, 116, 16))
    for x in range(-80, w + 80, 64):
        draw.rounded_rectangle([x, 424, x + 30, 450], radius=5, fill=(243, 200, 116, 70))
        draw.rounded_rectangle([x, 522, x + 30, 548], radius=5, fill=(243, 200, 116, 70))

    # reel
    cx, cy, r = 960, 300, 118
    draw.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(243, 200, 116, 210), width=4)
    draw.ellipse([cx - 46, cy - 46, cx + 46, cy + 46], outline=(243, 200, 116, 170), width=3)
    for a in range(0, 360, 60):
        hx = cx + 78 * math.cos(math.radians(a))
        hy = cy + 78 * math.sin(math.radians(a))
        draw.ellipse([hx - 13, hy - 13, hx + 13, hy + 13], fill=(5, 6, 12, 255))

    bold = find_font(True)
    regular = find_font(False)
    try:
        f_big = ImageFont.truetype(bold, 92)
        f_mid = ImageFont.truetype(bold, 34)
        f_small = ImageFont.truetype(regular, 25)
        f_tag = ImageFont.truetype(regular, 22)
    except OSError:
        f_big = f_mid = f_small = f_tag = ImageFont.load_default()

    draw.text((90, 130), "NOVA", font=f_big, fill=(255, 241, 207, 255))
    draw.text((90, 232), "CINEMA", font=f_mid, fill=(243, 200, 116, 235))
    draw.text((90, 300), "Where legends stream", font=f_small, fill=(200, 205, 225, 220))
    draw.text((90, 345), "آلاف الأفلام والمسلسلات في مكان واحد", font=f_tag, fill=(154, 161, 181, 235))
    draw.rounded_rectangle([90, 405, 330, 465], radius=30, fill=(243, 200, 116, 22),
                           outline=(243, 200, 116, 120), width=2)
    draw.text((122, 422), "NOVA CINEMA", font=f_tag, fill=(243, 200, 116, 240))
    draw.line([(90, 500), (500, 500)], fill=(243, 200, 116, 90), width=2)

    img = img.convert("RGB")
    img.save(IMG / "og-cover.jpg", quality=88, optimize=True)


def apple_icon() -> None:
    size = 180
    img = Image.new("RGBA", (size, size), (5, 6, 12, 255))
    draw = ImageDraw.Draw(img)
    gold = (243, 200, 116, 255)
    draw.rounded_rectangle([0, 0, size - 1, size - 1], radius=42, fill=(8, 10, 20, 255))
    cx = cy = size // 2
    draw.ellipse([cx - 58, cy - 58, cx + 58, cy + 58], outline=gold, width=8)
    draw.ellipse([cx - 17, cy - 17, cx + 17, cy + 17], outline=gold, width=6)
    draw.polygon([(cx - 9, cy - 22), (cx + 20, cy), (cx - 9, cy + 22)], fill=gold)
    img.save(IMG / "apple-touch-icon.png")


def main() -> None:
    (IMG / "hero-cover.svg").write_text(hero_cover(), encoding="utf-8")
    (IMG / "no-poster.svg").write_text(no_poster(), encoding="utf-8")
    (IMG / "logo.svg").write_text(logo(), encoding="utf-8")
    (IMG / "favicon.svg").write_text(favicon(), encoding="utf-8")

    dust_rnd = random.Random(42)
    dust = "".join(
        f'<circle cx="{dust_rnd.uniform(20, 580):.0f}" cy="{dust_rnd.uniform(80, 860):.0f}" '
        f'r="{dust_rnd.choice([1, 1.4, 2, 2.6])}" opacity="{dust_rnd.uniform(0.1, 0.5):.2f}"/>'
        for _ in range(70)
    )
    (IMG / "brand-poster.svg").write_text(brand_poster().replace("__DUST__", dust), encoding="utf-8")

    og_image()
    apple_icon()
    print("✔ assets written to", IMG)


if __name__ == "__main__":
    main()
