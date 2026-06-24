# -*- coding: utf-8 -*-
import os
import random
from io import BytesIO
from PIL import Image, ImageDraw, ImageFont, ImageFilter

HILO_MULTIPLIERS = {
    0: 1.00,
    1: 1.25,
    2: 1.55,
    3: 1.95,
    4: 2.45,
    5: 3.10,
    6: 3.90,
    7: 4.95,
    8: 6.30,
    9: 8.00,
    10: 10.20
}

def get_hilo_multiplier(wins):
    if wins in HILO_MULTIPLIERS:
        return HILO_MULTIPLIERS[wins]
    elif wins > 10:
        return HILO_MULTIPLIERS[10]
    return 1.00

def hilo_generate_table_image(current_card, next_card=None, prev_card=None, status="playing", multiplier=1.00, potential_win=0.0, streak=0, is_turn_one=False):
    """Generate a premium Hi-Lo table image matching the reference.
    status: 'playing', 'win', 'loss'
    """
    width, height = 1200, 800
    # Very dark background #15151a
    img = Image.new("RGBA", (width, height), (21, 21, 26, 255))
    draw = ImageDraw.Draw(img, "RGBA")
    
    # Fonts
    def get_font(name, size):
        try:
            return ImageFont.truetype(name, size)
        except:
            try:
                return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", size)
            except:
                return ImageFont.load_default()

    font_title = get_font("arialbd.ttf", 80)
    font_subtitle = get_font("arialbd.ttf", 24)
    font_card_val = get_font("arialbd.ttf", 60)
    font_card_suit = get_font("arial.ttf", 100)
    font_card_suit_small = get_font("arial.ttf", 40)
    font_label = get_font("arialbd.ttf", 20)
    font_btn = get_font("arialbd.ttf", 36)

    # Big background circle for win/loss
    if status == "win":
        circle_img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        cdraw = ImageDraw.Draw(circle_img)
        cdraw.ellipse([(width//2 - 350, height//2 - 300), (width//2 + 350, height//2 + 400)], fill=(30, 180, 80, 200))
        circle_img = circle_img.filter(ImageFilter.GaussianBlur(15))
        img.paste(circle_img, (0, 0), circle_img)
    elif status == "loss":
        circle_img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        cdraw = ImageDraw.Draw(circle_img)
        cdraw.ellipse([(width//2 - 350, height//2 - 300), (width//2 + 350, height//2 + 400)], fill=(180, 40, 40, 200))
        circle_img = circle_img.filter(ImageFilter.GaussianBlur(15))
        img.paste(circle_img, (0, 0), circle_img)

    # Gold Title
    title_text = "HI-LO"
    # Subtle glow behind title
    for i in range(5, 0, -1):
        draw.text((width // 2, 80), title_text, fill=(255, 215, 0, 20 * i), font=font_title, anchor="mm")
    draw.text((width // 2, 80), title_text, fill=(255, 225, 100, 255), font=font_title, anchor="mm")

    subtitle = "HIGHER OR LOWER?" if is_turn_one else "PREDICT THE NEXT CARD"
    draw.text((width // 2, 140), subtitle, fill=(180, 180, 180, 255), font=font_subtitle, anchor="mm")
    draw.line([(width // 2 - 150, 160), (width // 2 + 150, 160)], fill=(212, 175, 55, 150), width=2)

    def create_card_image(value, suit, is_face_down=False):
        cw, ch = 240, 360
        cimg = Image.new("RGBA", (cw + 40, ch + 40), (0, 0, 0, 0))
        cdraw = ImageDraw.Draw(cimg, "RGBA")
        
        cx, cy = 20, 20
        # Shadow
        cdraw.rounded_rectangle([(cx + 10, cy + 10), (cx + cw + 10, cy + ch + 10)], radius=20, fill=(0, 0, 0, 100))
        
        if is_face_down:
            cdraw.rounded_rectangle([(cx, cy), (cx + cw, cy + ch)], radius=20, fill=(20, 20, 40, 255), outline=(212, 175, 55, 255), width=4)
            # Diamond pattern
            for x in range(cx + 10, cx + cw - 10, 30):
                for y in range(cy + 10, cy + ch - 10, 30):
                    cdraw.polygon([(x+15, y), (x+30, y+15), (x+15, y+30), (x, y+15)], outline=(40, 40, 80, 255))
            
            qfont = get_font("arialbd.ttf", 100)
            cdraw.text((cx + cw//2, cy + ch//2), "?", fill=(212, 175, 55, 255), font=qfont, anchor="mm")
        else:
            cdraw.rounded_rectangle([(cx, cy), (cx + cw, cy + ch)], radius=20, fill=(250, 245, 240, 255), outline=(200, 200, 200, 255), width=2)
            color = (200, 30, 30, 255) if suit in ["♥", "♦"] else (20, 20, 20, 255)
            
            cdraw.text((cx + 35, cy + 40), value, fill=color, font=font_card_val, anchor="mm")
            cdraw.text((cx + 35, cy + 90), suit, fill=color, font=font_card_suit_small, anchor="mm")
            
            cdraw.text((cx + cw - 35, cy + ch - 40), value, fill=color, font=font_card_val, anchor="mm")
            # Rotate suit for bottom right
            s_img = Image.new("RGBA", (100, 100), (0,0,0,0))
            ImageDraw.Draw(s_img).text((50, 50), suit, fill=color, font=font_card_suit_small, anchor="mm")
            s_img = s_img.rotate(180)
            cimg.paste(s_img, (cx + cw - 85, cy + ch - 140), s_img)
            
            cdraw.text((cx + cw//2, cy + ch//2), suit, fill=color, font=font_card_suit, anchor="mm")
            
        return cimg

    def paste_card(cimg, x, y, rotation=0, scale=1.0, label=""):
        if scale != 1.0:
            nw = int(cimg.width * scale)
            nh = int(cimg.height * scale)
            cimg = cimg.resize((nw, nh), Image.LANCZOS)
        if rotation != 0:
            cimg = cimg.rotate(rotation, resample=Image.BICUBIC, expand=True)
            
        px = x - cimg.width // 2
        py = y - cimg.height // 2
        img.paste(cimg, (px, py), cimg)
        
        if label:
            # Position label below card
            ly = py + cimg.height - 10
            draw.text((x, ly), label, fill=(212, 175, 55, 255), font=font_label, anchor="mm")

    cy = 450
    if is_turn_one:
        c1 = create_card_image(current_card["value"], current_card["suit"])
        paste_card(c1, width//2, cy, scale=1.3)
        draw.text((width//2, cy + 300), "HIGHER OR LOWER?", fill=(255, 215, 0, 255), font=font_btn, anchor="mm")
    else:
        # 3 cards layout
        # Left (Previous)
        if prev_card:
            cp = create_card_image(prev_card["value"], prev_card["suit"])
            paste_card(cp, width//2 - 320, cy + 20, rotation=-12, scale=0.85, label="PREVIOUS")
            
        # Right (Next)
        if next_card:
            cn = create_card_image(next_card["value"], next_card["suit"])
            paste_card(cn, width//2 + 320, cy + 20, rotation=12, scale=0.85, label="NEXT")
        elif status == "playing":
            cn = create_card_image("", "", is_face_down=True)
            paste_card(cn, width//2 + 320, cy + 20, rotation=12, scale=0.85, label="NEXT")
            
        # Center (Current)
        cc = create_card_image(current_card["value"], current_card["suit"])
        paste_card(cc, width//2, cy, scale=1.0, label="CURRENT")

    # Win / Loss Banner
    if status in ["win", "loss"]:
        bw, bh = 400, 80
        bx = width//2 - bw//2
        by = cy + 240
        b_color = (20, 180, 80, 255) if status == "win" else (180, 40, 40, 255)
        
        draw.rounded_rectangle([(bx, by), (bx + bw, by + bh)], radius=15, fill=b_color)
        draw.rounded_rectangle([(bx+2, by+2), (bx + bw-2, by + bh-2)], radius=13, outline=(255, 255, 255, 100), width=2)
        
        msg = f"+{potential_win:,.0f}" if status == "win" else f"-{potential_win:,.0f}"
        draw.text((width//2, by + bh//2), msg, fill=(255, 255, 255, 255), font=font_btn, anchor="mm")

    # Convert to RGB and return
    img = img.convert("RGB")
    output = BytesIO()
    output.name = "hilo.png"
    img.save(output, format="PNG")
    output.seek(0)
    return output

