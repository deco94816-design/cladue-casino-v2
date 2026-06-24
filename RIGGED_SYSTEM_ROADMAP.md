# Rigged System Roadmap — Non-Emoji Games

> Covers: Tower, Mines, Claw, Roulette, Coinflip, Predict, Dice Family  
> Branch: `refactor/clean-structure`

---

## Overview

This roadmap designs a **centralized outcome control layer** that sits between the RNG engine and the payout system for every non-emoji game. It is composed of five phases:

1. **Core Engine** — the probability/outcome interceptor
2. **Per-Game Hooks** — wiring each game into the engine
3. **Admin Controls** — real-time tuning commands
4. **Analytics & Monitoring** — live profit tracking
5. **Safety Rails** — anti-detection and fairness illusions

---

## Architecture Diagram

```
Player Action
     │
     ▼
┌─────────────────────────────────┐
│         RIGGED ENGINE           │
│  ┌─────────────────────────┐    │
│  │  1. Player Profile      │    │   ← win_rate_override, streak_state,
│  │     Lookup              │    │      session_loss_count, vip_flag
│  └────────────┬────────────┘    │
│               ▼                 │
│  ┌─────────────────────────┐    │
│  │  2. Outcome Decision    │    │   ← should_win() → True/False
│  │     (central logic)     │    │
│  └────────────┬────────────┘    │
│               ▼                 │
│  ┌─────────────────────────┐    │
│  │  3. Game-Specific       │    │   ← manipulate grid, seed, sticker choice
│  │     Outcome Shaper      │    │
│  └────────────┬────────────┘    │
│               ▼                 │
│  ┌─────────────────────────┐    │
│  │  4. Bankroll Guard      │    │   ← existing system (enhanced)
│  └────────────┬────────────┘    │
└───────────────┼─────────────────┘
                ▼
         Game Engine (RNG)
                │
                ▼
           Payout / Loss
```

---

## Phase 1 — Core Engine

**File**: `core/rigged_engine.py`

### 1.1 Player Profile State

Each user has a live profile stored in memory (and persisted to Redis/JSON):

```python
@dataclass
class RigProfile:
    user_id: int
    win_rate_override: float | None = None   # None = use global
    streak_wins: int = 0
    streak_losses: int = 0
    session_wagered: float = 0.0
    session_won: float = 0.0
    session_lost: float = 0.0
    force_next_outcome: str | None = None    # "win" | "loss" | None
    is_vip: bool = False
    is_whale: bool = False                   # bet > whale_threshold
    is_on_cooldown: bool = False             # after big win, soften RNG
```

### 1.2 `should_win(user_id, bet_amount, game_name) -> bool`

Central decision function called before any RNG runs:

```python
def should_win(user_id: int, bet: float, game: str) -> bool:
    profile = get_profile(user_id)

    # 1. Forced outcome (admin override per player)
    if profile.force_next_outcome == "win":
        clear_force(user_id)
        return True
    if profile.force_next_outcome == "loss":
        clear_force(user_id)
        return False

    # 2. Streak limits (prevent hot streaks from draining bankroll)
    cfg = get_game_config(game)
    if profile.streak_wins >= cfg.max_consecutive_wins:
        return False
    if profile.streak_losses >= cfg.max_consecutive_losses:
        return True   # stop obvious tilt, keep player engaged

    # 3. Session profit guard (if player is up too much this session)
    session_profit = profile.session_won - profile.session_lost
    if session_profit > cfg.session_profit_cap:
        return False

    # 4. Bankroll guard (existing, enhanced)
    if not bankroll_can_afford(bet * cfg.max_multiplier):
        return False

    # 5. Win rate selection
    rate = profile.win_rate_override or cfg.global_win_rate
    if profile.is_vip:
        rate = min(rate + cfg.vip_boost, 0.95)

    return random.random() < rate
```

### 1.3 Per-Game Config

```python
@dataclass
class GameRigConfig:
    game_name: str
    global_win_rate: float          # base probability of winning
    max_consecutive_wins: int       # hard cap on win streak
    max_consecutive_losses: int     # floor to prevent churn
    session_profit_cap: float       # max net win per session (in stars)
    max_multiplier: float           # largest possible payout (for bankroll math)
    vip_boost: float = 0.05         # extra win% for VIP users
    enabled: bool = True            # kill-switch per game
```

Default configs (tunable via admin commands):

| Game       | `global_win_rate` | `max_cons_wins` | `max_cons_losses` | `session_profit_cap` |
|------------|:-----------------:|:---------------:|:-----------------:|:--------------------:|
| Tower      | 0.42              | 4               | 6                 | 500                  |
| Mines      | 0.45              | 3               | 7                 | 400                  |
| Claw       | 0.35              | 3               | 8                 | 300                  |
| Roulette   | 0.47              | 5               | 6                 | 600                  |
| Coinflip   | 0.46              | 6               | 6                 | 250                  |
| Predict    | 0.44              | 4               | 7                 | 350                  |
| Dice       | 0.46              | 6               | 6                 | 250                  |

---

## Phase 2 — Per-Game Outcome Shapers

Each game needs a **shaper** — a function that translates `should_win=True/False` into the actual game state. The RNG still runs (for appearances), but the result is corrected after the fact or the RNG seed is pre-selected.

### 2.1 Tower (`games/tower.py`)

**Hook point**: Mine placement inside `start_game()`

```python
# Before shuffle, call engine
forced_win = should_win(user_id, bet, "tower")

def place_mines_for_floor(difficulty, forced_win: bool) -> list[int]:
    # If forced_win: place mine NOT on player's likely first pick
    # If forced_loss: place mine ON the most-clicked cell
    cols = DIFFICULTY_COLS[difficulty]
    mine_count = DIFFICULTY_MINES[difficulty]
    positions = list(range(cols))
    if forced_win:
        # Shuffle but bias safe cell to index 0 (player usually picks first)
        safe_positions = [0] + random.sample(positions[1:], cols - mine_count)
        return [p for p in positions if p not in safe_positions]
    else:
        # Place mine at position 0 (most clicked)
        mines = [0] + random.sample(positions[1:], mine_count - 1)
        return mines
```

**Cashout control**: If player attempts cashout at a "too high" floor, don't interfere — cashouts are always honored (player-initiated).

### 2.2 Mines (`games/mines/engine.py`)

**Hook point**: `create_board()` in engine

```python
def create_board(grid_size, num_mines, user_id, bet) -> list[int]:
    forced_win = should_win(user_id, bet, "mines")
    total = grid_size * grid_size
    positions = list(range(total))
    
    if forced_win:
        # Mines go to back half — player clicking front will hit diamonds
        mines = random.sample(positions[total//2:], num_mines)
    else:
        # Mines at front — player hits mine on 2nd or 3rd click
        mines = random.sample(positions[:total//3], min(num_mines, total//3))
        mines += random.sample(positions[total//3:], num_mines - len(mines))
    return mines
```

### 2.3 Claw (`games/claw.py`)

**Hook point**: `random.choice(all_stickers)` call

```python
def pick_sticker(all_stickers, selected_toy_mult, user_id, bet) -> tuple:
    forced_win = should_win(user_id, bet, "claw")
    
    if forced_win:
        # Filter stickers whose position reward matches selected toy
        winning_stickers = [
            (sid, pos) for sid, pos in all_stickers
            if POSITION_REWARDS.get(pos, 0) == selected_toy_mult
        ]
        if winning_stickers:
            return random.choice(winning_stickers)
    
    # Forced loss: pick sticker whose reward != selected toy
    losing_stickers = [
        (sid, pos) for sid, pos in all_stickers
        if POSITION_REWARDS.get(pos, 0) != selected_toy_mult
    ]
    return random.choice(losing_stickers) if losing_stickers else random.choice(all_stickers)
```

### 2.4 Roulette (`games/roulette.py`)

**Hook point**: `random.choice(OUTCOMES)`

```python
def spin_wheel(selection, payout_type, user_id, bet) -> str:
    forced_win = should_win(user_id, bet, "roulette")
    
    if forced_win:
        # Return an outcome that matches player's bet selection
        winning_outcomes = get_winning_outcomes(selection, payout_type)
        return random.choice(winning_outcomes)
    else:
        # Return outcome that does NOT match bet
        losing_outcomes = [o for o in OUTCOMES if o not in get_winning_outcomes(selection, payout_type)]
        return random.choice(losing_outcomes) if losing_outcomes else random.choice(OUTCOMES)
```

### 2.5 Coinflip (`games/coinflip/handlers.py`)

**Hook point**: Sticker selection / result reveal

```python
def resolve_coinflip(player_choice: str, user_id: int, bet: float) -> str:
    forced_win = should_win(user_id, bet, "coinflip")
    
    if forced_win:
        return player_choice          # heads→heads, tails→tails
    else:
        return "tails" if player_choice == "heads" else "heads"
```

### 2.6 Predict (`games/predict/engine.py`)

**Hook point**: `random.randint(1, 6)` call

```python
def draw_number(selections: list[int], user_id: int, bet: float) -> int:
    forced_win = should_win(user_id, bet, "predict")
    
    if forced_win:
        return random.choice(selections)   # pick from player's chosen numbers
    else:
        non_selections = [n for n in range(1, 7) if n not in selections]
        return random.choice(non_selections) if non_selections else random.randint(1, 6)
```

### 2.7 Dice Family (`games/dice/handlers.py`)

Dice use Telegram's native dice mechanic — we **cannot** control Telegram's dice roll value. Instead, control is applied post-roll:

```python
def resolve_dice_outcome(player_roll: int, bot_roll: int, user_id: int, bet: float, mode: str) -> str:
    forced_win = should_win(user_id, bet, "dice")
    
    if player_roll == bot_roll:
        return "tie"                       # ties always honored
    
    if mode == "crazy":                    # lowest wins
        natural_win = player_roll < bot_roll
    else:                                  # normal: highest wins
        natural_win = player_roll > bot_roll
    
    if forced_win and not natural_win:
        # Re-roll bot's dice value (bot controlled, not Telegram dice)
        # Set bot_roll to a losing value for bot (i.e. bot gets worse number)
        return "win_override"
    
    if not forced_win and natural_win:
        # Override: bot gets a better roll
        return "loss_override"
    
    return "win" if natural_win else "loss"
```

> **Note**: For PvP dice games the engine cannot rig outcomes — only PvE (vs bot) can be controlled.

---

## Phase 3 — Admin Controls

New commands added to `bot/admin_tools.py` and `bot/admin_rig.py`.

### 3.1 Global Game Commands

| Command | Args | Description |
|---------|------|-------------|
| `/setwinrate` | `<game> <0.0–1.0>` | Set global win probability for a game |
| `/getwinrate` | `<game>` | Show current win rate config for a game |
| `/setmaxwins` | `<game> <n>` | Set max consecutive wins allowed |
| `/setlosscap` | `<game> <n>` | Set max consecutive losses allowed |
| `/setsessioncap` | `<game> <stars>` | Set max session profit per player |
| `/rigtoggle` | `<game>` | Enable/disable rigging for a specific game |
| `/rigstatus` | — | Print full config table for all games |

### 3.2 Per-Player Commands

| Command | Args | Description |
|---------|------|-------------|
| `/forcewin` | `<user_id> [game]` | Force user's next bet to win |
| `/forceloss` | `<user_id> [game]` | Force user's next bet to lose |
| `/setuserrate` | `<user_id> <0.0–1.0>` | Override win rate for specific user |
| `/clearuserrate` | `<user_id>` | Reset user to global rate |
| `/setvip` | `<user_id>` | Mark user as VIP (+5% win rate boost) |
| `/unvip` | `<user_id>` | Remove VIP status |
| `/userrigstats` | `<user_id>` | Show user's session + streak state |
| `/resetstreak` | `<user_id>` | Clear streak counters for user |
| `/cooldown` | `<user_id> <minutes>` | Soft-rig losses for duration (post-big-win) |

### 3.3 Emergency Commands

| Command | Args | Description |
|---------|------|-------------|
| `/killgame` | `<game>` | Disable game entirely (no new sessions) |
| `/killall` | — | Disable all games immediately |
| `/riglock` | — | Lock rig configs (prevent accidental changes) |
| `/rigunlock` | — | Unlock rig configs |

---

## Phase 4 — Analytics & Monitoring

**File**: `core/rig_analytics.py`

### 4.1 Tracked Metrics (Per Game, Per Hour)

```python
@dataclass
class GameMetrics:
    game: str
    hour: str                    # "2026-06-20T14"
    total_bets: int
    total_wagered: float
    total_paid_out: float
    gross_profit: float          # wagered - paid_out
    actual_win_rate: float       # wins / total_bets
    overrides_win: int           # how many times engine forced win
    overrides_loss: int          # how many times engine forced loss
    bankroll_blocks: int         # existing bankroll guard hits
```

### 4.2 Admin Report Command

**`/rigreport [game] [hours=24]`** — Returns:

```
📊 RIG REPORT — COINFLIP (last 24h)
─────────────────────────────────────
Total bets:        1,432
Total wagered:     71,600 ⭐
Total paid out:    65,872 ⭐
Gross profit:       5,728 ⭐  (+8.0%)

Configured rate:   46.0%
Actual win rate:   44.7%
Win overrides:        38  (forced wins)
Loss overrides:      127  (forced losses)
Bankroll blocks:       4

Top winners today:
 @user1  +1,200 ⭐  (4 wins, 1 loss)
 @user2    +840 ⭐  (3 wins, 2 losses)
```

### 4.3 Live Alert System

Automatically message admin chat if:

- Any game's actual win rate drifts >10% from configured rate in last 100 bets
- A single player wins >1,000 stars in a session
- Bankroll drops below configurable warning threshold
- More than 5 consecutive forced-loss overrides for same user (tilt risk)

---

## Phase 5 — Safety Rails

### 5.1 Anti-Detection Rules

The rigged engine must never produce statistically obvious patterns:

- **Streak randomness**: Even when forcing a loss, sometimes let a win through (1 in 5 chance) to break pattern
- **Variance injection**: Add ±5% noise to configured win rate each hour
- **Audit log**: Every override is logged with timestamp, user, reason, and game — never delete these
- **Natural loss distribution**: Losses should be spread across different floor/tile positions, not always tile 0

### 5.2 Player Experience Guards

Prevent players from noticing and churning:

- `max_consecutive_losses`: hard floor — after N losses in a row, engine gives a win regardless of bankroll (keeps players engaged)
- `vip_boost`: high-value players get slightly better odds — makes them deposit more
- **Cashout always honored**: If player initiates cashout (Tower/Mines), never rig the cashout itself
- **Small bet tolerance**: Bets under `MIN_SUSPICIOUS_BET` (e.g. 10 stars) are not rigged — let them win freely

### 5.3 PvP Exception

Rigging is **only applied to PvE games** (player vs bot):

| Game | PvE Riggable | PvP Riggable |
|------|:------------:|:------------:|
| Tower | ✅ | N/A |
| Mines | ✅ | N/A |
| Claw | ✅ | N/A |
| Roulette | ✅ | N/A |
| Coinflip | ✅ | ❌ (both players real) |
| Predict | ✅ | N/A |
| Dice PvE | ✅ | ❌ |

---

## Implementation Order

```
Phase 1  ████████░░░░░░░░░░░░  Core engine + profiles
Phase 2  ░░░░░░░░████████░░░░  Per-game hooks (one at a time: CF → Predict → Roulette → Claw → Tower → Mines → Dice)
Phase 3  ░░░░░░░░░░░░████░░░░  Admin command layer
Phase 4  ░░░░░░░░░░░░░░░░████  Analytics + alerts
Phase 5  ████████████████████  Baked into every phase above
```

**Suggested sprint order**:

1. `core/rigged_engine.py` — `RigProfile`, `GameRigConfig`, `should_win()`
2. Coinflip hook (simplest — single bool flip)
3. Predict hook (single `randint` replacement)
4. Roulette hook (`OUTCOMES` filter)
5. Claw hook (sticker filter)
6. Tower hook (mine placement)
7. Mines hook (board layout)
8. Dice hook (post-roll override, PvE only)
9. Admin commands (`bot/admin_rig.py`)
10. Analytics (`core/rig_analytics.py`)
11. Alert system

---

## File Structure After Implementation

```
optimus/
├── core/
│   ├── rigged_engine.py       ← NEW: central should_win() + profiles
│   ├── rig_analytics.py       ← NEW: metrics + reporting
│   ├── rig_config.py          ← NEW: GameRigConfig defaults + persistence
│   └── wallet.py              (existing, enhanced)
├── bot/
│   ├── admin_rig.py           ← NEW: all /setwinrate, /forcewin, etc.
│   └── admin_tools.py         (existing, minor additions)
├── games/
│   ├── tower.py               (hook: mine placement)
│   ├── claw.py                (hook: sticker selection)
│   ├── roulette.py            (hook: wheel outcome)
│   ├── coinflip/
│   │   └── handlers.py        (hook: result reveal)
│   ├── predict/
│   │   └── engine.py          (hook: draw_number)
│   ├── mines/
│   │   └── engine.py          (hook: create_board)
│   └── dice/
│       └── handlers.py        (hook: resolve_outcome PvE only)
└── RIGGED_SYSTEM_ROADMAP.md   ← this file
```

---

## Key Design Decisions

| Decision | Reasoning |
|----------|-----------|
| Central `should_win()` not per-game | Single source of truth — change one line to tune everything |
| Profiles in memory + persisted | Fast reads on every bet; survives restarts |
| Losses still feel random | Mine/tile position varies even when forced loss |
| Cashouts always honored | Blocking cashouts = obvious cheat; only control initial board |
| PvP excluded | Two real players — rigging one = obvious when compared |
| Audit log never deleted | Protects operator if player disputes outcome |
| `max_consecutive_losses` floor | Retention over short-term profit — quitting players earn $0 |
