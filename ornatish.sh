#!/usr/bin/env bash
# Ubuntu serverga botni o'rnatadi yoki yangilaydi. root bilan ishga tushiring:
#   bash ornatish.sh            o'rnatish / yangilash
#   bash ornatish.sh kalit      kalitlarni qaytadan kiritish
set -euo pipefail
JOY=/opt/zakaz-bot
TARMOQ=${TARMOQ:-lichka-zakaz}
export DEBIAN_FRONTEND=noninteractive

apt-get update -q
apt-get install -yq git python3-venv
id zakazbot >/dev/null 2>&1 || useradd --system --home "$JOY" --shell /usr/sbin/nologin zakazbot
if [ -d "$JOY/.git" ]; then
  git -C "$JOY" fetch -q origin "$TARMOQ"
  git -C "$JOY" checkout -q -B "$TARMOQ" "origin/$TARMOQ"
else
  git clone -q -b "$TARMOQ" https://github.com/halolmeathouse/zakaz-bot "$JOY"
fi
[ -x "$JOY/venv/bin/python" ] || python3 -m venv "$JOY/venv"
"$JOY/venv/bin/pip" install -q --no-cache-dir -r "$JOY/requirements.txt"
install -d -o zakazbot -g zakazbot -m 700 /var/lib/zakaz-bot

SOZLAMA=/etc/zakaz-bot.env
if [ ! -f "$SOZLAMA" ] || [ "${1:-}" = kalit ]; then
  # Yozilgan narsa ekranda ko'rinmaydi.
  read -rsp "Telegram bot tokeni (BotFather bergan): " TOKEN; echo
  read -rsp "OpenAI kaliti (sk-...): " KALIT; echo
  [ -n "$TOKEN" ] && [ -n "$KALIT" ] || { echo "Token yoki kalit bo'sh qoldi"; exit 1; }
  ( umask 077
    printf 'TELEGRAM_TOKEN=%s\nOPENAI_API_KEY=%s\nGURUH_ID=%s\nMAVZU_ID=%s\nDATA_DIR=/var/lib/zakaz-bot\n' \
      "$TOKEN" "$KALIT" "${GURUH_ID:-}" "${MAVZU_ID:-}" > "$SOZLAMA" )
  # Bo'sh qatorlar qolmasin: kod o'z qiymatini oladi.
  sed -i '/=$/d' "$SOZLAMA"
fi

cat > /etc/systemd/system/zakaz-bot.service <<EOF
[Unit]
Description=Meat House zakaz bot
After=network-online.target
Wants=network-online.target

[Service]
User=zakazbot
WorkingDirectory=$JOY
EnvironmentFile=$SOZLAMA
ExecStart=$JOY/venv/bin/python bot.py
Restart=always
RestartSec=5
MemoryMax=250M

[Install]
WantedBy=multi-user.target
EOF
systemctl daemon-reload
systemctl enable -q zakaz-bot
systemctl restart zakaz-bot
sleep 6
systemctl --no-pager --lines=8 status zakaz-bot
