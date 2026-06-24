# -*- coding: utf-8 -*-
"""Mines callback handlers (grid/mines/tile-click/cashout/newgame).

Lifted verbatim from button_callback. Shared, non-rebound helpers and the
mines_games store are imported from librate_casino; the MinesGame engine lives
in games.mines.engine. The dispatcher delegates here for any "mines_"/"mine_click_"
callback (same control-flow position as before).
"""

from datetime import datetime

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes
from telegram.constants import ParseMode

from librate_casino import (
    t, get_user_balance, mines_games, update_game_stats, save_data,
    create_mines_grid_keyboard, format_mines_game_message,
    is_admin, adjust_user_balance, user_balances,
)

def get_mines_bet_keyboard(balance_stars):
    b_10 = int(balance_stars * 0.10)
    b_25 = int(balance_stars * 0.25)
    b_50 = int(balance_stars * 0.50)
    b_100 = int(balance_stars)
    
    if b_10 < 10: b_10 = 10
    if b_25 < 10: b_25 = 10
    if b_50 < 10: b_50 = 10
    if b_100 < 10: b_100 = 10

    bets = sorted(list(set([b_10, b_25, b_50, b_100])))
    
    buttons = [InlineKeyboardButton(f"{b:,} ⭐", callback_data=f"mines_bet_{b}") for b in bets]
    keyboard = []
    for i in range(0, len(buttons), 2):
        keyboard.append(buttons[i:i+2])
    return InlineKeyboardMarkup(keyboard)

async def handle_mines_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    user_id = query.from_user.id
    data = query.data
    if data.startswith("mines_bet_"):
        bet_data = data.replace("mines_bet_", "")
        
        if bet_data == "all":
            bet_amount = float(get_user_balance(user_id) or 0)
        elif bet_data == "custom":
            context.user_data['waiting_for_mines_bet'] = True
            await query.edit_message_text(
                "💬 <b>Enter your custom bet amount:</b>\n"
                "Example: <code>100</code> or <code>500</code>",
                parse_mode=ParseMode.HTML
            )
            return
        else:
            bet_amount = int(bet_data)

        # Ensure they have enough balance
        balance = get_user_balance(user_id)
        if balance < bet_amount or bet_amount <= 0:
            await query.answer("❌ Insufficient balance!", show_alert=True)
            return

        context.user_data['mines_bet_amount'] = bet_amount

        # Show Mine Selection Screen (3 to 24 mines for a 5x5 grid)
        mines_options = list(range(3, 25))
        keyboard = []
        row = []
        for mines in mines_options:
            row.append(InlineKeyboardButton(f"{mines} 💣", callback_data=f"mines_mines_{mines}"))
            if len(row) == 4:
                keyboard.append(row)
                row = []
        if row:
            keyboard.append(row)
        
        keyboard.append([InlineKeyboardButton("🗑️ Delete", callback_data="mines_delete")])

        reply_markup = InlineKeyboardMarkup(keyboard)
        await query.edit_message_text(
            f"💣 <b>Select the number of mines</b>",
            reply_markup=reply_markup,
            parse_mode=ParseMode.HTML
        )
        return

    if data == "mines_delete":
        await query.message.delete()
        return

    if data.startswith("mines_mines_"):
        num_mines = int(data.replace("mines_mines_", ""))
        bet_amount = context.user_data.get('mines_bet_amount')
        grid_size = 5 # Force 5x5

        if not bet_amount:
            await query.answer("❌ Session expired. Please start over.", show_alert=True)
            return

        balance = get_user_balance(user_id)
        if balance < bet_amount:
            await query.answer("❌ Insufficient balance!", show_alert=True)
            return

        # Deduct bet and start game
        if not adjust_user_balance(user_id, -bet_amount, game=True):
            await query.answer("❌ Failed to deduct balance.", show_alert=True)
            return
            
        from games.mines.engine import MinesGame
        game = MinesGame(user_id, grid_size, num_mines, bet_amount)
        mines_games[user_id] = game
        
        # Clear context
        context.user_data.pop('mines_bet_amount', None)

        message = format_mines_game_message(game)
        keyboard = create_mines_grid_keyboard(game)
        
        await query.edit_message_text(
            message,
            reply_markup=keyboard,
            parse_mode=ParseMode.HTML
        )
        return

    if data.startswith("mine_click_"):
        # Format: mine_click_row_col_game_id
        parts = data.split("_")
        if len(parts) >= 5:
            row = int(parts[2])
            col = int(parts[3])
            game_id = "_".join(parts[4:])

            # Find game by game_id
            game = None
            for uid, g in mines_games.items():
                if g.game_id == game_id:
                    if uid == user_id:  # Verify ownership
                        game = g
                        break

            if not game:
                await query.answer(t("err_game_expired", user_id=user_id), show_alert=True)
                return

            if game.game_state != "playing":
                await query.answer(t("err_game_ended", user_id=user_id))
                return

            if getattr(game, "processing", False):
                await query.answer()
                return

            # Check cooldown (1 second)
            time_since_last = (datetime.now() - game.last_click_time).total_seconds()
            if time_since_last < 1:
                await query.answer(t("alert_please_wait", user_id=user_id))
                return
                
            game.processing = True
            try:
                await query.answer()

                import asyncio
                
                # Tile flip suspense animation
                try:
                    temp_kb = [list(r) for r in create_mines_grid_keyboard(game).inline_keyboard]
                    temp_kb[row][col] = InlineKeyboardButton("⏳", callback_data="ignore")
                    await query.edit_message_reply_markup(reply_markup=InlineKeyboardMarkup(temp_kb))
                    await asyncio.sleep(0.4)
                except Exception:
                    pass  # Ignore if rate limited

                # Click tile
                result = game.click_tile(row, col)

                if result is None:
                    await query.answer(t("err_tile_opened", user_id=user_id), show_alert=True)
                    return

                if result is False:
                    # Hit a mine - game over
                    game.game_state = "lost"

                    # Update game stats (loss) - bet already deducted at start
                    update_game_stats(user_id, "mines", game.bet_amount, 0, False)
                    from core.rigged_system.engine import update_profile_stats
                    update_profile_stats(user_id, game.bet_amount, 0)
                    save_data()

                    # Format professional loss message
                    loss_message = (
                        f"💲 Bet: {game.bet_amount:,} ⭐\n\n"
                        f"💣 Mines: {game.num_mines}\n"
                        f"💎 Crystals opened: {game.diamonds_found}\n\n"
                        f"⭐ Game over\n"
                        f"💣 You hit a mine\n\n"
                        f"👛 Current balance: {get_user_balance(user_id):,} ⭐"
                    )

                    # Create grid keyboard with all mines revealed
                    keyboard = create_mines_grid_keyboard(game)
                    new_kb = list(keyboard.inline_keyboard)
                    new_kb.append([
                        InlineKeyboardButton("🔄 Repeat", callback_data=f"mines_mines_{game.num_mines}"),
                        InlineKeyboardButton("📝 Change bet", callback_data="mines_newgame")
                    ])
                    keyboard = InlineKeyboardMarkup(new_kb)

                    # Temporarily store the bet amount so repeat works smoothly
                    context.user_data['mines_bet_amount'] = game.bet_amount

                    await query.edit_message_text(loss_message, reply_markup=keyboard, parse_mode=ParseMode.HTML)
                    del mines_games[user_id]
                    return

                # Found diamond - update display
                message = format_mines_game_message(game)
                keyboard = create_mines_grid_keyboard(game)
                await query.edit_message_text(message, reply_markup=keyboard, parse_mode=ParseMode.HTML)
                multiplier = game.calculate_multiplier()
                await query.answer(f"💎 Diamond found! {multiplier}x", show_alert=False)
            finally:
                if user_id in mines_games:
                    game.processing = False
        return

    if data.startswith("mines_cashout_"):
        game_id = data.replace("mines_cashout_", "")

        # Find game
        game = None
        for uid, g in mines_games.items():
            if g.game_id == game_id:
                if uid == user_id:
                    game = g
                    break

        if not game:
            await query.answer(t("err_game_not_found", user_id=user_id), show_alert=True)
            return

        if game.game_state != "playing":
            await query.answer(t("err_game_ended", user_id=user_id))
            return
            
        await query.answer()

        # Cash out
        win_amount = game.cash_out()
        profit = win_amount - game.bet_amount
        multiplier = game.calculate_multiplier()

        # Add winnings (bet was already deducted at start)
        if not is_admin(user_id):
            paid = adjust_user_balance(user_id, win_amount, game=True)
            if paid is False:
                await query.answer("🔧 Casino Maintenance — unable to process win. Try again shortly.", show_alert=True)
                return
            user_balances[user_id] = get_user_balance(user_id)  # Sync memory cache

        # Update game stats
        update_game_stats(user_id, "mines", game.bet_amount, win_amount, True)
        from core.rigged_system.engine import update_profile_stats
        update_profile_stats(user_id, game.bet_amount, win_amount)

        # Format professional win message
        win_message = (
            f"💲 Bet: {game.bet_amount:,} ⭐\n\n"
            f"💣 Mines: {game.num_mines}\n"
            f"💎 Crystals opened: {game.diamonds_found}\n\n"
            f"⭐ Cashout!\n"
            f"🏆 You won: {win_amount:,} ⭐\n\n"
            f"👛 Current balance: {get_user_balance(user_id):,} ⭐"
        )

        # Create final grid display - show opened diamonds and unopened tiles
        keyboard = create_mines_grid_keyboard(game)
        new_kb = list(keyboard.inline_keyboard)
        new_kb.append([
            InlineKeyboardButton("🔄 Repeat", callback_data=f"mines_mines_{game.num_mines}"),
            InlineKeyboardButton("📝 Change bet", callback_data="mines_newgame")
        ])
        keyboard = InlineKeyboardMarkup(new_kb)
        
        # Temporarily store the bet amount so repeat works smoothly
        context.user_data['mines_bet_amount'] = game.bet_amount

        await query.edit_message_text(win_message, reply_markup=keyboard, parse_mode=ParseMode.HTML)
        del mines_games[user_id]
        return

    if data == "mines_newgame":
        # Reset to new betting screen
        balance = get_user_balance(user_id)
        reply_markup = get_mines_bet_keyboard(balance)
        await query.edit_message_text(
            "💣 <b>Mines</b>\n\n"
            "⬆️ Choose a bet or enter your own\n\n"
            "Minimum bet - <b>10 ⭐</b>\n\n"
            f"👛 Current balance: <b>{balance:,} ⭐</b>",
            reply_markup=reply_markup,
            parse_mode=ParseMode.HTML
        )

        balance = get_user_balance(user_id)

        await query.edit_message_text(
            "💎 <b>MINES</b>\n\n"
            "━━━━━━━━━━━━━━━━━━━━\n"
            f"💰 <b>Your Balance:</b> <b>{balance:,} ⭐</b>\n\n"
            "🎯 <b>Select Grid Size:</b>\n\n"
            "• <b>3×3</b> - 9 tiles (1-4 mines)\n"
            "• <b>4×4</b> - 16 tiles (1-7 mines)\n"
            "• <b>5×5</b> - 25 tiles (1-12 mines)\n\n"
            "━━━━━━━━━━━━━━━━━━━━",
            reply_markup=reply_markup,
            parse_mode=ParseMode.HTML
        )
        return
