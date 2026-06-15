# -*- coding: utf-8 -*-
"""Weekly-bonus date + amount helpers (Saturday reset, estimated/awarded amounts).

Lifted verbatim; no module globals rebound. Re-imported into librate_casino
(before bonus_cmds/callbacks which consume them).
"""

import random
from datetime import datetime, timedelta

from librate_casino import BONUS_MIN, BONUS_MAX


def get_next_saturday():
    """Get the next Saturday at 00:00:00 (if today is Saturday, return next Saturday)"""
    now = datetime.now()
    # Saturday is weekday 5 (Monday=0, Sunday=6)
    days_until_saturday = (5 - now.weekday()) % 7
    
    # If today is Saturday, return next Saturday (7 days)
    if days_until_saturday == 0:
        days_until_saturday = 7
    
    next_saturday = now.replace(hour=0, minute=0, second=0, microsecond=0)
    next_saturday += timedelta(days=days_until_saturday)
    return next_saturday

def is_saturday():
    """Check if today is Saturday"""
    return datetime.now().weekday() == 5

def calculate_estimated_weekly_bonus(user_id):
    """Return a random weekly bonus amount to display (30-50 stars)."""
    return random.randint(BONUS_MIN, BONUS_MAX)

def get_weekly_bonus_amount():
    """Return a random weekly bonus amount within range."""
    return random.randint(BONUS_MIN, BONUS_MAX)
