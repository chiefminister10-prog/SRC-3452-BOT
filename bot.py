import asyncio
import logging
import os
import re
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.constants import ChatMemberStatus
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    ChatMemberHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

try:
    import yt_dlp
except ImportError:
    yt_dlp = None

BOT_TOKEN = os.environ.get("BOT_TOKEN")
OWNER_ID = int(os.environ.get("OWNER_ID", "0"))
ADMIN_IDS = {int(x) for x in os.environ.get("ADMIN_IDS", "").split(",") if x.strip().isdigit()}
if OWNER_ID:
    ADMIN_IDS.add(OWNER_ID)
FORCE_CHANNEL = os.environ.get("FORCE_CHANNEL", "").strip()  # e.g. @yourchannel
DOWNLOAD_DIR = Path(os.environ.get("DOWNLOAD_DIR", "data/downloads"))
FILE_DIR = Path(os.environ.get("FILE_DIR", "data/files"))
DB_PATH = os.environ.get("DB_PATH", "data/bot.db")
OWNER_NAME = "Deshraj"
DEVELOPER_NAME = "Deshraj"

logging.basicConfig(format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", level=logging.INFO)
logger = logging.getLogger(__name__)


def db_connection():
    Path(DB_PATH).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with db_connection() as db:
        db.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                username TEXT,
                first_name TEXT,
                chat_id INTEGER,
                joined_at TEXT NOT NULL,
                last_seen TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS auto_replies (
                keyword TEXT PRIMARY KEY,
                response TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS saved_files (
                file_id TEXT PRIMARY KEY,
                file_name TEXT,
                file_type TEXT,
                saved_by INTEGER,
                saved_at TEXT NOT NULL
            );
            """
        )
        db.execute("INSERT OR IGNORE INTO auto_replies(keyword, response) VALUES (?, ?)", ("hello", "Hello! Welcome to Deshraj Bot."))
        db.execute("INSERT OR IGNORE INTO auto_replies(keyword, response) VALUES (?, ?)", ("help", "Use /help to see all available commands."))


def track_user(update: Update):
    user = update.effective_user
    chat = update.effective_chat
    if not user or not chat:
        return
    now = datetime.now(timezone.utc).isoformat()
    with db_connection() as db:
        db.execute(
            """INSERT INTO users(user_id, username, first_name, chat_id, joined_at, last_seen)
               VALUES (?, ?, ?, ?, ?, ?)
               ON CONFLICT(user_id) DO UPDATE SET username=excluded.username,
               first_name=excluded.first_name, chat_id=excluded.chat_id, last_seen=excluded.last_seen""",
            (user.id, user.username, user.first_name, chat.id, now, now),
        )


def is_admin(user_id: Optional[int]) -> bool:
    return bool(user_id and user_id in ADMIN_IDS)


def admin_only(func):
    async def wrapped(update: Update, context: ContextTypes.DEFAULT_TYPE):
        if not is_admin(update.effective_user.id if update.effective_user else None):
            await update.effective_message.reply_text("This command is restricted to bot admins.")
            return
        return await func(update, context)
    return wrapped


async def force_subscription_ok(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    if not FORCE_CHANNEL or not update.effective_user:
        return True
    try:
        member = await context.bot.get_chat_member(FORCE_CHANNEL, update.effective_user.id)
        if member.status in {ChatMemberStatus.MEMBER, ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.OWNER}:
            return True
    except Exception:
        logger.exception("Force-subscription check failed")
    keyboard = [[InlineKeyboardButton("Join channel", url=f"https://t.me/{FORCE_CHANNEL.lstrip('@')}"), InlineKeyboardButton("I joined", callback_data="check_join")]]
    await update.effective_message.reply_text("Please join the required channel, then tap ‘I joined’." , reply_markup=InlineKeyboardMarkup(keyboard))
    return False


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    track_user(update)
    if not await force_subscription_ok(update, context):
        return
    keyboard = [[InlineKeyboardButton("Help", callback_data="help"), InlineKeyboardButton("About", callback_data="about")], [InlineKeyboardButton("My ID", callback_data="my_id")]]
    await update.message.reply_text(
        f"Hello, {update.effective_user.first_name}!\n\nI am Deshraj's feature-rich Telegram bot.",
        reply_markup=InlineKeyboardMarkup(keyboard),
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    track_user(update)
    if not await force_subscription_ok(update, context):
        return
    await update.effective_message.reply_text(
        "Commands:\n"
        "/start /help /about /id\n\n"
        "Admin:\n/admins /stats /broadcast /ban /unban /mute /warn\n"
        "/setreply <keyword> | <response>\n/savefile (reply to a file)\n/files\n\n"
        "Downloader:\n/download <direct URL>\n\n"
        "Send a saved file name with /getfile <name>."
    )


async def about(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.effective_message.reply_text(f"Deshraj Bot\n\nDeveloper: {DEVELOPER_NAME}\nOwner: {OWNER_NAME}")


async def ids(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.effective_message.reply_text(f"User ID: {update.effective_user.id}\nChat ID: {update.effective_chat.id}")


async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    if query.data == "check_join":
        if await force_subscription_ok(update, context):
            await query.edit_message_text("Subscription verified. You can use the bot now.")
    elif query.data == "help":
        await query.edit_message_text("Use /help to view all commands.")
    elif query.data == "about":
        await query.edit_message_text(f"Developer: {DEVELOPER_NAME}\nOwner: {OWNER_NAME}")
    elif query.data == "my_id":
        await query.edit_message_text(f"Your Telegram ID: {query.from_user.id}")


async def welcome(update: Update, context: ContextTypes.DEFAULT_TYPE):
    member = update.chat_member
    if not member or member.new_chat_member.status not in {ChatMemberStatus.MEMBER, ChatMemberStatus.RESTRICTED}:
        return
    user = member.new_chat_member.user
    await context.bot.send_message(member.chat.id, f"Welcome, {user.mention_html()}! Please read the group rules.", parse_mode="HTML")


@admin_only
async def stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    with db_connection() as db:
        count = db.execute("SELECT COUNT(*) AS count FROM users").fetchone()["count"]
    await update.effective_message.reply_text(f"Tracked users: {count}")


@admin_only
async def admins(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.effective_message.reply_text("Admin IDs: " + (", ".join(map(str, sorted(ADMIN_IDS))) if ADMIN_IDS else "none configured"))


async def target_user(update: Update, context: ContextTypes.DEFAULT_TYPE) -> Optional[int]:
    if update.message.reply_to_message:
        return update.message.reply_to_message.from_user.id
    if context.args and context.args[0].lstrip("-").isdigit():
        return int(context.args[0])
    return None


@admin_only
async def ban(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = await target_user(update, context)
    if not user_id or update.effective_chat.type == "private":
        await update.effective_message.reply_text("Reply to a user's message or provide their numeric ID in a group.")
        return
    await context.bot.ban_chat_member(update.effective_chat.id, user_id)
    await update.effective_message.reply_text("User banned.")


@admin_only
async def unban(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = await target_user(update, context)
    if not user_id:
        await update.effective_message.reply_text("Reply to a user's message or provide their numeric ID.")
        return
    await context.bot.unban_chat_member(update.effective_chat.id, user_id, only_if_banned=True)
    await update.effective_message.reply_text("User unbanned.")


@admin_only
async def mute(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = await target_user(update, context)
    minutes = int(context.args[1]) if len(context.args) > 1 and context.args[1].isdigit() else 10
    if not user_id or update.effective_chat.type == "private":
        await update.effective_message.reply_text("Reply to a user's message, optionally followed by minutes.")
        return
    until = datetime.now(timezone.utc) + timedelta(minutes=minutes)
    await context.bot.restrict_chat_member(update.effective_chat.id, user_id, permissions={}, until_date=until)
    await update.effective_message.reply_text(f"User muted for {minutes} minutes.")


@admin_only
async def warn(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = await target_user(update, context)
    await update.effective_message.reply_text(f"Warning issued to {user_id or 'the mentioned user'}.")


@admin_only
async def setreply(update: Update, context: ContextTypes.DEFAULT_TYPE):
    raw = update.message.text.partition(" ")[2]
    if "|" not in raw:
        await update.message.reply_text("Usage: /setreply keyword | response")
        return
    keyword, response = [part.strip() for part in raw.split("|", 1)]
    with db_connection() as db:
        db.execute("INSERT INTO auto_replies(keyword, response) VALUES (?, ?) ON CONFLICT(keyword) DO UPDATE SET response=excluded.response", (keyword.lower(), response))
    await update.message.reply_text(f"Auto-reply saved for: {keyword}")


@admin_only
async def broadcast(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text.partition(" ")[2].strip()
    if not text:
        await update.message.reply_text("Usage: /broadcast your message")
        return
    with db_connection() as db:
        users = [row["chat_id"] for row in db.execute("SELECT chat_id FROM users")]
    sent = 0
    for chat_id in users:
        try:
            await context.bot.send_message(chat_id, text)
            sent += 1
            await asyncio.sleep(0.05)
        except Exception:
            logger.warning("Could not broadcast to %s", chat_id)
    await update.message.reply_text(f"Broadcast sent to {sent}/{len(users)} chats.")


async def savefile(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message.reply_to_message or not is_admin(update.effective_user.id):
        await update.message.reply_text("Admins must reply to a document, photo, audio, or video with /savefile.")
        return
    msg = update.message.reply_to_message
    item = msg.document or msg.photo[-1] if msg.photo else (msg.audio or msg.video)
    if not item:
        await update.message.reply_text("Unsupported file type.")
        return
    file_id = item.file_id
    file_name = getattr(item, "file_name", None) or f"file_{file_id[:8]}"
    file_type = "document" if msg.document else "photo" if msg.photo else "audio" if msg.audio else "video"
    with db_connection() as db:
        db.execute("INSERT OR REPLACE INTO saved_files(file_id, file_name, file_type, saved_by, saved_at) VALUES (?, ?, ?, ?, ?)", (file_id, file_name, file_type, update.effective_user.id, datetime.now(timezone.utc).isoformat()))
    await update.message.reply_text(f"Saved as: {file_name}")


async def files(update: Update, context: ContextTypes.DEFAULT_TYPE):
    with db_connection() as db:
        rows = db.execute("SELECT file_name FROM saved_files ORDER BY saved_at DESC LIMIT 50").fetchall()
    await update.message.reply_text("Saved files:\n" + ("\n".join(f"- {r['file_name']}" for r in rows) if rows else "No files saved yet."))


async def getfile(update: Update, context: ContextTypes.DEFAULT_TYPE):
    name = update.message.text.partition(" ")[2].strip()
    with db_connection() as db:
        row = db.execute("SELECT * FROM saved_files WHERE file_name = ?", (name,)).fetchone()
    if not row:
        await update.message.reply_text("File not found. Use /files to list saved files.")
        return
    await context.bot.send_document(update.effective_chat.id, row["file_id"], caption=row["file_name"])


async def download(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not yt_dlp:
        await update.message.reply_text("Downloader is not installed. Run: pip install yt-dlp")
        return
    url = context.args[0] if context.args else ""
    if not re.match(r"^https?://", url):
        await update.message.reply_text("Usage: /download https://example.com/file")
        return
    DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)
    await update.message.reply_text("Download started. Only download content you are authorized to use.")
    try:
        options = {"outtmpl": str(DOWNLOAD_DIR / "%(title)s.%(ext)s"), "max_filesize": 50 * 1024 * 1024, "noplaylist": True, "quiet": True}
        with yt_dlp.YoutubeDL(options) as ydl:
            info = await asyncio.to_thread(ydl.extract_info, url, download=True)
            path = Path(ydl.prepare_filename(info))
        if path.exists() and path.stat().st_size <= 50 * 1024 * 1024:
            await update.message.reply_document(path.open("rb"), caption=path.name)
        else:
            await update.message.reply_text("The downloaded file is missing or exceeds the 50 MB upload limit.")
    except Exception as exc:
        logger.exception("Download failed")
        await update.message.reply_text(f"Download failed: {exc.__class__.__name__}")


async def text_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    track_user(update)
    text = (update.message.text or "").lower().strip()
    if not text:
        return
    with db_connection() as db:
        rows = db.execute("SELECT keyword, response FROM auto_replies").fetchall()
    for row in rows:
        if row["keyword"] in text:
            await update.message.reply_text(row["response"])
            return


def main():
    if not BOT_TOKEN:
        raise RuntimeError("BOT_TOKEN is not set. Generate a fresh token with @BotFather first.")
    init_db()
    application = Application.builder().token(BOT_TOKEN).build()
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CommandHandler("about", about))
    application.add_handler(CommandHandler("id", ids))
    application.add_handler(CommandHandler("stats", stats))
    application.add_handler(CommandHandler("admins", admins))
    application.add_handler(CommandHandler("ban", ban))
    application.add_handler(CommandHandler("unban", unban))
    application.add_handler(CommandHandler("mute", mute))
    application.add_handler(CommandHandler("warn", warn))
    application.add_handler(CommandHandler("setreply", setreply))
    application.add_handler(CommandHandler("broadcast", broadcast))
    application.add_handler(CommandHandler("savefile", savefile))
    application.add_handler(CommandHandler("files", files))
    application.add_handler(CommandHandler("getfile", getfile))
    application.add_handler(CommandHandler("download", download))
    application.add_handler(CallbackQueryHandler(button_handler))
    application.add_handler(ChatMemberHandler(welcome, ChatMemberHandler.CHAT_MEMBER))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, text_handler))
    logger.info("Starting Deshraj Bot")
    application.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()
