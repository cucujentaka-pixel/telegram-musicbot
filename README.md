# 🎵 Bot Musik Grup Telegram

Bot musik untuk voice chat grup Telegram, dibuat dari awal dengan Python,
Pyrogram, dan PyTgCalls. Musik diambil dari YouTube (pencarian atau link)
lewat yt-dlp.

## Perintah

| Perintah | Fungsi |
|----------|--------|
| `/start` | Sapaan bot (chat pribadi) |
| `/help` | Daftar perintah |
| `/play <judul / link YouTube>` | Putar lagu atau tambah ke antrean |
| `/skip` | Lewati lagu yang sedang diputar |
| `/pause` | Jeda pemutaran |
| `/resume` | Lanjutkan pemutaran |
| `/stop` | Hentikan dan kosongkan antrean |
| `/queue` | Lihat antrean lagu |
| `/leave` | Keluar dari voice chat |
| `/ping` | Cek bot masih hidup |

Hanya admin grup yang bisa mengontrol pemutaran. Bot otomatis keluar dari
voice chat saat antrean habis.

## Cara kerja

Bot ini memakai **dua akun Telegram**:

1. **Bot** (dari @BotFather) — menerima perintah di grup.
2. **Akun asisten** (akun Telegram biasa, lewat `STRING_SESSION`) — yang
   benar-benar masuk ke voice chat dan memutar musik. Bot API tidak bisa
   masuk voice chat, jadi asisten ini wajib.

## Persiapan (sekali saja)

### 1. Buat bot di @BotFather

1. Buka Telegram, cari `@BotFather`, kirim `/newbot`.
2. Ikuti langkahnya sampai dapat **token bot**. Simpan token itu.
3. Matikan privacy mode supaya bot bisa baca perintah di grup:
   `@BotFather` → `/mybots` → pilih bot → *Bot Settings* → *Group Privacy*
   → *Turn off*.

### 2. Ambil API_ID dan API_HASH

1. Buka https://my.telegram.org, login dengan nomor Telegram kamu.
2. Buka *API development tools*, buat aplikasi baru.
3. Catat `API_ID` (angka) dan `API_HASH`.

### 3. Buat STRING_SESSION (akun asisten)

Akun asisten adalah akun Telegram biasa (bisa akun kedua, atau akun utama
kamu). Buat session string-nya sekali saja di komputer/VPS kamu:

```bash
pip install pyrogram
python3 -c "
from pyrogram import Client
with Client('asisten', api_id=API_ID_KAMU, api_hash='API_HASH_KAMU') as app:
    print(app.export_session_string())
"
```

Masukkan nomor telepon akun asisten saat diminta, lalu kode login dari
Telegram. Hasil `export_session_string()` itulah `STRING_SESSION`.
Simpan baik-baik, jangan dibagikan ke siapa pun.

### 4. Isi `.env`

```bash
cp .env.example .env
nano .env
```

Isi `API_ID`, `API_HASH`, `BOT_TOKEN`, `STRING_SESSION`, dan `OWNER_ID`
(ID Telegram kamu, lihat lewat `@userinfobot`). `LOG_GROUP_ID` boleh
dikosongkan.

## Jalankan di VPS Ubuntu

### Cara cepat (deploy otomatis)

```bash
git clone <URL_REPO_KAMU> telegram-music-bot
cd telegram-music-bot
chmod +x deploy.sh
sudo ./deploy.sh
nano /opt/telegram-music-bot/.env   # isi dulu
sudo systemctl restart telegram-music-bot
sudo journalctl -u telegram-music-bot -f   # lihat log
```

`deploy.sh` akan install Python 3.11, ffmpeg, dan git, menyalin kode ke
`/opt/telegram-music-bot`, membuat virtualenv, install dependencies, dan
memasang systemd service `telegram-music-bot` (auto-start saat VPS reboot
dan auto-restart kalau bot mati).

### Cara manual

```bash
sudo apt update && sudo apt install -y python3.11 python3.11-venv ffmpeg git
python3.11 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # isi dulu
python main.py
```

## Pakai di grup

1. Tambahkan bot **dan akun asisten** ke grup.
2. Jadikan keduanya admin grup (bot butuh izin hapus pesan tidak wajib,
   tapi asisten wajib bisa masuk voice chat).
3. Mulai voice chat di grup.
4. Ketik `/play judul lagu` — bot akan masuk voice chat dan memutarnya.

## Perintah systemd yang berguna

```bash
sudo systemctl status telegram-music-bot   # cek status
sudo systemctl restart telegram-music-bot  # restart bot
sudo systemctl stop telegram-music-bot     # hentikan bot
sudo journalctl -u telegram-music-bot -f   # lihat log live
```

## Keamanan

- Jangan pernah commit file `.env` atau file `*.session` ke Git.
- Jangan bagikan `BOT_TOKEN`, `API_HASH`, atau `STRING_SESSION` di chat.
- Kalau token/session bocor, cabut dan buat baru: token bot lewat
  `@BotFather` → `/revoke`, session lewat *Telegram → Settings → Devices*.

## Lisensi

Kode ini ditulis dari awal untuk keperluan pribadi. Hormati hak cipta
musik yang diputar dan aturan platform (YouTube / Telegram).
