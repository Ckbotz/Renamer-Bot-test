"""File -> new name -> Media/Document button -> download -> upload."""
import asyncio
import html
import logging
import os
import secrets
import shutil

from cbgram import Client, enums, filters
from cbgram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message

from config import ADMIN_IDS, DOWNLOAD_DIR, MAX_JOBS
from helpers.media import clean_name, get_thumbnail, media_kind, probe
from helpers.progress import Progress, human_size, safe_edit

logger = logging.getLogger(__name__)

MAX_SIZE = 2000 * 1024 * 1024  # bot upload limit
MAX_PENDING = 50
MEDIA_TYPES = ("document", "video", "audio", "voice", "animation", "photo")

jobs = {}      # token -> {user_id, message, size, name}
awaiting = {}  # user_id -> token of the file waiting for a name
slots = asyncio.Semaphore(MAX_JOBS)

admin = filters.user(ADMIN_IDS)
incoming_file = (
    filters.document | filters.video | filters.audio
    | filters.voice | filters.animation | filters.photo
)


def get_media(message: Message):
    for kind in MEDIA_TYPES:
        media = getattr(message, kind, None)
        if media:
            return media


@Client.on_message(filters.private & admin & incoming_file)
async def on_file(client: Client, message: Message):
    media = get_media(message)
    size = getattr(media, "file_size", 0) or 0
    if size > MAX_SIZE:
        await message.reply("❌ Too large. Bots can upload at most 2000 MB.", quote=True)
        return

    user_id = message.from_user.id
    jobs.pop(awaiting.pop(user_id, None), None)  # replace an unnamed file
    while len(jobs) >= MAX_PENDING:
        jobs.pop(next(iter(jobs)))

    token = secrets.token_hex(6)
    jobs[token] = {"user_id": user_id, "message": message, "size": size, "name": None}
    awaiting[user_id] = token

    old_name = getattr(media, "file_name", None) or "unnamed"
    await message.reply(
        f"📄 <code>{html.escape(old_name)}</code> ({human_size(size)})\n\n"
        "Send the new name <b>with extension</b>, e.g. <code>My Video.mp4</code>",
        parse_mode=enums.ParseMode.HTML,
        quote=True,
    )


@Client.on_message(filters.private & admin & filters.command("cancel"))
async def on_cancel(client: Client, message: Message):
    token = awaiting.pop(message.from_user.id, None)
    jobs.pop(token, None)
    await message.reply("Cancelled." if token else "Nothing is waiting for a name.")


@Client.on_message(filters.private & admin & filters.text)
async def on_name(client: Client, message: Message):
    if message.text.startswith("/"):
        return
    token = awaiting.get(message.from_user.id)
    if token not in jobs:
        await message.reply("Send me a file first.")
        return

    name = clean_name(message.text)
    if not name:
        await message.reply("❌ Send a name with an extension (and not too long), e.g. movie.mkv")
        return

    jobs[token]["name"] = name
    del awaiting[message.from_user.id]
    await message.reply(
        f"Upload <code>{html.escape(name)}</code> as:",
        parse_mode=enums.ParseMode.HTML,
        reply_markup=InlineKeyboardMarkup([[
            InlineKeyboardButton("🎬 Media", callback_data=f"rn:media:{token}"),
            InlineKeyboardButton("📁 Document", callback_data=f"rn:doc:{token}"),
        ]]),
        quote=True,
    )


@Client.on_callback_query(filters.regex(r"^rn:(media|doc):(\w+)$"))
async def on_choice(client: Client, query: CallbackQuery):
    if query.from_user.id not in ADMIN_IDS:
        await query.answer("Not allowed.", show_alert=True)
        return

    mode, token = query.matches[0].group(1), query.matches[0].group(2)
    # pop() makes a double tap harmless
    job = jobs.pop(token, None)
    if not job or not job["name"]:
        await query.answer("This request expired. Send the file again.", show_alert=True)
        return

    await query.answer()
    status = query.message
    if slots.locked():
        await safe_edit(status, "⏳ Queued…")
    async with slots:
        await process(client, job, token, mode, status)


async def process(client: Client, job: dict, token: str, mode: str, status: Message):
    name, size = job["name"], job["size"]
    workdir = os.path.join(DOWNLOAD_DIR, token)
    path = os.path.join(workdir, name)
    try:
        os.makedirs(workdir, exist_ok=True)
        free = shutil.disk_usage(workdir).free
        if size + 50 * 1024 * 1024 > free:
            await safe_edit(status, f"❌ Not enough disk space ({human_size(free)} free).")
            return

        async with Progress(status, "📥 Downloading", "Download", size) as progress:
            result = await client.download_media(
                job["message"], file_name=path, progress=progress.update
            )
        # The library can log an error and return instead of raising.
        if not result or not os.path.isfile(path) or (size and os.path.getsize(path) < size):
            raise RuntimeError("download incomplete")

        real_size = os.path.getsize(path)
        kind = media_kind(name, real_size) if mode == "media" else "document"
        async with Progress(status, "📤 Uploading", "Upload", real_size) as progress:
            sent = await upload(client, status.chat.id, job["message"], path, name, kind, progress)
        if not sent:
            raise RuntimeError("upload failed")

        note = ""
        if mode == "media" and kind == "document":
            note = "\nThis type can't be sent as media, so it went as a document."
        await safe_edit(status, f"✅ Done.{note}")
    except Exception as e:
        logger.exception("Rename job failed")
        await safe_edit(status, f"❌ Failed: <code>{html.escape(str(e)[:300])}</code>")
    finally:
        shutil.rmtree(workdir, ignore_errors=True)


async def upload(client, chat_id, source, path, name, kind, progress):
    common = dict(
        caption=f"<code>{html.escape(name)}</code>",
        parse_mode=enums.ParseMode.HTML,
        progress=progress.update,
    )
    if kind == "photo":  # Telegram photos have no file name or thumbnail
        return await client.send_photo(chat_id, path, **common)

    common.update(thumb=get_thumbnail(), file_name=name)
    if kind == "document":
        return await client.send_document(chat_id, path, force_document=True, **common)

    info = await asyncio.to_thread(probe, path)
    original = get_media(source)
    for key in ("duration", "width", "height"):
        value = getattr(original, key, None) or info.get(key)
        if value:
            info[key] = value

    if kind == "video":
        return await client.send_video(chat_id, path, supports_streaming=True, **info, **common)
    return await client.send_audio(
        chat_id, path, duration=info.get("duration", 0), **common
    )
