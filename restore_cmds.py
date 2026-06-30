with open(r'c:\Users\Administrator\Downloads\optimus\bot\admin_tools.py', 'r', encoding='utf-8') as f:
    content = f.read()

code_to_insert = """
@handle_errors
async def withdrawals_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if not is_admin(user_id):
        await update.message.reply_html(translate_text("❌ You are not authorized", user_id=user_id))
        return
        
    pending = lc.db.get_pending_withdrawals()
    if not pending:
        await update.message.reply_html("✅ No pending withdrawals.")
        return
        
    text = "📋 <b>Pending Withdrawals</b>\\n\\n"
    for wd in pending[:20]: # show first 20
        text += f"ID: <code>{wd['id']}</code> | User: <code>{wd['user_id']}</code> | {wd['amount']} ⭐ | {wd['currency'].upper()} -> <code>{wd['destination']}</code>\\n"
        
    text += "\\nApprove: <code>/approve_wd &lt;id&gt;</code>\\nReject: <code>/reject_wd &lt;id&gt; &lt;reason&gt;</code>"
    await update.message.reply_html(text)

@handle_errors
async def approve_wd_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if not is_admin(user_id):
        return
        
    if not context.args:
        await update.message.reply_html("ℹ️ Usage: <code>/approve_wd &lt;id&gt;</code>")
        return
        
    try:
        wd_id = int(context.args[0])
    except ValueError:
        return
        
    lc.db.update_withdrawal_status(wd_id, "paid")
    await update.message.reply_html(f"✅ Withdrawal #{wd_id} marked as paid.")

@handle_errors
async def reject_wd_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if not is_admin(user_id):
        return
        
    if not context.args:
        await update.message.reply_html("ℹ️ Usage: <code>/reject_wd &lt;id&gt; &lt;reason&gt;</code>")
        return
        
    try:
        wd_id = int(context.args[0])
    except ValueError:
        return
        
    reason = " ".join(context.args[1:]) if len(context.args) > 1 else "No reason provided"
    
    conn = lc.db.get_db_connection()
    wd = conn.execute("SELECT user_id, amount, status FROM withdrawals WHERE id = ?", (wd_id,)).fetchone()
    if not wd:
        await update.message.reply_html("❌ Withdrawal not found.")
        return
        
    if wd[2] != 'pending':
        await update.message.reply_html("❌ Withdrawal is not pending.")
        return
        
    target_user_id, amount = wd[0], wd[1]
    
    lc.adjust_user_balance(target_user_id, amount)
    lc.db.update_withdrawal_status(wd_id, "rejected")
    
    await update.message.reply_html(f"✅ Withdrawal #{wd_id} rejected and {amount} ⭐ refunded to user <code>{target_user_id}</code>.")
    
    try:
        await context.bot.send_message(
            chat_id=target_user_id,
            text=f"❌ <b>Withdrawal Rejected</b>\\n\\nYour withdrawal request for {amount} ⭐ has been rejected.\\nReason: {reason}\\n\\nThe stars have been refunded to your balance.",
            parse_mode="HTML"
        )
    except Exception:
        pass
"""

content = content.replace('@handle_errors\nasync def wd_command', code_to_insert + '\n@handle_errors\nasync def wd_command')

with open(r'c:\Users\Administrator\Downloads\optimus\bot\admin_tools.py', 'w', encoding='utf-8') as f:
    f.write(content)

print("Restored successfully")
