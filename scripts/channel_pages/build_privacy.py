#!/usr/bin/env python3
"""Генерує public/privacy.html — політика конфіденційності golovne.media (потрібна для Meta/YouTube/TikTok застосунків).
Запуск: python3 scripts/channel_pages/build_privacy.py"""
import re, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(HERE))
from build import CSS_EXTRA, E, SITE  # noqa: E402
from site_nav import ADS_URL, NAV_CSS, dropdown_html, footer_html, home_footer  # noqa: E402
sys.path.insert(0, str(HERE.parent))
import brand  # noqa: E402

UPDATED = "21 грудня 2026"
CONTACT = ADS_URL  # менеджер мережі в Telegram

SECTIONS = [
    ("Хто ми", [
        "Медіамережа «Головне» — мережа новинних телеграм-каналів і сторінок у соцмережах (Україна Головне, Київ Головне, Захід Головне, Рівне Головне та інші). Ця політика стосується сайту golovne.media і наших застосунків, через які ми публікуємо власні матеріали у свої акаунти в Instagram, Facebook, YouTube і TikTok.",
    ]),
    ("Які дані ми обробляємо", [
        "<b>Відвідувачі сайту.</b> Сайт не має реєстрації і форм. Ми використовуємо Google Analytics, щоб бачити знеособлену статистику відвідувань: сторінки, джерела переходів, тип пристрою, приблизне місто. Для цього Google ставить cookie. Імені, телефону чи email ми не збираємо.",
        "<b>Наші застосунки для соцмереж.</b> Застосунки працюють лише з акаунтами, які належать мережі «Головне». Через офіційні API платформ ми отримуємо і зберігаємо ідентифікатори наших сторінок і акаунтів, токени доступу до них, статус і статистику наших публікацій (перегляди, охоплення). Дані сторонніх користувачів соцмереж, їхні профілі, повідомлення чи коментарі застосунки не збирають і не зберігають.",
        "<b>Звернення до нас.</b> Якщо ви пишете нам у Telegram, ми бачимо ваше імʼя користувача і текст повідомлення та використовуємо їх лише для відповіді.",
    ]),
    ("Навіщо", [
        "Щоб публікувати наші новинні відео й пости у власні акаунти мережі, оцінювати, які матеріали цікаві аудиторії, і покращувати сайт. Ми не продаємо дані, не передаємо їх рекламодавцям і не використовуємо для таргетування окремих людей.",
    ]),
    ("Де зберігаються дані і скільки", [
        "Токени й статистика публікацій зберігаються на нашому захищеному сервері з доступом лише для технічної команди мережі. Токен видаляємо, щойно відключаємо застосунок від акаунта. Статистику публікацій зберігаємо, поки вона потрібна для аналітики, але не довше 24 місяців. Дані Google Analytics зберігаються за налаштуваннями Google (до 14 місяців).",
    ]),
    ("Кому передаються", [
        "Лише платформам, через які ми публікуємо (Meta, Google/YouTube, TikTok), у межах їхніх API, і хостинг-провайдерам сайту та сервера. Кожна платформа обробляє дані за власною політикою конфіденційності.",
    ]),
    ("Ваші права і видалення даних", [
        "Ви можете попросити показати, виправити або видалити дані про вас, які є в нас. Напишіть менеджеру мережі в Telegram (посилання нижче) з темою «Видалення даних». Ми відповімо і видалимо дані протягом 30 днів.",
        "Відключити наш застосунок від свого акаунта Facebook чи Instagram можна в налаштуваннях: «Налаштування і конфіденційність» → «Застосунки та вебсайти». Після цього ми втрачаємо доступ, а повʼязані дані видаляємо.",
        "Cookie Google Analytics можна заблокувати в налаштуваннях браузера або розширенням Google Analytics Opt-out.",
    ]),
    ("Зміни політики", [
        "Якщо політика зміниться, ми оновимо цю сторінку і дату вгорі.",
    ]),
]

CSS_PAGE = """
.legal{max-width:760px}
.legal h1{margin:14px 0 10px}
.legal .upd{color:var(--muted);font-size:14px;margin-bottom:8px}
.legal h2{font-size:clamp(22px,2.4vw,28px);margin:44px 0 14px}
.legal p{font-size:17px;line-height:1.6;margin:0 0 14px}
.legal a{color:var(--accent);text-decoration:underline}
"""


def main():
    nav = (HERE / "nav.html").read_text()
    nav = re.sub(r'<a href="/kanaly" (class="scp0" style="[^"]*")>Канали</a>', lambda m: dropdown_html(m.group(1)), nav, count=1)
    base = (HERE / "base.css").read_text()
    headc = (HERE / "headcommon.html").read_text()
    theme = (HERE / "theme.js").read_text()
    url = SITE + "/privacy"
    title = "Політика конфіденційності — медіамережа «Головне»"
    desc = "Які дані обробляє сайт golovne.media і застосунки мережі «Головне», навіщо, як довго зберігаємо і як попросити видалення."
    body = "".join(f'<h2>{E(h)}</h2>' + "".join(f"<p>{p}</p>" for p in ps) for h, ps in SECTIONS)
    contact = (f'<h2>Контакти</h2><p>Медіамережа «Головне», сайт <a href="{SITE}">golovne.media</a>. '
               f'Менеджер мережі в Telegram: <a href="{CONTACT}" target="_blank" rel="noopener">написати</a>.</p>')
    doc = f"""<!DOCTYPE html><html lang="uk" data-theme="light"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{E(title)}</title>
<meta name="description" content="{E(desc)}">
<link rel="canonical" href="{url}"><link rel="icon" href="/favicon.svg">
<meta property="og:title" content="{E(title)}"><meta property="og:description" content="{E(desc)}"><meta property="og:url" content="{url}"><meta property="og:type" content="website">
{headc}
<style>{base}{CSS_EXTRA}{NAV_CSS}{CSS_PAGE}</style></head><body>
{nav}
<main class="wrap legal">
<div class="crumbs"><a href="/">Головне</a> / Політика конфіденційності</div>
<h1>Політика конфіденційності</h1>
<div class="upd">Оновлено {UPDATED}</div>
{body}{contact}
</main>
{footer_html()}
{home_footer()}
{theme}
</body></html>"""
    doc = brand.apply(doc)
    (ROOT / "public" / "privacy.html").write_text(doc)
    print("public/privacy.html", len(doc))


if __name__ == "__main__":
    main()
