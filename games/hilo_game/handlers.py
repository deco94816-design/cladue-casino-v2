import logging
import asyncio
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes
from telegram.constants import ParseMode

logger = logging.getLogger(__name__)

from optimus.games.hilo_engine import hilo_generate_table_image, get_hilo_multiplier
from optimus.games.blackjack_engine import bj_create_deck, bj_card_points

import librate_casino as lc

def get_hilo_bet_keyboard(balance_stars):
    b_10 = int(balance_stars * 0.10)
    b_25 = int(balance_stars * 0.25)
    b_50 = int(balance_stars * 0.50)
    b_100 = int(balance_stars)
    
    if b_10 < 10: b_10 = 10
    if b_25 < 10: b_25 = 10
    if b_50 < 10: b_50 = 10
    if b_100 < 10: b_100 = 10

    bets = sorted(list(set([b_10, b_25, b_50, b_100])))
    
    buttons = [InlineKeyboardButton(f"{b:,} ⭐", callback_data=f"hilo_bet_{b}") for b in bets]
    keyboard = []
    for i in range(0, len(buttons), 2):
        keyboard.append(buttons[i:i+2])
        
    return InlineKeyboardMarkup(keyboard)

def get_hilo_action_keyboard():
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("⬆ Higher", callback_data="hilo_higher"),
            InlineKeyboardButton("⬇ Lower", callback_data="hilo_lower")
        ]
    ])

def get_hilo_win_keyboard():
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("⬆ Continue", callback_data="hilo_continue"),
            InlineKeyboardButton("💰 Cash Out", callback_data="hilo_cashout")
        ]
    ])

def get_hilo_loss_keyboard():
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("🔄 Repeat", callback_data="hilo_repeat"),
            InlineKeyboardButton("🪙 Change Bet", callback_data="hilo_change_bet")
        ]
    ])

@lc.handle_errors
async def hilo_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if lc.is_banned(user_id):
        return
        
    balance = lc.get_user_balance(user_id)
    username = lc.get_user_link(user_id, update.effective_user.first_name)
    
    bet_text = " ".join(context.args) if context.args else None
    
    if bet_text:
        try:
            parsed = float(bet_text)
            if parsed > 0:
                bet = parsed
                if bet < 10.0:
                    await update.message.reply_html("❌ Minimum bet is ⭐10.")
                    return
                if bet > balance:
                    await update.message.reply_html("❌ Insufficient balance!")
                    return
                await start_hilo_game(context, update.message.chat_id, user_id, bet)
                return
        except ValueError:
            pass

    markup = get_hilo_bet_keyboard(balance)
    text = (
        "🃏 <b>HI-LO</b>\n\n"
        "⬆️ Choose a bet\n"
        "Minimum bet - ⭐10\n\n"
        f"💳 Current balance: ⭐{balance:,.2f}"
    )
    msg = await update.message.reply_html(text, reply_markup=markup)
    lc.register_menu_owner(msg, user_id)

async def start_hilo_game(context, chat_id, user_id, bet, message_to_edit=None):
    deck = bj_create_deck()
    card = deck.pop()
    
    lc.game_sessions[user_id] = {
        "game": "hilo",
        "bet": bet,
        "deck": deck,
        "current_card": card,
        "previous_card": None,
        "streak": 0,
        "multiplier": get_hilo_multiplier(0)
    }
    
    # Deduct bet immediately
    lc.adjust_user_balance(user_id, -bet, game=True)
    
    await send_hilo_table(context, user_id, chat_id, status="playing", message_to_edit=message_to_edit)

async def send_hilo_table(context, user_id, chat_id, status="playing", message_to_edit=None, new_card=None):
    session = lc.game_sessions.get(user_id)
    if not session or session.get("game") != "hilo":
        return
        
    bet = session["bet"]
    multiplier = session["multiplier"]
    potential_win = bet * multiplier
    
    if status == "playing":
        markup = get_hilo_action_keyboard()
    elif status == "win":
        markup = get_hilo_win_keyboard()
    else:
        markup = get_hilo_loss_keyboard()
        
    img = hilo_generate_table_image(
        current_card=session["current_card"], 
        next_card=new_card, 
        prev_card=session.get("previous_card"),
        status=status, 
        multiplier=multiplier, 
        potential_win=potential_win,
        streak=session.get("streak", 0),
        is_turn_one=session.get("previous_card") is None
    )
    
    bet = session["bet"]
    
    if status == "loss":
        balance = lc.get_user_balance(user_id)
        coin_emoji = '⭐'
        trophy_emoji = '<tg-emoji emoji-id="5422894210689219626">🏆</tg-emoji>'
        wallet_emoji = '<tg-emoji emoji-id="6113927924866358642">👛</tg-emoji>'
        caption = (
            f"💵 Bet: {bet:,.0f}{coin_emoji}\n"
            f"{trophy_emoji} Winnings: 0.00{coin_emoji}\n"
            f"{wallet_emoji} Balance: {balance:,.0f}{coin_emoji}"
        )
    else:
        caption = f"💵 Bet: {bet:,.0f}⭐\n💠 Multiplier: {multiplier:.2f}x"
    
    if message_to_edit:
        try:
            from telegram import InputMediaPhoto
            # Copy image bytes so we can reuse if edit fails
            img_bytes = img.getvalue()
            import io
            new_img = io.BytesIO(img_bytes)
            new_img.name = "hilo.png"
            media = InputMediaPhoto(media=new_img, caption=caption, parse_mode=ParseMode.HTML)
            msg = await context.bot.edit_message_media(
                chat_id=chat_id, 
                message_id=message_to_edit.message_id, 
                media=media, 
                reply_markup=markup
            )
            return msg
        except Exception as e:
            logger.error(f"HiLo edit failed: {e}")
            import io
            img = io.BytesIO(img_bytes)
            img.name = "hilo.png"
            
    # Send new message
    msg = await context.bot.send_photo(
        chat_id=chat_id, 
        photo=img, 
        caption=caption,
        parse_mode=ParseMode.HTML,
        reply_markup=markup
    )
    lc.register_menu_owner(msg, user_id)
    return msg

async def handle_hilo_action(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    user_id = update.effective_user.id
    
    key = (query.message.chat_id, query.message.message_id)
    if key not in lc.menu_owners or lc.menu_owners[key] != user_id:
        await query.answer("❌ This is not your menu!", show_alert=True)
        return
        
    data = query.data
    
    if data.startswith("hilo_bet_"):
        try:
            bet = float(data.split("_")[-1])
        except ValueError:
            return
            
        balance = lc.get_user_balance(user_id)
        if bet < 10.0:
            await query.answer("❌ Minimum bet is ⭐10.", show_alert=True)
            return
        if bet > balance:
            await query.answer("❌ Insufficient balance!", show_alert=True)
            return
            
        # Delete bet menu
        try:
            await query.message.delete()
        except Exception:
            pass
            
        await start_hilo_game(context, query.message.chat_id, user_id, bet)
        return
        
    if data == "hilo_change_bet":
        balance = lc.get_user_balance(user_id)
        markup = get_hilo_bet_keyboard(balance)
        text = (
            "🃏 <b>HI-LO</b>\n\n"
            "⬆️ Choose a bet\n"
            "Minimum bet - ⭐10\n\n"
            f"💳 Current balance: ⭐{balance:,.2f}"
        )
        try:
            await query.message.delete()
        except Exception:
            pass
        msg = await context.bot.send_message(chat_id=query.message.chat_id, text=text, parse_mode=ParseMode.HTML, reply_markup=markup)
        lc.register_menu_owner(msg, user_id)
        return
        
    session = lc.game_sessions.get(user_id)
    if not session or session.get("game") != "hilo":
        await query.answer("❌ Session expired or game changed.", show_alert=True)
        return
        
    if data == "hilo_repeat":
        bet = session["bet"]
        balance = lc.get_user_balance(user_id)
        if bet > balance:
            await query.answer("❌ Insufficient balance for replay!", show_alert=True)
            return
            
        # Try to delete the old result message before starting a new one
        try:
            await query.message.delete()
        except Exception:
            pass
            
        await start_hilo_game(context, query.message.chat_id, user_id, bet)
        return
        
    if data == "hilo_cashout":
        if session.get("processing"):
            await query.answer()
            return
        if session.get("game_over"):
            await query.answer("Game already finished.")
            return
        session["processing"] = True
        try:
            bet = session["bet"]
            win_amount = bet * session["multiplier"]
            lc.adjust_user_balance(user_id, win_amount, game=True)
            lc.update_game_stats(user_id, 'hilo', bet, win_amount, won=True)
            
            balance = lc.get_user_balance(user_id)
            
            # Don't show pop up alert on winning
            await query.answer()
            
            session["game_over"] = True
            
            coin_emoji = '⭐'
            trophy_emoji = '<tg-emoji emoji-id="5422894210689219626">🏆</tg-emoji>'
            wallet_emoji = '<tg-emoji emoji-id="6113927924866358642">👛</tg-emoji>'
            
            new_caption = (
                f"💵 Bet: {bet:,.0f}{coin_emoji}\n"
                f"{trophy_emoji} Winnings: {win_amount:,.2f}{coin_emoji}\n"
                f"{wallet_emoji} Balance: {balance:,.0f}{coin_emoji}"
            )
            
            markup = get_hilo_loss_keyboard()
            
            try:
                await query.edit_message_caption(caption=new_caption, reply_markup=markup, parse_mode=ParseMode.HTML)
            except Exception:
                try:
                    await query.edit_message_reply_markup(reply_markup=markup)
                except Exception:
                    pass
        finally:
            session["processing"] = False
        return
        
    if data in ["hilo_continue", "hilo_higher", "hilo_lower"]:
        if session.get("processing"):
            await query.answer()
            return
        if session.get("game_over"):
            await query.answer("Game already finished.")
            return
        session["processing"] = True
        await query.answer()

    if data == "hilo_continue":
        try:
            session["previous_card"] = session["current_card"]
            session["current_card"] = session["new_card"]
            del session["new_card"]
            await send_hilo_table(context, user_id, query.message.chat_id, status="playing", message_to_edit=query.message)
        finally:
            session["processing"] = False
        return
        
    if data in ["hilo_higher", "hilo_lower"]:
        try:
            deck = session["deck"]
            if len(deck) < 5:
                # Reshuffle if deck runs low
                deck = bj_create_deck()
                session["deck"] = deck
                
            new_card = deck.pop()
            session["new_card"] = new_card
            
            prev_val = bj_card_points(session["current_card"]["value"])
            new_val = bj_card_points(new_card["value"])
            
            won = False
            if data == "hilo_higher" and new_val > prev_val:
                won = True
            elif data == "hilo_lower" and new_val < prev_val:
                won = True
                
            if won:
                session["streak"] += 1
                session["multiplier"] = get_hilo_multiplier(session["streak"])
                await send_hilo_table(context, user_id, query.message.chat_id, status="win", message_to_edit=query.message, new_card=new_card)
            else:
                session["game_over"] = True
                lc.update_game_stats(user_id, 'hilo', session["bet"], 0, won=False)
                await send_hilo_table(context, user_id, query.message.chat_id, status="loss", message_to_edit=query.message, new_card=new_card)
        finally:
            session["processing"] = False

