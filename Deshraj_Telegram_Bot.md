# Deshraj Telegram Bot

A safe starter Telegram bot with:

- `/start`
- `/help`
- `/about`
- `/id`
- Owner-only `/status`
- Credits: **Developer: Deshraj** and **Owner: Deshraj**

## Security first

The token previously sent in chat must be considered compromised. Open Telegram's **@BotFather**, run `/revoke` for that bot (or generate a new token), and use only the new token locally. Do not commit `.env`, paste the token into `bot.py`, or share it in chat.

## Run locally

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export BOT_TOKEN='paste_the_new_token_here'
export OWNER_ID='your_numeric_telegram_user_id'
python bot.py
```

Send `/id` to the bot to see your numeric Telegram user ID, stop the process, set `OWNER_ID`, and start it again.

## Extending it

The reference bot's actual command list and source code were not provided, so this starter does not copy private functionality. To reproduce its behavior, provide a list of commands/features you own or are authorized to replicate; those handlers can then be added to `bot.py`.
