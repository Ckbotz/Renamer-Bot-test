from cbgram import Client, filters
from cbgram.types import Message

from config import ADMIN_IDS


@Client.on_message(filters.command(["start", "help"]) & filters.private)
async def start_handler(client: Client, message: Message):
    if not message.from_user or message.from_user.id not in ADMIN_IDS:
        await message.reply("⛔ This bot is private.")
        return
    await message.reply(
        "Send me a file, then the new name with its extension.\n"
        "/cancel discards the file waiting for a name."
    )
