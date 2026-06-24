import asyncio
import random
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.constants import ParseMode
from telegram.ext import ContextTypes

import librate_casino as lc

MULTIPLIERS = {
    2: {"emoji": "🌸", "target": 47.50},
    3: {"emoji": "💸", "target": 31.00},
    4: {"emoji": "✨", "target": 23.00},
    5: {"emoji": "⚡", "target": 18.50},
    10: {"emoji": "🔥", "target": 9.00},
    30: {"emoji": "🚀", "target": 3.00},
    50: {"emoji": "🌌", "target": 1.80},
    100: {"emoji": "💎", "target": 0.90}
}

def get_emoji_keyboard(selected_mult=2):
    keyboard = []
    
    # Row 1
    row1 = []
    for mult in [2, 3, 4, 5]:
        emoji = MULTIPLIERS[mult]["emoji"]
        text = f"{mult}x {emoji}"
        if mult == selected_mult:
            text = f"• {text} •"
        row1.append(InlineKeyboardButton(text, callback_data=f"emoji_game_mult_{mult}"))
    keyboard.append(row1)

    # Row 2
    row2 = []
    for mult in [10, 30, 50, 100]:
        emoji = MULTIPLIERS[mult]["emoji"]
        text = f"{mult}x {emoji}"
        if mult == selected_mult:
            text = f"• {text} •"
        row2.append(InlineKeyboardButton(text, callback_data=f"emoji_game_mult_{mult}"))
    keyboard.append(row2)

    # Controls
    keyboard.append([InlineKeyboardButton("🎮 Play", callback_data="emoji_game_play")])
    keyboard.append([InlineKeyboardButton("📝 Change Bet", callback_data="emoji_game_change_bet")])
    keyboard.append([InlineKeyboardButton("🗑 Delete", callback_data="emoji_game_cancel")])
    
    return InlineKeyboardMarkup(keyboard)

def get_emoji_bet_keyboard(balance):
    b_10 = int(balance * 0.10)
    b_25 = int(balance * 0.25)
    b_50 = int(balance * 0.50)
    b_100 = int(balance)
    
    if b_10 < 1: b_10 = 1
    if b_25 < 1: b_25 = 1
    if b_50 < 1: b_50 = 1
    if b_100 < 1: b_100 = 1

    bets = sorted(list(set([b_10, b_25, b_50, b_100])))
    
    buttons = [InlineKeyboardButton(f"{b:,} ⭐", callback_data=f"emoji_game_setbet_{b}") for b in bets]
    keyboard = []
    for i in range(0, len(buttons), 2):
        keyboard.append(buttons[i:i+2])
        
    keyboard.append([InlineKeyboardButton("🗑 Delete", callback_data="emoji_game_cancel")])
    return InlineKeyboardMarkup(keyboard)

def get_emoji_panel_text(balance, bet):
    return (
        "🌸 Emoji Bet\n\n"
        f"💰 Current Balance: ⭐{balance:,.2f}\n"
        f"🎲 Current Bet: ⭐{bet:,.2f}\n\n"
        "Choose a multiplier:"
    )

@lc.handle_errors
async def emoji_game_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    balance = lc.get_user_balance(user_id)
    
    bet_text = " ".join(context.args) if context.args else None
    
    if bet_text:
        try:
            parsed = float(bet_text)
            if parsed > 0:
                bet = parsed
                if bet < 1.0: bet = 1.0
                if bet > balance:
                    await update.message.reply_html("❌ Insufficient balance!")
                    return
                lc.game_sessions[user_id] = {"game": "emoji", "bet": bet, "multiplier": 2}
                text = get_emoji_panel_text(balance, bet)
                markup = get_emoji_keyboard(2)
                msg = await update.message.reply_html(text, reply_markup=markup)
                lc.register_menu_owner(msg, user_id)
                return
        except ValueError:
            pass

    # No args or invalid args: show bet selection
    lc.game_sessions[user_id] = {"game": "emoji", "bet": 1.0, "multiplier": 2}
    markup = get_emoji_bet_keyboard(balance)
    text = f"🌸 <b>Emoji Game</b>\n\n💰 Current balance: {balance:,.2f} ⭐\n\nSelect your bet amount:"
    msg = await update.message.reply_html(text, reply_markup=markup)
    lc.register_menu_owner(msg, user_id)

async def handle_emoji_action(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    user_id = update.effective_user.id
    
    key = (query.message.chat_id, query.message.message_id)
    if key not in lc.menu_owners or lc.menu_owners[key] != user_id:
        await query.answer("❌ This is not your menu!", show_alert=True)
        return
        
    session = lc.game_sessions.get(user_id)
    if not session or session.get("game") != "emoji":
        await query.answer("❌ Session expired or game changed.", show_alert=True)
        return
        
    data = query.data
    
    if data == "emoji_game_cancel":
        await query.message.delete()
        if user_id in lc.game_sessions and lc.game_sessions[user_id].get("game") == "emoji":
            del lc.game_sessions[user_id]
        return
        
    if data.startswith("emoji_game_setbet_"):
        try:
            bet = float(data.split("_")[-1])
        except ValueError:
            return
            
        balance = lc.get_user_balance(user_id)
        if bet > balance:
            await query.answer("❌ Insufficient balance!", show_alert=True)
            return
            
        session["bet"] = bet
        text = get_emoji_panel_text(balance, session["bet"])
        markup = get_emoji_keyboard(session["multiplier"])
        await query.edit_message_text(text, reply_markup=markup, parse_mode=ParseMode.HTML)
        return
        
    if data == "emoji_game_change_bet":
        balance = lc.get_user_balance(user_id)
        markup = get_emoji_bet_keyboard(balance)
        text = f"🌸 <b>Emoji Game</b>\n\n💰 Current balance: {balance:,.2f} ⭐\n\nSelect your bet amount:"
        await query.edit_message_text(text, reply_markup=markup, parse_mode=ParseMode.HTML)
        return
        
    if data.startswith("emoji_game_mult_"):
        mult = int(data.split("_")[-1])
        if session.get("multiplier") == mult:
            await query.answer()
            return
            
        session["multiplier"] = mult
        balance = lc.get_user_balance(user_id)
        
        text = get_emoji_panel_text(balance, session["bet"])
        markup = get_emoji_keyboard(mult)
        
        await query.edit_message_text(text, reply_markup=markup, parse_mode=ParseMode.HTML)
        return
        
    if data == "emoji_game_play":
        bet = session["bet"]
        mult = session["multiplier"]
        emoji = MULTIPLIERS[mult]["emoji"]
        target = MULTIPLIERS[mult]["target"]
        
        balance = lc.get_user_balance(user_id)
        if balance < bet:
            await query.answer("❌ Insufficient balance!", show_alert=True)
            return
            
        lc.adjust_user_balance(user_id, -bet, game=True)
        
        # Delete the old game panel so it doesn't clutter the chat
        try:
            await query.message.delete()
        except Exception:
            pass
            
        # Send the selected emoji as a brand new message
        await context.bot.send_message(chat_id=query.message.chat_id, text=emoji, parse_mode=ParseMode.HTML)
        
        # Add a slight delay for dramatic effect
        await asyncio.sleep(1.0)
        
        # Generate result
        result = round(random.uniform(0, 100), 2)
        won = result < target
        winnings = bet * mult if won else 0
        
        if won:
            lc.adjust_user_balance(user_id, winnings, game=True)
            lc.update_game_stats(user_id, 'emoji', bet, winnings, won=True)
            new_bal = lc.get_user_balance(user_id)
            msg_status = (
                "✅ Game finished\n\n"
                f"🎫 Number rolled: {result:.2f}\n"
                f"🏆 Winnings: {winnings:,.2f} ⭐"
            )
        else:
            lc.update_game_stats(user_id, 'emoji', bet, 0, won=False)
            new_bal = lc.get_user_balance(user_id)
            msg_status = (
                "❌ Game finished\n\n"
                f"🎫 Number rolled: {result:.2f}\n"
                f"💸 Lost: {bet:,.2f} ⭐"
            )
            
        msg_details = (
            f"Emoji: {emoji}\n"
            f"💱 Multiplier ×{mult}\n"
            f"💲 Current bet: {bet:,.2f} ⭐\n\n"
            f"🪙 Current balance {new_bal:,.2f} ⭐"
        )
            
        markup = get_emoji_keyboard(mult)
        
        # Send status
        await context.bot.send_message(
            chat_id=query.message.chat_id,
            text=msg_status,
            parse_mode=ParseMode.HTML
        )
        
        # Send details with keyboard
        new_msg = await context.bot.send_message(
            chat_id=query.message.chat_id,
            text=msg_details,
            reply_markup=markup,
            parse_mode=ParseMode.HTML
        )
        # Register the newly sent result message so its buttons work
        lc.register_menu_owner(new_msg, user_id)
        
        return