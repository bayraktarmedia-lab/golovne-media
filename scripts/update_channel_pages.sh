#!/bin/bash
# Автооновлення сторінок каналів golovne.media (cron раз на 3 год):
# перезбирає public/kanaly/*.html (стата з бота + свіжі пости з t.me/s) і пушить у main → Vercel деплоїть.
# Без ШІ й платних API. Лог: /root/golovne-media-work/scripts/update_channel_pages.log
set -euo pipefail
cd /root/golovne-media-work
exec 9>/tmp/golovne_channel_pages.lock
flock -n 9 || { echo "$(date -u +%F_%T) вже працює"; exit 0; }

export PYTHONDONTWRITEBYTECODE=1
git pull --quiet --rebase --autostash origin main
python3 scripts/channel_pages/build.py >/dev/null
python3 - <<'EOF'
# lastmod у sitemap для сторінок каналів = сьогодні
import re, datetime
p = "public/sitemap.xml"; s = open(p).read(); d = datetime.date.today().isoformat()
s = re.sub(r"(<loc>https://golovne.media/kanaly/[^<]+</loc><lastmod>)[^<]+", lambda m: m.group(1) + d, s)
open(p, "w").write(s)
EOF
if git diff --quiet -- public/kanaly public/sitemap.xml; then
  echo "$(date -u +%F_%T) без змін"; exit 0
fi
git add public/kanaly public/sitemap.xml
git commit --quiet -m "Сторінки каналів: оновлення стати й новин $(TZ=Europe/Kyiv date +'%d.%m %H:%M')"
git push --quiet origin main
echo "$(date -u +%F_%T) оновлено і запушено"
