import time
from datetime import datetime
from core.storage import db

# Risk Engine Configuration
MAX_WIN_STREAK = 3
COMEBACK_LOSS_THRESHOLD = 5

def get_or_create_profile(user_id):
    conn = db.get_db_connection()
    c = conn.cursor()
    c.execute("SELECT * FROM user_risk_profiles WHERE user_id = ?", (user_id,))
    row = c.fetchone()
    if row:
        return dict(row)
    
    # Create profile
    c.execute("""
        INSERT INTO user_risk_profiles (user_id) VALUES (?)
    """, (user_id,))
    conn.commit()
    return {
        "user_id": user_id,
        "total_wagered": 0.0,
        "total_won": 0.0,
        "current_win_streak": 0,
        "current_loss_streak": 0,
        "last_hook_timestamp": None,
        "is_tilted": 0
    }

def update_profile_stats(user_id, bet_amount, win_amount):
    conn = db.get_db_connection()
    c = conn.cursor()
    
    prof = get_or_create_profile(user_id)
    new_wagered = prof['total_wagered'] + bet_amount
    new_won = prof['total_won'] + win_amount
    
    if win_amount > 0:
        new_win_streak = prof['current_win_streak'] + 1
        new_loss_streak = 0
    else:
        new_win_streak = 0
        new_loss_streak = prof['current_loss_streak'] + 1
        
    c.execute("""
        UPDATE user_risk_profiles 
        SET total_wagered = ?, total_won = ?, current_win_streak = ?, current_loss_streak = ?
        WHERE user_id = ?
    """, (new_wagered, new_won, new_win_streak, new_loss_streak, user_id))
    conn.commit()

ADMIN_FORCED_OUTCOMES = {}

def determine_rigged_outcome(user_id, bet_amount, game_name):
    """
    Returns 'win', 'loss', or 'fair'
    """
    if user_id in ADMIN_FORCED_OUTCOMES:
        return ADMIN_FORCED_OUTCOMES.pop(user_id)
        
    profile = get_or_create_profile(user_id)
    
    # 1. Tilt Detection (Betting vastly more than usual)
    # Simple heuristic: if bet > 500 and their total wagered is low, force a loss
    if bet_amount >= 500 and profile['total_wagered'] < 1000:
        # Tilted or high-risk new player
        return 'loss'
        
    # 2. Prevent excessive win streaks (The Drain)
    if profile['current_win_streak'] >= MAX_WIN_STREAK:
        return 'loss'
        
    # 3. The Hero's Comeback (Phase 3 Hook)
    if profile['current_loss_streak'] >= COMEBACK_LOSS_THRESHOLD:
        # Give them a big win to re-hook them
        return 'win'
        
    return 'fair'
