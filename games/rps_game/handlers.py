import random
import asyncio
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes
from telegram.constants import ParseMode

import librate_casino as lc

RPS_EMOJIS = {
    "rock": "✊",
    "paper": "🖐",
    "scissors": "✌"
}

def get_rps_bet_keyboard(balance):
    b_10 = int(balance * 0.10)
    b_25 = int(balance * 0.25)
    b_50 = int(balance * 0.50)
    b_100 = int(balance)
    
    b_10 = max(50, b_10)
    b_25 = max(50, b_25)
    b_50 = max(50, b_50)
    b_100 = max(50, b_100)

    bets = sorted(list(set([b_10, b_25, b_50, b_100])))
    
    buttons = [InlineKeyboardButton(f"⭐{b:,}", callback_data=f"rps_bet_{b}") for b in bets]
    keyboard = []
    for i in range(0, len(buttons), 2):
        keyboard.append(buttons[i:i+2])
        
    keyboard.append([InlineKeyboardButton("📝 Custom Bet", callback_data="rps_custom_bet")])
    keyboard.append([InlineKeyboardButton("🗑 Delete", callback_data="rps_cancel")])
    return InlineKeyboardMarkup(keyboard)

def get_rps_action_keyboard():
    keyboard = [
        [
            InlineKeyboardButton("✊", callback_data="rps_choice_rock"),
            InlineKeyboardButton("✌", callback_data="rps_choice_scissors"),
            InlineKeyboardButton("🖐", callback_data="rps_choice_paper")
        ]
    ]
    return InlineKeyboardMarkup(keyboard)

def get_rps_result_keyboard():
    keyboard = [
        [
            InlineKeyboardButton("🔄 Repeat", callback_data="rps_repeat"),
            InlineKeyboardButton("×2 Double", callback_data="rps_double")
        ]
    ]
    return InlineKeyboardMarkup(keyboard)

async def start_rps_game(context: ContextTypes.DEFAULT_TYPE, chat_id: int, user_id: int, bet: float, username: str, message_to_edit=None):
    # Deduct bet immediately
    lc.adjust_user_balance(user_id, -bet, game=True)
    
    text = (
        "✅ The game has started\n\n"
        f"Player 1: {username}\n"
        "Player 2: 🤖 Librate Casino\n"
        f"Bet: ⭐{bet:,.2f}\n\n"
        "<b>Select an action using the buttons</b>\n"
        "<i>If a player does not choose within 30 seconds, the bot will do it automatically.</i>"
    )
    
    markup = get_rps_action_keyboard()
    if message_to_edit:
        msg = await message_to_edit.edit_text(text=text, reply_markup=markup, parse_mode=ParseMode.HTML)
        if isinstance(msg, bool):
            msg = message_to_edit
    else:
        msg = await context.bot.send_message(chat_id=chat_id, text=text, reply_markup=markup, parse_mode=ParseMode.HTML)
        
    lc.register_menu_owner(msg, user_id)
    
    # Store session
    lc.game_sessions[user_id] = {
        "game": "rps",
        "status": "waiting",
        "bet": bet,
        "username": username,
        "start_message_id": msg.message_id
    }
    
    # Start timeout job
    job_data = {
        "user_id": user_id,
        "chat_id": chat_id,
        "message_id": msg.message_id,
        "bet": bet,
        "username": username
    }
    # Save the job reference in the session so we can cancel it if the user clicks
    job = context.job_queue.run_once(rps_timeout_job, 30.0, data=job_data, name=f"rps_timeout_{user_id}")
    lc.game_sessions[user_id]["job"] = job

@lc.handle_errors
async def rps_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    balance = lc.get_user_balance(user_id)
    username = lc.get_user_link(user_id, update.effective_user.first_name)
    
    bet_text = " ".join(context.args) if context.args else None
    
    if bet_text:
        try:
            parsed = float(bet_text)
            if parsed > 0:
                bet = parsed
                if bet < 50.0:
                    await update.message.reply_html("❌ Minimum bet is ⭐50.")
                    return
                if bet > balance:
                    await update.message.reply_html("❌ Insufficient balance!")
                    return
                await start_rps_game(context, update.message.chat_id, user_id, bet, username)
                return
        except ValueError:
            pass

    # No args or invalid args: show bet selection
    markup = get_rps_bet_keyboard(balance)
    text = (
        "✊✌🖐 RPS\n\n"
        "⬆️ Choose a bet or enter your own\n"
        "Minimum bet - ⭐50\n\n"
        f"💳 Current balance: ⭐{balance:,.2f}"
    )
    msg = await update.message.reply_html(text, reply_markup=markup)
    lc.register_menu_owner(msg, user_id)

async def rps_timeout_job(context: ContextTypes.DEFAULT_TYPE):
    job = context.job
    data = job.data
    user_id = data['user_id']
    chat_id = data['chat_id']
    bet = data['bet']
    username = data['username']
    
    # Check if session is still valid and waiting
    session = lc.game_sessions.get(user_id)
    if not session or session.get("game") != "rps" or session.get("status") != "waiting":
        return
        
    # Mark as resolved
    session["status"] = "resolved"
    start_message_id = session.get("start_message_id")
    
    # Auto pick
    user_choice = random.choice(["rock", "paper", "scissors"])
    
    await resolve_rps_game(context.bot, chat_id, user_id, bet, user_choice, username, start_message_id)

async def resolve_rps_game(bot, chat_id, user_id, bet, user_choice, username, start_message_id):
    bot_choice = random.choice(["rock", "paper", "scissors"])
    
    user_emoji = RPS_EMOJIS[user_choice]
    bot_emoji = RPS_EMOJIS[bot_choice]
    
    # Step 4 - Reveal animation (sent concurrently in reply)
    await asyncio.gather(
        bot.send_message(chat_id=chat_id, text=user_emoji, reply_to_message_id=start_message_id),
        bot.send_message(chat_id=chat_id, text=bot_emoji, reply_to_message_id=start_message_id)
    )
    
    # Evaluate win logic
    if user_choice == bot_choice:
        result = "draw"
    elif (user_choice == "rock" and bot_choice == "scissors") or \
         (user_choice == "scissors" and bot_choice == "paper") or \
         (user_choice == "paper" and bot_choice == "rock"):
        result = "win"
    else:
        result = "loss"
        
    # Payouts
    if result == "win":
        winnings = bet * 2
        lc.adjust_user_balance(user_id, winnings, game=True)
        lc.update_game_stats(user_id, 'rps', bet, winnings, won=True)
        msg_text = (
            "✅ The game has ended\n\n"
            f"👑 Winner: {username} - {user_emoji}\n"
            f"👎 Loser: 🤖 Librate Casino - {bot_emoji}\n"
            f"Winnings - ⭐{winnings:,.2f}"
        )
    elif result == "draw":
        refund_amount = bet * 0.90 # 10% draw fee
        lc.adjust_user_balance(user_id, refund_amount, game=True)
        lc.update_game_stats(user_id, 'rps', bet, refund_amount, won=False)
        msg_text = (
            "✅ The game has ended\n\n"
            "🤝 Draw\n\n"
            f"Player: {user_emoji}\n"
            f"Bot: {bot_emoji}\n"
            f"Refund - ⭐{refund_amount:,.2f}"
        )
    else:
        lc.update_game_stats(user_id, 'rps', bet, 0, won=False)
        msg_text = (
            "✅ The game has ended\n\n"
            f"👑 Winner: 🤖 Librate Casino - {bot_emoji}\n"
            f"👎 Loser: {username} - {user_emoji}\n"
            f"Winnings - ⭐{bet * 2:,.2f}"
        )
        
    # Clean up session but keep bet amount for repeat/double
    lc.game_sessions[user_id]["status"] = "finished"
        
    markup = get_rps_result_keyboard()
    new_msg = await bot.send_message(chat_id=chat_id, text=msg_text, reply_markup=markup, parse_mode=ParseMode.HTML, reply_to_message_id=start_message_id)
    lc.register_menu_owner(new_msg, user_id)

async def handle_rps_action(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    user_id = update.effective_user.id
    username = lc.get_user_link(user_id, update.effective_user.first_name)
    
    key = (query.message.chat_id, query.message.message_id)
    if key not in lc.menu_owners or lc.menu_owners[key] != user_id:
        await query.answer("❌ This is not your menu!", show_alert=True)
        return
        
    data = query.data
    
    if data == "rps_cancel":
        await query.message.delete()
        if user_id in lc.game_sessions and lc.game_sessions[user_id].get("game") == "rps":
            del lc.game_sessions[user_id]
        return
        
    if data == "rps_custom_bet":
        await query.answer("Use /rps <amount> to set a custom bet.", show_alert=True)
        return
        
    if data.startswith("rps_bet_"):
        try:
            bet = float(data.split("_")[-1])
        except ValueError:
            return
            
        balance = lc.get_user_balance(user_id)
        if bet < 50.0:
            await query.answer("❌ Minimum bet is ⭐50.", show_alert=True)
            return
        if bet > balance:
            await query.answer("❌ Insufficient balance!", show_alert=True)
            return
            
        await start_rps_game(context, query.message.chat_id, user_id, bet, username, message_to_edit=query.message)
        return
        
    session = lc.game_sessions.get(user_id)
    if not session or session.get("game") != "rps":
        await query.answer("❌ Session expired or game changed.", show_alert=True)
        return
        
    if data.startswith("rps_choice_"):
        if session.get("status") != "waiting":
            await query.answer("❌ Game already resolved.", show_alert=True)
            return
            
        choice = data.split("_")[-1]
        
        # Mark as resolved to prevent duplicate clicks
        session["status"] = "resolved"
        
        # Cancel the timeout job if it exists
        job = session.get("job")
        if job:
            job.schedule_removal()
            
        # Remove buttons from the message
        try:
            await query.edit_message_reply_markup(reply_markup=None)
        except Exception:
            pass
            
        start_message_id = session.get("start_message_id")
        await resolve_rps_game(context.bot, query.message.chat_id, user_id, session["bet"], choice, username, start_message_id)
        return
        
    if data == "rps_repeat":
        bet = session.get("bet", 50.0)
        balance = lc.get_user_balance(user_id)
        if bet > balance:
            await query.answer("❌ Insufficient balance!", show_alert=True)
            return
            
        # Remove buttons from old message
        try:
            await query.edit_message_reply_markup(reply_markup=None)
        except Exception:
            pass
            
        await start_rps_game(context, query.message.chat_id, user_id, bet, username)
        return
        
    if data == "rps_double":
        bet = session.get("bet", 50.0) * 2
        balance = lc.get_user_balance(user_id)
        if bet > balance:
            await query.answer("❌ Insufficient balance!", show_alert=True)
            return
            
        # Remove buttons from old message
        try:
            await query.edit_message_reply_markup(reply_markup=None)
        except Exception:
            pass
            
        await start_rps_game(context, query.message.chat_id, user_id, bet, username)
        return
