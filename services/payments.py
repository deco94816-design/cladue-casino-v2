# -*- coding: utf-8 -*-
"""Telegram Stars payment flow: send_invoice -> precheckout_callback ->
successful_payment (credits deposits / routes gift payments).

Lifted verbatim; no module globals rebound. Re-imported into librate_casino so
the PreCheckoutQuery/SuccessfulPayment handler registration and button_callback's
send_invoice call resolve unchanged.
"""

from telegram import Update, LabeledPrice
from telegram.ext import ContextTypes
from telegram.constants import ParseMode

from librate_casino import (
    PROVIDER_TOKEN,
    adjust_user_balance,
    get_user_balance,
    handle_errors,
    is_admin,
    is_frozen,
    logger,
    process_gift_after_payment,
)


async def send_invoice(query, amount):
    title = f"Deposit {amount} Stars"
    description = f"Add {amount} ⭐ to your game balance"
    payload = f"deposit_{amount}_{query.from_user.id}"
    prices = [LabeledPrice("Stars", amount)]

    try:
        await query.message.reply_invoice(
            title=title,
            description=description,
            payload=payload,
            provider_token=PROVIDER_TOKEN,
            currency="XTR",
            prices=prices
        )
        await query.edit_message_text(
            f"💳 Invoice for <b>{amount} ⭐</b> sent!\n"
            f"Complete the payment to add Stars to your balance.",
            parse_mode=ParseMode.HTML
        )
    except Exception:
        try:
            await query.answer(
                "ℹ️ Our servers are refreshing this table. Please try again shortly.",
                show_alert=True
            )
        except Exception:
            pass

@handle_errors
async def precheckout_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.pre_checkout_query
    precheckout_user_id = query.from_user.id
    if is_frozen(precheckout_user_id) and not is_admin(precheckout_user_id):
        await query.answer(ok=False, error_message="Your account is frozen. Contact an admin.")
        return
    await query.answer(ok=True)

@handle_errors
async def successful_payment(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    payment = update.message.successful_payment

    amount = payment.total_amount
    payload = payment.invoice_payload

    # Check if this is a gift payment
    if payload and payload.startswith('gift_payment_'):
        # This is a gift payment - process gift automatically
        logger.info(f"Admin {user_id}: Gift payment received, processing gift automatically")
        await process_gift_after_payment(update, context)
        return

    # Block frozen users from depositing (payment already went through precheckout, but just in case)
    if is_frozen(user_id) and not is_admin(user_id):
        await update.message.reply_html(
            "🧊 <b>Your account is frozen.</b>\n\n"
            "Payment received but your account is frozen. Contact an admin to resolve."
        )
        # Still credit the balance since payment already processed by Telegram
        adjust_user_balance(user_id, amount)
        return

    # Regular deposit payment
    adjust_user_balance(user_id, amount)
    balance = get_user_balance(user_id)
    
    import random
    effect_ids = [
        "5046509860389126442",  # 🎉 Party Popper
        "5104841245755180586",  # ✨ Sparkles
        "5107584321108051014",  # 🔥 Fire
    ]
    await update.message.reply_html(
        f"✅ <b>Payment successful!</b>\n\n"
        f"💰 Added: <b>{amount} ⭐</b>\n"
        f"💳 New balance: <b>{balance:,} ⭐</b>",
        message_effect_id=random.choice(effect_ids)
    )
