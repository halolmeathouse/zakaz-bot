#!/usr/bin/env bash
# Ubuntu serverga botni o'rnatadi yoki yangilaydi. root bilan ishga tushiring:
#   bash ornatish.sh            o'rnatish / yangilash
#   bash ornatish.sh kalit      kalitlarni qaytadan kiritish
#   bash ornatish.sh ovoz       ovozli xabarlar uchun ElevenLabs kalitini qo'shish
set -euo pipefail
if [ "${1:-}" = ovoz ]; then
  F=/etc/zakaz-bot.env
  read -rsp "ElevenLabs kaliti (yozilgani ko'rinmaydi), keyin Enter: " K; echo; K=${K//[[:space:]]/}
  [[ "$K" =~ ^[A-Za-z0-9_-]{20,}$ ]] || { echo "Bu kalitga o'xshamaydi, qaytadan urinib ko'ring"; exit 1; }
  ( umask 077; grep -v '^ELEVENLABS_API_KEY=' "$F" > "$F.yangi" || true; printf 'ELEVENLABS_API_KEY=%s\n' "$K" >> "$F.yangi"; mv "$F.yangi" "$F" )
  systemctl restart zakaz-bot
  echo "Tayyor, kalit saqlandi va bot qayta yondi"
  exit 0
fi
umask 022  # bot kodni boshqa foydalanuvchi nomidan o'qiydi
JOY=/opt/zakaz-bot
TARMOQ=${TARMOQ:-lichka-zakaz}
export DEBIAN_FRONTEND=noninteractive

apt-get update -q
apt-get install -yq git python3-venv ffmpeg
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
  read -rsp "Telegram bot tokeni (BotFather bergan): " TOKEN; echo; TOKEN=${TOKEN//[[:space:]]/}
  # KALIT_FAYL berilsa, undagi ANTHROPIC_API_KEY ishlatiladi (kalit ekranga chiqmaydi).
  if [ -n "${KALIT_FAYL:-}" ]; then
    NOM=ANTHROPIC_API_KEY
    KALIT=$(sed -n 's/^ANTHROPIC_API_KEY=//p' "$KALIT_FAYL" | tail -1 | tr -d "\"' \r")
  else
    read -rsp "AI kaliti (OpenAI yoki Claude, sk-...): " KALIT; echo; KALIT=${KALIT//[[:space:]]/}
    case "$KALIT" in sk-ant-*) NOM=ANTHROPIC_API_KEY ;; *) NOM=OPENAI_API_KEY ;; esac
  fi
  [ -n "$TOKEN" ] && [ -n "$KALIT" ] || { echo "Token yoki kalit bo'sh qoldi"; exit 1; }
  ( umask 077
    { printf 'TELEGRAM_TOKEN=%s\n%s=%s\nDATA_DIR=/var/lib/zakaz-bot\n' "$TOKEN" "$NOM" "$KALIT"
      for x in GURUH_ID MAVZU_ID ADMIN_ID XOTAM_ID MENEJER_ID RUXSAT_AKKAUNTLAR KECHIK_SOAT KECHIK_DAQIQA FABRIKA TOPSHIRIQ_ID MUAMMO_ID MUAMMO_MASUL XARAJAT_ID XARAJAT_MAVZU LOKATSIYA_KANAL SOTUVCHILAR; do
        if [ -n "${!x:-}" ]; then printf '%s=%s\n' "$x" "${!x}"; fi
      done; } > "$SOZLAMA" )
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
