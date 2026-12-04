#!/usr/bin/env python3
"""
Bot Musik Grup Telegram — dibuat dari awal.

Fitur:
- Memutar musik di voice chat grup (Pyrogram + PyTgCalls)
- Sumber lagu: pencarian YouTube atau URL YouTube (yt-dlp)
- Antrean per grup, hanya admin yang bisa mengontrol pemutaran
- Auto-leave saat antrean habis

Cara jalan:
    cp .env.example .env   # isi dulu semua nilainya
    pip install -r requirements.txt
    python main.py

Semua konfigurasi dibaca dari .env, jangan pernah tulis token
atau session string langsung di kode ini.
"""

import asyncio
import os
import time
from typing import Dict, List, Optional

from dotenv import load_dotenv
from pyrogram import Client, filters
from pyrogram.types import Message
from pytgcalls import PyTgCalls
from pytgcalls.types import MediaStream
import yt_dlp

# ---------------------------------------------------------------------------
# Konfigurasi dari .env
# ---------------------------------------------------------------------------
load_dotenv()

API_ID = int(os.getenv("API_ID", "0"))
API_HASH = os.getenv("API_HASH", "")
BOT_TOKEN = os.getenv("BOT_TOKEN", "")
STRING_SESSION = os.getenv("STRING_SESSION", "")
OWNER_ID = int(os.getenv("OWNER_ID", "0") or 0)
LOG_GROUP_ID = int(os.getenv("LOG_GROUP_ID", "0") or 0)

if not API_ID or not API_HASH or not BOT_TOKEN or not STRING_SESSION:
    raise SystemExit(
        "Konfigurasi belum lengkap. Isi API_ID, API_HASH, BOT_TOKEN, "
        "dan STRING_SESSION di file .env (lihat .env.example)."
    )

# ---------------------------------------------------------------------------
# Client Pyrogram: bot + akun asisten (user account untuk voice chat)
# Bot API tidak bisa masuk voice chat, jadi streaming dijalankan
# oleh akun asisten lewat PyTgCalls.
# ---------------------------------------------------------------------------
bot = Client(
    "music_bot",
    api_id=API_ID,
    api_hash=API_HASH,
    bot_token=BOT_TOKEN,
)

assistant = Client(
    "assistant",
    api_id=API_ID,
    api_hash=API_HASH,
    session_string=STRING_SESSION,
)

call = PyTgCalls(assistant)

# ---------------------------------------------------------------------------
# Antrean per grup: chat_id -> list lagu
# Setiap lagu: {"title": str, "url": str, "duration": int,
#               "webpage_url": str, "requested_by": str}
# ---------------------------------------------------------------------------
queues: Dict[int, List[dict]] = {}
now_playing: Dict[int, dict] = {}


def get_queue(chat_id: int) -> List[dict]:
    """Ambil antrean grup, buat baru kalau belum ada."""
    return queues.setdefault(chat_id, [])


# ---------------------------------------------------------------------------
# YouTube: cari lagu dan ambil URL audio langsung (tanpa download file)
# Dijalankan di thread terpisah supaya tidak memblokir event loop.
# ---------------------------------------------------------------------------
YTDL_OPTS = {
    "format": "bestaudio/best",
    "quiet": True,
    "noplaylist": True,
    "default_search": "ytsearch",
    "no_warnings": True,
    "extract_flat": False,
}


def _extract_audio(query: str) -> Optional[dict]:
    """Cari di YouTube / buka URL YouTube, kembalikan info lagu."""
    with yt_dlp.YoutubeDL(YTDL_OPTS) as ydl:
        # Kalau bukan URL, jadikan pencarian YouTube (ambil hasil pertama)
        target = query if query.startswith(("http://", "https://")) else f"ytsearch1:{query}"
        info = ydl.extract_info(target, download=False)
        # Hasil pencarian dibungkus di dalam "entries"
        if "entries" in info and info["entries"]:
            info = info["entries"][0]
        if not info:
            return None
        return {
            "title": info.get("title", "Tanpa judul"),
            "url": info.get("url", ""),  # URL audio langsung
            "duration": info.get("duration", 0),
            "webpage_url": info.get("webpage_url", query),
        }


async def search_youtube(query: str) -> Optional[dict]:
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(None, _extract_audio, query)


def format_duration(seconds: int) -> str:
    """Ubah detik jadi mm:ss."""
    if not seconds:
        return "-"
    minutes, secs = divmod(int(seconds), 60)
    return f"{minutes}:{secs:02d}"


# ---------------------------------------------------------------------------
# Cek admin: hanya admin grup (dan OWNER_ID) yang boleh mengontrol bot
# ---------------------------------------------------------------------------
async def is_admin(chat_id: int, user_id: int) -> bool:
    if OWNER_ID and user_id == OWNER_ID:
        return True
    try:
        member = await bot.get_chat_member(chat_id, user_id)
        return member.status in ("administrator", "creator")
    except Exception:
        return False


async def require_admin(message: Message) -> bool:
    """Kirim peringatan kalau pemanggil bukan admin. True kalau boleh lanjut."""
    if message.chat.type == "private":
        return True
    if await is_admin(message.chat.id, message.from_user.id):
        return True
    await message.reply_text("❌ Perintah ini hanya untuk admin grup.")
    return False


# ---------------------------------------------------------------------------
# Pemutaran: putar lagu berikutnya dari antrean
# ---------------------------------------------------------------------------
async def play_next(chat_id: int):
    """Putar lagu berikutnya. Kalau antrean habis, keluar dari voice chat."""
    queue = get_queue(chat_id)
    if not queue:
        now_playing.pop(chat_id, None)
        try:
            await call.leave_group_call(chat_id)
        except Exception:
            pass
        return

    track = queue.pop(0)
    now_playing[chat_id] = track
    try:
        await call.play(chat_id, MediaStream(track["url"]))
    except Exception as e:
        # Gagal memutar lagu ini, lanjut ke lagu berikutnya
        print(f"[play_next] gagal memutar {track['title']}: {e}")
        await play_next(chat_id)


@call.on_stream_end()
async def on_stream_end(client, update):
    """Dipanggil PyTgCalls saat lagu selesai: lanjut ke antrean berikutnya."""
    chat_id = update.chat_id
    # Beri jeda singkat supaya tidak bentrok dengan perintah manual
    await asyncio.sleep(1)
    # Hanya lanjut otomatis kalau lagu yang selesai masih yang tercatat
    await play_next(chat_id)


@call.on_closed_voice_chat()
async def on_voice_chat_closed(client, update):
    """Voice chat ditutup/dibubarkan: bersihkan antrean grup itu."""
    chat_id = update.chat_id
    queues.pop(chat_id, None)
    now_playing.pop(chat_id, None)


@call.on_kicked()
async def on_kicked(client, update):
    """Asisten dikeluarkan dari voice chat: bersihkan antrean grup itu."""
    chat_id = update.chat_id
    queues.pop(chat_id, None)
    now_playing.pop(chat_id, None)


# ---------------------------------------------------------------------------
# Perintah bot
# ---------------------------------------------------------------------------
@bot.on_message(filters.command("start") & filters.private)
async def cmd_start(_, message: Message):
    await message.reply_text(
        "🎵 **Bot Musik Grup**\n\n"
        "Tambahkan aku ke grup, jadikan aku admin, lalu mulai voice chat.\n"
        "Ketik /play <judul lagu atau link YouTube> untuk memutar musik.\n\n"
        "Ketik /help untuk daftar perintah lengkap."
    )


@bot.on_message(filters.command("help"))
async def cmd_help(_, message: Message):
    await message.reply_text(
        "🎵 **Perintah Bot Musik**\n\n"
        "/play <judul / link YouTube> — putar lagu atau tambah ke antrean\n"
        "/skip — lewati lagu yang sedang diputar\n"
        "/pause — jeda pemutaran\n"
        "/resume — lanjutkan pemutaran\n"
        "/stop — hentikan dan kosongkan antrean\n"
        "/queue — lihat antrean lagu\n"
        "/leave — keluar dari voice chat\n"
        "/ping — cek apakah bot masih hidup\n\n"
        "Hanya admin grup yang bisa mengontrol pemutaran."
    )


@bot.on_message(filters.command("ping"))
async def cmd_ping(_, message: Message):
    start = time.time()
    reply = await message.reply_text("🏓 Pong!")
    latency = round((time.time() - start) * 1000)
    await reply.edit_text(f"🏓 Pong! `{latency} ms`")


@bot.on_message(filters.command("play") & filters.group)
async def cmd_play(_, message: Message):
    if not await require_admin(message):
        return
    if len(message.command) < 2:
        await message.reply_text("✏️ Pakai: /play <judul lagu atau link YouTube>")
        return

    query = message.text.split(None, 1)[1].strip()
    chat_id = message.chat.id
    status = await message.reply_text(f"🔎 Mencari: `{query}`...")

    track = await search_youtube(query)
    if not track or not track.get("url"):
        await status.edit_text("❌ Lagu tidak ditemukan. Coba kata kunci lain.")
        return

    track["requested_by"] = message.from_user.mention
    queue = get_queue(chat_id)
    queue.append(track)

    # Kalau tidak ada yang sedang diputar, langsung putar lagu ini
    if chat_id not in now_playing:
        try:
            await call.join_group_call(chat_id, MediaStream(track["url"]))
            now_playing[chat_id] = queue.pop(0)
            await status.edit_text(
                f"▶️ **Memutar:** {track['title']}\n"
                f"⏱ Durasi: {format_duration(track['duration'])}\n"
                f"👤 Diminta oleh: {track['requested_by']}"
            )
        except Exception as e:
            queues[chat_id] = []
            await status.edit_text(
                "❌ Gagal masuk voice chat. Pastikan voice chat grup sudah "
                f"dimulai dan akun asisten sudah jadi anggota grup.\n`{e}`"
            )
    else:
        position = len(queue)
        await status.edit_text(
            f"➕ **Ditambahkan ke antrean #{position}:** {track['title']}\n"
            f"⏱ Durasi: {format_duration(track['duration'])}"
        )


@bot.on_message(filters.command("skip") & filters.group)
async def cmd_skip(_, message: Message):
    if not await require_admin(message):
        return
    chat_id = message.chat.id
    if chat_id not in now_playing:
        await message.reply_text("❌ Tidak ada lagu yang sedang diputar.")
        return
    skipped = now_playing[chat_id]["title"]
    await play_next(chat_id)
    await message.reply_text(f"⏭ Dilewati: **{skipped}**")


@bot.on_message(filters.command("pause") & filters.group)
async def cmd_pause(_, message: Message):
    if not await require_admin(message):
        return
    try:
        await call.pause_stream(message.chat.id)
        await message.reply_text("⏸ Pemutaran dijeda.")
    except Exception as e:
        await message.reply_text(f"❌ Gagal menjeda: `{e}`")


@bot.on_message(filters.command("resume") & filters.group)
async def cmd_resume(_, message: Message):
    if not await require_admin(message):
        return
    try:
        await call.resume_stream(message.chat.id)
        await message.reply_text("▶️ Pemutaran dilanjutkan.")
    except Exception as e:
        await message.reply_text(f"❌ Gagal melanjutkan: `{e}`")


@bot.on_message(filters.command("stop") & filters.group)
async def cmd_stop(_, message: Message):
    if not await require_admin(message):
        return
    chat_id = message.chat.id
    queues[chat_id] = []
    now_playing.pop(chat_id, None)
    try:
        await call.leave_group_call(chat_id)
    except Exception:
        pass
    await message.reply_text("⏹ Pemutaran dihentikan dan antrean dikosongkan.")


@bot.on_message(filters.command("queue") & filters.group)
async def cmd_queue(_, message: Message):
    chat_id = message.chat.id
    queue = get_queue(chat_id)
    current = now_playing.get(chat_id)
    if not current and not queue:
        await message.reply_text("📭 Antrean kosong. Ketik /play untuk memutar lagu.")
        return
    text = "🎵 **Antrean:**\n\n"
    if current:
        text += f"▶️ Sedang diputar: **{current['title']}**\n"
    for i, track in enumerate(queue, start=1):
        text += f"{i}. {track['title']} ({format_duration(track['duration'])})\n"
    await message.reply_text(text)


@bot.on_message(filters.command("leave") & filters.group)
async def cmd_leave(_, message: Message):
    if not await require_admin(message):
        return
    chat_id = message.chat.id
    queues[chat_id] = []
    now_playing.pop(chat_id, None)
    try:
        await call.leave_group_call(chat_id)
        await message.reply_text("👋 Bot keluar dari voice chat.")
    except Exception as e:
        await message.reply_text(f"❌ Gagal keluar: `{e}`")


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------
async def main():
    print("🎵 Bot Musik Grup starting...")
    await assistant.start()
    print(f"✅ Asisten masuk sebagai: {(await assistant.get_me()).username}")
    await call.start()
    await bot.start()
    print(f"✅ Bot masuk sebagai: {(await bot.get_me()).username}")
    if LOG_GROUP_ID:
        try:
            await bot.send_message(LOG_GROUP_ID, "🎵 Bot Musik Grup sudah online.")
        except Exception as e:
            print(f"[log] tidak bisa kirim ke LOG_GROUP_ID: {e}")
    print("✅ Bot siap. Tekan Ctrl+C untuk berhenti.")
    await asyncio.Event().wait()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n👋 Bot berhenti.")
