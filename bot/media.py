# -*- coding: utf-8 -*-
"""Media + broadcast capture handlers: withdrawal-video upload (/video flow) and
the admin broadcast message capture.

Lifted verbatim except the bridge for user_tickets / withdraw_video_file_id via
``lc.*``. Re-imported last (depends on perform_broadcast from bot/admin_misc).
"""

import asyncio

from telegram import Update, Bot
from telegram.ext import ContextTypes
from telegram.constants import ParseMode
from telegram.error import BadRequest, Forbidden

import librate_casino as lc
from librate_casino import (
    logger, translate_text, handle_errors, is_admin, save_data,
    broadcast_waiting, perform_broadcast, get_all_user_ids_from_bot, network_db,
)


@handle_errors
async def handle_video_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle video upload from admin for withdraw feature and support ticket submissions"""
    user_id = update.effective_user.id
    
    # Check if user has a support ticket waiting for video/mp3
    ticket_id = context.user_data.get('support_waiting_video_ticket_id')
    if ticket_id:
        # Find the ticket
        user_ticket_list = lc.user_tickets.get(user_id, [])
        ticket = None
        for t in user_ticket_list:
            if t.get('ticket_id') == ticket_id and t.get('waiting_for_video'):
                ticket = t
                break
        
        if ticket:
            # Get video/audio/document from message
            video = update.message.video or update.message.animation or update.message.document
            audio = update.message.audio
            
            # Check if it's a video, audio (mp3), or document
            if video or audio:
                # Mark ticket as video received
                ticket['waiting_for_video'] = False
                ticket['video_received'] = True
                save_data()
                
                # Clear the context flag
                context.user_data.pop('support_waiting_video_ticket_id', None)
                
                # Get withdrawal_id for the confirmation message
                withdrawal_id = ticket.get('withdrawal_id')
                
                if withdrawal_id:
                    await update.message.reply_text(
                        translate_text(f"Your message has been sent to the support team. We will get back to you shortly. The ticket is linked to exchange #{withdrawal_id}.", user_id=user_id)
                    )
                else:
                    await update.message.reply_text(
                        translate_text(f"Your message has been sent to the support team. We will get back to you shortly.", user_id=user_id)
                    )
                return
    
    # Only process if admin is waiting to set video
    if not context.user_data.get('waiting_for_video'):
        return
    
    if not is_admin(user_id):
        return
    
    # Get video from message (can be video or animation/GIF)
    video = update.message.video or update.message.animation or update.message.document
    
    if not video:
        await update.message.reply_html(
            "❌ <b>Invalid file!</b>\n\n"
            "Please send a valid video file (MP4, etc.)\n\n"
            "Use /cancel to abort."
        )
        return
    
    # Check if it's a document, verify it's a video type
    if update.message.document:
        mime_type = update.message.document.mime_type or ""
        if not mime_type.startswith('video/'):
            await update.message.reply_html(
                "❌ <b>Invalid file type!</b>\n\n"
                "Please send a video file (MP4, etc.)\n\n"
                "Use /cancel to abort."
            )
            return
    
    lc.withdraw_video_file_id = video.file_id
    context.user_data['waiting_for_video'] = False
    
    await update.message.reply_html(
        "✅ <b>Withdraw video set successfully!</b>\n\n"
        "This video will now be sent with all /withdraw messages.\n\n"
        "📍 <b>Commands:</b>\n"
        "• /video status - Check current video\n"
        "• /video remove - Remove video\n"
        "• /video - Set new video"
    )
    
    logger.info(f"Admin {user_id} set withdraw video: {video.file_id[:50]}...")

@handle_errors
async def handle_broadcast_capture(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Capture any message from admin when broadcast mode is active."""
    user_id = update.effective_user.id

    # ── Broadcast All (multi-bot) ──
    if context.user_data.get("broadcastall_waiting") and update.effective_chat.type == "private":
        if not is_admin(user_id):
            context.user_data["broadcastall_waiting"] = False
            return
        context.user_data["broadcastall_waiting"] = False

        bots = network_db.get_all_bots()
        total_sent = 0
        total_errors = 0
        total_users = 0

        status_msg = await context.bot.send_message(
            chat_id=user_id, text="📢 Broadcasting to all bots..."
        )

        for bot_info in bots:
            try:
                bot_obj = Bot(token=bot_info["token"])
                user_ids = get_all_user_ids_from_bot(bot_info["db_path"])
                total_users += len(user_ids)
                for uid in user_ids:
                    try:
                        await bot_obj.copy_message(
                            chat_id=uid,
                            from_chat_id=update.message.chat_id,
                            message_id=update.message.message_id
                        )
                        total_sent += 1
                    except (Forbidden, BadRequest):
                        total_errors += 1
                    except Exception:
                        total_errors += 1
                    await asyncio.sleep(0.05)
            except Exception as e:
                logger.error(f"Broadcast to {bot_info['name']} failed: {e}")

        await status_msg.edit_text(
            f"📢 <b>Broadcast All Complete</b>\n\n"
            f"👥 Total users: {total_users:,}\n"
            f"✅ Sent: {total_sent:,}\n"
            f"❌ Failed: {total_errors:,}",
            parse_mode=ParseMode.HTML
        )
        return

    # ── Normal single-bot broadcast ──
    if user_id not in broadcast_waiting:
        return
    if update.effective_chat.type != "private":
        return
    if not is_admin(user_id):
        broadcast_waiting.discard(user_id)
        return

    await perform_broadcast(update, context, update.message)
    broadcast_waiting.discard(user_id)
