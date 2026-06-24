import asyncio
import aiohttp
from telegram import Bot
from core.storage import db
import os

MASTER_TON_WALLET = os.getenv("MASTER_TON_WALLET", "UQBFRA-V3_2oRMx0MpJ-P5DZdH-aS9bAfDN74vr7PezrIx2P")

async def get_ton_price_usd() -> float | None:
    url = "https://api.coingecko.com/api/v3/simple/price?ids=the-open-network&vs_currencies=usd"
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(url, timeout=5) as resp:
                data = await resp.json()
                return float(data.get("the-open-network", {}).get("usd", 0.0))
    except Exception as e:
        print(f"[ton_indexer] Error fetching TON price: {e}", flush=True)
        return None

async def poll_ton_node(bot: Bot):
    """
    Polls the TonCenter API for incoming transactions to the Master Wallet.
    If a transaction has a Memo matching a user_id, credits them.
    """
    url = f"https://toncenter.com/api/v2/getTransactions?address={MASTER_TON_WALLET}&limit=20"
    
    print(f"[ton_indexer] Started polling TON node for {MASTER_TON_WALLET}", flush=True)

    async with aiohttp.ClientSession() as session:
        while True:
            try:
                async with session.get(url, timeout=10) as resp:
                    if resp.status != 200:
                        await asyncio.sleep(10)
                        continue
                        
                    data = await resp.json()
                    transactions = data.get("result", [])
                    
                    if not transactions:
                        await asyncio.sleep(10)
                        continue
                        
                    for tx in reversed(transactions):
                        tx_hash = tx.get("transaction_id", {}).get("hash", "")
                        if not tx_hash or db.is_ton_tx_processed(tx_hash):
                            continue
                            
                        # Look for incoming message
                        in_msg = tx.get("in_msg", {})
                        if not in_msg:
                            continue
                            
                        value_nano = int(in_msg.get("value", "0"))
                        if value_nano <= 0:
                            continue
                            
                        # Extract Memo (TonCenter stores text comments in message -> text)
                        clean_memo = in_msg.get("message", "").strip().upper()
                        
                        # Look up short memo in db
                        user_id = db.get_user_by_short_memo(clean_memo)
                        
                        if not user_id:
                            # Fallback: check if it's the raw Telegram ID (long)
                            if clean_memo.isdigit() and len(clean_memo) > 7:
                                user_id = int(clean_memo)
                            else:
                                continue
                                
                        amount_ton = value_nano / 1e9
                        
                        # Fetch price
                        ton_price = await get_ton_price_usd()
                        if not ton_price:
                            continue  # Wait for next poll
                            
                        amount_usd = amount_ton * ton_price
                        stars = int(amount_usd * 100) # $1.00 = 100 stars.
                        
                        import librate_casino as lc
                        db.adjust_user_balance(user_id, stars)
                        db.record_ton_tx(tx_hash, user_id, amount_ton, stars)
                        
                        try:
                            await bot.send_message(
                                chat_id=user_id,
                                text=(
                                    "✅ <b>TON Deposit Confirmed!</b>\n\n"
                                    f"💎 Received: <b>{amount_ton:.2f} TON</b> (${amount_usd:.2f})\n"
                                    f"⭐ Stars Credited: <b>{stars}</b> ⭐"
                                ),
                                parse_mode="HTML"
                            )
                        except Exception as e:
                            print(f"[ton_indexer] Failed to notify {user_id}: {e}")
                            
            except Exception as e:
                print(f"[ton_indexer] Loop Error: {e}")
                
            await asyncio.sleep(10)
