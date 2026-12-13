# Deshraj Telegram Bot

Feature-rich Telegram starter with:

- Inline-button menu and `/start`, `/help`, `/about`, `/id`
- SQLite user tracking and `/stats`
- Welcome messages for new group members
- Admin moderation: `/ban`, `/unban`, `/mute`, `/warn`
- Keyword auto-replies and admin `/setreply keyword | response`
- Owner/admin `/broadcast message`
- File saving and sharing: reply to a file with `/savefile`, then use `/files` and `/getfile <name>`
- Optional `/download <URL>` using `yt-dlp`
- Optional force-subscription check using `FORCE_CHANNEL`
- Credits: **Developer: Deshraj** and **Owner: Deshraj**

## Security first

The token previously sent in chat must be considered compromised. Open Telegram's **@BotFather**, revoke it or generate a new token, and use only the new token locally. Never commit a token or paste it into source code.

## Run locally

```bash
cd /home/ubuntu/deshraj_bot
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export BOT_TOKEN='paste_the_new_token_here'
export OWNER_ID='your_numeric_telegram_user_id'
export ADMIN_IDS="$OWNER_ID"
# Optional: channel username for force subscription, for example @mychannel
# export FORCE_CHANNEL='@mychannel'
python bot.py
```

Send `/id` to the bot to see your numeric Telegram user ID. For moderation, add the bot as a group administrator with permission to delete/restrict/ban members. For force subscription, add the bot as an administrator in the required channel so it can verify membership.

## Notes

The downloader is only a technical integration. Use it only for content you own or are authorized to download, and follow the relevant site's terms. Telegram bot uploads are limited by Telegram and this starter rejects downloads above 50 MB.

The reference bot's private implementation was not provided, so this starter implements the requested general feature categories rather than copying private code. Specific authorized commands can be added as separate handlers.
