import asyncio
import ipaddress
import os
import socket
import tempfile
from pathlib import Path
from urllib.parse import urlsplit, urljoin, unquote
import httpx
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, ContextTypes, filters

LIMIT = 49_000_000
OWNER = int(os.environ["ALLOWED_USER_ID"])
TOKEN = os.environ["BOT_TOKEN"]
LOCK = asyncio.Lock()

async def validate(url):
    p = urlsplit(url)
    if p.scheme not in ("http", "https") or not p.hostname or p.username or p.password or p.port not in (None, 80, 443):
        raise ValueError("URL không hợp lệ.")
    addresses = await asyncio.to_thread(socket.getaddrinfo, p.hostname, p.port or (443 if p.scheme == "https" else 80))
    if not addresses or any(not ipaddress.ip_address(a[4][0]).is_global for a in addresses):
        raise ValueError("Không hỗ trợ địa chỉ mạng nội bộ.")
    return p

async def direct(url, folder):
    async with httpx.AsyncClient(timeout=30, follow_redirects=False, trust_env=False) as client:
        for _ in range(6):
            p = await validate(url)
            async with client.stream("GET", url) as response:
                if response.is_redirect:
                    url = urljoin(url, response.headers["location"])
                    continue
                response.raise_for_status()
                if "text/html" in response.headers.get("content-type", "").lower():
                    raise ValueError("Đây là trang web, không phải link file trực tiếp.")
                if int(response.headers.get("content-length", "0")) > LIMIT:
                    raise ValueError("File vượt giới hạn 49 MB.")
                name = Path(unquote(p.path)).name or "download"
                name = "".join(c for c in name if c.isalnum() or c in " ._-")[:120].strip(" .") or "download"
                target = folder / name
                size = 0
                with target.open("wb") as f:
                    async for chunk in response.aiter_bytes(65536):
                        size += len(chunk)
                        if size > LIMIT:
                            raise ValueError("File vượt giới hạn 49 MB.")
                        f.write(chunk)
                return target
        raise ValueError("Quá nhiều chuyển hướng.")

MEDIA = ("youtube.com", "youtu.be", "tiktok.com", "instagram.com", "facebook.com", "fb.watch", "x.com", "twitter.com", "vimeo.com", "soundcloud.com")

async def media(url, folder):
    proc = await asyncio.create_subprocess_exec(
        "yt-dlp", "--ignore-config", "--no-playlist", "--no-cache-dir",
        "--no-progress", "--max-filesize", "49M", "--socket-timeout", "20",
        "--retries", "2", "-f", "b[height<=720]/b",
        "-o", str(folder / "%(title).100B.%(ext)s"), "--", url,
        stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL)
    try:
        await asyncio.wait_for(proc.wait(), 180)
    finally:
        if proc.returncode is None:
            proc.kill()
            await proc.wait()
    files = [p for p in folder.iterdir() if p.is_file() and p.suffix not in (".part", ".ytdl")]
    if proc.returncode or len(files) != 1:
        raise ValueError("Không tải được video từ nguồn này.")
    return files[0]

def authorized(update):
    return update.effective_user and update.effective_user.id == OWNER and update.effective_chat.type == "private"

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if authorized(update):
        await update.message.reply_text("Roy DownloadKit V1 — Dán một URL file hoặc video công khai được phép tải. Giới hạn 49 MB. /help để xem hướng dẫn.")

async def download(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not authorized(update):
        return
    if LOCK.locked():
        await update.message.reply_text("Đang xử lý tác vụ trước. Anh thử lại sau nhé.")
        return
    url = update.message.text.strip()
    async with LOCK:
        status = await update.message.reply_text("Đang kiểm tra và tải file…")
        try:
            p = await validate(url)
            with tempfile.TemporaryDirectory(prefix="roy-") as tmp:
                folder = Path(tmp)
                host = p.hostname.lower()
                engine = media if any(host == d or host.endswith("." + d) for d in MEDIA) else direct
                path = await asyncio.wait_for(engine(url, folder), 240)
                if path.stat().st_size > LIMIT or not path.stat().st_size:
                    raise ValueError("File rỗng hoặc vượt giới hạn 49 MB.")
                await status.edit_text("Đang gửi file…")
                with path.open("rb") as f:
                    await update.message.reply_document(f, filename=path.name, write_timeout=180, read_timeout=180)
                await status.edit_text("Hoàn tất.")
        except ValueError as e:
            await status.edit_text(str(e) if len(str(e)) < 200 else "URL hoặc file không hợp lệ.")
        except Exception:
            await status.edit_text("Tải thất bại hoặc hết thời gian. Kiểm tra link và thử lại.")

if __name__ == "__main__":
    app = Application.builder().token(TOKEN).build()
    app.add_handler(CommandHandler(["start", "help"], start))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, download))
    app.run_polling(drop_pending_updates=True)
