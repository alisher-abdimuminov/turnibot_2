#!/usr/bin/env bash
# turnibot2 ni serverning o'zida (Ubuntu/Debian) to'liq avtomatik deploy qiladi.
#
# Birinchi marta ham, yangilash uchun ham loyiha papkasida:
#   ./deploy.sh
#
# .env da yetishmagan BOT_TOKEN, ADMINS va FC_DB_PATH ni so'raydi.
# Shuningdek ularni o'zgaruvchi qilib berish mumkin:
#   BOT_TOKEN=123:abc ADMINS=111,222 FC_DB_PATH=/srv/fc/backend/db.sqlite3 ./deploy.sh

set -euo pipefail

main() {
  APP_NAME="turnibot2"
  APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
  RUN_USER="$(id -un)"
  SUDO=""; [[ $(id -u) -ne 0 ]] && SUDO="sudo"

  cd "$APP_DIR"

  # ---------- tizim paketlari ----------
  info "Tizim paketlari"
  local need=()
  command -v curl >/dev/null || need+=(curl ca-certificates)
  command -v git  >/dev/null || need+=(git)
  if [[ ${#need[@]} -gt 0 ]]; then
    $SUDO apt-get update -qq
    $SUDO DEBIAN_FRONTEND=noninteractive apt-get install -y -qq "${need[@]}" >/dev/null
  fi
  ok "Paketlar tayyor"

  # ---------- uv ----------
  info "uv"
  UV="$(command -v uv || true)"
  if [[ -z "$UV" ]]; then
    [[ -x "$HOME/.local/bin/uv" ]] || curl -LsSf https://astral.sh/uv/install.sh | sh >/dev/null
    UV="$HOME/.local/bin/uv"
  fi
  ok "uv: $("$UV" --version)"

  # ---------- kodni yangilash ----------
  if [[ -d .git ]]; then
    info "GitHub'dan yangilanishlarni tortish"
    git pull --ff-only || warn "git pull bajarilmadi, mavjud kod bilan davom etaman"
  fi

  # ---------- .env ----------
  info ".env sozlamalari"
  # Ustunlik: muhit o'zgaruvchisi -> mavjud .env -> so'rash
  local token="${BOT_TOKEN:-$(env_get BOT_TOKEN)}"
  local admins="${ADMINS:-$(env_get ADMINS)}"
  local fc_db="${FC_DB_PATH:-$(env_get FC_DB_PATH)}"
  local db="${DB_PATH:-$(env_get DB_PATH)}"
  if [[ -z "$token" ]]; then
    [[ -t 0 ]] || die "BOT_TOKEN berilmagan. BOT_TOKEN=... ADMINS=... FC_DB_PATH=... ./deploy.sh qilib ishga tushiring"
    read -rsp "BOT_TOKEN (@BotFather bergan): " token; echo
  fi
  if [[ -z "$admins" ]]; then
    [[ -t 0 ]] || die "ADMINS berilmagan"
    read -rp "ADMINS (Telegram ID'lar, vergul bilan): " admins
  fi
  if [[ -z "$fc_db" ]]; then
    [[ -t 0 ]] || die "FC_DB_PATH berilmagan"
    read -rp "FC_DB_PATH (FC backend db.sqlite3 ga to'liq yo'l): " fc_db
  fi
  [[ "$token" =~ ^[0-9]+:[A-Za-z0-9_-]+$ ]] || die "BOT_TOKEN formati noto'g'ri"
  [[ "$admins" =~ ^[0-9]+(,[[:space:]]*[0-9]+)*$ ]] || die "ADMINS faqat raqamlar bo'lishi kerak (masalan 111,222)"
  [[ -r "$fc_db" ]] || die "FC bazasi topilmadi yoki o'qishga ruxsat yo'q: $fc_db"
  (umask 077; printf 'BOT_TOKEN=%s\nADMINS=%s\nFC_DB_PATH=%s\nDB_PATH=%s\n' \
    "$token" "$admins" "$fc_db" "${db:-bot.db}" > .env)
  chmod 600 .env
  ok ".env tayyor"

  # ---------- kutubxonalar ----------
  info "Kutubxonalarni o'rnatish"
  "$UV" sync --frozen --no-dev -q
  ok "Kutubxonalar o'rnatildi"

  # ---------- systemd ----------
  info "systemd xizmati"
  $SUDO tee "/etc/systemd/system/${APP_NAME}.service" >/dev/null <<EOF
[Unit]
Description=${APP_NAME} Telegram bot
After=network-online.target
Wants=network-online.target

[Service]
User=${RUN_USER}
WorkingDirectory=${APP_DIR}
ExecStart=${UV} run --frozen --no-dev main.py
Restart=always
RestartSec=5
Environment=PYTHONUNBUFFERED=1

[Install]
WantedBy=multi-user.target
EOF
  $SUDO systemctl daemon-reload
  $SUDO systemctl enable "$APP_NAME" >/dev/null 2>&1
  $SUDO systemctl restart "$APP_NAME"

  sleep 4
  if ! $SUDO systemctl is-active --quiet "$APP_NAME"; then
    $SUDO journalctl -u "$APP_NAME" -n 30 --no-pager
    die "Bot ishga tushmadi (yuqoridagi loglarga qarang)"
  fi

  ok "Bot ishlayapti!"
  cat <<EOF

Foydali buyruqlar:
  Loglar:      ${SUDO:+sudo }journalctl -u $APP_NAME -f
  Holat:       ${SUDO:+sudo }systemctl status $APP_NAME
  To'xtatish:  ${SUDO:+sudo }systemctl stop $APP_NAME
  Yangilash:   cd $APP_DIR && ./deploy.sh
EOF
}

env_get() { [[ -f .env ]] || return 0; sed -n "s/^$1=//p" .env | tail -n 1; }
info() { printf '\033[1;34m==>\033[0m %s\n' "$*"; }
ok()   { printf '\033[1;32m✔\033[0m %s\n' "$*"; }
warn() { printf '\033[1;33m!\033[0m %s\n' "$*"; }
die()  { printf '\033[1;31m✘ %s\033[0m\n' "$*" >&2; exit 1; }

# Hammasi funksiya ichida: git pull skriptning o'zini yangilasa ham ishlash buzilmaydi.
main "$@"
