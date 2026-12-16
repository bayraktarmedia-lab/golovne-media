#!/usr/bin/env python3
"""Генерує сторінки каналів мережі: public/kanaly/<slug>.html.

Запуск: python3 scripts/channel_pages/build.py [slug ...]   (без аргументів — усі з channels.py)
Статистика — з /root/golovne-stats/stats.db (бот статистики мережі), останні пости — з t.me/s/<handle>.
"""
import html, json, re, sqlite3, statistics, sys, urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
OUT = ROOT / "public" / "kanaly"
DB = "/root/golovne-stats/stats.db"
sys.path.insert(0, str(HERE))
from channels import CHANNELS, NETWORK, REVIEWS  # noqa: E402
from geo import GEO  # noqa: E402
from site_nav import NAV_CSS, dropdown_html, footer_html  # noqa: E402
sys.path.insert(0, str(HERE.parent))
import brand  # noqa: E402

KYIV = timezone(timedelta(hours=2))
SITE = "https://golovne.media"
E = html.escape


def fmt_int(n):
    return f"{int(round(n)):,}".replace(",", " ")


def fmt_k(n):
    if n >= 1_000_000:
        return f"{n / 1_000_000:.1f}".replace(".", ",") + " млн"
    if n >= 1000:
        return f"{round(n / 1000)} тис."
    return str(int(n))


def stats(handle):
    c = sqlite3.connect(DB)
    rows = c.execute("SELECT date, subscribers, reach, posts_count, err FROM daily_stats "
                     "WHERE channel_username=? ORDER BY date", (handle,)).fetchall()
    if not rows:
        raise SystemExit(f"нема статистики для {handle}")
    last7 = rows[-7:]
    d_now, subs = rows[-1][0], rows[-1][1]
    by_date = {r[0]: r[1] for r in rows}
    d30 = (date.fromisoformat(d_now) - timedelta(days=30)).isoformat()
    base30 = next((by_date[d] for d in sorted(by_date) if d >= d30), rows[0][1])
    series = [(r[0], r[1]) for r in rows if r[1]][-182:]
    return {
        "date": d_now, "subs": subs,
        "reach": statistics.mean(r[2] for r in last7 if r[2]),
        # ERR від середнього охоплення (Льоша 16.12): узгоджено з плиткою «переглядів одного поста»
        "err": statistics.mean(r[2] / r[1] * 100 for r in last7 if r[2] and r[1]),
        "posts": statistics.median(r[3] for r in last7 if r[3]),
        "d30": subs - base30,
        "since": (rows[0][0], subs - rows[0][1]),
        "series": series,
    }


def ch_avatar(handle):
    """Поточна аватарка каналу з t.me (og:image) → public/kanaly/av/<handle>.jpg; перезапис лише якщо змінилась."""
    dst = OUT / "av" / f"{handle}.jpg"
    try:
        req = urllib.request.Request(f"https://t.me/{handle}", headers={"User-Agent": "Mozilla/5.0"})
        page = urllib.request.urlopen(req, timeout=20).read().decode("utf-8", "replace")
        m = re.search(r'<meta property="og:image" content="([^"]+)"', page)
        if m and "telesco.pe" in m.group(1):
            img = urllib.request.urlopen(urllib.request.Request(m.group(1), headers={"User-Agent": "Mozilla/5.0"}), timeout=20).read()
            if img[:3] == b"\xff\xd8\xff" and (not dst.exists() or dst.read_bytes() != img):
                dst.parent.mkdir(exist_ok=True)
                dst.write_bytes(img)
    except Exception as e:  # noqa: BLE001
        print(f"  avatar {handle}: {e}", file=sys.stderr)
    return f"/kanaly/av/{handle}.jpg" if dst.exists() else f"/channels/{handle.replace('_', '-')}.jpg"


def recent_posts(handle, n=6):
    try:
        req = urllib.request.Request(f"https://t.me/s/{handle}", headers={"User-Agent": "Mozilla/5.0"})
        s = urllib.request.urlopen(req, timeout=20).read().decode("utf-8", "replace")
    except Exception as e:  # noqa: BLE001
        print("  t.me недоступний:", e)
        return []
    out = []
    for blk in re.split(r'<div class="tgme_widget_message_wrap', s)[1:]:
        m_text = re.search(r'js-message_text"[^>]*>(.*?)</div>', blk, re.S)
        m_link = re.search(r'data-post="([^"]+)"', blk)
        m_time = re.search(r'datetime="([^"]+)"', blk)
        if not (m_text and m_link and m_time):
            continue
        t = re.sub(r"<br\s*/?>", "\n", m_text.group(1))
        t = html.unescape(re.sub(r"<[^>]+>", "", t))
        lines = [x.strip() for x in t.split("\n") if x.strip()]
        # підпис каналу/службові рядки внизу поста не потрібні
        lines = [x for x in lines if not re.search(r"Головне|Надіслати новину|Наш чат|Підписатися|Підпишись", x)]
        lines = [re.sub(r"^[\W_]+", "", x).strip() for x in lines]
        lines = [x for x in lines if x]
        text = " ".join(x if x[-1] in ".!?:;…»\")" else x + "." for x in lines).strip()
        text = re.sub(r"\s*▪️?\s*", " · ", text).strip(" ·")
        if len(text) < 25 or re.search(r"#реклама|#ad\b|erid", text, re.I):
            continue
        if len(text) > 170:
            text = text[:170].rsplit(" ", 1)[0].rstrip(".,;:—- ") + "…"
        ts = datetime.fromisoformat(m_time.group(1)).astimezone(KYIV)
        out.append({"text": text, "url": f"https://t.me/{m_link.group(1)}", "ts": ts})
    return out[-n:][::-1]


def sparkline(series, w=520, h=120):
    pts = series[::max(1, len(series) // 60)] + [series[-1]]
    vals = [v for _, v in pts]
    lo, hi = min(vals), max(vals)
    span = (hi - lo) or 1
    xy = [(round(i * w / (len(pts) - 1), 1), round(h - 8 - (v - lo) / span * (h - 24), 1)) for i, (_, v) in enumerate(pts)]
    line = " ".join(f"{x},{y}" for x, y in xy)
    area = f"0,{h} " + line + f" {w},{h}"
    return (f'<svg class="spark" viewBox="0 0 {w} {h}" preserveAspectRatio="none" role="img" '
            f'aria-label="Динаміка підписників за пів року">'
            f'<polygon points="{area}" fill="var(--accent)" opacity=".10"/>'
            f'<polyline points="{line}" fill="none" stroke="var(--accent)" stroke-width="2.5" '
            f'vector-effect="non-scaling-stroke" stroke-linejoin="round"/></svg>')


AVATARS = {"Анатолій": "/assets/avatars/anatolii.jpg", "Марія": "/assets/avatars/maria.jpg", "Яна": "/assets/avatars/yana.jpg"}
INITIAL_BG = {"Ярослав": "#22c55e", "Катерина": "#6366f1", "Анна": "#f59e0b"}


def avatar(name):
    if name in AVATARS:
        return f'<img src="{AVATARS[name]}" alt="" width="44" height="44">'
    return f'<span class="ini" style="background:{INITIAL_BG.get(name, "#888")}">{E(name[0])}</span>'


def page_link(handle):
    for slug, ch in CHANNELS.items():
        if ch["handle"] == handle:
            return f"/kanaly/{slug}", False
    return f"https://t.me/{handle}", True


CSS_EXTRA = """
.crumbs{font-size:13px;color:var(--muted);margin-bottom:22px}.crumbs a:hover{color:var(--ink)}
.hero{display:grid;grid-template-columns:minmax(0,1.25fr) minmax(0,.9fr);gap:clamp(28px,4vw,64px);align-items:center}
.hero h1{margin:14px 0 18px}
.btns{display:flex;flex-wrap:wrap;gap:12px;margin-top:28px}
.btn{display:inline-flex;align-items:center;gap:8px;padding:15px 24px;border-radius:14px;font-weight:600;font-size:15px;transition:transform .15s ease,background .2s}
.btn:active{transform:scale(.98)}
.btn-main{background:var(--accent);color:#fff}
.btn-ghost{border:1.5px solid var(--hairline2);color:var(--ink)}.btn-ghost:hover{border-color:var(--ink)}
.card{background:var(--recess);border-radius:28px;padding:clamp(22px,2.6vw,34px)}
.ch{display:flex;align-items:center;gap:16px}.ch img{width:72px;height:72px;border-radius:50%;object-fit:cover}
.ch b{display:block;font-size:19px}.ch span{color:var(--muted);font-size:14px}
.badge{display:inline-block;margin-top:18px;padding:5px 12px;border-radius:999px;font-size:12px;font-weight:600;background:color-mix(in srgb,var(--accent) 14%,transparent);color:var(--accent)}
.big{font-family:'Unbounded',sans-serif;font-size:clamp(40px,4.6vw,64px);font-weight:600;letter-spacing:-.03em;line-height:1;margin:22px 0 4px}
.sub{color:var(--muted);font-size:14px}.up{color:#14a44d;font-weight:600}
.spark{display:block;width:100%;height:92px;margin-top:18px}
.stats{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:1px;background:var(--hairline);border-radius:22px;overflow:hidden;margin-top:clamp(40px,5vw,64px)}
.stats div{background:var(--canvas);padding:22px clamp(16px,2vw,28px)}
.stats b{display:block;font-family:'Unbounded',sans-serif;font-size:clamp(24px,2.4vw,34px);font-weight:600;letter-spacing:-.02em}
.stats span{color:var(--muted);font-size:14px}
.upd{margin-top:12px;font-size:13px;color:var(--muted)}
section.s{margin-top:clamp(64px,8vw,112px)}
section.s h2{font-weight:500;font-size:clamp(26px,3vw,44px);line-height:1.05;letter-spacing:-.03em;margin:14px 0 26px}
.news{list-style:none;margin:0;padding:0;border-top:1px solid var(--hairline)}
.news li{border-bottom:1px solid var(--hairline)}
.news a{display:grid;grid-template-columns:88px minmax(0,1fr) auto;gap:18px;padding:18px 4px;align-items:baseline}
.news a:hover p{color:var(--accent)}
.news time{color:var(--muted);font-size:13px;font-variant-numeric:tabular-nums}
.news p{margin:0;font-size:16px;line-height:1.45;transition:color .2s}
.news i{font-style:normal;color:var(--muted);font-size:13px}
.two{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:20px}
.row{margin:14px 0}.row label{display:flex;justify-content:space-between;font-size:15px;margin-bottom:6px}
.track{display:block;height:10px;border-radius:99px;background:var(--hairline)}.track i{display:block;height:100%;border-radius:99px;background:var(--accent)}
.ph{border:1.5px dashed var(--hairline2);border-radius:18px;padding:18px;color:var(--muted);font-size:14px}
.formats{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:16px}
.formats .card h3{font-size:18px;font-weight:600;margin:0 0 10px;letter-spacing:-.01em}.formats .card p{margin:0;color:var(--muted);font-size:15px}
.examples{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:16px;margin-top:16px}
.examples .ph{aspect-ratio:3/4;display:flex;align-items:center;justify-content:center;text-align:center}
.examples img{width:100%;border-radius:18px;display:block}
.reviews{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:16px;margin-top:16px}
.reviews blockquote{margin:0;display:flex;flex-direction:column;justify-content:space-between}.reviews p{margin:0 0 18px;font-size:15px}.reviews cite{font-style:normal;font-weight:600;display:flex;align-items:center;gap:12px}.reviews cite img{width:44px;height:44px;border-radius:50%;object-fit:cover;object-position:center 22%}.reviews .ini{width:42px;height:42px;border-radius:50%;color:#fff;display:flex;align-items:center;justify-content:center;font-weight:700;font-size:17px}
h3.k{font-family:'Onest',sans-serif;font-size:13px;letter-spacing:.14em;text-transform:uppercase;color:var(--muted);font-weight:600;margin:40px 0 0}
.chips{display:flex;flex-wrap:wrap;gap:10px}
.chips a{padding:11px 18px;border-radius:999px;border:1.5px solid var(--hairline2);font-weight:500;font-size:15px}.chips a:hover{border-color:var(--accent);color:var(--accent)}
details{border-bottom:1px solid var(--hairline);padding:18px 0}details summary{cursor:pointer;font-weight:600;font-size:17px;list-style:none;display:flex;justify-content:space-between;gap:16px}
details summary::after{content:"+";color:var(--accent);font-size:22px;line-height:1}details[open] summary::after{content:"−"}
details p{margin:12px 0 0;color:var(--muted);max-width:820px}
.stick{display:none}
.cta a.cta-btn{background:#fff;color:var(--accent);padding:13px 22px;border-radius:12px;margin-top:18px}
a:focus-visible,summary:focus-visible{outline:2px solid var(--accent);outline-offset:3px;border-radius:8px}
@media (max-width:900px){.hero,.two{grid-template-columns:1fr}.formats,.reviews{grid-template-columns:1fr}.examples{grid-template-columns:repeat(2,minmax(0,1fr))}.stats{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media (max-width:720px){
.news a{grid-template-columns:1fr;gap:4px;padding:14px 2px}.news i{display:none}
.examples{grid-template-columns:repeat(2,minmax(0,1fr));gap:8px}.hero .btns .btn{flex:1 1 100%;justify-content:center}.examples .ph{font-size:11px;padding:8px}
.stick{display:flex;gap:8px;position:fixed;left:0;right:0;bottom:0;z-index:70;padding:10px 12px calc(10px + env(safe-area-inset-bottom));background:color-mix(in srgb,var(--canvas) 82%,transparent);backdrop-filter:blur(18px);border-top:1px solid var(--hairline)}
.stick a{flex:1;justify-content:center;padding:13px 10px;font-size:14px}
footer{padding-bottom:96px}
}
.logos-wrap{margin-top:clamp(28px,3vw,44px)}
#logos-strip .lrow{display:flex;width:max-content;align-items:center;animation:marq 55s linear infinite}
#logos-strip .litem{display:flex;align-items:center;justify-content:center;padding:24px 44px;flex:0 0 auto}
#logos-strip .litem img{height:32px;width:auto;max-width:150px;object-fit:contain;filter:grayscale(1);opacity:.72}
#logos-strip:hover .lrow{animation-play-state:paused}
[data-theme="dark"] #logos-strip .litem img{filter:grayscale(1) invert(1) brightness(1.12);opacity:.82}
@keyframes marq{from{transform:translateX(0)}to{transform:translateX(-50%)}}
@media(max-width:600px){#logos-strip .litem{padding:18px 26px}#logos-strip .litem img{height:26px}#formats [style*="grid-template-columns: 120px"]{grid-template-columns:56px 1fr!important}}
@media (prefers-reduced-motion:reduce){#logos-strip .lrow{animation:none}}
@media (prefers-reduced-motion:reduce){*{transition:none!important}}
"""


def build(slug):
    ch = CHANNELS[slug]
    h, name = ch["handle"], ch["name"]
    st = stats(h)
    posts = recent_posts(h)
    tg = f"https://t.me/{h}"
    ads = "https://t.me/golovne_ads"
    upd = date.fromisoformat(st["date"]).strftime("%d.%m.%Y")
    since_d = date.fromisoformat(st["since"][0]).strftime("%d.%m.%Y")
    url = f"{SITE}/kanaly/{slug}"
    title = f"{name} — телеграм-канал новин {ch['city_gen']} | {fmt_k(st['subs'])} підписників"
    desc = (f"«{name}» у Telegram: новини {ch['city_gen']}, тривоги, відключення та головні події. "
            f"{fmt_k(st['subs'])} підписників, ~{fmt_k(st['reach'])} переглядів поста. Підписатися або розмістити рекламу.")

    faq = [
        (f"Як підписатися на «{name}»?",
         f"Відкрийте канал за посиланням t.me/{h} або знайдіть у пошуку Telegram @{h} і натисніть «Підписатися». Канал безкоштовний."
         + (f" Його також шукають як «{ch['alt']}»." if ch.get("alt") else "")),
        (f"Скільки підписників у «{name}»?",
         f"Станом на {upd} — {fmt_int(st['subs'])} підписників. Один пост у середньому переглядають {fmt_int(st['reach'])} людей, залученість (ERR) — {str(round(st['err'], 1)).replace('.', ',')}%."),
        (f"Як розмістити рекламу в «{name}»?",
         f"Напишіть менеджеру мережі «Головне» в Telegram: @golovne_ads. Він підбере формат і дату, порахує вартість і, якщо потрібно, запропонує пакет з іншими каналами мережі."),
        (f"Хто веде «{name}»?",
         f"Канал веде редакція мережі «Головне» — 25 регіональних телеграм-каналів України. Новину чи фото для каналу можна надіслати через бота, посилання є в описі каналу."),
    ]

    geo = GEO.get(h)
    if geo:
        votes, rows = geo
        geo_html = "".join(f'<div class="row"><label><span>{E(k)}</span><b>{v}%</b></label><span class="track"><i style="width:{v}%"></i></span></div>'
                           for k, v in rows)
        geo_html += f'<p class="sub" style="margin-top:18px">Опитування в каналі, {fmt_int(votes)} голосів.</p>'
    else:
        geo_html = '<div class="ph">Дані з опитувальника аудиторії каналу.</div>'

    if ch.get("ad_examples"):
        ex = ('<h3 class="k">Приклади реклами в каналі</h3><div class="examples">'
              + "".join(f'<img src="{E(p)}" alt="Приклад реклами в каналі {E(name)}" loading="lazy">' for p in ch["ad_examples"])
              + '</div>')
    else:
        ex = ""  # без скрінів блок не показуємо

    news = "".join(
        f'<li><a href="{E(p["url"])}" target="_blank" rel="noopener"><time datetime="{p["ts"].isoformat()}">'
        f'{p["ts"].strftime("%d.%m, %H:%M")}</time><p>{E(p["text"])}</p><i>у каналі ↗</i></a></li>' for p in posts)

    chips = ""
    for nh in ch["nearby"]:
        href, ext = page_link(nh)
        chips += f'<a href="{href}"{" target=_blank rel=noopener" if ext else ""}>{E(NETWORK.get(nh, nh))}</a>'
    chips += '<a href="/kanaly">Усі канали мережі</a>'

    ld = [
        {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Головне", "item": SITE + "/"},
            {"@type": "ListItem", "position": 2, "name": "Телеграм-канали мережі", "item": SITE + "/kanaly"},
            {"@type": "ListItem", "position": 3, "name": name, "item": url}]},
        {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
            {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faq]},
    ]

    nav = (HERE / "nav.html").read_text()
    nav = re.sub(r'<a href="/kanaly" (class="scp0" style="[^"]*")>Канали</a>', lambda m: dropdown_html(m.group(1)), nav, count=1)
    logos = (HERE / "logos.html").read_text()
    formats = (HERE / "formats.html").read_text()
    base = (HERE / "base.css").read_text()
    headc = (HERE / "headcommon.html").read_text()
    theme = (HERE / "theme.js").read_text()
    av = ch_avatar(h)
    rank = f'<span class="badge">{E(ch["rank"])}</span>' if ch.get("rank") else ""
    sub_line = f'підписників · <span class="up">+{fmt_int(st["d30"])}</span> за 30 днів' if st["d30"] > 0 else "підписників"
    since_n = st["since"][1]
    if st["d30"] > 0:
        grow_tile = f"<div><b>+{fmt_k(st['d30'])}</b><span>нових підписників за 30 днів</span></div>"
    elif since_n > 0:
        grow_tile = f"<div><b>+{fmt_k(since_n)}</b><span>нових підписників з {date.fromisoformat(st['since'][0]).strftime('%d.%m.%Y')}</span></div>"
    else:
        grow_tile = f"<div><b>{fmt_k(st['subs'])}</b><span>підписників</span></div>"

    doc = f"""<!DOCTYPE html><html lang="uk" data-theme="light"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{E(title)}</title>
<meta name="description" content="{E(desc)}">
<link rel="canonical" href="{url}"><link rel="icon" href="/favicon.svg">
<meta property="og:title" content="{E(name)} — телеграм-канал новин {E(ch['city_gen'])}"><meta property="og:description" content="{E(desc)}"><meta property="og:image" content="{SITE}{av}"><meta property="og:url" content="{url}"><meta property="og:type" content="website">
{headc}<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>
<style>{base}{CSS_EXTRA}{NAV_CSS}</style></head><body>
{nav}
<main class="wrap">
<div class="crumbs"><a href="/">Головне</a> / <a href="/kanaly">Канали</a> / {E(name)}</div>
<div class="hero">
 <div>
  <span class="eyebrow">Телеграм-канал · {E(ch['region'])}</span>
  <h1>{E(name)}</h1>
  <p class="lead">{E(ch['about'])}</p>
  <div class="btns"><a class="btn btn-main" href="{tg}" target="_blank" rel="noopener">Підписатися на канал</a><a class="btn btn-ghost" href="#reklama">Реклама в каналі</a></div>
 </div>
 <div class="card">
  <div class="ch"><img src="{av}" alt="{E(name)}" width="72" height="72"><div><b>{E(name)}</b><span>@{E(h)}</span></div></div>
  {rank}
  <div class="big">{fmt_int(st['subs'])}</div>
  <div class="sub">{sub_line}</div>
  {sparkline(st['series'])}
 </div>
</div>
<div class="stats">
 {grow_tile}
 <div><b>~{fmt_k(st['reach'])}</b><span>переглядів одного поста</span></div>
 <div><b>{str(round(st['err'], 1)).replace('.', ',')}%</b><span>залученість (ERR)</span></div>
 <div><b>~{int(st['posts'])}</b><span>постів на добу</span></div>
</div>
<div class="logos-wrap">{logos}</div>

<section class="s">
 <span class="eyebrow">Що зараз у каналі</span>
 <h2>Останні новини {E(ch['city_gen'])}</h2>
 <ul class="news">{news}</ul>
 <div class="btns"><a class="btn btn-main" href="{tg}" target="_blank" rel="noopener">Читати всі новини в Telegram</a></div>
</section>

<section class="s">
 <span class="eyebrow">Аудиторія</span>
 <h2>Хто читає «{E(name)}»</h2>
 <div class="two">
  <div class="card bars"><h3 class="k" style="margin-top:0">Де живуть читачі</h3>{geo_html}</div>
  <div class="card bars"><h3 class="k" style="margin-top:0">Стать і вік (по мережі)</h3>
   <div class="row"><label><span>Жінки</span><b>59%</b></label><span class="track"><i style="width:59%"></i></span></div>
   <div class="row"><label><span>Чоловіки</span><b>41%</b></label><span class="track"><i style="width:41%"></i></span></div>
   <p class="sub" style="margin-top:18px">Основний вік — 25–45 років: працююче, платоспроможне населення.</p></div>
 </div>
</section>

{formats}

<section class="s" id="reklama">
 <span class="eyebrow">Для рекламодавців</span>
 <h2>Реклама в «{E(name)}»</h2>
 <p class="lead">Пост у каналі побачать близько {fmt_int(st['reach'])} читачів {ch['where']}. Це аудиторія, яка щодня відкриває канал, щоб дізнатися, що відбувається поруч. Тому реклама тут працює і на впізнаваність, і на продажі бізнесу в регіоні.</p>
{ex}
 <h3 class="k">Відгуки рекламодавців мережі</h3>
 <div class="reviews">{''.join(f'<blockquote class="card"><p>{E(t)}</p><cite>{avatar(n)}{E(n)}</cite></blockquote>' for n, t in REVIEWS)}</div>
 <section class="cta"><span class="eyebrow">Розміщення в «{E(name)}»</span><h2>Дізнайтеся вартість і вільні дати</h2><p>Менеджер підбере формат і час публікації, порахує ціну для одного каналу або пакета.</p><a class="btn" href="{ads}" target="_blank" rel="noopener">Написати @golovne_ads</a></section>
</section>

<section class="s">
 <span class="eyebrow">Мережа «Головне»</span>
 <h2>Інші канали поруч</h2>
 <div class="chips">{chips}</div>
</section>

<section class="s">
 <span class="eyebrow">Питання</span>
 <h2>Часті питання про «{E(name)}»</h2>
 {''.join(f'<details><summary>{E(q)}</summary><p>{E(a)}</p></details>' for q, a in faq)}
</section>
</main>
<div class="stick"><a class="btn btn-main" href="{tg}" target="_blank" rel="noopener">Підписатися</a><a class="btn btn-ghost" href="{ads}" target="_blank" rel="noopener">Реклама</a></div>
{footer_html()}
<footer><span>© Головне медіа</span><span><a href="/">golovne.media</a> · <a href="/kanaly">Канали</a> · <a href="{ads}">@golovne_ads</a></span></footer>
{theme}
</body></html>"""
    # кнопка .btn у .cta має власний стиль з base.css (білий фон) — прибираємо конфлікт з нашим .btn
    doc = doc.replace('<a class="btn" href="' + ads, '<a class="btn cta-btn" href="' + ads)
    OUT.mkdir(parents=True, exist_ok=True)
    doc = brand.apply(doc)
    (OUT / f"{slug}.html").write_text(doc)
    print(f"  {slug}: {fmt_int(st['subs'])} підп., охоплення {fmt_int(st['reach'])}, постів у стрічці {len(posts)}")


if __name__ == "__main__":
    for s in (sys.argv[1:] or list(CHANNELS)):
        build(s)
