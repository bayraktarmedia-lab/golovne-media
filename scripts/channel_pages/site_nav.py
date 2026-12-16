#!/usr/bin/env python3
"""Ідемпотентно вшиває на home.html і kanaly.html:
- випадний список каналів під пунктом «Канали» в шапці (десктоп);
- блок «Канали мережі» перед футером (перелінковка);
- посилання з таблиці /kanaly на сторінки каналів.
Також повертає ті самі фрагменти для build.py (dropdown_html, footer_html, NAV_CSS)."""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PUB = HERE.parent.parent / "public"
sys.path.insert(0, str(HERE))
from channels import CHANNELS  # noqa: E402

NAV_CSS = """
.chdd{position:relative;display:inline-flex}
.chdd>a::after{content:"";display:inline-block;width:6px;height:6px;margin-left:7px;border-right:1.5px solid currentColor;border-bottom:1.5px solid currentColor;transform:translateY(-3px) rotate(45deg);opacity:.6}
.chdd-menu{position:absolute;top:100%;left:50%;transform:translateX(-50%);padding-top:14px;display:none;z-index:80}
.chdd:hover .chdd-menu,.chdd:focus-within .chdd-menu{display:block}
.chdd-box{width:min(640px,90vw);display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:2px 10px;padding:16px;border-radius:18px;background:var(--canvas);border:1px solid var(--hairline);box-shadow:0 18px 50px rgba(0,0,0,.14)}
.chdd-box a{display:block;padding:8px 10px;border-radius:10px;font-size:14px;color:var(--ink);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.chdd-box a:hover{background:var(--hairline);color:var(--accent)}
.chdd-box a.all{grid-column:1/-1;color:var(--accent);font-weight:600;border-top:1px solid var(--hairline);border-radius:0;margin-top:6px;padding-top:12px}
.chfoot{max-width:1340px;margin:0 auto;padding:clamp(32px,4vw,56px) clamp(18px,4vw,72px) 0}
.chfoot h2{font-family:'Onest',sans-serif;font-size:12px;letter-spacing:.14em;text-transform:uppercase;color:var(--muted);font-weight:600;margin:0 0 16px}
.chfoot ul{list-style:none;margin:0;padding:0;columns:5 180px;column-gap:24px}
footer.hfoot{max-width:none;margin:0;padding:0;display:block;color:var(--ink);font-size:inherit}
footer.hfoot .scp4:hover{color:var(--accent)!important}
.chfoot li{margin:0 0 9px;font-size:14px;break-inside:avoid}.chfoot a{color:var(--ink)}.chfoot a:hover{color:var(--accent)}
"""


# Трекінгове посилання на менеджера (Льоша 16.12): статистика переходів замість голого t.me/golovne_ads
ADS_URL = "https://t.me/m/CK2jFuLEYjJi"


def swap_ads(s):
    return s.replace("https://t.me/golovne_ads", ADS_URL)


def home_footer():
    """Футер головної для решти сторінок: якорі ведуть на головну."""
    h = (PUB / "home.html").read_text()
    i = h.rfind("<footer")
    f = h[i:h.find("</footer>", i) + 9]
    f = re.sub(r' data-dc-tpl="\d+"', "", f)
    f = f.replace('href="#top"', 'href="/"')
    f = re.sub(r'href="#([\w-]+)"', r'href="/#\1"', f)
    return swap_ads(f.replace("<footer ", '<footer class="hfoot" ', 1))


def _links(cls=""):
    return "".join(f'<a href="/kanaly/{slug}"{cls}>{ch["name"]}</a>' for slug, ch in CHANNELS.items())


def dropdown_html(link_attrs='class="scp0" style="transition: color 0.2s;"'):
    return (f'<span class="chdd"><!--chdd--><a href="/kanaly" {link_attrs}>Канали</a>'
            f'<span class="chdd-menu"><span class="chdd-box">{_links()}<a class="all" href="/kanaly">Усі канали мережі</a></span></span></span>')


def footer_html():
    items = "".join(f'<li><a href="/kanaly/{slug}">{ch["name"]}</a></li>' for slug, ch in CHANNELS.items())
    return f'<nav class="chfoot" aria-label="Канали мережі"><!--chfoot--><h2>Телеграм-канали мережі «Головне»</h2><ul>{items}</ul></nav>'


def _strip_old(s):
    s = re.sub(r'<span class="chdd"><!--chdd--><a href="/kanaly"([^>]*)>Канали</a>.*?</span></span></span>',
               r'<a href="/kanaly"\1>Канали</a>', s, flags=re.S)
    s = re.sub(r'<nav class="chfoot".*?</nav>', "", s, flags=re.S)
    s = re.sub(r'<style id="chnav-css">.*?</style>', "", s, flags=re.S)
    return s


def patch(path):
    s = _strip_old(path.read_text())
    # шапка: перший лінк «Канали» в nav-links
    m = re.search(r'<a (?:data-dc-tpl="\d+" )?href="/kanaly" (class="scp0" style="[^"]*")>Канали</a>', s)
    if not m:
        raise SystemExit(f"{path.name}: не знайшов пункт «Канали» в шапці")
    s = s[:m.start()] + dropdown_html(m.group(1)) + s[m.end():]
    # блок каналів перед футером
    i = s.rfind("<footer")
    if path.name != "home.html":  # футер як на головній
        s = s[:i] + home_footer() + s[s.find("</footer>", i) + 9:]
    s = s[:i] + footer_html() + s[i:]
    s = swap_ads(s)
    s = s.replace("</head>", f'<style id="chnav-css">{NAV_CSS}</style></head>', 1)
    path.write_text(s)
    print("patched", path.name)


def link_table():
    """У таблиці /kanaly назва каналу веде на його сторінку (лінк на t.me лишається в колонці «Посилання»)."""
    p = PUB / "kanaly.html"
    s = p.read_text()
    for slug, ch in CHANNELS.items():
        s = s.replace(f'<tr><td><a href="https://t.me/{ch["handle"]}" rel="noopener">{ch["name"]}</a>',
                      f'<tr><td><a href="/kanaly/{slug}">{ch["name"]}</a>')
    p.write_text(s)


def link_home_cards():
    """Картки каналів на головній ведуть на сторінки каналів (там є кнопка «Підписатися»)."""
    p = PUB / "home.html"
    s = p.read_text()
    for slug, ch in CHANNELS.items():
        s = s.replace(f'href="https://t.me/{ch["handle"]}" target="_blank" class="scp2"', f'href="/kanaly/{slug}" class="scp2"')
        # аватарка картки = поточна з Telegram (build.py кладе в /kanaly/av/)
        if (PUB / "kanaly" / "av" / f"{ch['handle']}.jpg").exists():
            s = re.sub(rf'(href="/kanaly/{slug}" class="scp2".{{0,900}}?<img[^>]*?src=")[^"]+"', rf'\g<1>/kanaly/av/{ch["handle"]}.jpg"', s, count=1, flags=re.S)
    p.write_text(s)


if __name__ == "__main__":
    patch(PUB / "home.html")
    patch(PUB / "kanaly.html")
    link_table()
    link_home_cards()
