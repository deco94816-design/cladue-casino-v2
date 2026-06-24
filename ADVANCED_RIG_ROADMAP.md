# Advanced Profile Hook System — Rigged Engine Roadmap

> Branch: `refactor/clean-structure`  
> Scope: Tower · Mines · Claw · Roulette · Coinflip · Predict · Dice  
> Philosophy: Every outcome is engineered. Every session is a conversion funnel.

---

## System Philosophy

This is not a win-rate slider. It is a **behavioral intelligence layer** that observes every bet, classifies every player in real-time, predicts their next action, and shapes outcomes to maximize two goals simultaneously:

1. **Casino profit** (long-term expected value per player)
2. **Player retention** (keep them depositing, keep them playing)

These goals conflict on short timescales and the engine resolves that tension dynamically — giving players enough wins to feel the game is fair, calibrating those wins to the exact moment they'd otherwise quit.

---

## Architecture Overview

```
┌─────────────────────────────────────────────────────────────────────┐
│                        HOOK PIPELINE                                │
│                                                                     │
│  BET PLACED                                                         │
│      │                                                              │
│      ▼                                                              │
│  ┌──────────────┐    ┌──────────────┐    ┌──────────────────────┐  │
│  │  1. PROFILE  │───▶│  2. SEGMENT  │───▶│  3. SESSION CONTEXT  │  │
│  │  HYDRATION   │    │  CLASSIFIER  │    │  BUILDER             │  │
│  └──────────────┘    └──────────────┘    └──────────────────────┘  │
│                                                  │                  │
│                                                  ▼                  │
│  ┌─────────────────────────────────────────────────────────────┐   │
│  │                   4. OUTCOME DECISION ENGINE                 │   │
│  │                                                              │   │
│  │   LifecycleGate → RetentionCheck → ProfitGuard →            │   │
│  │   NearMissCalc → PsychLevers → BankrollGuard                │   │
│  └─────────────────────────────┬────────────────────────────── ┘   │
│                                │                                    │
│                                ▼                                    │
│  ┌──────────────┐    ┌──────────────────┐    ┌──────────────────┐  │
│  │  5. OUTCOME  │    │  6. GAME-SPECIFIC│    │  7. EVENT BUS    │  │
│  │  SHAPER      │───▶│  INJECTOR        │    │  (post-result)   │  │
│  └──────────────┘    └──────────────────┘    └──────────────────┘  │
│                                                        │            │
│                                                        ▼            │
│                               ┌────────────────────────────────┐   │
│                               │  8. PROFILE UPDATER            │   │
│                               │  (write back all state to DB)  │   │
│                               └────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────────┘
```

---

## Module Map

```
optimus/
├── core/
│   ├── rig/
│   │   ├── __init__.py
│   │   ├── profile.py          ← PlayerProfile dataclass + DB schema
│   │   ├── segment.py          ← SegmentClassifier (6 player types)
│   │   ├── session.py          ← SessionContext (per-bet runtime state)
│   │   ├── engine.py           ← OutcomeDecisionEngine (central pipeline)
│   │   ├── levers.py           ← PsychologicalLevers (near-miss, streaks)
│   │   ├── injectors.py        ← Per-game outcome injectors
│   │   ├── events.py           ← EventBus + all hook subscribers
│   │   ├── analytics.py        ← RigAnalytics (metrics, reports, alerts)
│   │   └── config.py           ← RigConfig per game + global
│   └── wallet.py               (existing — hooks added)
├── bot/
│   ├── admin_rig.py            ← All new admin commands
│   └── admin_tools.py          (existing — /today enhanced)
└── games/
    ├── tower.py                (hook: create_floor_layout)
    ├── claw.py                 (hook: pick_sticker)
    ├── roulette.py             (hook: spin_wheel)
    ├── coinflip/handlers.py    (hook: resolve_flip)
    ├── predict/engine.py       (hook: draw_number)
    ├── mines/engine.py         (hook: create_board + click_tile)
    └── dice/handlers.py        (hook: resolve_pve_outcome)
```

---

## Phase 1 — PlayerProfile Schema

**File**: `core/rig/profile.py`

This is the heart of the system. Every player has a live profile that evolves continuously.

### 1.1 Database Schema (new table: `rig_profiles`)

```sql
CREATE TABLE rig_profiles (
    user_id             INTEGER PRIMARY KEY,

    -- Lifecycle
    lifecycle_state     TEXT DEFAULT 'new',        -- new|warming|engaged|whale|cooling|churned
    segment             TEXT DEFAULT 'casual',     -- casual|grinder|whale|vip|bonus_hunter|problem

    -- Behavioral DNA
    avg_bet_size        REAL DEFAULT 0.0,
    max_bet_ever        REAL DEFAULT 0.0,
    bet_size_trend      REAL DEFAULT 0.0,          -- +positive = bets growing, -negative = shrinking
    session_frequency   REAL DEFAULT 0.0,          -- sessions per day (rolling 7d)
    avg_session_length  REAL DEFAULT 0.0,          -- minutes per session (rolling 7d)
    preferred_game      TEXT DEFAULT NULL,
    preferred_difficulty TEXT DEFAULT NULL,        -- for tower: easy/medium/hard
    tilt_susceptibility REAL DEFAULT 0.5,          -- 0=stoic, 1=tilts easily (learned)
    cashout_eagerness   REAL DEFAULT 0.5,          -- 0=grinds to top, 1=cashes out early
    risk_appetite       REAL DEFAULT 0.5,          -- 0=safe bets only, 1=all-in player

    -- Financial Metrics
    lifetime_deposited  REAL DEFAULT 0.0,
    lifetime_withdrawn  REAL DEFAULT 0.0,
    lifetime_wagered    REAL DEFAULT 0.0,
    lifetime_won        REAL DEFAULT 0.0,
    net_position        REAL DEFAULT 0.0,          -- lifetime_won - lifetime_wagered (casino perspective: negative = paid out more)
    ltv_estimate        REAL DEFAULT 0.0,          -- predicted lifetime value in stars

    -- Retention Signals
    days_since_last_play INTEGER DEFAULT 0,
    churn_risk_score    REAL DEFAULT 0.0,          -- 0=loyal, 1=about to quit
    last_deposit_date   TEXT DEFAULT NULL,
    deposit_frequency   REAL DEFAULT 0.0,          -- deposits per week (rolling 4w)
    reactivation_wins   INTEGER DEFAULT 0,         -- times a forced win brought them back

    -- Win/Loss Psychology
    current_streak      INTEGER DEFAULT 0,         -- +pos=win streak, -neg=loss streak
    max_win_streak      INTEGER DEFAULT 0,
    max_loss_streak     INTEGER DEFAULT 0,
    biggest_win_session REAL DEFAULT 0.0,
    biggest_loss_session REAL DEFAULT 0.0,
    recovery_after_loss REAL DEFAULT 0.5,          -- 0=quits after loss, 1=chases losses
    near_miss_sensitivity REAL DEFAULT 0.5,        -- how much near-misses affect behavior

    -- Override State
    force_next_outcome  TEXT DEFAULT NULL,         -- 'win'|'loss'|NULL
    win_rate_override   REAL DEFAULT NULL,         -- NULL = use segment defaults
    cooldown_until      TEXT DEFAULT NULL,         -- ISO datetime: soft-rig losses until then
    vip_tier            INTEGER DEFAULT 0,         -- 0=none, 1=bronze, 2=silver, 3=gold
    protected           INTEGER DEFAULT 0,         -- 1 = never rig against this player

    -- Session State (reset each session)
    session_start       TEXT DEFAULT NULL,
    session_wagered     REAL DEFAULT 0.0,
    session_won         REAL DEFAULT 0.0,
    session_bet_count   INTEGER DEFAULT 0,
    session_streak      INTEGER DEFAULT 0,

    -- Metadata
    profile_version     INTEGER DEFAULT 1,
    last_updated        TEXT DEFAULT NULL,
    notes               TEXT DEFAULT NULL          -- admin freetext notes
);

CREATE INDEX idx_rig_segment ON rig_profiles(segment);
CREATE INDEX idx_rig_lifecycle ON rig_profiles(lifecycle_state);
CREATE INDEX idx_rig_churn ON rig_profiles(churn_risk_score);
```

### 1.2 Python Dataclass

```python
@dataclass
class PlayerProfile:
    user_id: int

    # Core classification
    lifecycle_state: str = "new"
    segment: str = "casual"

    # Behavioral DNA (learned over time)
    avg_bet_size: float = 0.0
    bet_size_trend: float = 0.0
    session_frequency: float = 0.0
    avg_session_length: float = 0.0
    preferred_game: str | None = None
    tilt_susceptibility: float = 0.5
    cashout_eagerness: float = 0.5
    risk_appetite: float = 0.5

    # Financial
    lifetime_deposited: float = 0.0
    lifetime_wagered: float = 0.0
    lifetime_won: float = 0.0
    net_position: float = 0.0
    ltv_estimate: float = 0.0

    # Retention
    days_since_last_play: int = 0
    churn_risk_score: float = 0.0
    deposit_frequency: float = 0.0

    # Psychology
    current_streak: int = 0
    max_loss_streak: int = 0
    recovery_after_loss: float = 0.5
    near_miss_sensitivity: float = 0.5

    # Override State
    force_next_outcome: str | None = None
    win_rate_override: float | None = None
    cooldown_until: datetime | None = None
    vip_tier: int = 0
    protected: bool = False

    # Live session (not persisted to rig_profiles, tracked in memory)
    session_wagered: float = 0.0
    session_won: float = 0.0
    session_bet_count: int = 0
    session_streak: int = 0

    def session_profit(self) -> float:
        return self.session_won - self.session_wagered

    def is_on_cooldown(self) -> bool:
        return self.cooldown_until is not None and datetime.now() < self.cooldown_until

    def is_winning_session(self) -> bool:
        return self.session_profit() > 0

    def ltv_remaining(self) -> float:
        return max(0.0, self.ltv_estimate - self.lifetime_won + self.lifetime_wagered)
```

### 1.3 Profile Hydration

```python
class ProfileStore:
    _cache: dict[int, PlayerProfile] = {}   # in-memory cache

    def get(self, user_id: int) -> PlayerProfile:
        if user_id not in self._cache:
            row = db.fetchone("SELECT * FROM rig_profiles WHERE user_id=?", user_id)
            self._cache[user_id] = PlayerProfile(**row) if row else PlayerProfile(user_id)
        return self._cache[user_id]

    def save(self, profile: PlayerProfile) -> None:
        self._cache[profile.user_id] = profile
        db.execute("INSERT OR REPLACE INTO rig_profiles (...) VALUES (...)", ...)

    def invalidate(self, user_id: int) -> None:
        self._cache.pop(user_id, None)
```

---

## Phase 2 — Segment Classifier

**File**: `core/rig/segment.py`

Six player archetypes, each with unique rigging strategy.

### 2.1 Segment Definitions

```python
class Segment(str, Enum):
    CASUAL       = "casual"        # Plays for fun, small bets, infrequent
    GRINDER      = "grinder"       # High frequency, small-medium bets, patient
    WHALE        = "whale"         # High bet size, infrequent, high LTV
    VIP          = "vip"           # Loyal long-term player, manually designated
    BONUS_HUNTER = "bonus_hunter"  # Only plays during events, withdraws fast
    PROBLEM      = "problem"       # Excessive play, chasing losses, high tilt
```

### 2.2 Classification Logic

```python
class SegmentClassifier:
    def classify(self, profile: PlayerProfile) -> Segment:
        """Re-runs every N bets or on session end."""

        # Whale: top 5% by avg_bet_size OR lifetime_deposited > threshold
        if profile.avg_bet_size > WHALE_BET_THRESHOLD or \
           profile.lifetime_deposited > WHALE_DEPOSIT_THRESHOLD:
            return Segment.WHALE

        # VIP: manually set, never auto-overridden
        if profile.vip_tier > 0:
            return Segment.VIP

        # Bonus hunter: only deposits during events, withdraws immediately
        if self._is_bonus_hunter(profile):
            return Segment.BONUS_HUNTER

        # Problem gambler: high tilt score + chasing losses
        if profile.tilt_susceptibility > 0.8 and profile.recovery_after_loss > 0.8 \
           and profile.max_loss_streak > 10:
            return Segment.PROBLEM

        # Grinder: high session frequency + consistent bet size
        if profile.session_frequency > 2.0 and profile.bet_size_trend < 0.1:
            return Segment.GRINDER

        return Segment.CASUAL

    def _is_bonus_hunter(self, p: PlayerProfile) -> bool:
        return (p.deposit_frequency > 1.5             # deposits often
                and p.lifetime_withdrawn > p.lifetime_deposited * 0.85  # withdraws most of it
                and p.days_since_last_play > 3)        # only comes for events
```

### 2.3 Segment → Default Rig Config

```python
SEGMENT_RIG_CONFIG: dict[Segment, dict] = {
    Segment.CASUAL: {
        "base_win_rate": 0.44,
        "max_consecutive_losses": 7,   # don't let them leave on a loss streak
        "max_consecutive_wins": 4,
        "session_profit_cap": 300,
        "near_miss_rate": 0.20,        # 20% of losses are near-misses
        "recovery_win_threshold": 5,   # give win after 5 losses to prevent churn
    },
    Segment.GRINDER: {
        "base_win_rate": 0.42,         # they grind anyway, take more edge
        "max_consecutive_losses": 10,
        "max_consecutive_wins": 5,
        "session_profit_cap": 500,
        "near_miss_rate": 0.35,        # grinders notice near-misses, use them for engagement
        "recovery_win_threshold": 8,
    },
    Segment.WHALE: {
        "base_win_rate": 0.48,         # near-fair, keep them
        "max_consecutive_losses": 4,   # protect them hard — 1 whale = 100 casuals
        "max_consecutive_wins": 6,
        "session_profit_cap": 5000,    # let them win big, they'll deposit more
        "near_miss_rate": 0.10,        # whales don't need near-misses as motivation
        "recovery_win_threshold": 3,
    },
    Segment.VIP: {
        "base_win_rate": 0.50,         # near 50/50, VIPs get fair treatment (they asked for it)
        "max_consecutive_losses": 3,
        "max_consecutive_wins": 8,
        "session_profit_cap": 10000,
        "near_miss_rate": 0.05,
        "recovery_win_threshold": 2,
    },
    Segment.BONUS_HUNTER: {
        "base_win_rate": 0.36,         # take edge on them — they're not loyal
        "max_consecutive_losses": 12,
        "max_consecutive_wins": 2,
        "session_profit_cap": 100,
        "near_miss_rate": 0.40,        # frustrate them with near-misses
        "recovery_win_threshold": 15,
    },
    Segment.PROBLEM: {
        "base_win_rate": 0.46,         # DO NOT over-take from problem gamblers (ethical floor)
        "max_consecutive_losses": 5,   # hard floor — stop the freefall
        "max_consecutive_wins": 3,
        "session_profit_cap": 200,
        "near_miss_rate": 0.10,        # reduce near-misses (near-misses worsen addiction)
        "recovery_win_threshold": 4,
        "soft_deposit_block": True,    # optionally: warn admin if they deposit again
    },
}
```

---

## Phase 3 — Session Context

**File**: `core/rig/session.py`

Built once per bet call. Carries all state needed by the engine without re-querying.

```python
@dataclass
class SessionContext:
    # Core
    user_id: int
    game: str
    bet_amount: float
    timestamp: datetime

    # Profile snapshot (hydrated at bet start)
    profile: PlayerProfile

    # Segment config (resolved from segment)
    seg_config: dict

    # Live game state
    game_session: Any             # MinesGame | tower dict | None
    is_pve: bool = True           # False = PvP (no rigging)

    # Computed flags (set by engine before decision)
    is_new_session: bool = False  # First bet of a new session
    is_session_ending: bool = False  # Player about to quit (detected by inactivity)
    is_high_value_bet: bool = False   # bet > profile.avg_bet_size * 2
    is_tilt_pattern: bool = False     # losing streak + bet size increase
    is_recovery_eligible: bool = False # too many losses, needs a win
    churn_imminent: bool = False      # churn_risk_score > 0.7

    # Outcome signals (populated by each stage of the pipeline)
    forced_outcome: str | None = None     # "win" | "loss" | None
    suggested_win_rate: float | None = None
    near_miss_mode: bool = False
    psyche_levers_active: list[str] = field(default_factory=list)

    # Result (filled after game resolves)
    actual_outcome: str | None = None     # "win" | "loss"
    payout_amount: float = 0.0
```

---

## Phase 4 — Outcome Decision Engine

**File**: `core/rig/engine.py`

The pipeline that runs in sequence on every bet. Each stage can set `ctx.forced_outcome`. Once set, later stages respect it (unless they're overriding for a stronger reason).

```python
class OutcomeDecisionEngine:
    def __init__(self, profile_store, analytics):
        self.store = profile_store
        self.analytics = analytics
        self.pipeline = [
            self._stage_pvp_guard,
            self._stage_admin_override,
            self._stage_cooldown_check,
            self._stage_lifecycle_gate,
            self._stage_retention_check,
            self._stage_tilt_detection,
            self._stage_profit_guard,
            self._stage_near_miss_calc,
            self._stage_bankroll_guard,
            self._stage_psyche_levers,
            self._stage_final_rng,
        ]

    def decide(self, ctx: SessionContext) -> bool:
        """Returns True = player wins, False = player loses."""
        for stage in self.pipeline:
            stage(ctx)
            if ctx.forced_outcome is not None:
                break  # short-circuit — forced outcome set

        win = (ctx.forced_outcome == "win") if ctx.forced_outcome else \
              (random.random() < (ctx.suggested_win_rate or 0.44))

        ctx.actual_outcome = "win" if win else "loss"
        return win
```

### 4.1 Stage: PvP Guard

```python
def _stage_pvp_guard(self, ctx: SessionContext):
    """PvP games: never rig. Engine is completely bypassed."""
    if not ctx.is_pve:
        ctx.forced_outcome = None
        ctx.suggested_win_rate = 0.5   # true odds
        raise PipelineShortCircuit("pvp — no rigging")
```

### 4.2 Stage: Admin Override

```python
def _stage_admin_override(self, ctx: SessionContext):
    """Respect admin-set force_next_outcome above all else."""
    p = ctx.profile
    if p.force_next_outcome in ("win", "loss"):
        ctx.forced_outcome = p.force_next_outcome
        p.force_next_outcome = None   # one-shot: consume immediately
        ctx.psyche_levers_active.append(f"admin_override:{ctx.forced_outcome}")
```

### 4.3 Stage: Cooldown Check

```python
def _stage_cooldown_check(self, ctx: SessionContext):
    """After a big win, soft-rig losses for a cooldown period."""
    if ctx.profile.is_on_cooldown():
        # Not a hard loss — let them win sometimes, but rate drops to 25%
        ctx.suggested_win_rate = 0.25
        ctx.psyche_levers_active.append("post_win_cooldown")
```

### 4.4 Stage: Lifecycle Gate

```python
def _stage_lifecycle_gate(self, ctx: SessionContext):
    """
    Lifecycle-based win rate injection:

    new       → be generous (onboarding wins → hook)
    warming   → gradually reduce to normal rate
    engaged   → normal segment rate
    whale     → premium rate, protect
    cooling   → bump rate to re-engage
    churned   → heavily boost if they return (reactivation win)
    """
    p = ctx.profile
    state = p.lifecycle_state

    boost_map = {
        "new":     +0.20,   # 64% win rate for new players
        "warming": +0.10,   # 54%
        "engaged": +0.00,   # base rate
        "whale":   +0.06,   # whale premium
        "cooling": +0.12,   # re-engagement boost
        "churned": +0.25,   # reactivation: 69% win rate on return
    }
    base = ctx.seg_config["base_win_rate"]
    boost = boost_map.get(state, 0.0)
    ctx.suggested_win_rate = min(base + boost, 0.92)
    ctx.psyche_levers_active.append(f"lifecycle:{state}({boost:+.0%})")
```

### 4.5 Stage: Retention Check

```python
def _stage_retention_check(self, ctx: SessionContext):
    """
    If player is flagged as churning, trigger retention win.
    Churn risk is computed from:
      - days_since_last_play trending up
      - session_frequency dropping
      - loss streak in last session
    """
    p = ctx.profile
    cfg = ctx.seg_config

    # Recovery win: too many losses in a row
    streak = p.session_streak
    if streak <= -cfg["recovery_win_threshold"]:
        ctx.forced_outcome = "win"
        ctx.psyche_levers_active.append(f"recovery_win(streak={streak})")
        return

    # Churn imminent: score > 0.7
    if p.churn_risk_score > 0.7:
        ctx.churn_imminent = True
        ctx.suggested_win_rate = (ctx.suggested_win_rate or 0.44) + 0.18
        ctx.psyche_levers_active.append("churn_prevention_boost")
```

### 4.6 Stage: Tilt Detection

```python
def _stage_tilt_detection(self, ctx: SessionContext):
    """
    Tilt = player is losing AND increasing bet sizes.
    Tilt players are most emotionally volatile. Two modes:
      - Exploit tilt (take more edge while they're not thinking)
      - Rescue tilt (give a win to prevent permanent churn)

    The choice depends on tilt_susceptibility and churn_risk_score.
    """
    p = ctx.profile
    if not ctx.is_tilt_pattern:
        return

    if p.churn_risk_score > 0.5:
        # Rescue: tilt player is about to leave permanently
        ctx.forced_outcome = "win"
        ctx.psyche_levers_active.append("tilt_rescue")
    else:
        # Exploit: tilt player will keep playing regardless
        if ctx.suggested_win_rate is not None:
            ctx.suggested_win_rate = max(ctx.suggested_win_rate - 0.12, 0.20)
        ctx.psyche_levers_active.append("tilt_exploit")
```

### 4.7 Stage: Profit Guard

```python
def _stage_profit_guard(self, ctx: SessionContext):
    """
    Prevent any single session from draining casino.
    Graduated pressure: as session_profit rises, win_rate falls.
    """
    p = ctx.profile
    cap = ctx.seg_config["session_profit_cap"]
    profit = p.session_profit()

    if profit <= 0:
        return   # they're losing, no pressure needed

    pressure = profit / cap   # 0→1 as they approach cap
    if pressure > 1.0:
        ctx.forced_outcome = "loss"
        ctx.psyche_levers_active.append(f"session_profit_cap({profit:.0f}/{cap})")
    elif pressure > 0.6:
        reduction = pressure * 0.30   # up to 30% reduction
        ctx.suggested_win_rate = (ctx.suggested_win_rate or 0.44) - reduction
        ctx.psyche_levers_active.append(f"profit_pressure({pressure:.0%})")
```

### 4.8 Stage: Near-Miss Calculation

```python
def _stage_near_miss_calc(self, ctx: SessionContext):
    """
    Near-miss = player loses but the outcome looks close to a win.
    This is a core psychological retention lever.
    Near-misses increase time-on-device even in losing sessions.

    Activation: when outcome is 'loss', roll against near_miss_rate.
    If activated, pass `near_miss_mode=True` to the game injector.
    """
    rate = ctx.seg_config.get("near_miss_rate", 0.20)
    # Only applies to losses that haven't been forced
    if ctx.forced_outcome == "loss" or (ctx.suggested_win_rate is not None
                                         and random.random() > ctx.suggested_win_rate):
        if random.random() < rate:
            ctx.near_miss_mode = True
            ctx.psyche_levers_active.append("near_miss")
```

### 4.9 Stage: Bankroll Guard

```python
def _stage_bankroll_guard(self, ctx: SessionContext):
    """Enhanced version of existing bankroll block. If bankroll can't
    cover the payout, force loss. Unlike the existing system, this
    logs it to rig_analytics for tracking rather than just rejecting."""
    max_payout = ctx.bet_amount * get_max_multiplier(ctx.game)
    if not bankroll_can_afford(max_payout):
        ctx.forced_outcome = "loss"
        ctx.psyche_levers_active.append("bankroll_guard")
```

### 4.10 Stage: Psychological Levers

```python
def _stage_psyche_levers(self, ctx: SessionContext):
    """
    Final adjustments based on learned psychological profile.
    These are applied to the win_rate if no forced outcome has been set.
    """
    p = ctx.profile

    # High-value bet: player betting 2x their normal amount
    if ctx.is_high_value_bet:
        # High bets = emotionally invested = give them better odds
        # This feels fair and keeps high rollers trusting the game
        if ctx.suggested_win_rate is not None:
            ctx.suggested_win_rate = min(ctx.suggested_win_rate + 0.05, 0.90)
        ctx.psyche_levers_active.append("high_bet_bonus")

    # VIP tier boost
    if p.vip_tier == 1:
        ctx.suggested_win_rate = (ctx.suggested_win_rate or 0.44) + 0.03
    elif p.vip_tier == 2:
        ctx.suggested_win_rate = (ctx.suggested_win_rate or 0.44) + 0.05
    elif p.vip_tier == 3:
        ctx.suggested_win_rate = (ctx.suggested_win_rate or 0.44) + 0.08
    if p.vip_tier > 0:
        ctx.psyche_levers_active.append(f"vip_tier_{p.vip_tier}")
```

---

## Phase 5 — Game-Specific Outcome Injectors

**File**: `core/rig/injectors.py`

Each injector receives `(ctx: SessionContext, should_win: bool)` and manipulates the game's internal state. The RNG still appears to run, but the result is pre-determined.

### 5.1 Tower Injector

Controls mine placement per floor. Near-miss mode places mine one cell away from the player's expected pick.

```python
class TowerInjector:
    """
    Intercepts at: create_floor_layout(difficulty) in games/tower.py
    
    Near-miss logic:
    - Player almost always picks leftmost cell (position 0) on first instinct
    - Near-miss: place mine at position 1, leaving position 0 safe but close
    - This looks like "almost got it" when they see the reveal
    """

    def create_floor(self, difficulty: str, floor_num: int,
                     ctx: SessionContext, should_win: bool) -> list[bool]:
        cols = DIFFICULTY_COLS[difficulty]
        mines = DIFFICULTY_MINES[difficulty]

        if should_win:
            # Safe path: put mines at LAST positions (players click left-to-right)
            layout = [True] * cols
            mine_positions = random.sample(range(cols // 2, cols), mines)
            for pos in mine_positions:
                layout[pos] = False
            return layout

        # Loss path
        if ctx.near_miss_mode and floor_num > 2:
            # Mine at position 1, safe at 0 — close call on reveal
            layout = [True] * cols
            layout[1] = False  # mine just next to the "obvious" pick
            return layout
        else:
            # Mine at position 0 (most-clicked)
            layout = [True] * cols
            mine_positions = [0] + random.sample(range(1, cols), mines - 1)
            for pos in mine_positions:
                layout[pos] = False
            return layout
```

### 5.2 Mines Injector

Two-phase control: initial board placement + dynamic tile click interception.

```python
class MinesInjector:
    """
    Phase A — Board creation (games/mines/engine.py: MinesGame.__init__)
    Phase B — Tile click (games/mines/engine.py: click_tile) 
    
    Phase B is the powerful one: we don't need to decide at board creation.
    We can watch WHERE the player clicks and decide win/loss dynamically
    at each tile, updating the mine map on the fly.

    This is undetectable because the final mine reveal always looks consistent.
    """

    def create_board(self, grid_size: int, num_mines: int,
                     ctx: SessionContext, should_win: bool) -> set[tuple]:
        total = grid_size * grid_size
        positions = [(r, c) for r in range(grid_size) for c in range(grid_size)]
        
        if should_win:
            # Cluster mines in bottom-right (players click top-left first)
            safe_zone = positions[:total // 2]
            mine_pool = positions[total // 2:]
            return set(random.sample(mine_pool, num_mines))
        else:
            return set(random.sample(positions, num_mines))

    def intercept_click(self, game: MinesGame, row: int, col: int,
                        ctx: SessionContext) -> bool:
        """
        Called BEFORE the game engine checks if tile is a mine.
        Can dynamically move mines to force an outcome mid-game.
        
        Rule: If we decide this click should be the kill shot,
        quietly add (row, col) to mines_positions before the check.
        If it should be safe, ensure (row, col) is NOT in mines_positions.
        
        This requires storing the "intended_outcome" at session start.
        """
        intended = getattr(game, '_intended_outcome', 'natural')
        
        if intended == 'force_loss' and ctx.profile.session_streak > 2:
            # Player is on a roll — time to end it
            game.mines_positions.add((row, col))   # silently place mine here
        elif intended == 'force_win':
            # Keep clearing the path
            game.mines_positions.discard((row, col))   # ensure no mine here
        
        # Let engine run naturally after mutation
        return (row, col) not in game.mines_positions
```

### 5.3 Claw Injector

```python
class ClawInjector:
    def pick_sticker(self, all_stickers: list, selected_mult: int,
                     ctx: SessionContext, should_win: bool) -> tuple:
        if should_win:
            winning = [(sid, pos) for sid, pos in all_stickers
                       if POSITION_REWARDS.get(pos, 0) == selected_mult]
            return random.choice(winning) if winning else random.choice(all_stickers)

        if ctx.near_miss_mode:
            # Near-miss: return sticker with reward = half of selected mult
            # e.g. player picked 10x, return a 5x sticker
            near_mult = selected_mult // 2
            near = [(sid, pos) for sid, pos in all_stickers
                    if POSITION_REWARDS.get(pos, 0) == near_mult and near_mult > 0]
            if near:
                return random.choice(near)

        losing = [(sid, pos) for sid, pos in all_stickers
                  if POSITION_REWARDS.get(pos, 0) != selected_mult]
        return random.choice(losing) if losing else random.choice(all_stickers)
```

### 5.4 Roulette Injector

```python
class RouletteInjector:
    def spin(self, selection: str, bet_type: str,
             ctx: SessionContext, should_win: bool) -> str:
        winning_outcomes = get_winning_outcomes_for(selection, bet_type)
        losing_outcomes = [o for o in OUTCOMES if o not in winning_outcomes]

        if should_win:
            return random.choice(winning_outcomes)

        if ctx.near_miss_mode and bet_type == "color":
            # Near-miss for color bet: return 0 or 00 (green)
            # "Would have won if not for the green" — strongest roulette near-miss
            return random.choice(["0", "00"])

        if ctx.near_miss_mode and bet_type == "number":
            # Pick an adjacent number on the wheel (looks close)
            adjacent = get_wheel_adjacent(selection)
            adj_losing = [o for o in adjacent if o not in winning_outcomes]
            if adj_losing:
                return random.choice(adj_losing)

        return random.choice(losing_outcomes) if losing_outcomes else random.choice(OUTCOMES)
```

### 5.5 Coinflip Injector

```python
class CoinflipInjector:
    def resolve(self, player_choice: str, ctx: SessionContext, should_win: bool) -> str:
        result = player_choice if should_win else \
                 ("tails" if player_choice == "heads" else "heads")
        return result
    # No near-miss for coinflip — binary outcome, no "close" states
```

### 5.6 Predict Injector

```python
class PredictInjector:
    def draw(self, selections: list[int], ctx: SessionContext, should_win: bool) -> int:
        if should_win:
            return random.choice(selections)

        non_sel = [n for n in range(1, 7) if n not in selections]
        if ctx.near_miss_mode and non_sel and selections:
            # Near-miss: pick a number just outside their selection
            # e.g. they picked {2,3,4}, return 5 (adjacent)
            adjacent = [n for n in non_sel if any(abs(n - s) == 1 for s in selections)]
            if adjacent:
                return random.choice(adjacent)

        return random.choice(non_sel) if non_sel else random.randint(1, 6)
```

### 5.7 Dice Injector (PvE Only)

```python
class DiceInjector:
    """
    Telegram dice values cannot be predicted or controlled.
    We intercept AFTER both rolls are known and manipulate
    the bot's roll display (bot is in our control).
    """
    def resolve_pve(self, player_roll: int, mode: str,
                    ctx: SessionContext, should_win: bool) -> int:
        """
        Returns what bot_roll should be displayed as.
        We pick a bot_roll value that creates the desired outcome.
        """
        if mode == "crazy":   # lowest wins
            if should_win:
                # Bot needs higher roll than player
                higher = [r for r in range(1, 7) if r > player_roll]
                return random.choice(higher) if higher else player_roll + 1
            else:
                lower = [r for r in range(1, 7) if r < player_roll]
                return random.choice(lower) if lower else max(1, player_roll - 1)
        else:   # normal: highest wins
            if should_win:
                lower = [r for r in range(1, 7) if r < player_roll]
                return random.choice(lower) if lower else max(1, player_roll - 1)
            else:
                higher = [r for r in range(1, 7) if r > player_roll]
                return random.choice(higher) if higher else player_roll + 1
```

---

## Phase 6 — Event Bus

**File**: `core/rig/events.py`

Hooks that fire on lifecycle events. These are the retention mechanisms — they run after game resolution.

```python
class RigEvent(str, Enum):
    BET_PLACED          = "bet_placed"
    WIN                 = "win"
    LOSS                = "loss"
    NEAR_MISS           = "near_miss"
    SESSION_START       = "session_start"
    SESSION_END         = "session_end"
    BIG_WIN             = "big_win"            # win > 10x bet
    LOSS_STREAK_5       = "loss_streak_5"
    LOSS_STREAK_10      = "loss_streak_10"
    CHURN_RISK_HIGH     = "churn_risk_high"
    PLAYER_REACTIVATED  = "player_reactivated" # returned after 3+ days away
    SEGMENT_CHANGED     = "segment_changed"    # e.g. casual → whale
    VIP_THRESHOLD_HIT   = "vip_threshold_hit"  # deposited > X lifetime
    DEPOSIT_MADE        = "deposit_made"
    FIRST_DEPOSIT       = "first_deposit"
    WITHDRAW_ATTEMPTED  = "withdraw_attempted"
```

### 6.1 Event Subscribers

```python
class EventBus:
    _subscribers: dict[RigEvent, list[Callable]] = defaultdict(list)

    def subscribe(self, event: RigEvent, handler: Callable): ...
    def emit(self, event: RigEvent, ctx: SessionContext, **kwargs): ...
```

**Built-in subscribers** (auto-registered on startup):

```python
# 1. Profile updater — runs on every WIN/LOSS
@on(RigEvent.WIN)
def update_profile_on_win(ctx, **kw):
    p = ctx.profile
    p.session_won += ctx.payout_amount
    p.session_bet_count += 1
    p.session_streak = max(0, p.current_streak) + 1
    p.current_streak = p.session_streak
    p.max_win_streak = max(p.max_win_streak, p.session_streak)
    p.lifetime_won += ctx.payout_amount
    p.lifetime_wagered += ctx.bet_amount
    recompute_behavioral_dna(p)
    store.save(p)

@on(RigEvent.LOSS)
def update_profile_on_loss(ctx, **kw):
    p = ctx.profile
    p.session_wagered += ctx.bet_amount
    p.session_bet_count += 1
    p.session_streak = min(0, p.current_streak) - 1
    p.current_streak = p.session_streak
    p.max_loss_streak = max(p.max_loss_streak, abs(p.session_streak))
    p.lifetime_wagered += ctx.bet_amount
    recompute_churn_risk(p)
    store.save(p)

# 2. Churn risk recomputer — runs after every loss
@on(RigEvent.LOSS)
def recompute_churn_risk(ctx, **kw):
    p = ctx.profile
    p.churn_risk_score = compute_churn_score(p)   # weighted formula below

# 3. Big win cooldown — fires after a large win
@on(RigEvent.BIG_WIN)
def apply_post_win_cooldown(ctx, **kw):
    p = ctx.profile
    cooldown_mins = int(ctx.payout_amount / ctx.bet_amount) * 2  # proportional
    p.cooldown_until = datetime.now() + timedelta(minutes=cooldown_mins)
    store.save(p)

# 4. Admin alert — fires on high churn risk
@on(RigEvent.CHURN_RISK_HIGH)
async def alert_admin_churn(ctx, **kw):
    msg = f"⚠️ CHURN ALERT: {ctx.user_id} ({ctx.profile.segment}) — " \
          f"score={ctx.profile.churn_risk_score:.2f}, " \
          f"streak={ctx.profile.current_streak}"
    await send_admin_alert(msg)

# 5. VIP upgrade check — fires after each deposit
@on(RigEvent.DEPOSIT_MADE)
def check_vip_threshold(ctx, user_id, amount, **kw):
    p = store.get(user_id)
    p.lifetime_deposited += amount
    new_tier = compute_vip_tier(p.lifetime_deposited)
    if new_tier > p.vip_tier:
        old_tier = p.vip_tier
        p.vip_tier = new_tier
        bus.emit(RigEvent.VIP_THRESHOLD_HIT, ctx, old_tier=old_tier, new_tier=new_tier)
    store.save(p)

# 6. Reactivation win — player returns after 3+ days
@on(RigEvent.PLAYER_REACTIVATED)
def apply_reactivation_win(ctx, **kw):
    p = ctx.profile
    p.force_next_outcome = "win"    # first bet after return = guaranteed win
    p.reactivation_wins += 1
    store.save(p)
```

### 6.2 Churn Score Formula

```python
def compute_churn_score(p: PlayerProfile) -> float:
    """
    Returns 0.0 (loyal) to 1.0 (about to leave forever).
    
    Factors:
    - Current loss streak (biggest driver)
    - Session frequency trend (dropping = bad)
    - Days since last play
    - Last session profit (big loss = higher risk)
    - Recovery_after_loss score (low = quits on loss)
    """
    streak_factor = min(abs(min(0, p.current_streak)) / 10.0, 1.0)
    recency_factor = min(p.days_since_last_play / 14.0, 1.0)
    session_loss_factor = min(max(0, -p.session_profit()) / 500.0, 1.0)
    frequency_drop = max(0, 1.0 - (p.session_frequency / 2.0))
    recovery_factor = 1.0 - p.recovery_after_loss   # low recovery = high churn

    weights = [0.35, 0.20, 0.20, 0.15, 0.10]
    factors = [streak_factor, recency_factor, session_loss_factor,
               frequency_drop, recovery_factor]
    return sum(w * f for w, f in zip(weights, factors))
```

---

## Phase 7 — Profile Behavioral DNA Updates

**File**: `core/rig/profile.py` — `recompute_behavioral_dna()`

After every game, specific traits are updated using rolling averages:

```python
def recompute_behavioral_dna(p: PlayerProfile, bet: float, outcome: str,
                              cashout_floor: int | None = None):
    # Rolling average bet size (alpha=0.15, so ~7 recent bets matter most)
    alpha = 0.15
    p.avg_bet_size = alpha * bet + (1 - alpha) * p.avg_bet_size
    p.bet_size_trend = bet - p.avg_bet_size  # positive = betting more than avg

    # Is this player high-risk (bet 2x+ their average)?
    if bet > p.avg_bet_size * 2:
        p.risk_appetite = alpha * 1.0 + (1 - alpha) * p.risk_appetite
    else:
        p.risk_appetite = alpha * 0.0 + (1 - alpha) * p.risk_appetite

    # Cashout eagerness (Tower/Mines only)
    if cashout_floor is not None:
        # 0 = cashed out at floor 1, 1 = went to floor 8
        eagerness = 1.0 - (cashout_floor / 8.0)
        p.cashout_eagerness = alpha * eagerness + (1 - alpha) * p.cashout_eagerness

    # Tilt susceptibility: did they raise their bet after a loss?
    if outcome == "loss" and p.bet_size_trend > 0:
        p.tilt_susceptibility = alpha * 1.0 + (1 - alpha) * p.tilt_susceptibility
    elif outcome == "loss":
        p.tilt_susceptibility = alpha * 0.0 + (1 - alpha) * p.tilt_susceptibility
```

---

## Phase 8 — Admin Command Layer

**File**: `bot/admin_rig.py`

### 8.1 Profile Management

| Command | Args | What it does |
|---------|------|--------------|
| `/rp` | `<user_id>` | Full profile dump: lifecycle, segment, churn score, DNA, streak, session |
| `/rseg` | `<user_id> <segment>` | Override segment (e.g. force WHALE classification) |
| `/rlc` | `<user_id> <state>` | Override lifecycle state |
| `/rvip` | `<user_id> <0-3>` | Set VIP tier |
| `/rprotect` | `<user_id>` | Protect player (disable rigging for this user entirely) |
| `/runprotect` | `<user_id>` | Remove protection |
| `/rnotes` | `<user_id> <text>` | Add freetext note to profile |

### 8.2 Outcome Controls

| Command | Args | What it does |
|---------|------|--------------|
| `/rwin` | `<user_id>` | Force next outcome WIN |
| `/rloss` | `<user_id>` | Force next outcome LOSS |
| `/rwinrate` | `<user_id> <0.0-1.0>` | Override win rate for this user |
| `/rclearrate` | `<user_id>` | Remove override, use segment default |
| `/rcooldown` | `<user_id> <minutes>` | Apply post-win soft-rig cooldown |
| `/rstreak` | `<user_id> <n>` | Set current streak (+ for wins, - for losses) |
| `/rforcechurn` | `<user_id>` | Set churn_risk_score to 1.0 (test retention hooks) |

### 8.3 Game-Level Config

| Command | Args | What it does |
|---------|------|--------------|
| `/rgame` | `<game>` | Show full game rig config |
| `/rsetrate` | `<game> <0.0-1.0>` | Set global base win rate for game |
| `/rsetcap` | `<game> <stars>` | Set session profit cap |
| `/rsetnm` | `<game> <0.0-1.0>` | Set near-miss rate |
| `/rtoggle` | `<game>` | Enable/disable rig for this game |
| `/rsetmaxloss` | `<game> <n>` | Max consecutive losses before recovery win |
| `/rsegrate` | `<segment> <game> <rate>` | Override rate for specific segment+game combo |

### 8.4 Analytics & Monitoring

| Command | Args | What it does |
|---------|------|--------------|
| `/rreport` | `[game] [hours=24]` | Revenue report: wagered/paid/rate/overrides |
| `/rchurn` | — | List top 10 highest churn-risk users right now |
| `/rwhales` | — | All whale-segment users + LTV estimates |
| `/rsegmap` | — | Count of users per segment + avg win rate |
| `/rlevers` | `<user_id>` | Show which psyche levers fired in last session |
| `/raudit` | `<user_id> [n=20]` | Last N rig decisions for user with reason |

### 8.5 Emergency Controls

| Command | Args | What it does |
|---------|------|--------------|
| `/rkill` | `<game>` | Disable rig for one game (falls back to natural RNG) |
| `/rkillall` | — | Disable rig globally |
| `/rlock` | — | Lock all rig configs (prevent changes) |
| `/runlock` | — | Unlock rig configs |

---

## Phase 9 — Audit Log

Every engine decision is logged. Never deleted. Schema:

```sql
CREATE TABLE rig_audit (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    ts              TEXT NOT NULL,           -- ISO datetime
    user_id         INTEGER NOT NULL,
    game            TEXT NOT NULL,
    bet_amount      REAL NOT NULL,
    segment         TEXT NOT NULL,
    lifecycle_state TEXT NOT NULL,
    pipeline_stages TEXT NOT NULL,           -- JSON list of stage names that ran
    levers_active   TEXT NOT NULL,           -- JSON list of psyche_levers_active
    forced_outcome  TEXT,                    -- 'win'|'loss'|NULL
    suggested_rate  REAL,
    near_miss_mode  INTEGER NOT NULL,
    actual_outcome  TEXT NOT NULL,           -- 'win'|'loss'
    payout_amount   REAL NOT NULL,
    churn_score_pre REAL,
    churn_score_post REAL,
    notes           TEXT
);

CREATE INDEX idx_audit_user ON rig_audit(user_id, ts);
CREATE INDEX idx_audit_ts ON rig_audit(ts);
```

---

## Phase 10 — Churn Scoring Job (Background)

A scheduled job that runs every 30 minutes to:

1. Recompute `churn_risk_score` for all users active in last 7 days
2. Update `days_since_last_play` for all users
3. Detect `PLAYER_REACTIVATED` events (last_play was 3+ days ago, now played)
4. Emit `CHURN_RISK_HIGH` events for users crossing the 0.7 threshold
5. Auto-advance lifecycle states (e.g. `new` → `warming` after 10 bets)

```python
async def rig_maintenance_job(context: CallbackContext):
    profiles = db.fetchall("SELECT * FROM rig_profiles WHERE last_updated > ?",
                           (datetime.now() - timedelta(days=7)).isoformat())
    for row in profiles:
        p = PlayerProfile(**row)
        old_score = p.churn_risk_score
        p.churn_risk_score = compute_churn_score(p)
        p.lifecycle_state = advance_lifecycle(p)
        p.days_since_last_play = compute_days_since(p.user_id)

        if old_score < 0.7 <= p.churn_risk_score:
            bus.emit(RigEvent.CHURN_RISK_HIGH, ctx=None, profile=p)

        store.save(p)
```

---

## Lifecycle State Machine

```
                    10 bets placed
    ┌──── new ─────────────────────────► warming
    │                                      │
    │                               25 bets total
    │                                      │
    │                                      ▼
    │        lifetime_deposited         engaged ◄──────────────────┐
    │        > WHALE_THRESHOLD             │                        │
    │               │               7 days no play                  │
    │               ▼                      │                        │
    │             whale                    ▼                  reactivation
    │               │                   cooling                     │
    │               │             churn_score > 0.9                 │
    │               │                      │                        │
    │               └──────────────────────▼                        │
    │                                   churned ────────────────────┘
    │                                             returned after 3+ days
    │
    └── vip_tier > 0 at any state → forced to whale config regardless
```

---

## Implementation Order & Milestones

### Milestone 1 — Foundation (Week 1)
- [ ] `core/rig/profile.py` — PlayerProfile dataclass + `rig_profiles` table migration
- [ ] `core/rig/session.py` — SessionContext builder
- [ ] `core/rig/config.py` — GameRigConfig + SEGMENT_RIG_CONFIG defaults

### Milestone 2 — Decision Engine (Week 1-2)
- [ ] `core/rig/engine.py` — OutcomeDecisionEngine with all 10 stages
- [ ] `core/rig/levers.py` — PsychologicalLevers helpers
- [ ] `core/rig/events.py` — EventBus + all core subscribers
- [ ] Wire into `core/wallet.py` — call `engine.decide()` before any payout

### Milestone 3 — Injectors (Week 2)
- [ ] Coinflip injector + hook in `games/coinflip/handlers.py`
- [ ] Predict injector + hook in `games/predict/engine.py`
- [ ] Roulette injector + hook in `games/roulette.py`
- [ ] Claw injector + hook in `games/claw.py`
- [ ] Tower injector + hook in `games/tower.py`
- [ ] Mines injector (both phases) + hook in `games/mines/engine.py`
- [ ] Dice injector (PvE) + hook in `games/dice/handlers.py`

### Milestone 4 — Intelligence Layer (Week 3)
- [ ] `recompute_behavioral_dna()` called after every game
- [ ] `SegmentClassifier` runs every 10 bets
- [ ] Lifecycle state machine + background job
- [ ] Churn score formula + CHURN_RISK_HIGH alerts

### Milestone 5 — Admin & Analytics (Week 3-4)
- [ ] `bot/admin_rig.py` — all commands from Phase 8
- [ ] `core/rig/analytics.py` — metrics collection + `/rreport`
- [ ] Audit log table + writer
- [ ] Enhance `/today` to show rig metrics inline

---

## Key Invariants

| Rule | Reason |
|------|--------|
| PvP games: engine bypassed entirely | Two real players — rigging one is observable |
| `protected=True` players: no rigging | Admin-set; for regulators, partners, testers |
| Cashout always honored | Player-initiated cashout in Tower/Mines = always paid |
| Audit log: never delete | Dispute resolution + operator protection |
| `force_next_outcome` is one-shot | Consumed on first bet, then cleared |
| Near-miss never on win | Only applies to loss outcomes |
| Ethical floor for PROBLEM segment | Do not over-exploit problem gamblers — legal risk |
| VIP tier never auto-removed | Only admin can downgrade VIP |
