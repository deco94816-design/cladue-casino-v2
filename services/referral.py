# -*- coding: utf-8 -*-
"""Referral system: code generation, lookup, rate tiers, and earning credit.

Lifted verbatim except the global-state bridge: rebound referral maps + the
STARS_TO_USD rate via ``lc.*``. Re-imported into librate_casino (after user_stats,
before bonus_cmds/gift_flow which consume it) so all call sites resolve.
"""

import secrets
import time

import librate_casino as lc
from librate_casino import db, logger, get_or_create_profile, get_user_level


def generate_referral_code():
    """Generate a unique 8-character referral code"""
    import secrets
    max_attempts = 100
    attempts = 0
    while attempts < max_attempts:
        code = secrets.token_hex(4)[:8]  # 8 characters from hex
        if code not in lc.referral_code_to_user:
            return code
        attempts += 1
    # Fallback: use timestamp-based code if all attempts fail
    import time
    code = hex(int(time.time() * 1000000))[-8:].ljust(8, '0')
    return code

def get_or_create_referral_code(user_id):
    """Get or create a referral code for a user"""
    code = db.get_referral_code(user_id)
    if not code:
        code = generate_referral_code()
        db.set_referral_code(user_id, code)
        # Keep in memory for compatibility
        lc.user_referral_codes[user_id] = code
        lc.referral_code_to_user[code] = user_id
    return code

def get_referral_rate(user_id):
    """Get referral commission rate based on user's level"""
    try:
        profile = get_or_create_profile(user_id)
        total_bets = profile.get('total_bets', 0.0)
        total_bets_usd = total_bets * lc.STARS_TO_USD
        level = get_user_level(total_bets_usd)
        
        # Rate tiers based on level
        if level <= 8:  # Steel to Bronze IV
            return 10.0
        elif level <= 12:  # Silver I to Silver IV
            return 12.0
        elif level <= 20:  # Gold I to Platinum IV
            return 15.0
        else:  # Diamond I to Diamond V
            return 20.0
    except Exception:
        return 10.0  # Default rate

def process_referral_earning(referred_user_id, loss_amount):
    """Process referral earnings when a referred user loses"""
    referrer_id = db.get_referrer(referred_user_id)
    if not referrer_id:
        # Check memory cache for compatibility
        referrer_id = lc.user_referrers.get(referred_user_id)
        if referrer_id:
            db.set_referrer(referred_user_id, referrer_id)
        else:
            return
    
    rate = get_referral_rate(referrer_id)
    earnings = (loss_amount * rate) / 100
    
    # Get current stats
    stats = db.get_referral_stats(referrer_id)
    new_lifetime = stats['lifetime_earnings'] + earnings
    new_balance = stats['withdrawable_balance'] + earnings
    
    # Update in database
    db.update_referral_stats(referrer_id, new_lifetime, new_balance)
    
    # Keep in memory for compatibility
    lc.user_referral_earnings[referrer_id] = new_lifetime
    lc.user_referral_balance[referrer_id] = new_balance
    
    logger.info(f"Referral earning: User {referred_user_id} lost {loss_amount} stars, "
                f"Referrer {referrer_id} earned {earnings} stars ({rate}%)")
