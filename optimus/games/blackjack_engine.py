# -*- coding: utf-8 -*-
"""Pure blackjack engine: deck, scoring, table image, and resolution.

Extracted verbatim from librate_casino.py. These functions depend only on the
card constants below, the standard library, and Pillow — no bot state — so they
are safe to live on their own. librate_casino re-imports them, so all existing
call sites are unchanged.
"""

import random
from io import BytesIO

from PIL import Image, ImageDraw, ImageFont

BJ_SUITS = ["♠", "♣", "♥", "♦"]
BJ_VALUES = ["A", "2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K"]


def bj_create_deck():
    """Create and shuffle a full 52-card deck."""
    deck = []
    for suit in BJ_SUITS:
        for value in BJ_VALUES:
            deck.append({"suit": suit, "value": value})
    random.shuffle(deck)
    return deck


def bj_card_points(value):
    """Get point value of a card."""
    if value in ["J", "Q", "K"]:
        return 10
    elif value == "A":
        return 11
    else:
        return int(value)


def bj_calculate_score(cards):
    """Calculate hand score with ace logic."""
    score = 0
    aces = 0
    for card in cards:
        pts = bj_card_points(card["value"])
        score += pts
        if card["value"] == "A":
            aces += 1
    while score > 21 and aces:
        score -= 10
        aces -= 1
    return score


def bj_calculate_visible_score(bot_cards, hide_second=True):
    """Calculate visible score (hide second card if needed)."""
    if hide_second and len(bot_cards) > 1:
        visible = [bot_cards[0]]
    else:
        visible = bot_cards
    return bj_calculate_score(visible)


def bj_hand_str(cards):
    """Return human-readable hand string like 'K ♠ Q ♥'."""
    return " ".join(f"{c['value']}{c['suit']}" for c in cards)


def bj_generate_table_image(player_cards, bot_cards, hide_bot_second=True, result_text=None, balance=0, bet=0):
    width, height = 800, 600 # Increased height for top bar
    
    # Fonts
    try:
        font_large = ImageFont.truetype("arial.ttf", 32)
        font_medium = ImageFont.truetype("arial.ttf", 24)
        font_small = ImageFont.truetype("arial.ttf", 18)
        font_suit_big = ImageFont.truetype("arial.ttf", 50)
        font_score = ImageFont.truetype("arialbd.ttf", 26)
        font_topbar = ImageFont.truetype("arialbd.ttf", 22)
    except (OSError, IOError):
        font_large = ImageFont.load_default()
        font_medium = font_large
        font_small = font_large
        font_suit_big = font_large
        font_score = font_large
        font_topbar = font_large

    def create_base_table():
        img = Image.new("RGB", (width, height), (25, 100, 50)) # Felt color
        draw = ImageDraw.Draw(img)
        
        # Felt texture - subtle gradient
        for y_pos in range(height):
            shade = int(25 + 8 * (y_pos / height))
            g = int(100 + 20 * (y_pos / height))
            for x_pos in range(0, width, 4):
                draw.point((x_pos, y_pos), fill=(shade, g, shade))

        # Top Bar
        draw.rectangle([(0, 0), (width, 50)], fill=(15, 15, 15))
        draw.text((20, 15), f"💰 Balance: {balance} ⭐", fill=(255, 215, 0), font=font_topbar)
        draw.text((width - 200, 15), f"🎯 Bet: {bet} ⭐", fill=(255, 100, 100), font=font_topbar)
        
        # Gold wooden frame border
        draw.rectangle([(0, 50), (width - 1, height - 1)], outline=(139, 101, 42), width=8)
        draw.rectangle([(8, 58), (width - 9, height - 9)], outline=(184, 134, 11), width=3)
        
        return img, draw

    def draw_card(draw, x, y, value, suit, hidden=False, glow=False, shadow=True):
        card_w, card_h = 150, 200 # 66% bigger
        
        if shadow:
            draw.rounded_rectangle([(x+5, y+5), (x + card_w + 5, y + card_h + 5)], radius=10, fill=(10, 30, 20, 150))
            
        if glow:
            draw.rounded_rectangle(
                [(x - 5, y - 5), (x + card_w + 5, y + card_h + 5)], radius=15,
                outline=(0, 255, 100), width=5
            )

        if hidden:
            # Face down card
            draw.rounded_rectangle([(x, y), (x + card_w, y + card_h)], radius=10,
                           fill=(20, 40, 120), outline=(200, 200, 200), width=2)
            draw.rounded_rectangle([(x + 10, y + 10), (x + card_w - 10, y + card_h - 10)], radius=6,
                           outline=(100, 100, 200), width=2)
            # Diamond pattern on back
            cx, cy_c = x + card_w // 2, y + card_h // 2
            draw.polygon([(cx, cy_c - 40), (cx + 30, cy_c), (cx, cy_c + 40), (cx - 30, cy_c)],
                         outline=(80, 80, 180), fill=(30, 50, 140))
        else:
            # Face up card
            draw.rounded_rectangle([(x, y), (x + card_w, y + card_h)], radius=10,
                           fill=(255, 255, 255), outline=(180, 180, 180), width=2)

            suit_colors = {"♠": (0, 0, 0), "♣": (0, 0, 0), "♥": (200, 0, 0), "♦": (200, 0, 0)}
            rgb = suit_colors.get(suit, (0, 0, 0))

            # Value top left
            draw.text((x + 12, y + 10), value, fill=rgb, font=font_large)
            draw.text((x + 15, y + 45), suit, fill=rgb, font=font_medium)

            # Value bottom right
            draw.text((x + card_w - 30, y + card_h - 45), value, fill=rgb, font=font_large)
            draw.text((x + card_w - 28, y + card_h - 25), suit, fill=rgb, font=font_medium)

            # Large suit center
            draw.text((x + card_w // 2, y + card_h // 2), suit, fill=rgb, font=font_suit_big, anchor="mm")

    def draw_score_bubble(draw, cx, cy, score, color=(50, 50, 50)):
        bubble_w = 80
        bubble_h = 40
        x1 = cx - bubble_w // 2
        y1 = cy - bubble_h // 2
        x2 = cx + bubble_w // 2
        y2 = cy + bubble_h // 2
        draw.rounded_rectangle([(x1, y1), (x2, y2)], radius=20, fill=color, outline=(255,255,255), width=2)
        draw.text((cx, cy), str(score), fill="white", font=font_score, anchor="mm")

    # Animation frames
    frames = []
    
    # Calculate spacing
    bot_spacing = 160
    player_spacing = 160
    
    # We will just generate a static image for now and convert to GIF if requested,
    # but the prompt asked for "card slides from deck".
    # Let's animate the dealing of the LAST player card.
    
    # If game over (result_text exists), animate dealer revealing card or final result banner popup.
    # To keep it simple, let's just make 5 frames where the newest card drops in.
    
    for frame_idx in range(5):
        img, draw = create_base_table()
        
        # "DEALER" label
        draw.text((width // 2, 85), "DEALER", fill=(200, 200, 200), font=font_medium, anchor="mm")

        # BOT CARDS - top area
        bot_start_x = width // 2 - (len(bot_cards) * bot_spacing) // 2
        for i, card in enumerate(bot_cards):
            cx = bot_start_x + i * bot_spacing
            cy = 110
            hidden = (i == 1 and hide_bot_second)
            draw_card(draw, cx, cy, card["value"], card["suit"], hidden=hidden)

        # Bot score
        visible_score = 0 # Calculate it here or receive it. For this scratch script, just placeholder.
        draw_score_bubble(draw, width // 2, 330, "?", color=(50, 50, 50))

        # "PLAYER" label
        draw.text((width // 2, 380), "PLAYER", fill=(200, 200, 200), font=font_medium, anchor="mm")

        # PLAYER CARDS
        player_start_x = width // 2 - (len(player_cards) * player_spacing) // 2
        for i, card in enumerate(player_cards):
            cx = player_start_x + i * player_spacing
            
            # Animate the last card sliding down
            offset_y = 0
            if i == len(player_cards) - 1 and not result_text:
                # Slide down
                slide_amount = (4 - frame_idx) * 20
                cy = 410 - slide_amount
            else:
                cy = 410
                
            draw_card(draw, cx, cy, card["value"], card["suit"], glow=bool(result_text and "WIN" in result_text.upper()))

        # Status badge if game is over
        if result_text and frame_idx == 4:
            overlay = Image.new("RGBA", (width, 80), (0, 0, 0, 200))
            img_rgba = img.convert("RGBA")
            img_rgba.paste(overlay, (0, height // 2 - 40), overlay)
            img = img_rgba.convert("RGB")
            draw = ImageDraw.Draw(img)
            
            # Assign color based on result
            color = (255, 255, 100)
            if "WIN" in result_text: color = (100, 255, 100)
            elif "LOST" in result_text or "BUST" in result_text: color = (255, 100, 100)
            
            draw.text((width // 2, height // 2), result_text, fill=color, font=font_large, anchor="mm")

        frames.append(img)
        if result_text: break # No slide animation for game over, just static frame

    output = BytesIO()
    if len(frames) > 1:
        frames[0].save(output, format="GIF", save_all=True, append_images=frames[1:], duration=50, loop=0)
    else:
        frames[0].save(output, format="PNG")
        
    output.seek(0)
    return output


def bj_resolve(player_score, bot_score, bet, is_natural_bj=False):
    """Resolve blackjack game. Returns (result_type, payout).
    payout is total amount returned to player (0 = lost everything)."""
    if player_score > 21:
        return "bust", 0
    if is_natural_bj:
        if bot_score == 21:
            return "push", bet
        return "blackjack", int(bet * 2.5)
    if bot_score > 21:
        return "win", bet * 2
    if player_score > bot_score:
        return "win", bet * 2
    if player_score == bot_score:
        return "push", bet
    return "loss", 0
