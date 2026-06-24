import asyncio
import json
import logging
import time
from telegram import Update, InlineKeyboardMarkup, InlineKeyboardButton, WebAppInfo, ReplyKeyboardRemove
from telegram.ext import ContextTypes
from telegram.error import Forbidden
from core.wallet import Wallet
from core.storage import db
import librate_casino  # To access global state like wallet if needed, though we can use core directly.

logger = logging.getLogger(__name__)

# Netlify URL (Live Drop Site)
MINI_APP_URL = "https://lucky-wheel-27162.netlify.app"

async def wheel_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Sends a message with a button that opens the Spin the Wheel Web App."""
    user_id = update.effective_user.id

    # Telegram only allows web_app buttons in private chats. In groups/channels
    # we fall back to a URL button that deep-links the user into the bot's DM.
    if update.effective_chat.type == "private":
        keyboard = InlineKeyboardMarkup(
            [[InlineKeyboardButton(
                text="🎮 Play Lucky Wheel",
                web_app=WebAppInfo(url=MINI_APP_URL)
            )]]
        )
        await update.message.reply_html(
            "🎡 <b>Welcome to the Lucky Wheel!</b> Tap below to spin and win stars — "
            "added to your balance instantly!",
            reply_markup=keyboard
        )
    else:
        keyboard = InlineKeyboardMarkup(
            [[InlineKeyboardButton(
                text="🎮 Play Lucky Wheel",
                url=f"https://t.me/{context.bot.username}?start=spin"
            )]]
        )
        await update.message.reply_html(
            "🎡 <b>Lucky Wheel</b> opens in a private chat with me — tap below 👇",
            reply_markup=keyboard
        )

async def wheel_data_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handles the data sent back from the Web App via sendData."""
    if not update.message or not update.message.web_app_data:
        return

    user_id = update.effective_user.id
    data_str = update.message.web_app_data.data

    try:
        data = json.loads(data_str)
        if data.get("action") == "spin_win":
            amount = int(data.get("amount", 0))

            if amount > 0:
                # Credit the user using the central economic wallet logic
                # We use librate_casino.wallet to ensure we use the same state instance
                success = librate_casino.wallet.adjust_user_balance(user_id, amount, game=True)

                if success:
                    # Remove the keyboard
                    await update.message.reply_html(
                        f"🎉 <b>Congratulations!</b>\n\n"
                        f"You won <b>{amount} stars</b> from the Lucky Wheel!\n"
                        f"They have been added to your balance.",
                        reply_markup=ReplyKeyboardRemove()
                    )
                else:
                    await update.message.reply_html(
                        "❌ <b>Error processing payout.</b>\n\n"
                        "The casino bankroll might be too low. Please contact an admin.",
                        reply_markup=ReplyKeyboardRemove()
                    )
        elif data.get("action") == "activate_key":
            amount = int(data.get("amount", 0))
            code = data.get("code", "UNKNOWN")
            
            if amount > 0:
                success = librate_casino.wallet.adjust_user_balance(user_id, amount, game=True)
                if success:
                    await update.message.reply_html(
                        f"✅ <b>Promo Code Activated!</b>\n\n"
                        f"You successfully claimed the code <code>{code}</code>.\n"
                        f"<b>+{amount} stars</b> have been permanently added to your wallet!",
                        reply_markup=ReplyKeyboardRemove()
                    )
                else:
                    await update.message.reply_html(
                        "❌ <b>Error processing promo code.</b>\n\n"
                        "The casino bankroll might be too low. Please contact an admin.",
                        reply_markup=ReplyKeyboardRemove()
                    )
        elif data.get("action") == "activate_key":
            amount = int(data.get("amount", 0))
            code = data.get("code", "UNKNOWN")
            
            if amount > 0:
                success = librate_casino.wallet.adjust_user_balance(user_id, amount, game=True)
                if success:
                    await update.message.reply_html(
                        f"✅ <b>Promo Code Activated!</b>\n\n"
                        f"You successfully claimed the code <code>{code}</code>.\n"
                        f"<b>+{amount} stars</b> have been permanently added to your wallet!",
                        reply_markup=ReplyKeyboardRemove()
                    )
                else:
                    await update.message.reply_html(
                        "❌ <b>Error processing promo code.</b>\n\n"
                        "The casino bankroll might be too low. Please contact an admin.",
                        reply_markup=ReplyKeyboardRemove()
                    )
    except json.JSONDecodeError:
        logger.error(f"Failed to parse web_app_data: {data_str}")
    except Exception as e:
        logger.error(f"Error in wheel_data_handler: {e}", exc_info=True)


# ── Spin-reminder broadcast (every 3 days, restart-safe) ──────────────────────
SPIN_REMINDER_TEXT = (
    "🎡 <b>Your free spin is waiting!</b> Spin the Lucky Wheel and win stars — "
    "added to your balance instantly!"
)
_BROADCAST_INTERVAL = 3 * 24 * 60 * 60          # 3 days, in seconds
_BROADCAST_LAST_KEY = "spin_broadcast_last"     # epoch seconds, persisted in DB


async def spin_reminder_tick(context: ContextTypes.DEFAULT_TYPE):
    """Ticks hourly, but only broadcasts once every 3 days (persisted across restarts)."""
    now = time.time()
    last = db._get_setting(_BROADCAST_LAST_KEY)
    if last is None:
        # First ever run: start the clock without an immediate mass-DM.
        db._set_setting(_BROADCAST_LAST_KEY, str(int(now)))
        return
    try:
        due = (now - float(last)) >= _BROADCAST_INTERVAL
    except (TypeError, ValueError):
        due = True
    if not due:
        return

    # Mark before sending so a restart mid-broadcast can't double-fire.
    db._set_setting(_BROADCAST_LAST_KEY, str(int(now)))
    await _send_spin_broadcast(context.bot)


async def _send_spin_broadcast(bot):
    """Send the spin reminder to every user; skip anyone who blocked the bot."""
    keyboard = InlineKeyboardMarkup([[InlineKeyboardButton(
        text="🎮 Spin the Wheel!",
        web_app=WebAppInfo(url=MINI_APP_URL)
    )]])
    try:
        user_ids = db.get_all_user_ids()
    except Exception as e:
        logger.error(f"spin broadcast: could not load users: {e}")
        return {"sent": 0, "blocked": 0, "failed": 0, "total": 0}

    sent = blocked = failed = 0
    for uid in user_ids:
        try:
            await bot.send_message(
                chat_id=uid,
                text=SPIN_REMINDER_TEXT,
                parse_mode="HTML",
                reply_markup=keyboard,
            )
            sent += 1
            await asyncio.sleep(0.05)        # gentle on Telegram flood limits
        except Forbidden:
            blocked += 1                      # user blocked the bot — skip silently
        except Exception:
            failed += 1
    logger.info(
        f"spin broadcast done: sent={sent} blocked={blocked} failed={failed} total={len(user_ids)}"
    )
    return {"sent": sent, "blocked": blocked, "failed": failed, "total": len(user_ids)}


async def spinblast_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Admin-only: trigger the spin-reminder broadcast immediately (testing/ops)."""
    if not update.message:
        return
    user_id = update.effective_user.id
    if not librate_casino.is_admin(user_id):
        await update.message.reply_html(
            "❌ <b>You don't have permission to use this command.</b>"
        )
        return
    await update.message.reply_html("📣 Sending the Lucky Wheel reminder to all users…")
    stats = await _send_spin_broadcast(context.bot)
    await update.message.reply_html(
        "✅ <b>Spin reminder broadcast finished.</b>\n"
        f"Total users: {stats['total']}\n"
        f"Sent: {stats['sent']}\n"
        f"Blocked (skipped): {stats['blocked']}\n"
        f"Failed: {stats['failed']}"
    )
