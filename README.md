# Telegram Renamer Bot

Admin-only file renamer built on cbgram 3.1.11 + cbcrypto 0.8.4.

## Flow
Send a file → send the new name with extension → tap **Media** or **Document** →
progress (refreshed every 7s) for download, then upload.

## Thumbnail
Put your image at `img/thumbnail.png`. It is converted to a Telegram-sized JPEG
automatically. Without it the bot still works. Commit it before deploying.
Photos sent as Media cannot carry a thumbnail or file name.

## Variables
| Name | Meaning |
|---|---|
| `API_ID`, `API_HASH` | from my.telegram.org |
| `BOT_TOKEN` | from @BotFather |
| `ADMIN_IDS` | user IDs, comma or space separated |
| `MAX_JOBS` | simultaneous transfers (default 1) |
| `PORT` | health check port (default 8080) |

## Run
    pip install -r requirements.txt
    export API_ID=... API_HASH=... BOT_TOKEN=... ADMIN_IDS=...
    python bot.py

The bot reads real environment variables; `.env.example` is only a reference.

## Koyeb
Deploy with the Dockerfile, add the variables, expose port 8080 (`/health`).
The free instance has little disk and CPU, so large files can be slow or be
refused for lack of space.

## Troubleshooting
Set `CBGRAM_RUST_CORE=0` to use the pure-Python transfer path, or
`CBCRYPTO_DEBUG=1` to trace the Rust engine.

Pending files are held in memory: after a restart, send the file again.
