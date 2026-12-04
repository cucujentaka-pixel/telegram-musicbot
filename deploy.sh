#!/usr/bin/env bash
# Deploy Bot Musik Grup Telegram ke VPS Ubuntu.
# Jalankan sebagai root (atau dengan sudo) dari folder repo ini:
#   chmod +x deploy.sh
#   ./deploy.sh
#
# Skrip ini akan:
#   1. Install Python 3, ffmpeg, dan git
#   2. Menyalin kode bot ke /opt/telegram-music-bot
#   3. Membuat virtualenv dan install dependencies
#   4. Memasang systemd service agar bot jalan terus dan auto-restart
#
# Setelah selesai, isi /opt/telegram-music-bot/.env lalu:
#   sudo systemctl restart telegram-music-bot
#   sudo systemctl status telegram-music-bot

set -e
cd "$(dirname "$0")"

INSTALL_DIR="/opt/telegram-music-bot"
SERVICE_FILE="telegram-music-bot.service"

echo "== 1. Install paket sistem (Python 3, ffmpeg, git) =="
apt-get update -y
apt-get install -y python3 python3-venv git ffmpeg

echo "== 2. Salin kode ke $INSTALL_DIR =="
mkdir -p "$INSTALL_DIR"
cp main.py requirements.txt "$INSTALL_DIR/"
cp "$SERVICE_FILE" /etc/systemd/system/telegram-music-bot.service
# Jangan timpa .env yang sudah ada
if [ ! -f "$INSTALL_DIR/.env" ]; then
    cp .env.example "$INSTALL_DIR/.env"
    echo "   -> .env dibuat dari .env.example, ISI DULU sebelum start bot."
else
    echo "   -> .env sudah ada, tidak ditimpa."
fi

echo "== 3. Buat virtualenv dan install dependencies =="
python3 -m venv "$INSTALL_DIR/venv"
"$INSTALL_DIR/venv/bin/pip" install --upgrade pip
"$INSTALL_DIR/venv/bin/pip" install -r "$INSTALL_DIR/requirements.txt"

echo "== 4. Pasang systemd service =="
systemctl daemon-reload
systemctl enable telegram-music-bot

echo ""
echo "✅ Deploy selesai."
echo "   Isi dulu:  nano $INSTALL_DIR/.env"
echo "   Lalu:     sudo systemctl restart telegram-music-bot"
echo "   Cek log:  sudo journalctl -u telegram-music-bot -f"
