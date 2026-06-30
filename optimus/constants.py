# -*- coding: utf-8 -*-
"""Pure configuration constants and static data for the casino bot.

Extracted verbatim from librate_casino. Immutable data only (game configs,
level/rank tables, multipliers, leaderboard data, premium-emoji pack IDs,
filenames, fixed rates). Runtime-mutable state (balances, sessions, event flags,
the live STARS_TO_USD / MIN_WITHDRAWAL admins change) stays in librate_casino.
Re-imported there so every existing call site is unchanged.
"""

import os

# Project root = parent of this optimus/ package, so data paths resolve
# regardless of the current working directory.
_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

BOT_DB = "bot_data.db"  # SQLite database (fresh start)

DATA_FILE = "bot_data.json"  # JSON data file

ADMIN_BALANCE = 9999999999

GIFT_MESSAGES = [
    "🎉 Surprise! A special gift just for you.",
    "🎂 Lucky player! Enjoy this free casino reward.",
    "💰 Bonus unlocked! Time to play and win.",
    "💎 A gift from the house — good luck!",
    "🔥 You're on a lucky streak! Claim your gift.",
    "💎 Exclusive reward for you. Don't miss it!",
    "🎲 Free coins added — spin now!",
    "⚡ Limited-time gift! Play before it expires.",
    "💰 Winners get rewards — here's yours!",
    "📊 Thanks for playing! Enjoy this bonus."
]

TEMPLATES_DB = "templates.db"

EMOJI_DB = "emoji_mappings.db"

PACK_EMOJI_MAP: dict[str, str] = {
    "0️⃣": "6114022787809024775",
    "1️⃣": "6111826942829271640",
    "2️⃣": "6111496921837214536",
    "3️⃣": "6113967352666135290",
    "4️⃣": "6114129328767769624",
    "5️⃣": "6111563214657427973",
    "6️⃣": "6113638298041719612",
    "7️⃣": "6113755567828771200",
    "8️⃣": "6113942798338104243",
    "9️⃣": "6111746150199466816",
    "©️": "6114126674477981913",
    "🃏": "6114122693043296454",
    "🉑": "6111945148919193316",
    "🌐": "6113693642990296264",
    "🌙": "6113896691864181654",
    "🌟": "6113930884098823987",
    "🍏": "6111673191590009480",
    "🍑": "6113664050665627038",
    "🎁": "6113797662803237818",
    "🎉": "6111455466812874411",
    "🎟": "6111922634700627535",
    "🎫": "6111628966311763378",
    "🎯": "6111583254974831218",
    "🎰": "6111493262525077768",
    "🎲": "6113963100648512468",
    "🎳": "6113935045922134733",
    "🏀": "6113650736267010407",
    "🏅": "6114149446394583417",
    "🏆": "6113884210689219626",
    "🏝": "6113669934770822707",
    "🏦": "6114143540814551799",
    "🏪": "6111580171188322502",
    "🏴‍☠️": "6111589280813947800",
    "🐕": "6111421635355482752",
    "🐬": "6111771138319194729",
    "🐳": "6114006368149053409",
    "🐶": "6113670999922712120",
    "🐸": "6111395607853669307",
    "🐹": "6111426248150358900",
    "👅": "6111923759982059219",
    "👊": "6111667633902328232",
    "👋": "6111866662686825703",
    "👍": "6114016310998342604",
    "👎": "6114098598276766482",
    "👑": "6113908949700845406",
    "👛": "6113927924866358642",
    "👤": "6111694314239174008",
    "👥": "6111779268692286630",
    "💃": "6111610755650427825",
    "💎": "6113902223782058655",
    "💖": "6111576980027612117",
    "💙": "6113985090881067770",
    "💠": "6111775772588906842",
    "💡": "6113699647354575994",
    "💤": "6111851127790116810",
    "💬": "6111558619042421818",
    "💰": "6111501702135815626",
    "💲": "6114020223713550008",
    "💳": "6114107475974166922",
    "💸": "6111665933095279128",
    "💻": "6114092134350985741",
    "📈": "6113709195066874926",
    "📉": "6111756737293852039",
    "📌": "6113707623108843767",
    "📎": "6113644646003383301",
    "📖": "6111738024121342598",
    "📚": "6114127043845167948",
    "📞": "6111518246349838229",
    "📢": "6111786651741068237",
    "📣": "6111471431206314677",
    "📤": "6111527166996913059",
    "📥": "6114139434825817835",
    "📰": "6111765275688835886",
    "📶": "6114028238122523697",
    "🔁": "6111809024225713005",
    "🔄": "6111397076732484727",
    "🔎": "6113836613861646277",
    "🔐": "6113827298077579994",
    "🔒": "6111706370212372478",
    "🔗": "6111717665976359348",
    "🔜": "6114091189458181371",
    "🔞": "6113764222187872798",
    "🔥": "6113815177679870968",
    "🔨": "6114151280345618937",
    "🕓": "6113887608008351340",
    "🖼️": "6114062692350172772",
    "🖼": "6111569528259353014",
    "🗑️": "6113973752167406646",
    "🗑": "6113973752167406646",
    "🗡": "6111534352477199504",
    "🗣": "6113688398835228390",
    "😊": "6111727694724996003",
    "😔": "6113904659028516214",
    "🙀": "6111742606851449477",
    "🚩": "6111405271530085254",
    "🚰": "6114130161991425566",
    "🛍️": "6111923021247682614",
    "🛒": "6111550883806321922",
    "🛜": "6111621673457294491",
    "🤑": "6111577851905973449",
    "🤖": "5327820601845369150",
    "🤝": "6113908588923590769",
    "🤡": "6113754653000735478",
    "🤥": "6113961605999893153",
    "🥇": "6113868246295780816",
    "🥶": "6113750396688144704",
    "🦋": "6113895016826937538",
    "🦴": "6114168915481342503",
    "🧡": "6114102596891318599",
    "🪙": "6111830812594806438",
    "↩": "5390841868160355895",
    "ℹ️": "6111422155046525368",
    "⌨️": "6111916003271122836",
    "☺️": "6111578491856099942",
    "⚙️": "6111786630266231296",
    "⚠️": "6113689725980121538",
    "⚡": "6114042669212639438",
    "⚽️": "6111397617898363466",
    "⛺️": "6111607238072212936",
    "✅": "6111695280606812565",
    "✈️": "6111930296922283758",
    "❌": "6114018136359443360",
    "❓": "6114071028881693079",
    "❤️": "6111881862576088892",
    "➕": "6111433768638101415",
    "⬆️": "6111595010300321739",
    "⬇️": "6111513178288429946",
    "⭐": "6111820298514864751",
}

STARS_TO_TON = 0.01201014

BONUS_AMOUNT = 20  # legacy/profile bonus

BONUS_MIN = 30

BONUS_MAX = 50

MATCHES_PER_PAGE = 7

MATCH_ID_BASE = 1100000  # Base offset for match IDs

MATCH_GAME_DISPLAY = {
    'dice': {'emoji': '🎲', 'name': 'Dice Battle'},
    'dart': {'emoji': '🎯', 'name': 'Predict'},
    'arrow': {'emoji': '🎯', 'name': 'Predict'},
    'football': {'emoji': '🎯', 'name': 'Predict'},
    'basket': {'emoji': '🎯', 'name': 'Predict'},
    'bowl': {'emoji': '🎯', 'name': 'Predict'},
    'coinflip': {'emoji': '🎲', 'name': 'Coinflip'},
    'mines': {'emoji': '💎', 'name': 'Mines'},
    'predict': {'emoji': '🎲', 'name': 'Predict'},
    'blackjack': {'emoji': '🎴', 'name': 'Blackjack'},
}

COINFLIP_STICKERS_FILE = os.path.join(_ROOT, "data", "coinflip_stickers.json")

CF_MULTIPLIER = 1.92

BJ_BET_OPTIONS = [50, 100, 250, 500, 1000]  # Star amounts

GAME_TYPES = {
    'dice': {'emoji': '🎲', 'name': 'Dice', 'max_value': 6, 'icon': '🎲'},
    'bowl': {'emoji': '🎳', 'name': 'Bowling', 'max_value': 6, 'icon': '🎳'},
    'dart': {'emoji': '🎯', 'name': 'Darts', 'max_value': 6, 'icon': '🎯'},
    'arrow': {'emoji': '🎯', 'name': 'Darts', 'max_value': 6, 'icon': '🎯'},
    'football': {'emoji': '⚽', 'name': 'Football', 'max_value': 5, 'icon': '⚽'},
    'basket': {'emoji': '🏀', 'name': 'Basketball', 'max_value': 5, 'icon': '🏀'},
    'coinflip': {'emoji': '🎲', 'name': 'Coinflip', 'max_value': 2, 'icon': '🎲'}
}

GAME_CONFIG = {
    "dice": {
        "emoji": "🎲",
        "name": "Dice game",
        "action": "roll",
        "min": 1,
        "max": 6,
        "tg_emoji": "🎲"
    },
    "dart": {
        "emoji": "🎯",
        "name": "Dart game",
        "action": "throw",
        "min": 1,
        "max": 6,
        "tg_emoji": "🎯"
    },
    "football": {
        "emoji": "⚽",
        "name": "Football game",
        "action": "kick",
        "min": 1,
        "max": 5,
        "tg_emoji": "⚽"
    },
    "basket": {
        "emoji": "🏀",
        "name": "Basket game",
        "action": "shot",
        "min": 1,
        "max": 5,
        "tg_emoji": "🏀"
    },
    "bowl": {
        "emoji": "🎳",
        "name": "Bowling game",
        "action": "score",
        "min": 0,
        "max": 6,
        "tg_emoji": "🎳"
    }
}

MULTIPLIERS = {
    "normal": 1.92,
    "double": 1.92,
    "crazy": 1.92
}

PREDICT_HOUSE_EDGE = 0.05

PREDICT_DEFAULT_BET = 10

PREDICT_MIN_BET = 1

CASINO_LEVELS = {
    0: {"name": "Steel", "rakeback": 5.0, "weekly_mult": 1.09, "level_up_bonus": 0, "next_level": 1},
    1: {"name": "Iron I", "rakeback": 6.5, "weekly_mult": 1.09, "level_up_bonus": 5, "next_level": 2},
    2: {"name": "Iron II", "rakeback": 7.0, "weekly_mult": 1.12, "level_up_bonus": 5, "next_level": 3},
    3: {"name": "Iron III", "rakeback": 7.0, "weekly_mult": 1.12, "level_up_bonus": 5, "next_level": 4},
    4: {"name": "Iron IV", "rakeback": 7.0, "weekly_mult": 1.12, "level_up_bonus": 5, "next_level": 5},
    5: {"name": "Bronze I", "rakeback": 7.5, "weekly_mult": 1.15, "level_up_bonus": 7, "next_level": 6},
    6: {"name": "Bronze II", "rakeback": 8.0, "weekly_mult": 1.18, "level_up_bonus": 10, "next_level": 7},
    7: {"name": "Bronze III", "rakeback": 8.5, "weekly_mult": 1.21, "level_up_bonus": 12, "next_level": 8},
    8: {"name": "Bronze IV", "rakeback": 9.0, "weekly_mult": 1.25, "level_up_bonus": 15, "next_level": 9},
    9: {"name": "Silver I", "rakeback": 9.5, "weekly_mult": 1.30, "level_up_bonus": 20, "next_level": 10},
    10: {"name": "Silver II", "rakeback": 10.0, "weekly_mult": 1.35, "level_up_bonus": 25, "next_level": 11},
    11: {"name": "Silver III", "rakeback": 10.5, "weekly_mult": 1.40, "level_up_bonus": 30, "next_level": 12},
    12: {"name": "Silver IV", "rakeback": 11.0, "weekly_mult": 1.45, "level_up_bonus": 40, "next_level": 13},
    13: {"name": "Gold I", "rakeback": 12.0, "weekly_mult": 1.50, "level_up_bonus": 50, "next_level": 14},
    14: {"name": "Gold II", "rakeback": 13.0, "weekly_mult": 1.55, "level_up_bonus": 75, "next_level": 15},
    15: {"name": "Gold III", "rakeback": 14.0, "weekly_mult": 1.60, "level_up_bonus": 100, "next_level": 16},
    16: {"name": "Gold IV", "rakeback": 15.0, "weekly_mult": 1.70, "level_up_bonus": 150, "next_level": 17},
    17: {"name": "Platinum I", "rakeback": 16.0, "weekly_mult": 1.80, "level_up_bonus": 200, "next_level": 18},
    18: {"name": "Platinum II", "rakeback": 17.0, "weekly_mult": 1.90, "level_up_bonus": 250, "next_level": 19},
    19: {"name": "Platinum III", "rakeback": 18.0, "weekly_mult": 2.00, "level_up_bonus": 300, "next_level": 20},
    20: {"name": "Platinum IV", "rakeback": 20.0, "weekly_mult": 2.20, "level_up_bonus": 400, "next_level": 21},
    21: {"name": "Diamond I", "rakeback": 22.0, "weekly_mult": 2.40, "level_up_bonus": 500, "next_level": 22},
    22: {"name": "Diamond II", "rakeback": 24.0, "weekly_mult": 2.60, "level_up_bonus": 750, "next_level": 23},
    23: {"name": "Diamond III", "rakeback": 26.0, "weekly_mult": 2.80, "level_up_bonus": 1000, "next_level": 24},
    24: {"name": "Diamond IV", "rakeback": 28.0, "weekly_mult": 3.00, "level_up_bonus": 1500, "next_level": 25},
    25: {"name": "Diamond V", "rakeback": 30.0, "weekly_mult": 3.50, "level_up_bonus": 2500, "next_level": None}
}

LEVEL_THRESHOLDS = {
    0: 0,      # Steel
    1: 100,    # Iron I
    2: 250,    # Iron II
    3: 500,    # Iron III
    4: 1000,   # Iron IV
    5: 2000,   # Bronze I
    6: 3500,   # Bronze II
    7: 5500,   # Bronze III
    8: 8000,   # Bronze IV
    9: 12000,  # Silver I
    10: 18000, # Silver II
    11: 26000, # Silver III
    12: 36000, # Silver IV
    13: 50000, # Gold I
    14: 70000, # Gold II
    15: 95000, # Gold III
    16: 130000, # Gold IV
    17: 180000, # Platinum I
    18: 250000, # Platinum II
    19: 350000, # Platinum III
    20: 500000, # Platinum IV
    21: 750000, # Diamond I
    22: 1100000, # Diamond II
    23: 1600000, # Diamond III
    24: 2300000, # Diamond IV
    25: 3500000  # Diamond V (MAX)
}

RANKS = {
    1: {"name": "Iron I", "wager_required": 100, "bonus": 1.00, "perks": "Access to rakeback", "tier": "Iron", "emoji": "◇"},
    2: {"name": "Iron II", "wager_required": 300, "bonus": 2.00, "perks": None, "tier": "Iron", "emoji": "◆"},
    3: {"name": "Iron III", "wager_required": 500, "bonus": 4.00, "perks": None, "tier": "Iron", "emoji": "◆"},
    4: {"name": "Bronze I", "wager_required": 1000, "bonus": 5.00, "perks": "Extra 10% added to weekly bonus", "tier": "Bronze", "emoji": "◇"},
    5: {"name": "Bronze II", "wager_required": 1500, "bonus": 6.00, "perks": None, "tier": "Bronze", "emoji": "◆"},
    6: {"name": "Bronze III", "wager_required": 2000, "bonus": 7.00, "perks": None, "tier": "Bronze", "emoji": "◆"},
    7: {"name": "Silver I", "wager_required": 3000, "bonus": 8.00, "perks": "Withdrawal fee reduced by 1%", "tier": "Silver", "emoji": "◇"},
    8: {"name": "Silver II", "wager_required": 4000, "bonus": 10.00, "perks": None, "tier": "Silver", "emoji": "◆"},
    9: {"name": "Silver III", "wager_required": 5000, "bonus": 10.00, "perks": None, "tier": "Silver", "emoji": "◆"},
    10: {"name": "Gold I", "wager_required": 7500, "bonus": 11.00, "perks": "Monthly free spins worth $10.00\n✨ Access to private chat", "tier": "Gold", "emoji": "◇"},
    11: {"name": "Gold II", "wager_required": 10000, "bonus": 12.00, "perks": None, "tier": "Gold", "emoji": "◆"},
    12: {"name": "Gold III", "wager_required": 12500, "bonus": 12.00, "perks": None, "tier": "Gold", "emoji": "◆"},
    13: {"name": "Platinum I", "wager_required": 15000, "bonus": 12.00, "perks": "Weekly bonus claimed twice a week\n✨ Weekly free spins worth $4.00\n✨ Withdrawal fee reduced by 1.5%", "tier": "Platinum", "emoji": "◇"},
    14: {"name": "Platinum II", "wager_required": 20000, "bonus": 13.00, "perks": None, "tier": "Platinum", "emoji": "◆"},
    15: {"name": "Platinum III", "wager_required": 25000, "bonus": 15.00, "perks": None, "tier": "Platinum", "emoji": "◆"},
    16: {"name": "Diamond I", "wager_required": 40000, "bonus": 25.00, "perks": "Access to Reload\n✨ VIP support\n✨ Dice Battle fee reduced by 20%", "tier": "Diamond", "emoji": "◇"},
    17: {"name": "Diamond II", "wager_required": 50000, "bonus": 30.00, "perks": None, "tier": "Diamond", "emoji": "◆"},
    18: {"name": "Diamond III", "wager_required": 60000, "bonus": 50.00, "perks": None, "tier": "Diamond", "emoji": "◆"},
    19: {"name": "Amethyst I", "wager_required": 80000, "bonus": 70.00, "perks": "No withdrawal fee\n✨ VIP giveaways", "tier": "Amethyst", "emoji": "◇"},
    20: {"name": "Amethyst II", "wager_required": 100000, "bonus": 90.00, "perks": None, "tier": "Amethyst", "emoji": "◆"},
    21: {"name": "Amethyst III", "wager_required": 125000, "bonus": 120.00, "perks": None, "tier": "Amethyst", "emoji": "◆"},
    22: {"name": "Emerald I", "wager_required": 150000, "bonus": 150.00, "perks": None, "tier": "Emerald", "emoji": "◇"},
    23: {"name": "Emerald II", "wager_required": 200000, "bonus": 180.00, "perks": None, "tier": "Emerald", "emoji": "◆"},
    24: {"name": "Emerald III", "wager_required": 250000, "bonus": 200.00, "perks": None, "tier": "Emerald", "emoji": "◆"},
    25: {"name": "Sapphire I", "wager_required": 300000, "bonus": 220.00, "perks": None, "tier": "Sapphire", "emoji": "◇"},
    26: {"name": "Sapphire II", "wager_required": 400000, "bonus": 260.00, "perks": None, "tier": "Sapphire", "emoji": "◆"},
    27: {"name": "Sapphire III", "wager_required": 500000, "bonus": 270.00, "perks": None, "tier": "Sapphire", "emoji": "◆"},
    28: {"name": "Ruby I", "wager_required": 700000, "bonus": 290.00, "perks": None, "tier": "Ruby", "emoji": "◇"},
    29: {"name": "Ruby II", "wager_required": 900000, "bonus": 340.00, "perks": None, "tier": "Ruby", "emoji": "◆"},
    30: {"name": "Ruby III", "wager_required": 1100000, "bonus": 400.00, "perks": None, "tier": "Ruby", "emoji": "◆"},
    31: {"name": "Unreal I", "wager_required": 1400000, "bonus": 500.00, "perks": None, "tier": "Unreal", "emoji": "◇"},
    32: {"name": "Unreal II", "wager_required": 1750000, "bonus": 750.00, "perks": None, "tier": "Unreal", "emoji": "◆"},
    33: {"name": "Unreal III", "wager_required": 2000000, "bonus": 1000.00, "perks": None, "tier": "Unreal", "emoji": "◆"}
}

GAME_EMOJIS = {
    "dice": "🎲",
    "dice_battle": "🎲",
    "coinflip": "🌑",
    "mines": "💣",
    "blackjack": "🃏",
    "arrow": "🎯",
    "dart": "🎯",
    "bowl": "🎳",
    "football": "⚽",
    "soccer": "⚽",
    "basket": "🏀",
    "basketball": "🏀",
    "predict": "🔮"
}

GAME_NAMES = {
    "dice": "Dice",
    "dice_battle": "Dice Battle",
    "coinflip": "Flip",
    "mines": "Mines",
    "blackjack": "Blackjack",
    "arrow": "Dart",
    "dart": "Dart",
    "bowl": "Bowl",
    "football": "Football",
    "soccer": "Football",
    "basket": "Basket",
    "basketball": "Basket",
    "predict": "Predict"
}

LEADERBOARD_DATA = {
    "wins": {
        "title": "🏆 Most Wins",
        "entries": [
            ("🥇", "@zo_Yuji", "550 wins"),
            ("🥈", "@strut", "358 wins"),
            ("🥉", "?", "349 wins"),
            ("4.", "@sanixhhhhh", "307 wins"),
            ("5.", "@Agentplugz", "258 wins"),
            ("6.", "@Temporarilyuser", "251 wins"),
            ("7.", "@nawaz", "238 wins"),
            ("8.", "@simpstonate", "227 wins"),
        ]
    },
    "money": {
        "title": "💰 Most Money Won",
        "entries": [
            ("🥇", "@bnbsolxrpbtc", "$93,805"),
            ("🥈", "@nine", "$50,060"),
            ("🥉", "@frog", "$47,997"),
            ("4.", "@strut", "$43,394"),
            ("5.", "@OGUfed", "$40,070"),
            ("6.", "@qqqqqqqqqqqqq1237", "$25,529"),
            ("7.", "?", "$24,401"),
            ("8.", "@nawaz", "$19,886"),
        ]
    },
    "active": {
        "title": "🎮 Most Active",
        "entries": [
            ("🥇", "@zo_Yuji", "941 games"),
            ("🥈", "?", "737 games"),
            ("🥉", "@strut", "680 games"),
            ("4.", "@sanixhhhhh", "602 games"),
            ("5.", "@Agentplugz", "496 games"),
            ("6.", "@Temporarilyuser", "468 games"),
            ("7.", "@nawaz", "457 games"),
            ("8.", "@OGUfed", "442 games"),
        ]
    },
    "roller": {
        "title": "🎲 Highest Roller",
        "entries": [
            ("🥇", "@bnbsolxrpbtc", "$95,545"),
            ("🥈", "@nine", "$63,383"),
            ("🥉", "@frog", "$51,276"),
            ("4.", "@OGUfed", "$43,891"),
            ("5.", "@niiigggaaaaa", "$38,687"),
            ("6.", "@qqqqqqqqqqq4237", "$34,210"),
            ("7.", "?", "$27,770"),
            ("8.", "@NoHelm", "$20,490"),
        ]
    },
}

GIFT_STARS = 15  # Telegram's gift limit

PAYMENT_STARS = 1  # Payment amount for gift process
