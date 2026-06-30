# -*- coding: utf-8 -*-
"""User-facing core commands: /play (game menu), /balance (+/bal),
/deposit (+/depo), /custom (custom deposit amount).

Lifted verbatim except the bridge for STARS_TO_USD (refreshed at runtime by
/balance), accessed via ``lc.*``. Re-imported into librate_casino so command
registration resolves unchanged.
"""

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, LabeledPrice
from telegram.ext import ContextTypes

import librate_casino as lc
from librate_casino import (
    PROVIDER_TOKEN, t, translate_text, handle_errors,
    get_user_balance, get_or_create_profile, get_ton_price_usd,
    register_menu_owner, send_bot_reply_html,
)


@handle_errors
async def play_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    get_or_create_profile(user_id, update.effective_user.username or update.effective_user.first_name)
    
    keyboard = [
        [
            InlineKeyboardButton(t("game_dice", user_id=user_id), callback_data="play_game_dice"),
            InlineKeyboardButton(t("game_bowling", user_id=user_id), callback_data="play_game_bowl"),
        ],
        [
            InlineKeyboardButton(t("game_darts", user_id=user_id), callback_data="play_game_dart"),
            InlineKeyboardButton(t("game_football", user_id=user_id), callback_data="play_game_football"),
        ],
        [
            InlineKeyboardButton(t("game_basketball", user_id=user_id), callback_data="play_game_basket"),
            InlineKeyboardButton(t("game_coinflip", user_id=user_id), callback_data="play_game_coinflip"),
        ]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    play_text = t("play_text", user_id=user_id)
    sent = await send_bot_reply_html(
        update.message, play_text, message_key="play",
        reply_markup=reply_markup, chat_id=update.effective_chat.id
    )
    register_menu_owner(sent, user_id)

@handle_errors
async def balance_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    balance = get_user_balance(user_id)
    
    ton_price = await get_ton_price_usd()
    if ton_price:
        lc.STARS_TO_USD = ton_price / 200
        
    usd_value = balance * lc.STARS_TO_USD
    
    text = f"Your balance: ⭐ <b>{int(balance)}</b> (<b>${usd_value:.2f}</b>)"
    
    keyboard = [
        [
            InlineKeyboardButton(t("btn_deposit_inline", user_id=user_id), callback_data="balance_deposit"),
            InlineKeyboardButton(t("btn_withdraw_inline", user_id=user_id), url=f"https://t.me/{context.bot.username}?start=withdraw"),
        ]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await update.message.reply_html(text, reply_markup=reply_markup)

@handle_errors
async def deposit_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    custom_emoji = "6111820298514864751"
    keyboard = [
        [
            InlineKeyboardButton("10", callback_data="deposit_10", icon_custom_emoji_id=custom_emoji),
            InlineKeyboardButton("25", callback_data="deposit_25", icon_custom_emoji_id=custom_emoji),
        ],
        [
            InlineKeyboardButton("50", callback_data="deposit_50", icon_custom_emoji_id=custom_emoji),
            InlineKeyboardButton("100", callback_data="deposit_100", icon_custom_emoji_id=custom_emoji),
        ],
        [
            InlineKeyboardButton("250", callback_data="deposit_250", icon_custom_emoji_id=custom_emoji),
            InlineKeyboardButton("500", callback_data="deposit_500", icon_custom_emoji_id=custom_emoji),
        ],                [
                    InlineKeyboardButton(t("custom_amount_button", user_id=user_id), callback_data="deposit_custom"),
                ],
        [
            InlineKeyboardButton(t("crypto_deposit_button", user_id=user_id), callback_data="crypto_deposit"),
        ]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    sent = await send_bot_reply_html(
        update.message, t("select_deposit", user_id=user_id), message_key="deposit",
        reply_markup=reply_markup, chat_id=update.effective_chat.id
    )
    register_menu_owner(sent, update.effective_user.id)

@handle_errors
async def custom_deposit(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if not context.args or len(context.args) == 0:
        await update.message.reply_html(
            "💳 <b>Custom Deposit</b>\n\n"
            "Usage: /custom <amount>\n"
            "Example: /custom 150\n\n"
            "Minimum: 1 ⭐\n"
            "Maximum: 10000 ⭐"
        )
        return

    try:
        amount = int(context.args[0])

        if amount < 1:
            await update.message.reply_html(translate_text("❌ Minimum deposit is 1 ⭐", user_id=user_id))
            return

        if amount > 10000:
            await update.message.reply_html(translate_text("❌ Maximum deposit is 10000 ⭐", user_id=user_id))
            return
        
        title = f"Deposit {amount} Stars"
        description = f"Add {amount} ⭐ to your game balance"
        payload = f"deposit_{amount}_{update.effective_user.id}"
        prices = [LabeledPrice("Stars", amount)]
        
        await update.message.reply_invoice(
            title=title,
            description=description,
            payload=payload,
            provider_token=PROVIDER_TOKEN,
            currency="XTR",
            prices=prices
        )
    except ValueError:
        await update.message.reply_html(translate_text("❌ Invalid amount! Please enter a number.", user_id=user_id))

@handle_errors
async def withdraw_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    
    if update.effective_chat.type != "private":
        keyboard = [[InlineKeyboardButton("Withdraw", url=f"https://t.me/{context.bot.username}?start=withdraw")]]
        await update.message.reply_html("⚠️ <b>Withdrawals can only be made in private messages.</b>\nClick below to open the bot.", reply_markup=InlineKeyboardMarkup(keyboard))
        return
        
    get_or_create_profile(user_id, update.effective_user.username or update.effective_user.first_name)
    
    ton_price = await get_ton_price_usd()
    stars_to_usd = lc.STARS_TO_USD
    ton_amount = stars_to_usd / ton_price if ton_price and ton_price > 0 else 0

    text = (
        "✅ <b>Welcome to Stars Withdrawal!</b>\n\n"
        "<b>Withdraw:</b>\n"
        f"1 ⭐ = ${stars_to_usd:.4f} = {ton_amount:.8f} Gram (prev. toncoin)\n\n"
        f"<b>Minimum withdrawal: {lc.MIN_WITHDRAWAL} ⭐</b>\n\n"
        "<blockquote expandable>ℹ️ 🛈 <b>Good to know:</b>\n"
        "• When you exchange stars through a channel or bot, Telegram keeps a 15% fee and applies a 21-day hold.\n"
        "• We send Gram (prev. toncoin) immediately—factoring in this fee and a small service premium.</blockquote>"
    )

    keyboard = [
        [
            InlineKeyboardButton("⭐ Stars", callback_data="wd_select_stars"),
        ]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)

    if lc.withdraw_video_file_id:
        try:
            sent = await update.message.reply_animation(
                animation=lc.withdraw_video_file_id,
                caption=text,
                parse_mode="HTML",
                reply_markup=reply_markup
            )
            register_menu_owner(sent, user_id)
            return
        except Exception:
            pass

    sent = await send_bot_reply_html(
        update.message, text, message_key="withdraw",
        reply_markup=reply_markup, chat_id=update.effective_chat.id
    )
    register_menu_owner(sent, user_id)

@handle_errors
async def withdraw_stars_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    
    if update.effective_chat.type != "private":
        keyboard = [[InlineKeyboardButton("Withdraw", url=f"https://t.me/{context.bot.username}?start=withdraw")]]
        await update.message.reply_html("⚠️ <b>Withdrawals can only be made in private messages.</b>\nClick below to open the bot.", reply_markup=InlineKeyboardMarkup(keyboard))
        return
        
    if not context.args or len(context.args) == 0:
        await update.message.reply_html("ℹ️ <b>Usage:</b> <code>/withdraw_stars &lt;amount&gt;</code>")
        return
        
    try:
        amount = int(context.args[0])
    except ValueError:
        await update.message.reply_html("❌ Invalid amount.")
        return

    if amount < lc.MIN_WITHDRAWAL:
        await update.message.reply_html(f"❌ Minimum withdrawal is {lc.MIN_WITHDRAWAL} ⭐")
        return

    balance = get_user_balance(user_id)
    if balance < amount:
        await update.message.reply_html("❌ Insufficient balance.")
        return

    if not lc.adjust_user_balance(user_id, -amount):
        await update.message.reply_html("🔧 Casino maintenance. Please try again shortly.")
        return

    lc.db.create_withdrawal(user_id, float(amount), "stars", "bot_stars")
    await update.message.reply_html(f"✅ <b>Withdrawal Requested!</b>\n\nAmount: {amount} ⭐\nCurrency: Telegram Stars\n\nYour request is now pending admin approval.")

@handle_errors
async def withdraw_ton_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    
    if update.effective_chat.type != "private":
        keyboard = [[InlineKeyboardButton("Withdraw", url=f"https://t.me/{context.bot.username}?start=withdraw")]]
        await update.message.reply_html("⚠️ <b>Withdrawals can only be made in private messages.</b>\nClick below to open the bot.", reply_markup=InlineKeyboardMarkup(keyboard))
        return
        
    if not context.args or len(context.args) < 2:
        await update.message.reply_html("ℹ️ <b>Usage:</b> <code>/withdraw_ton &lt;amount&gt; &lt;ton_address&gt;</code>")
        return
        
    try:
        amount = int(context.args[0])
    except ValueError:
        await update.message.reply_html("❌ Invalid amount.")
        return

    address = context.args[1]

    if amount < lc.MIN_WITHDRAWAL:
        await update.message.reply_html(f"❌ Minimum withdrawal is {lc.MIN_WITHDRAWAL} ⭐")
        return

    balance = get_user_balance(user_id)
    if balance < amount:
        await update.message.reply_html("❌ Insufficient balance.")
        return

    if not lc.adjust_user_balance(user_id, -amount):
        await update.message.reply_html("🔧 Casino maintenance. Please try again shortly.")
        return

    lc.db.create_withdrawal(user_id, float(amount), "ton", address)
    await update.message.reply_html(f"✅ <b>Withdrawal Requested!</b>\n\nAmount: {amount} ⭐\nCurrency: Gram (prev. toncoin)\nDestination: <code>{address}</code>\n\nYour request is now pending admin approval.")
