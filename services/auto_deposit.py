"""
auto_deposit.py — OxaPay crypto deposit module for optimus-
============================================================
Drop this one file into your optimus- directory.

Then make TWO small changes to "casino v5 (1).py":

    # 1. Add near the top (with the other imports):
    from services.auto_deposit import setup_deposit_module

    # 2. Add just before application.run_polling():
    setup_deposit_module(application)

That's it.  Register https://your-domain.com/webhook/oxapay in your OxaPay
merchant dashboard so OxaPay can call it.

New pip deps:
    pip install fastapi uvicorn aiohttp
"""

# ── stdlib ────────────────────────────────────────────────────────────────────
import asyncio
import json
import threading
import aiohttp
import uvicorn
from fastapi import FastAPI, HTTPException, Request
from telegram import Bot, InlineKeyboardButton, InlineKeyboardMarkup, Update, CopyTextButton
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
)

# ── local (already in optimus-) ───────────────────────────────────────────────
from services.oxapay import OxaPay      # existing oxapay.py
from core.storage import db          # existing Database instance


# ═════════════════════════════════════════════════════════════════════════════
# ⚙️  CONFIG  — only section you need to edit
# ═════════════════════════════════════════════════════════════════════════════

import os
from dotenv import load_dotenv

load_dotenv()

OXAPAY_KEY       = os.getenv("OXAPAY_KEY")   # ← loaded from .env
WEBHOOK_PORT     = 8000                          # FastAPI listens here
POLL_INTERVAL    = 10   # seconds between fallback inquiry polls
DEPOSIT_LIFETIME = 60   # minutes an OxaPay address stays live
DEPOSIT_MIN_USD  = 0.10

# Add / remove coins freely — coin + network must match OxaPay's nomenclature
COINS: dict[str, dict] = {
    "BTC":   {"name": "₿ Bitcoin",      "icon_id": "6111578491856099942", "networks": {"Bitcoin": "Bitcoin"}},
    "ETH":   {"name": "♦️ Ethereum",     "icon_id": "6113712463536987709", "networks": {"Ethereum (ERC20)": "Ethereum", "BSC (BEP20)": "BSC", "Base": "Base"}},
    "USDT":  {"name": "₮ USDT",          "icon_id": "6113808159703309395", "networks": {"Tron (TRC20)": "Tron", "BSC (BEP20)": "BSC", "Ethereum (ERC20)": "Ethereum", "Polygon": "Polygon", "Solana": "Solana", "TON": "The Open Network"}},
    "USDC":  {"name": "💲 USDC",          "icon_id": "6111647864167865927", "networks": {"BSC (BEP20)": "BSC", "Ethereum (ERC20)": "Ethereum", "Solana": "Solana", "Base": "Base"}},
    "LTC":   {"name": "Ł Litecoin",      "icon_id": "5242585966538932843", "networks": {"Litecoin": "Litecoin"}},
    "SOL":   {"name": "◎ Solana",        "icon_id": "5240212838194104761", "networks": {"Solana": "Solana"}},
    "BNB":   {"name": "🔶 BNB",           "icon_id": "5249269678680852956", "networks": {"BSC (BEP20)": "BSC"}},
    "TRX":   {"name": "♦️ Tron",          "icon_id": "5240137306899235534", "networks": {"Tron (TRC20)": "Tron"}},
    "XMR":   {"name": "ɱ Monero",        "icon_id": "5242411749780504286", "networks": {"Monero": "Monero"}},
    "DAI":   {"name": "🟡 DAI",           "icon_id": "5242445430914039744", "networks": {"Ethereum (ERC20)": "Ethereum", "Polygon": "Polygon"}},
    "DOGE":  {"name": "🐶 Dogecoin",      "icon_id": "5247063603088999030", "networks": {"Dogecoin": "Dogecoin"}},
    "SHIB":  {"name": "🐕 Shiba Inu",     "icon_id": "5240440647554450637", "networks": {"Ethereum (ERC20)": "Ethereum", "BSC (BEP20)": "BSC"}},
    "BCH":   {"name": "₿ Bitcoin Cash",  "icon_id": "5240233630130784534", "networks": {"Bitcoin Cash": "BitcoinCash"}},
    "POL":   {"name": "♾ Polygon",       "icon_id": "5240232917166213676", "networks": {"Polygon": "Polygon"}},
    "TON":   {"name": "💎 Gram (prev. Toncoin)", "icon_id": "5280908091410389246", "networks": {"TON": "The Open Network"}},
}


# ═════════════════════════════════════════════════════════════════════════════
# 🔗  OXAPAY — reuses the existing oxapay.py already in optimus-
# ═════════════════════════════════════════════════════════════════════════════

_oxapay = OxaPay(merchant_key=OXAPAY_KEY)


# ═════════════════════════════════════════════════════════════════════════════
# 💾  DB SHIM
#     optimus-'s Database class doesn't have get_deposit_by_track_id, so we
#     add one thin helper here.  Everything else uses db directly.
# ═════════════════════════════════════════════════════════════════════════════

def _get_deposit_user_id(track_id: str) -> int | None:
    """Return the user_id that owns this deposit, or None if not found."""
    with db._lock:
        conn = db.get_db_connection()
        row = conn.execute(
            "SELECT user_id FROM deposits WHERE track_id = ?", (track_id,)
        ).fetchone()
        return int(row[0]) if row else None


# ═════════════════════════════════════════════════════════════════════════════
# 🤖  BOT HANDLERS  (python-telegram-bot v21+)
# ═════════════════════════════════════════════════════════════════════════════

def _coin_keyboard() -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    row:  list[InlineKeyboardButton]       = []
    for code, info in COINS.items():
        text = info["name"]
        if info.get("icon_id"):
            text = text.split(" ", 1)[-1] if " " in text else text
        row.append(InlineKeyboardButton(text=text, callback_data=f"dep_{code}", icon_custom_emoji_id=info.get("icon_id")))
        if len(row) == 2:
            rows.append(row)
            row = []
    if row:
        rows.append(row)
    return InlineKeyboardMarkup(rows)


async def cmd_deposit(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if update.callback_query:
        await update.callback_query.answer()
        await update.callback_query.edit_message_text(
            "💰 Select a coin to deposit:", reply_markup=_coin_keyboard(), parse_mode="HTML"
        )
    else:
        await update.message.reply_text(
            "💰 Select a coin to deposit:", reply_markup=_coin_keyboard(), parse_mode="HTML"
        )


async def cb_deposit(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()

    if query.data == "dep_menu":
        await query.edit_message_text(
            "💰 Select a coin to deposit:", 
            reply_markup=_coin_keyboard(), 
            parse_mode="HTML"
        )
        return

    parts = query.data.split("_")
    code = parts[1]
    
    if code not in COINS:
        await query.edit_message_text("❌ Unknown coin.", parse_mode="HTML")
        return

    info    = COINS[code]
    user_id = query.from_user.id

    if len(parts) == 2:
        # Show networks
        networks = info.get("networks", {})
        if not networks:
            await query.edit_message_text("❌ No networks configured for this coin.", parse_mode="HTML")
            return
            
        rows = []
        for net_display, net_id in networks.items():
            rows.append([InlineKeyboardButton(text=net_display, callback_data=f"dep_{code}_{net_id}")])
            
        # Add back button
        rows.append([InlineKeyboardButton(text="🔙 Back", callback_data="dep_menu")])
        
        await query.edit_message_text(
            f"🌐 Select a network for {info['name']}:", 
            reply_markup=InlineKeyboardMarkup(rows), 
            parse_mode="HTML"
        )
        return

    network_id = parts[2]
    # For some networks, there might be additional parts if the network name had an underscore, but we split by all.
    # To be safe, if network_id had an underscore, we should rejoin it.
    if len(parts) > 3:
        network_id = "_".join(parts[2:])

    await query.edit_message_text(f"⏳ Generating {code} deposit address on {network_id}…", parse_mode="HTML")

    if code == "TON":
        from services.ton_indexer import MASTER_TON_WALLET
        short_memo = db.get_or_create_short_memo(user_id)
        caption = (
            f"Deposit TON\n"
            f"⚠️ <b>You MUST include the Memo below or your deposit will be lost!</b>\n\n"
            f"Coin: Toncoin\n"
            f"Network: {network_id}\n\n"
            f"🔁 Transfer address: <code>{MASTER_TON_WALLET}</code>\n"
            f"📝 <b>Memo/Comment:</b> <code>{short_memo}</code>\n\n"
            f"💎 To top up your balance, send the desired amount to the specified address WITH the Memo.\n"
            f"ℹ️ Minimum deposit amount is {DEPOSIT_MIN_USD}$"
        )
        markup = InlineKeyboardMarkup([
            [InlineKeyboardButton(text="Copy", copy_text=CopyTextButton(text=MASTER_TON_WALLET))],
            [InlineKeyboardButton(text="🗑 Delete", callback_data="delete_message", api_kwargs={"style": ""})]
        ])
        await query.edit_message_text(text=caption, parse_mode="HTML", reply_markup=markup)
        return

    # Use 'code' instead of info["coin"] since 'code' maps exactly to the coin symbol, e.g., "BTC"
    life_time = 1440 if code in ("BTC", "ETH", "LTC", "BCH", "XMR") else 60

    # Dynamic min amounts: OxaPay enforces a higher minimum for BTC deposit generation (~$10)
    # Other coins (ETH, LTC, BCH, XMR, etc.) officially support $0.10 generation limits.
    min_amounts = {
        "BTC": 10.00,
    }
    req_amount = min_amounts.get(code, DEPOSIT_MIN_USD)

    # Overload the create_deposit_address in auto_deposit to pass lifeTime if we monkeypatch or just use the default
    url = f"{_oxapay.base_url}/merchants/request/whitelabel"
    payload = {
        "merchant": _oxapay.merchant_key,
        "amount": req_amount,
        "currency": "USD",
        "payCurrency": code,
        "network": network_id,
        "orderId": str(user_id),
        "lifeTime": life_time,
        "description": f"Deposit for user {user_id}"
    }
    
    async with aiohttp.ClientSession() as session:
        async with session.post(url, json=payload) as resp:
            if resp.status != 200:
                text = await resp.text()
                print(f"[auto_deposit] API Error {resp.status}: {text}")
                await query.edit_message_text(f"❌ Could not generate address. API Error {resp.status}. Please try again later.", parse_mode="HTML")
                return
                
            try:
                data = await resp.json()
            except aiohttp.ContentTypeError:
                text = await resp.text()
                print(f"[auto_deposit] ContentTypeError: {text}")
                await query.edit_message_text("❌ Could not generate address. Invalid API Response.", parse_mode="HTML")
                return
            
            if data.get("result") == 100:
                res = {
                    "address": data.get("address"),
                    "network": data.get("network"),
                    "trackId": str(data.get("trackId"))
                }
            else:
                res = {"error": data.get("message", "API Error")}
    if not res:
        await query.edit_message_text(
            "❌ Could not generate address. Please try again later.", parse_mode="HTML"
        )
        return
        
    if "error" in res:
        await query.edit_message_text(
            f"❌ Could not generate address.\nError: {res['error']}", parse_mode="HTML"
        )
        return

    # Uses optimus-'s existing db.create_deposit signature
    db.create_deposit(
        user_id    = user_id,
        track_id   = res["trackId"],
        address    = res["address"],
        currency   = code,
        amount_usd = req_amount,
    )

    coin_name = info["name"].split(" ", 1)[-1] if " " in info["name"] else info["name"]
    user_name = query.from_user.first_name.replace('<', '&lt;').replace('>', '&gt;')
    
    caption = (
        f"Deposit {coin_name}\n"
        f"⚠️ The address belongs only to user {user_name}\n\n"
        f"Coin: {coin_name}\n"
        f"Network: {res['network']}\n\n"
        f"🔁 Transfer address: <code>{res['address']}</code>\n\n"
        f"💎 To top up your balance, send the desired amount to the specified address.\n"
        f"ℹ️ Minimum deposit amount is {req_amount}$"
    )
    
    markup = InlineKeyboardMarkup([
        [InlineKeyboardButton(text="Copy", copy_text=CopyTextButton(text=res['address']))],
        [InlineKeyboardButton(text="🗑 Delete", callback_data="delete_message", api_kwargs={"style": ""})]
    ])
    await query.edit_message_text(
        text       = caption,
        parse_mode = "HTML",
        reply_markup = markup,
    )


# ═════════════════════════════════════════════════════════════════════════════
# 💸  DEPOSIT STATE MACHINE
#     Single function called by both the webhook AND the polling job.
#     Uses db methods that already exist in optimus-'s storage.py.
# ═════════════════════════════════════════════════════════════════════════════

_ton_price_cache = {"price": 0.0, "time": 0.0}

async def get_ton_price_usd() -> float | None:
    # Deprecated: use get_crypto_price_usd("TON")
    return await get_crypto_price_usd("TON")


_crypto_price_cache = {}

async def get_crypto_price_usd(coin: str) -> float | None:
    current_time = asyncio.get_event_loop().time()
    cache_entry = _crypto_price_cache.get(coin, {"price": 0.0, "time": 0.0})
    if current_time - cache_entry["time"] < 60 and cache_entry["price"] > 0:
        return cache_entry["price"]

    # CoinGecko ids for major coins
    coingecko_ids = {
        "BTC": "bitcoin",
        "ETH": "ethereum",
        "USDT": "tether",
        "USDC": "usd-coin",
        "LTC": "litecoin",
        "SOL": "solana",
        "BNB": "binancecoin",
        "TRX": "tron",
        "XMR": "monero",
        "DAI": "dai",
        "DOGE": "dogecoin",
        "SHIB": "shiba-inu",
        "BCH": "bitcoin-cash",
        "POL": "polygon-ecosystem-token",
        "TON": "the-open-network"
    }

    cg_id = coingecko_ids.get(coin.upper())
    if not cg_id:
        return None

    url = f"https://api.coingecko.com/api/v3/simple/price?ids={cg_id}&vs_currencies=usd"
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(url, timeout=10) as resp:
                data = await resp.json()
                price = float(data.get(cg_id, {}).get("usd", 0.0))
                if price > 0:
                    _crypto_price_cache[coin] = {"price": price, "time": current_time}
                return price
    except Exception as e:
        print(f"[auto_deposit] Error fetching {coin} price: {e}", flush=True)
        return cache_entry["price"] if cache_entry["price"] > 0 else None


async def process_deposit(bot: Bot, track_id: str, status: str, pay_amount: float, currency: str = "") -> None:
    if pay_amount <= 0:
        print(f"[auto_deposit] Aborting deposit {track_id} because pay_amount is <= 0: {pay_amount}", flush=True)
        return

    """
    Called by BOTH the webhook and the polling job when a deposit state changes.
    Only takes action once (storage checks prevent double-crediting).
    """
    status_title = status.title()
    
    if status_title == "Paid":
        # 1. Prevent double crediting
        if db.deposit_already_credited(track_id):
            return

        user_id = _get_deposit_user_id(track_id)
        if user_id is None:
            print(f"[auto_deposit] Paid webhook for unknown track_id={track_id}")
            return

        # Fetch live price of the deposited coin
        if not currency:
            # Fallback to DB if currency not passed via webhook (e.g. from polling job)
            row = db.get_db_connection().execute("SELECT currency FROM deposits WHERE track_id=?", (track_id,)).fetchone()
            currency = row["currency"] if row else "USDT"

        # Special case for stablecoins to avoid API rate limits/errors when $1 is guaranteed
        if currency in ("USDT", "USDC", "DAI"):
            coin_price = 1.0
        else:
            coin_price = await get_crypto_price_usd(currency)
            if not coin_price:
                print(f"[auto_deposit] Aborting deposit {track_id} because {currency} price could not be fetched.", flush=True)
                return

        usd_value = pay_amount * coin_price
        stars = int(usd_value / 0.025)

        # Uses optimus-'s existing storage methods
        db.mark_deposit_paid(track_id, pay_amount)
        db.adjust_user_balance(user_id, stars)
        await _notify_user(bot, user_id, usd_value, stars)

    elif status_title in ("Expired", "Cancelled", "Failed"):
        db.mark_deposit_expired(track_id, status_title.lower())

    elif status_title == "Confirming":
        if db.mark_deposit_confirming(track_id):
            user_id = _get_deposit_user_id(track_id)
            if user_id:
                try:
                    await bot.send_message(
                        chat_id=user_id,
                        text=(
                            "⏳ <b>Deposit Confirming!</b>\n\n"
                            "We see your deposit on the blockchain. "
                            "Waiting for network confirmations... you will be credited shortly."
                        ),
                        parse_mode="HTML"
                    )
                except Exception as exc:
                    print(f"[auto_deposit] Notify confirming failed for user {user_id}: {exc}")


async def _notify_user(bot: Bot, user_id: int, amount: float, stars: int) -> None:
    text = (
        "✅ <b>Deposit Converted!</b>\n\n"
        f"💵 Deposit confirmed: <b>${amount:.2f}</b>\n"
        f"⭐ Stars Credited: <b>{stars}</b> ⭐"
    )
    import random
    effect_ids = [
        "5046509860389126442",  # 🎉 Party Popper
        "5104841245755180586",  # ✨ Sparkles
        "5107584321108051014",  # 🔥 Fire
    ]
    try:
        await bot.send_message(
            chat_id=user_id, 
            text=text, 
            parse_mode="HTML",
            message_effect_id=random.choice(effect_ids)
        )
    except Exception as exc:
        print(f"[auto_deposit] Notify failed for user {user_id}: {exc}")


# ═════════════════════════════════════════════════════════════════════════════
# ⏱️  POLLING JOB
#     Runs on PTB's built-in job queue — no raw asyncio tasks.
#     Catches deposits whose webhook was delayed or missed.
# ═════════════════════════════════════════════════════════════════════════════

async def _check_one_deposit(dep: dict, context: ContextTypes.DEFAULT_TYPE) -> None:
    try:
        result = await _oxapay.inquiry_deposit(dep["track_id"])
        if not result or result.get("result") != 100:
            return

        remote_status = result.get("status", "")
        remote_status_title = remote_status.title()
        
        try:
            pay_amount = float(result.get("pay_amount", result.get("payAmount", 0)))
        except (ValueError, TypeError):
            pay_amount = 0

        if pay_amount <= 0:
            return

        if remote_status_title in ("Paid", "Expired", "Cancelled", "Failed", "Confirming"):
            await process_deposit(context.bot, dep["track_id"], remote_status, pay_amount, dep.get("currency", ""))
    except Exception as exc:
        print(f"[auto_deposit] Error checking deposit {dep.get('track_id')}: {exc}")


async def _poll_job(context: ContextTypes.DEFAULT_TYPE) -> None:
    """
    Fallback: inquire OxaPay for every pending deposit and update status.
    Fires every POLL_INTERVAL seconds. Paralleized using asyncio.gather.
    """
    try:
        pending = db.get_pending_deposits()   # [{track_id, user_id, ...}, ...]
        from datetime import datetime, timezone
        now = datetime.now(timezone.utc)
        tasks = []
        for dep in pending:
            created_str = dep.get("created")
            if not created_str:
                continue
            try:
                # Naive fromisoformat -> assume UTC, add tzinfo for subtraction
                created_dt = datetime.fromisoformat(created_str).replace(tzinfo=timezone.utc)
            except ValueError:
                continue
            
            age_mins = (now - created_dt).total_seconds() / 60.0
            
            # Exponential backoff checks
            # Note: _poll_job fires every 10 seconds.
            # If age < 10 mins: check every time (every 10s)
            # If age < 60 mins: check ~every 1 min (1/6 chance)
            # If age > 60 mins: check ~every 5 mins (1/30 chance)
            if age_mins > 60:
                import random
                if random.random() > (1.0 / 30.0):
                    continue
            elif age_mins > 10:
                import random
                if random.random() > (1.0 / 6.0):
                    continue
            
            tasks.append(_check_one_deposit(dep, context))

        if tasks:
            await asyncio.gather(*tasks)
    except Exception as exc:
        print(f"[auto_deposit] Poll error: {exc}")


# ═════════════════════════════════════════════════════════════════════════════
# 🌐  FASTAPI WEBHOOK
# ═════════════════════════════════════════════════════════════════════════════

webhook_app = FastAPI()

# These are set by _init_job once the bot's event loop is running
_bot_ref:  Bot                            | None = None
_bot_loop: asyncio.AbstractEventLoop     | None = None


@webhook_app.post("/webhook/oxapay")
async def oxapay_webhook(request: Request):
    """
    OxaPay calls this URL whenever a deposit status changes.
    Register it in your OxaPay merchant dashboard.
    """
    body = (await request.body()).decode("utf-8")
    sig  = request.headers.get("hmac", "")

    if not sig:
        raise HTTPException(status_code=400, detail="Missing HMAC")

    # Reuses the static method from optimus-'s existing oxapay.py
    if not OxaPay.verify_webhook_signature(body, sig, OXAPAY_KEY):
        raise HTTPException(status_code=400, detail="Invalid HMAC signature")

    try:
        data = json.loads(body)
    except json.JSONDecodeError:
        raise HTTPException(status_code=400, detail="Invalid JSON")

    track_id   = str(data.get("trackId", ""))
    status     = data.get("status", "")
    
    try:
        pay_amount = float(data.get("pay_amount", data.get("payAmount", 0)))
    except (ValueError, TypeError):
        pay_amount = 0

    if pay_amount <= 0:
        return {"status": "ok"}

    # Bridge from uvicorn's thread → bot's asyncio event loop
    if _bot_ref and _bot_loop:
        asyncio.run_coroutine_threadsafe(
            process_deposit(_bot_ref, track_id, status, pay_amount, data.get("payCurrency", "")),
            _bot_loop,
        )
    else:
        # Bot loop not ready yet — the fallback poll job will catch it
        print(f"[auto_deposit] Webhook received before loop ready: {track_id} {status}")

    return {"status": "ok"}


# ═════════════════════════════════════════════════════════════════════════════
# 🔌  PUBLIC ENTRY POINT
#     Call setup_deposit_module(application) in casino v5 (1).py before
#     application.run_polling().  That's all you need to do.
# ═════════════════════════════════════════════════════════════════════════════

def setup_deposit_module(application: Application) -> None:
    """
    Wire everything into the existing PTB Application in two steps:

    Step 1 — Register Telegram handlers + polling job (happens now).
    Step 2 — Capture bot event loop + start FastAPI (happens 3 sec after
              run_polling() starts, via a run_once job).

    Usage:
        from services.auto_deposit import setup_deposit_module
        ...
        setup_deposit_module(application)
        application.run_polling()
    """

    # ── 1. Bot handlers ───────────────────────────────────────────────────────
    application.add_handler(CallbackQueryHandler(cmd_deposit, pattern=r"^crypto_deposit$"))
    application.add_handler(
        CallbackQueryHandler(cb_deposit, pattern=r"^dep_")
    )

    # ── 2. Recurring poll job ─────────────────────────────────────────────────
    application.job_queue.run_repeating(
        callback = _poll_job,
        interval = POLL_INTERVAL,
        first    = POLL_INTERVAL,  # first run after one full interval
        name     = "oxapay_deposit_poll",
    )

    # ── 3. Init job: capture event loop + start uvicorn ───────────────────────
    async def _init_job(ctx: ContextTypes.DEFAULT_TYPE) -> None:
        global _bot_ref, _bot_loop
        _bot_ref  = ctx.bot
        _bot_loop = asyncio.get_running_loop()

        def _run_uvicorn() -> None:
            uvicorn.run(
                webhook_app,
                host      = "0.0.0.0",
                port      = WEBHOOK_PORT,
                log_level = "warning",
            )

        t = threading.Thread(target=_run_uvicorn, daemon=True)
        t.start()
        print(f"[auto_deposit] Webhook server listening on :{WEBHOOK_PORT}")

        from services.ton_indexer import poll_ton_node
        _bot_loop.create_task(poll_ton_node(ctx.bot))

    application.job_queue.run_once(_init_job, when=3, name="oxapay_init")
