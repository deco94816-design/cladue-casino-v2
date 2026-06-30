code = """
@handle_errors
async def wd_command(update, context):
    user_id = update.effective_user.id
    if not is_admin(user_id):
        await update.message.reply_html("❌ Admin only.")
        return
    
    if context.args:
        try:
            amount = int(context.args[0])
            if amount < 1:
                await update.message.reply_html("❌ Minimum withdrawal must be at least 1 ⭐")
                return
            lc.MIN_WITHDRAWAL = amount
            await update.message.reply_html(
                f"✅ <b>Minimum withdrawal updated!</b>\\n\\n"
                f"💰 New minimum: <b>{lc.MIN_WITHDRAWAL} ⭐</b>"
            )
        except ValueError:
            await update.message.reply_html("❌ Invalid amount format.")
        return

    context.user_data['waiting_for_min_withdrawal'] = True
    await update.message.reply_html(
        "⚙️ <b>Set Minimum Withdrawal</b>\\n\\n"
        f"Current minimum: {lc.MIN_WITHDRAWAL} ⭐\\n"
        "Send the new minimum amount (integer):"
    )
"""
with open(r'c:\Users\Administrator\Downloads\optimus\bot\admin_tools.py', 'a', encoding='utf-8') as f:
    f.write("\n" + code)
print("Done")
