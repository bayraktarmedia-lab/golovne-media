#!/usr/bin/env python3
"""Приводить сторінки golovne.media до брендбука «Головне Медіа» (затверджено 28.11.2026):
червоний #E30613, чорний #0D0D0F, заголовки Benzin Bold великими, текст Onest,
офіційне лого (рядкова версія) замість «ГОЛОВНЕ медіакіт», об'ємний знак, сяйво однією плямою.

CLI: python3 scripts/brand.py public/home.html public/kanaly.html
build.py каналів викликає apply() для кожної згенерованої сторінки."""
import re
import sys
from pathlib import Path

RED = "#E30613"
INK = "#0D0D0F"

BRAND_CSS = """
@font-face{font-family:'Benzin';src:url('/assets/fonts/Benzin-Bold.woff2') format('woff2');font-weight:100 900;font-style:normal;font-display:swap}
:root{--accent:#E30613;--canvas:#0D0D0F}
:root[data-theme="light"]{--accent:#E30613;--canvas:#FFFFFF}
h1,h2,h3,h4{font-family:'Benzin',sans-serif!important;text-transform:uppercase;font-style:normal!important;letter-spacing:0!important;line-height:1!important;font-weight:700!important}
h1 em,h2 em,h1 span,h2 span{font-style:normal!important}
.blogo{display:block;height:20px;width:auto}
.blogo-d{display:none}[data-theme="dark"] .blogo-l{display:none}[data-theme="dark"] .blogo-d{display:block}
@media (max-width:430px){.blogo{height:15px}}
h1,h2,h3{overflow-wrap:break-word}
@media (max-width:560px){
 h1{font-size:clamp(30px,10.5vw,46px)!important}
 main.wrap h1{font-size:clamp(22px,6.6vw,34px)!important}
 h2{font-size:clamp(19px,5.9vw,28px)!important}
 h3{font-size:clamp(16px,4.8vw,22px)!important}
}
"""

LOGO = ('<img class="blogo blogo-l" src="/assets/brand/logo-oneline-red-ink.svg" alt="Головне Медіа" width="251" height="20">'
        '<img class="blogo blogo-d" src="/assets/brand/logo-oneline-red-white.svg" alt="" width="251" height="20">')


def apply(s: str) -> str:
    # шрифт заголовків: Unbounded більше не вантажимо
    s = s.replace("family=Unbounded:wght@400;600;700;800&amp;", "").replace("family=Unbounded:wght@400;600;700;800&", "")
    s = s.replace("'Unbounded'", "'Benzin'")
    # кольори
    for old in ("#F5302E", "#E11A22", "#f5302e", "#e11a22"):
        s = s.replace(old, RED)
    s = re.sub(r"rgba\(245,\s*48,\s*46,", "rgba(227, 6, 19,", s)
    s = re.sub(r"rgb\(245,\s*48,\s*46\)", "rgb(227, 6, 19)", s)
    s = s.replace("#0B0B0D", INK)
    # лого: знак + «ГОЛОВНЕ» (+ «медіакіт») → офіційне рядкове лого
    s = re.sub(r'<img[^>]*src="/assets/logo\.png"[^>]*>\s*<span[^>]*>ГОЛОВНЕ</span>(\s*<span[^>]*>медіакіт</span>)?', LOGO, s)
    # плаваючий знак у герої — об'ємна версія з брендбука
    s = re.sub(r'(<img[^>]*class="hero-float-logo"[^>]*src=")/assets/logo\.png"', r'\1/assets/brand/mark-3d.svg"', s)
    s = s.replace('<link rel="icon" type="image/png" href="/assets/logo.png">', '<link rel="icon" type="image/svg+xml" href="/assets/brand/mark-red.svg">')
    # стилі бренду — останніми в <head>, щоб перекрити старі
    s = re.sub(r'<style id="brand-css">.*?</style>', "", s, flags=re.S)
    s = s.replace("</head>", f'<style id="brand-css">{BRAND_CSS}</style></head>', 1)
    return s


if __name__ == "__main__":
    for p in sys.argv[1:]:
        f = Path(p)
        f.write_text(apply(f.read_text()))
        print("branded", p)
