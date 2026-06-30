import os
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes
from librate_casino import handle_errors, logger
from bot.lang_cmds import t

# Support sessions: {user_id: {"topic": "Deposit", "msg_count": 0}}
active_support_sessions = {}

# Map admin message IDs to user IDs to handle replies
# { (admin_chat_id, admin_message_id): user_id }
admin_msg_map = {}

def get_support_admin_ids():
    group_id = os.environ.get("SUPPORT_GROUP_ID")
    if group_id:
        return [int(group_id)]
    
    # Fallback to all admins
    admin_ids = [int(i.strip()) for i in os.environ.get("ADMIN_IDS", "").split(",") if i.strip().isdigit()]
    return admin_ids

@handle_errors
async def support_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Sends the support menu"""
    if not update.message:
        return
    
    if update.effective_chat.type != "private":
        keyboard = [[InlineKeyboardButton("Support", url=f"https://t.me/{context.bot.username}?start=support")]]
        await update.message.reply_html("⚠️ <b>Support can only be accessed in private messages.</b>\nClick below to open the bot.", reply_markup=InlineKeyboardMarkup(keyboard))
        return
    
    user_id = update.effective_user.id
    
    if user_id in active_support_sessions:
        await update.message.reply_text("You are already in an active support session. Type your message to send it to the admins, or type /endsupport to close it.")
        return
        
    keyboard = [
        [
            InlineKeyboardButton("Deposit Issue", callback_data="support_topic_Deposit"),
            InlineKeyboardButton("Withdrawal Issue", callback_data="support_topic_Withdrawal")
        ],
        [
            InlineKeyboardButton("Game Issue", callback_data="support_topic_Game"),
            InlineKeyboardButton("Other / General", callback_data="support_topic_Other")
        ]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await update.message.reply_text(
        "Welcome to Support! Please select the topic you need help with:",
        reply_markup=reply_markup
    )

@handle_errors
async def support_topic_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handles category selection and starts support session"""
    query = update.callback_query
    user_id = query.from_user.id
    
    topic = query.data.replace("support_topic_", "")
    
    active_support_sessions[user_id] = {
        "topic": topic,
        "msg_count": 0
    }
    
    admin_ids = get_support_admin_ids()
    
    await query.answer()
    await query.edit_message_text(
        f"You are now connected to the Support Team for: <b>{topic}</b>\n\n"
        f"Send your message, photo, or video here and an admin will reply shortly.\n"
        f"Type /endsupport when your issue is resolved.",
        parse_mode="HTML"
    )
    
    # Notify admins
    for admin_id in admin_ids:
        try:
            username = f"@{query.from_user.username}" if query.from_user.username else f"ID: {user_id}"
            await context.bot.send_message(
                chat_id=admin_id,
                text=f"<b>New Support Ticket Opened</b>\nUser: {username}\nTopic: {topic}",
                parse_mode="HTML"
            )
        except Exception as e:
            logger.warning(f"Could not notify admin {admin_id}: {e}")

@handle_errors
async def end_support_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Ends the support session"""
    user_id = update.effective_user.id
    
    if user_id in active_support_sessions:
        topic = active_support_sessions[user_id]["topic"]
        del active_support_sessions[user_id]
        
        await update.message.reply_text("Your support session has been closed. Have a great day!")
        
        admin_ids = get_support_admin_ids()
        for admin_id in admin_ids:
            try:
                username = f"@{update.effective_user.username}" if update.effective_user.username else f"ID: {user_id}"
                await context.bot.send_message(
                    chat_id=admin_id,
                    text=f"<b>Ticket Closed</b> by user {username} (Topic: {topic})",
                    parse_mode="HTML"
                )
            except Exception:
                pass
    else:
        await update.message.reply_text("You are not in an active support session.")

async def forward_to_admin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Intercepts user messages and sends to admin"""
    user_id = update.effective_user.id
    if user_id not in active_support_sessions:
        return False
        
    admin_ids = get_support_admin_ids()
    if not admin_ids:
        await update.message.reply_text("Support is currently offline (No admins configured).")
        return True
        
    # Forward the message to all admins
    success_count = 0
    username = f"@{update.effective_user.username}" if update.effective_user.username else f"ID: {user_id}"
    
    for admin_id in admin_ids:
        try:
            # Add a prefix message so the admin knows who it's from
            prefix = await context.bot.send_message(
                chat_id=admin_id,
                text=f"<b>Message from {username}</b>:\n<i>(Reply to the forwarded message below to answer)</i>",
                parse_mode="HTML"
            )
            
            # Forward the actual message
            fwd_msg = await update.message.forward(chat_id=admin_id)
            
            # Map the forwarded message ID so we can catch replies
            admin_msg_map[(admin_id, fwd_msg.message_id)] = user_id
            
            # Map the prefix message ID too, just in case they reply to that
            admin_msg_map[(admin_id, prefix.message_id)] = user_id
            success_count += 1
        except Exception as e:
            logger.warning(f"Failed to forward to admin {admin_id}: {e}")
            
    if success_count > 0:
        active_support_sessions[user_id]["msg_count"] += 1
        if active_support_sessions[user_id]["msg_count"] == 1:
            await update.message.reply_text("📨 Your message has been sent to the support team!")
    else:
        await update.message.reply_text("Failed to send message to any admins. Please try again later.")
        
    return True

async def handle_admin_reply(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Intercepts admin replies and sends back to user"""
    if not update.message or not update.message.reply_to_message:
        return False
        
    chat_id = update.effective_chat.id
    reply_to_id = update.message.reply_to_message.message_id
    
    # Check if this is a reply to a forwarded support message
    user_id = admin_msg_map.get((chat_id, reply_to_id))
    
    if not user_id:
        return False
        
    # If admin types /close, close the ticket
    if update.message.text and update.message.text.strip() == "/close":
        if user_id in active_support_sessions:
            del active_support_sessions[user_id]
            await context.bot.send_message(chat_id=user_id, text="Your support session was closed by an admin.")
            await update.message.reply_text("Ticket closed.")
        return True
        
    # Send the admin's reply back to the user
    try:
        # Copy the message (supports text, photos, video, etc)
        await update.message.copy(
            chat_id=user_id,
            reply_markup=None
        )
        await update.message.reply_text("✅ Reply sent to user.")
    except Exception as e:
        logger.error(f"Failed to send admin reply: {e}")
        await update.message.reply_text(f"❌ Failed to send reply to user: {e}")
        
    return True
