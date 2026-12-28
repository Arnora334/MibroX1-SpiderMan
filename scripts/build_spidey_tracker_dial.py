"""Generator for the custom 'Spidey Tracker' (Spider-Man: Brand New Day)
360x360 watchface for Mibro Watch X1 (XPAW005 / OnMicro HS6621) in confirmed
*_2_dial.bin format.

Distinct Radar-First Layout (completely unique from rectangular terminal dials):
- Hero 116x116 circular 360-degree rotating NYC Radar Scope (12-frame 0xFD loop,
  sweeping phosphor radar cone + flaring red Spider-Tracer sighting blips)
- Chamfered left/right tactical telemetry wings flanking the radar (BPM left,
  PWR % + vertical 11-level Web-Fluid gauge right)
- Asymmetric beveled Spider-Visor time band (large white HH:MM on left, stacked
  crimson SS seconds [0x1B] + weekday on right)
- Single-row lower telemetry bar (MM/DD + STEPS) above a Brand New Day Spider
  emblem crest and dual-arc Red/Blue compass bezel
"""

from __future__ import annotations

import argparse
import hashlib
import math
import struct
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

import parse_dial

# Spidey Tracker (Brand New Day) Tactical Radar Palette
BG_VOID = (3, 7, 15)
BG_SCOPE = (5, 14, 24)
BG_VISOR = (9, 15, 28)
GRID_MAP = (16, 36, 62)
BLUE_SUIT = (24, 90, 184)
CYAN_DARK = (12, 74, 112)
CYAN_MID = (20, 160, 218)
CYAN_BRIGHT = (56, 228, 255)
CYAN_HOT = (205, 250, 255)
RADAR_GREEN = (38, 232, 138)
RADAR_DIM = (14, 84, 56)
SPIDEY_DARK = (115, 10, 22)
SPIDEY_RED = (228, 28, 44)
SPIDEY_HOT = (255, 92, 104)
WHITE_CRISP = (246, 251, 255)


@dataclass(frozen=True)
class PackedSprite:
    width: int
    height: int
    palette_bytes: bytes  # Little-endian RGB565 words (<= 256 colors)
    pixel_bytes: bytes  # width * height 8-bit palette indices


def _load_font(candidates: list[str], size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    win_fonts = Path("C:/Windows/Fonts")
    for name in candidates:
        fp = win_fonts / name
        if fp.is_file():
            return ImageFont.truetype(str(fp), size=size)
    return ImageFont.load_default()


def quantize_rgba_to_rgb565_sprite(
    img: Image.Image,
    *,
    max_colors: int = 250,
    transparent_bg: bool = True,
    matte_rgb: tuple[int, int, int] = BG_VISOR,
) -> PackedSprite:
    """Quantize an RGBA Pillow image into Mibro X1 RGB565 LE palette + 8-bit indices."""
    rgba = img.convert("RGBA")
    w, h = rgba.size

    if not transparent_bg:
        rgb = rgba.convert("RGB")
        quant = rgb.quantize(colors=min(max_colors, 255), method=Image.Quantize.MEDIANCUT)
        raw_pal = quant.getpalette() or []
        q_bytes = quant.tobytes()
        used_max = max(q_bytes) if w * h > 0 else 0
        color_count = max(1, min(used_max + 1, max_colors, 255))

        pal_words = []
        for idx in range(color_count):
            r, g, b = raw_pal[idx * 3 : idx * 3 + 3]
            pal_words.append(parse_dial.rgb888_to_rgb565_le(r, g, b))
        pix = bytes(min(p, color_count - 1) for p in q_bytes)
        pal_bytes = struct.pack(f"<{len(pal_words)}H", *pal_words)
        return PackedSprite(w, h, pal_bytes, pix)

    src_bytes = rgba.tobytes()
    alpha_mask = [src_bytes[i * 4 + 3] >= 36 for i in range(w * h)]
    if not any(alpha_mask):
        pal_bytes = struct.pack("<2H", 0x0000, 0x0000)
        return PackedSprite(w, h, pal_bytes, bytes(w * h))

    matte = Image.new("RGB", (w, h), matte_rgb)
    matte.paste(rgba, mask=rgba.split()[3])
    cap = min(max_colors - 1, 254)
    quant = matte.quantize(colors=cap, method=Image.Quantize.MEDIANCUT)
    raw_pal = quant.getpalette() or []
    q_data = quant.tobytes()

    remap: dict[int, int] = {}
    pal_words: list[int] = [0x0000]
    out_pixels = bytearray(w * h)

    for px_i, is_opaque in enumerate(alpha_mask):
        if not is_opaque:
            out_pixels[px_i] = 0
            continue
        q_idx = q_data[px_i]
        mapped = remap.get(q_idx)
        if mapped is None:
            r, g, b = raw_pal[q_idx * 3 : q_idx * 3 + 3]
            word = parse_dial.rgb888_to_rgb565_le(r, g, b)
            if word == 0x0000:
                word = 0x0821
            pal_words.append(word)
            mapped = len(pal_words) - 1
            remap[q_idx] = mapped
        out_pixels[px_i] = mapped

    pal_bytes = struct.pack(f"<{len(pal_words)}H", *pal_words)
    return PackedSprite(w, h, pal_bytes, bytes(out_pixels))


def _draw_glow_text(
    canvas: Image.Image,
    xy: tuple[int, int],
    text: str,
    font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
    *,
    fill: tuple[int, int, int, int],
    glow: tuple[int, int, int, int],
    blur_radius: float = 2.0,
    anchor: str = "mm",
) -> None:
    """Draw sharp HUD text with a crisp neon halo."""
    glow_layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    gdraw = ImageDraw.Draw(glow_layer)
    gdraw.text(xy, text, font=font, fill=glow, anchor=anchor)
    glow_layer = glow_layer.filter(ImageFilter.GaussianBlur(radius=blur_radius))
    canvas.alpha_composite(glow_layer)

    cdraw = ImageDraw.Draw(canvas)
    cdraw.text(xy, text, font=font, fill=fill, anchor=anchor)


def _draw_spider_emblem(
    draw: ImageDraw.ImageDraw,
    cx: int,
    cy: int,
    scale: float,
    color: tuple[int, int, int, int],
    width: int = 2,
) -> None:
    """Draw a sleek Brand New Day long-legged spider emblem."""
    tr = max(2, int(round(3.5 * scale)))
    ar_w = max(2, int(round(5.0 * scale)))
    ar_h = max(3, int(round(7.5 * scale)))
    draw.ellipse((cx - tr, cy - int(5 * scale) - tr, cx + tr, cy - int(5 * scale) + tr), fill=color)
    draw.ellipse((cx - ar_w, cy - int(1 * scale), cx + ar_w, cy - int(1 * scale) + ar_h * 2), fill=color)

    leg_shapes = [
        [(3, -5), (12, -16), (17, -30)],
        [(4, -3), (17, -10), (24, -19)],
        [(4, 0), (17, 6), (23, 18)],
        [(3, 3), (12, 15), (16, 30)],
    ]
    for pts in leg_shapes:
        for side in (-1, 1):
            scaled = [(cx + int(round(side * px * scale)), cy + int(round(py * scale))) for px, py in pts]
            draw.line(scaled, fill=color, width=width)


def _draw_static_radar_disc(canvas: Image.Image, cx: int, cy: int, radius: int) -> None:
    """Draw the circular NYC radar scope base (also used under static mode)."""
    draw = ImageDraw.Draw(canvas)
    draw.ellipse(
        (cx - radius, cy - radius, cx + radius, cy + radius),
        fill=(*BG_SCOPE, 255),
        outline=(*CYAN_MID, 255),
        width=2,
    )
    # Subtle Manhattan coastline & street grid clipped inside radar circle
    overlay = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    # Manhattan island silhouette
    island = [
        (cx - 12, cy - radius + 6),
        (cx + 14, cy - radius + 12),
        (cx + 22, cy + 10),
        (cx + 8, cy + radius - 10),
        (cx - 14, cy + radius - 14),
        (cx - 22, cy - 4),
    ]
    od.polygon(island, fill=(11, 28, 44, 255), outline=(22, 68, 96, 255))
    # Central Park tactical emerald rectangle
    od.polygon(
        [(cx - 5, cy - 22), (cx + 4, cy - 20), (cx + 2, cy - 4), (cx - 7, cy - 6)],
        fill=(10, 48, 36, 255),
    )
    # Tilted Manhattan avenues & cross-streets
    for step in range(-radius, radius + 1, 14):
        od.line([(cx + step - 12, cy - radius), (cx + step + 12, cy + radius)], fill=(14, 44, 62, 180), width=1)
        od.line([(cx - radius, cy + step + 8), (cx + radius, cy + step - 8)], fill=(14, 44, 62, 160), width=1)

    mask = Image.new("L", canvas.size, 0)
    ImageDraw.Draw(mask).ellipse((cx - radius + 2, cy - radius + 2, cx + radius - 2, cy + radius - 2), fill=255)
    canvas.paste(overlay, (0, 0), mask)

    # Concentric radar rings & crosshairs
    draw = ImageDraw.Draw(canvas)
    for r_ring in (18, 36, radius - 4):
        draw.ellipse((cx - r_ring, cy - r_ring, cx + r_ring, cy + r_ring), outline=(24, 92, 118, 255), width=1)
    draw.line([(cx - radius + 3, cy), (cx + radius - 3, cy)], fill=(20, 74, 98, 255), width=1)
    draw.line([(cx, cy - radius + 3), (cx, cy + radius - 3)], fill=(20, 74, 98, 255), width=1)

    # Outer precision radar housing ticks & cardinal brackets
    for deg in range(0, 360, 30):
        ang = math.radians(deg)
        r1 = radius + 1
        r2 = radius + (5 if deg % 90 == 0 else 3)
        col = (*SPIDEY_RED, 255) if deg % 90 == 0 else (*CYAN_MID, 255)
        draw.line(
            [
                (cx + int(r1 * math.cos(ang)), cy + int(r1 * math.sin(ang))),
                (cx + int(r2 * math.cos(ang)), cy + int(r2 * math.sin(ang))),
            ],
            fill=col,
            width=2 if deg % 90 == 0 else 1,
        )


def render_spidey_tracker_background(*, include_static_blips: bool = False) -> Image.Image:
    """Render the 360x360 Radar-First Spidey Tracker (Brand New Day) background."""
    bg = Image.new("RGBA", (360, 360), (0, 0, 0, 255))
    draw = ImageDraw.Draw(bg)

    # 1. Deep nocturnal navy backdrop with subtle curved spider-web geometry (NOT square grid!)
    for r in range(178, 0, -2):
        t = 1.0 - (r / 178.0)
        cr = int(BG_VOID[0] + 8 * (t**1.6))
        cg = int(BG_VOID[1] + 16 * (t**1.6))
        cb = int(BG_VOID[2] + 32 * (t**1.6))
        draw.ellipse((180 - r, 180 - r, 180 + r, 180 + r), fill=(cr, cg, cb, 255))

    # Subtle radial web strands radiating from the radar center (180, 102)
    web_cx, web_cy = 180, 102
    for deg in range(0, 360, 22):
        ang = math.radians(deg)
        draw.line(
            [(web_cx, web_cy), (web_cx + int(270 * math.cos(ang)), web_cy + int(270 * math.sin(ang)))],
            fill=(11, 24, 44, 255),
            width=1,
        )
    for wr in (82, 126, 174, 224):
        draw.ellipse((web_cx - wr, web_cy - wr, web_cx + wr, web_cy + wr), outline=(12, 27, 48, 255), width=1)

    font_title = _load_font(["bahnschrift.ttf", "arialbd.ttf", "consolab.ttf"], 12)
    font_micro = _load_font(["consolab.ttf", "consola.ttf", "lucon.ttf"], 10)
    font_tiny = _load_font(["consolab.ttf", "consola.ttf", "lucon.ttf"], 9)
    font_colon = _load_font(["bahnschrift.ttf", "arialbd.ttf"], 48)
    font_sec_colon = _load_font(["consolab.ttf", "arialbd.ttf"], 26)

    # 2. Top Compact Header Curve: SPIDEY TRACKER (y=24)
    draw.polygon([(126, 17), (234, 17), (226, 33), (134, 33)], fill=(*SPIDEY_RED, 255))
    draw.line([(126, 17), (234, 17)], fill=(*SPIDEY_HOT, 255), width=1)
    draw.text((180, 25), "SPIDEY TRACKER", font=font_title, fill=(*WHITE_CRISP, 255), anchor="mm")

    # 3. HERO Circular NYC Radar Scope centered at (180, 102), radius 56 (116x116 overlay area)
    _draw_static_radar_disc(bg, 180, 102, 56)
    if include_static_blips:
        draw.ellipse((196, 76, 204, 84), fill=(*SPIDEY_RED, 255), outline=(*WHITE_CRISP, 255), width=1)
        draw.ellipse((150, 114, 156, 120), fill=(*RADAR_GREEN, 255))
        draw.ellipse((177, 99, 183, 105), fill=(*SPIDEY_RED, 255))

    # 4. Left Chamfered Telemetry Wing — BPM (x=42..114, y=94..152)
    left_wing = [(56, 94), (114, 94), (114, 152), (42, 152), (42, 108)]
    draw.polygon(left_wing, fill=(*BG_VISOR, 240), outline=(*CYAN_MID, 255))
    draw.line([(56, 94), (114, 94)], fill=(*SPIDEY_RED, 255), width=2)
    # Tiny crimson pulse heart + BPM header
    draw.ellipse((55, 102, 60, 107), fill=(*SPIDEY_RED, 255))
    draw.ellipse((59, 102, 64, 107), fill=(*SPIDEY_RED, 255))
    draw.polygon([(55, 105), (64, 105), (59, 111)], fill=(*SPIDEY_RED, 255))
    draw.text((86, 106), "BPM", font=font_micro, fill=(*SPIDEY_HOT, 255), anchor="mm")

    # 5. Right Chamfered Telemetry Wing — PWR % + Vertical Web-Fluid Tube (x=246..318, y=94..152)
    right_wing = [(246, 94), (304, 94), (318, 108), (318, 152), (246, 152)]
    draw.polygon(right_wing, fill=(*BG_VISOR, 240), outline=(*CYAN_MID, 255))
    draw.line([(246, 94), (304, 94)], fill=(*BLUE_SUIT, 255), width=2)
    draw.text((271, 106), "WEB-PWR", font=font_tiny, fill=(*CYAN_BRIGHT, 255), anchor="mm")
    draw.text((291, 134), "%", font=font_micro, fill=(*CYAN_BRIGHT, 255), anchor="mm")
    # Housing for vertical 11-frame web-fluid tube at x=299..311, y=102..148
    draw.rounded_rectangle((298, 101, 312, 149), radius=2, fill=(6, 14, 24, 255), outline=(*BLUE_SUIT, 255), width=1)

    # 6. Asymmetric Beveled Spider-Visor Main Time Band (y=166..250, x=32..328)
    visor_poly = [
        (48, 166),
        (312, 166),
        (328, 182),
        (320, 236),
        (304, 250),
        (56, 250),
        (40, 236),
        (32, 182),
    ]
    draw.polygon(visor_poly, fill=(*BG_VISOR, 245), outline=(*CYAN_MID, 255))
    # Bold crimson top brow & blue lower accent (Spider-Man mask lens vibe)
    draw.line([(48, 166), (312, 166)], fill=(*SPIDEY_RED, 255), width=3)
    draw.line([(56, 250), (304, 250)], fill=(*BLUE_SUIT, 255), width=2)
    # Angled diagonal separator between HH:MM (left) and SS/WEEKDAY (right)
    draw.line([(242, 172), (236, 244)], fill=(*SPIDEY_DARK, 255), width=2)
    # Thin cyan sub-divider between SS and WEEKDAY inside right visor wing
    draw.line([(246, 217), (312, 217)], fill=(*CYAN_DARK, 255), width=1)

    # Glowing crimson ':' between HH and MM
    _draw_glow_text(
        bg,
        (140, 206),
        ":",
        font_colon,
        fill=(*SPIDEY_HOT, 255),
        glow=(*SPIDEY_RED, 225),
        blur_radius=2.4,
    )
    # Small ':' before SS
    _draw_glow_text(
        bg,
        (249, 195),
        ":",
        font_sec_colon,
        fill=(*SPIDEY_HOT, 255),
        glow=(*SPIDEY_RED, 190),
        blur_radius=1.6,
    )

    # 7. Single-Row Lower Telemetry Strip (NO 3-box grid!): DATE (left) // STEPS (right)
    # Centered pill-chevron at y=258..288, x=76..284
    lower_bar = [(86, 258), (274, 258), (284, 273), (274, 288), (86, 288), (76, 273)]
    draw.polygon(lower_bar, fill=(8, 16, 30, 242), outline=(*BLUE_SUIT, 255))
    draw.text((87, 273), "DT", font=font_tiny, fill=(*SPIDEY_HOT, 255), anchor="lm")
    draw.text((126, 273), "/", font=font_micro, fill=(*SPIDEY_RED, 255), anchor="mm")
    # Diagonal crimson slash separating DATE and STEPS
    draw.line([(168, 261), (162, 285)], fill=(*SPIDEY_RED, 255), width=2)
    draw.text((174, 273), "STP", font=font_tiny, fill=(*CYAN_BRIGHT, 255), anchor="lm")

    # 8. Bottom Brand New Day Spider Emblem Crest (y=295..342)
    _draw_spider_emblem(draw, 180, 313, scale=0.62, color=(*SPIDEY_RED, 255), width=2)
    # Symmetric tactical side wings flanking the spider emblem
    draw.line([(122, 310), (150, 310), (156, 316)], fill=(*CYAN_MID, 255), width=1)
    draw.line([(238, 310), (210, 310), (204, 316)], fill=(*CYAN_MID, 255), width=1)
    draw.text((180, 340), "NYC // SIG:OK", font=font_tiny, fill=(*RADAR_GREEN, 255), anchor="mm")

    # 9. Dual-Arc Suit-Inspired Compass Bezel (Red top & bottom arcs, Blue side arcs)
    draw.arc((3, 3, 356, 356), start=225, end=315, fill=(*SPIDEY_RED, 255), width=3)
    draw.arc((3, 3, 356, 356), start=45, end=135, fill=(*SPIDEY_RED, 255), width=3)
    draw.arc((3, 3, 356, 356), start=318, end=42, fill=(*BLUE_SUIT, 255), width=3)
    draw.arc((3, 3, 356, 356), start=138, end=222, fill=(*BLUE_SUIT, 255), width=3)
    for tick in range(60):
        ang = math.radians(tick * 6 - 90)
        is_card = tick % 15 == 0
        is_maj = tick % 5 == 0
        r_out = 174
        r_in = 165 if is_card else (168 if is_maj else 171)
        col = (*SPIDEY_HOT, 255) if is_card else ((*CYAN_BRIGHT, 255) if is_maj else (*CYAN_DARK, 255))
        draw.line(
            [
                (180 + int(round(r_in * math.cos(ang))), 180 + int(round(r_in * math.sin(ang)))),
                (180 + int(round(r_out * math.cos(ang))), 180 + int(round(r_out * math.sin(ang)))),
            ],
            fill=col,
            width=2 if is_card else 1,
        )

    # Mask outside circle radius 179 to pure black for round AMOLED
    px = bg.load()
    for y in range(360):
        dy2 = (y - 179.5) ** 2
        for x in range(360):
            if (x - 179.5) ** 2 + dy2 > 179.0**2:
                px[x, y] = (0, 0, 0, 255)

    return bg


def render_digit_strip(
    cell_w: int,
    cell_h: int,
    font_size: int,
    *,
    fill: tuple[int, int, int, int],
    glow: tuple[int, int, int, int],
    blur: float = 1.8,
    fonts: list[str] | None = None,
) -> Image.Image:
    """Render a crisp 10-frame vertical digit strip (0..9)."""
    strip = Image.new("RGBA", (cell_w, cell_h * 10), (0, 0, 0, 0))
    font = _load_font(fonts or ["bahnschrift.ttf", "arialbd.ttf", "consolab.ttf"], font_size)

    for digit in range(10):
        cell = Image.new("RGBA", (cell_w, cell_h), (0, 0, 0, 0))
        _draw_glow_text(
            cell,
            (cell_w // 2, cell_h // 2),
            str(digit),
            font,
            fill=fill,
            glow=glow,
            blur_radius=blur,
        )
        strip.paste(cell, (0, digit * cell_h))
    return strip


def render_weekday_strip(cell_w: int, cell_h: int) -> Image.Image:
    """Render a 7-frame compact weekday strip (MON..SUN) for right visor pod."""
    days = ["MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN"]
    strip = Image.new("RGBA", (cell_w, cell_h * 7), (0, 0, 0, 0))
    font = _load_font(["bahnschrift.ttf", "consolab.ttf"], 14)
    for idx, label in enumerate(days):
        cell = Image.new("RGBA", (cell_w, cell_h), (0, 0, 0, 0))
        _draw_glow_text(
            cell,
            (cell_w // 2, cell_h // 2),
            label,
            font,
            fill=(*CYAN_HOT, 255),
            glow=(*CYAN_MID, 180),
            blur_radius=1.1,
        )
        strip.paste(cell, (0, idx * cell_h))
    return strip


def render_vertical_web_fluid_11frame_bar(cell_w: int, cell_h: int) -> Image.Image:
    """Render a vertical 11-frame (0%..100%) Web-Fluid power tube (fills bottom-up)."""
    strip = Image.new("RGBA", (cell_w, cell_h * 11), (0, 0, 0, 0))
    seg_count = 10
    gap = 1
    seg_h = (cell_h - (seg_count - 1) * gap) // seg_count

    for level in range(11):
        y0 = level * cell_h
        draw = ImageDraw.Draw(strip)
        for s in range(seg_count):
            # Bottom-up index: s=0 is bottom segment
            sy1 = y0 + cell_h - 1 - s * (seg_h + gap)
            sy0 = sy1 - seg_h + 1
            if s < level:
                if level <= 2:
                    col = (*SPIDEY_RED, 255)
                elif s >= 7:
                    col = (*CYAN_HOT, 255)
                elif s >= 3:
                    col = (*CYAN_BRIGHT, 255)
                else:
                    col = (*SPIDEY_RED, 255)
                draw.rectangle((1, sy0, cell_w - 2, sy1), fill=col)
            else:
                draw.rectangle((1, sy0, cell_w - 2, sy1), fill=(14, 28, 48, 255))
    return strip


def render_rotating_nyc_radar_strip(size: int = 116, frames: int = 12) -> Image.Image:
    """Render a 12-frame 360-degree rotating Spidey-Tracker NYC radar scope."""
    strip = Image.new("RGBA", (size, size * frames), (0, 0, 0, 0))
    half = size // 2
    radius = half - 2

    # Base radar disc rendered once so every frame shares clean map geometry
    base_disc = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    _draw_static_radar_disc(base_disc, half, half, radius)

    # Fixed NYC sighting targets (angle_deg, dist_from_center, is_spidey)
    targets = [
        (-48.0, 29.0, True),   # Queens / Midtown Spidey sighting (red spider lock)
        (135.0, 34.0, False),  # Lower Manhattan ping (green)
        (30.0, 42.0, False),   # Brooklyn bridge ping (cyan)
    ]

    for f in range(frames):
        frame_img = base_disc.copy()
        sweep_layer = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        sd = ImageDraw.Draw(sweep_layer)

        # Clockwise radar sweep angle (30 deg per frame -> full 360 deg over 12 frames)
        sweep_deg = (f * (360.0 / frames)) - 90.0

        # Draw trailing phosphor sweep fan (55 deg wedge behind leading scanline)
        for step in range(28):
            frac = 1.0 - (step / 28.0)
            a_deg = sweep_deg - step * 2.0
            a_rad = math.radians(a_deg)
            x2 = half + int(round((radius - 2) * math.cos(a_rad)))
            y2 = half + int(round((radius - 2) * math.sin(a_rad)))
            alpha = int(135 * (frac**1.8))
            col = (
                int(RADAR_DIM[0] + (CYAN_BRIGHT[0] - RADAR_DIM[0]) * frac),
                int(RADAR_DIM[1] + (CYAN_BRIGHT[1] - RADAR_DIM[1]) * frac),
                int(RADAR_DIM[2] + (CYAN_BRIGHT[2] - RADAR_DIM[2]) * frac),
                alpha,
            )
            sd.line([(half, half), (x2, y2)], fill=col, width=2)

        # Leading bright scanline
        lead_rad = math.radians(sweep_deg)
        lx = half + int(round((radius - 2) * math.cos(lead_rad)))
        ly = half + int(round((radius - 2) * math.sin(lead_rad)))
        sd.line([(half, half), (lx, ly)], fill=(*CYAN_HOT, 235), width=2)

        frame_img.alpha_composite(sweep_layer)
        fd = ImageDraw.Draw(frame_img)

        # Target sighting blips that flare brightly right after sweep passes
        for t_deg, t_dist, is_spidey in targets:
            t_rad = math.radians(t_deg)
            tx = half + int(round(t_dist * math.cos(t_rad)))
            ty = half + int(round(t_dist * math.sin(t_rad)))
            delta = (sweep_deg - t_deg) % 360.0
            intensity = max(0.25, 1.0 - (delta / 210.0)) if delta < 210.0 else 0.25

            if is_spidey:
                # Pulsing crimson target lock ring around Spider-Man sighting
                if delta < 120.0:
                    ring_r = 6 + int((delta / 120.0) * 8)
                    fd.ellipse((tx - ring_r, ty - ring_r, tx + ring_r, ty + ring_r), outline=(*SPIDEY_RED, 255), width=1)
                dot_col = (*SPIDEY_HOT, 255) if intensity > 0.6 else (*SPIDEY_RED, 255)
                fd.ellipse((tx - 4, ty - 4, tx + 4, ty + 4), fill=dot_col, outline=(*WHITE_CRISP, 255), width=1)
                # Tiny crosshair ticks
                fd.line([(tx - 7, ty), (tx - 5, ty)], fill=(*SPIDEY_HOT, 255), width=1)
                fd.line([(tx + 5, ty), (tx + 7, ty)], fill=(*SPIDEY_HOT, 255), width=1)
            else:
                col = (*RADAR_GREEN, 255) if intensity > 0.55 else (*RADAR_DIM, 255)
                fd.ellipse((tx - 2, ty - 2, tx + 2, ty + 2), fill=col)

        # Center hub spider-tracer dot
        fd.ellipse((half - 4, half - 4, half + 4, half + 4), fill=(*SPIDEY_RED, 255), outline=(*CYAN_HOT, 255), width=1)

        # Clip cleanly to circle so edges stay transparent outside radar ring
        mask = Image.new("L", (size, size), 0)
        ImageDraw.Draw(mask).ellipse((1, 1, size - 2, size - 2), fill=255)
        clipped = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        clipped.paste(frame_img, (0, 0), mask)
        strip.paste(clipped, (0, f * size))

    return strip


def build_spidey_tracker_binary(*, animated: bool = True, anim_speed_div: int = 8) -> bytes:
    """Assemble the complete Radar-First Spidey Tracker *_2_dial.bin watchface."""
    if not 1 <= anim_speed_div <= 255:
        raise ValueError("anim_speed_div must be 1..255 (0 risks divide-by-zero in firmware)")

    bg_sprite = quantize_rgba_to_rgb565_sprite(
        render_spidey_tracker_background(include_static_blips=not animated),
        max_colors=252,
        transparent_bg=False,
    )
    big_digits = quantize_rgba_to_rgb565_sprite(
        render_digit_strip(
            42,
            66,
            58,
            fill=(*WHITE_CRISP, 255),
            glow=(*CYAN_BRIGHT, 210),
            blur=2.0,
            fonts=["bahnschrift.ttf", "arialbd.ttf", "consolab.ttf"],
        ),
        max_colors=64,
        transparent_bg=True,
        matte_rgb=BG_VISOR,
    )
    sec_digits = quantize_rgba_to_rgb565_sprite(
        render_digit_strip(
            22,
            34,
            30,
            fill=(*SPIDEY_HOT, 255),
            glow=(*SPIDEY_RED, 200),
            blur=1.6,
            fonts=["bahnschrift.ttf", "consolab.ttf"],
        ),
        max_colors=48,
        transparent_bg=True,
        matte_rgb=BG_VISOR,
    )
    wing_digits = quantize_rgba_to_rgb565_sprite(
        render_digit_strip(
            13,
            22,
            19,
            fill=(*WHITE_CRISP, 255),
            glow=(*CYAN_MID, 165),
            blur=1.1,
            fonts=["consolab.ttf", "bahnschrift.ttf"],
        ),
        max_colors=40,
        transparent_bg=True,
        matte_rgb=BG_VISOR,
    )
    date_digits = quantize_rgba_to_rgb565_sprite(
        render_digit_strip(
            11,
            18,
            15,
            fill=(*CYAN_HOT, 255),
            glow=(*CYAN_MID, 150),
            blur=0.9,
            fonts=["consolab.ttf", "bahnschrift.ttf"],
        ),
        max_colors=32,
        transparent_bg=True,
        matte_rgb=BG_VISOR,
    )
    steps_digits = quantize_rgba_to_rgb565_sprite(
        render_digit_strip(
            13,
            18,
            16,
            fill=(*WHITE_CRISP, 255),
            glow=(*CYAN_BRIGHT, 165),
            blur=1.0,
            fonts=["consolab.ttf", "bahnschrift.ttf"],
        ),
        max_colors=36,
        transparent_bg=True,
        matte_rgb=BG_VISOR,
    )
    weekday_sprite = quantize_rgba_to_rgb565_sprite(
        render_weekday_strip(54, 18),
        max_colors=32,
        transparent_bg=True,
        matte_rgb=BG_VISOR,
    )
    vert_batt_sprite = quantize_rgba_to_rgb565_sprite(
        render_vertical_web_fluid_11frame_bar(12, 44),
        max_colors=40,
        transparent_bg=True,
        matte_rgb=BG_SCOPE,
    )

    # Confirmed right-to-left (least-significant digit first) ordering
    specs: list[tuple[tuple[int, int, int, int], int, int, PackedSprite]] = [
        # 0. Background 360x360
        ((0x09, 0x01, 0x00, 0x00), 0, 0, bg_sprite),
        # 1-2. Hours HH inside Spider-Visor (ones x=90, tens x=46, y=175)
        ((0x00, 0x8A, 0x82, 0x00), 90, 175, big_digits),
        ((0x00, 0x8A, 0x82, 0x00), 46, 175, big_digits),
        # 3-4. Minutes MM inside Spider-Visor (ones x=192, tens x=148, y=175)
        ((0x01, 0x8A, 0x82, 0x00), 192, 175, big_digits),
        ((0x01, 0x8A, 0x82, 0x00), 148, 175, big_digits),
        # 5-6. Seconds SS stacked upper-right of Visor (0x1B confirmed)
        ((0x1B, 0x8A, 0x82, 0x00), 282, 177, sec_digits),
        ((0x1B, 0x8A, 0x82, 0x00), 258, 177, sec_digits),
        # 7-8. Weekday stacked lower-right of Visor (CN + EN paired)
        ((0x06, 0x87, 0x00, 0x82), 253, 223, weekday_sprite),
        ((0x06, 0x87, 0x00, 0x82), 253, 223, weekday_sprite),
        # 9-10. Month MM on lower telemetry strip (ones x=111, tens x=100, y=264)
        ((0x03, 0x8A, 0x82, 0x00), 111, 264, date_digits),
        ((0x03, 0x8A, 0x82, 0x00), 100, 264, date_digits),
        # 11-12. Day DD on lower telemetry strip (ones x=143, tens x=132, y=264)
        ((0x02, 0x8A, 0x82, 0x00), 143, 264, date_digits),
        ((0x02, 0x8A, 0x82, 0x00), 132, 264, date_digits),
        # 13. Vertical 11-level Web-Fluid Tube on right wing (x=299, y=103, 12x44*11)
        ((0x0B, 0x8B, 0x00, 0x00), 299, 103, vert_batt_sprite),
        # 14-16. Battery % 3-digit on right wing (ones x=273, tens x=260, hundreds x=247, y=121)
        ((0x0B, 0x8A, 0x03, 0x00), 273, 121, wing_digits),
        ((0x0B, 0x8A, 0x03, 0x00), 260, 121, wing_digits),
        ((0x0B, 0x8A, 0x03, 0x00), 247, 121, wing_digits),
        # 17-21. Steps 5-digit on lower telemetry strip (ones x=254 .. 10k x=202, y=264)
        ((0x0E, 0x8A, 0x85, 0x00), 254, 264, steps_digits),
        ((0x0E, 0x8A, 0x85, 0x00), 241, 264, steps_digits),
        ((0x0E, 0x8A, 0x85, 0x00), 228, 264, steps_digits),
        ((0x0E, 0x8A, 0x85, 0x00), 215, 264, steps_digits),
        ((0x0E, 0x8A, 0x85, 0x00), 202, 264, steps_digits),
        # 22-24. Heart Rate BPM 3-digit on left wing (ones x=85, tens x=72, hundreds x=59, y=121)
        ((0x10, 0x8A, 0x83, 0x00), 85, 121, wing_digits),
        ((0x10, 0x8A, 0x83, 0x00), 72, 121, wing_digits),
        ((0x10, 0x8A, 0x83, 0x00), 59, 121, wing_digits),
    ]
    if animated:
        anim_frames = 12
        radar_sprite = quantize_rgba_to_rgb565_sprite(
            render_rotating_nyc_radar_strip(116, anim_frames),
            max_colors=96,
            transparent_bg=True,
            matte_rgb=BG_SCOPE,
        )
        # 0xFD = loop mode, b1 = 0x80 | 12 (0x8C), b3 = tick divisor
        specs.append(((0xFD, 0x80 | anim_frames, 0x00, anim_speed_div), 122, 44, radar_sprite))

    count = len(specs)
    table_size = 4 + count * 20
    payload = bytearray()
    sprite_offsets: dict[int, tuple[int, int]] = {}
    descriptors = bytearray()

    for type_bytes, x, y, sp in specs:
        key = id(sp)
        if key not in sprite_offsets:
            off1 = table_size + len(payload)
            payload.extend(sp.palette_bytes)
            off2 = table_size + len(payload)
            payload.extend(sp.pixel_bytes)
            sprite_offsets[key] = (off1, off2)
        else:
            off1, off2 = sprite_offsets[key]

        descriptors.extend(
            struct.pack(
                "<4B4H2I",
                *type_bytes,
                x,
                y,
                sp.width,
                sp.height,
                off1,
                off2,
            )
        )

    return struct.pack("<I", count) + bytes(descriptors) + bytes(payload)


def render_realistic_watch_mockup(dial_bytes: bytes, *, anim_frame: int = 0) -> Image.Image:
    """Decode `dial_bytes` via `parse_dial` and render a realistic live watch state."""
    pkg = parse_dial.parse_dial_bytes(dial_bytes, source_name="spidey_tracker_2_dial.bin")
    canvas = Image.new("RGBA", (360, 360), (0, 0, 0, 255))

    # Simulated live values: 08:15:36, MON, 12/28, Battery 96% (bar 10), Steps 12480, BPM 084
    state_frames: dict[int, int] = {
        0: 0,
        1: 8,   # hour ones
        2: 0,   # hour tens
        3: 5,   # min ones
        4: 1,   # min tens
        5: 6,   # sec ones
        6: 3,   # sec tens
        7: -1,
        8: 0,   # MON
        9: 2,   # month ones
        10: 1,  # month tens
        11: 8,  # day ones
        12: 2,  # day tens
        13: 10, # vertical web-fluid bar -> 100%
        14: 6,  # batt ones -> 9[6]%
        15: 9,  # batt tens -> [9]6%
        16: -1,
        17: 0,  # steps -> 12480
        18: 8,
        19: 4,
        20: 2,
        21: 1,
        22: 4,  # bpm -> 84
        23: 8,
        24: -1,
    }
    frame_counts = {7: 7, 8: 7, 13: 11}

    for el in pkg.elements:
        pick = state_frames.get(el.index, 0)
        if pick < 0:
            continue
        sprite = parse_dial.element_to_image(el, transparent_zero=True)
        if el.type_bytes[0] in (0xFC, 0xFD, 0xFE, 0xFF):
            pick = anim_frame % el.infer_frame_count()
        frames = frame_counts.get(el.index, el.infer_frame_count())
        if frames > 1:
            fh = el.height // frames
            frame = sprite.crop((0, pick * fh, el.width, (pick + 1) * fh))
        else:
            frame = sprite
        canvas.alpha_composite(frame, dest=(el.x, el.y))

    return canvas


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Build custom Radar-First Spidey Tracker (Brand New Day) 360x360 watchface."
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=Path("output"),
        help="Output directory for generated .bin and preview PNG/GIF.",
    )
    parser.add_argument(
        "--static",
        action="store_true",
        help="Build static version without the 12-frame rotating 0xFD radar.",
    )
    parser.add_argument(
        "--anim-speed-div",
        type=int,
        default=8,
        help="Animation tick divisor b3 (1..255, default 8 for smooth calm radar sweep).",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    args.out_dir.mkdir(parents=True, exist_ok=True)
    animated = not args.static

    dial_bytes = build_spidey_tracker_binary(animated=animated, anim_speed_div=args.anim_speed_div)
    stem = "spidey_tracker_anim" if animated else "spidey_tracker"
    bin_path = args.out_dir / f"{stem}_2_dial.bin"
    bin_path.write_bytes(dial_bytes)
    digest = hashlib.sha256(dial_bytes).hexdigest()

    pkg = parse_dial.parse_dial_file(bin_path)
    meta = parse_dial.extract_dial_to_dir(pkg, args.out_dir / "extracted_check")

    mockup = render_realistic_watch_mockup(dial_bytes, anim_frame=2)
    mockup_path = args.out_dir / f"{stem}_mockup_360x360.png"
    mockup.save(mockup_path)
    if animated:
        gif_frames = [
            render_realistic_watch_mockup(dial_bytes, anim_frame=i).convert("RGB") for i in range(12)
        ]
        gif_path = args.out_dir / f"{stem}_preview.gif"
        gif_frames[0].save(
            gif_path, save_all=True, append_images=gif_frames[1:], duration=240, loop=0
        )
        print(f"GIF:       {gif_path}")

    print(f"Generated: {bin_path} ({len(dial_bytes)} bytes)")
    print(f"SHA-256:   {digest}")
    print(f"Elements:  {len(pkg.elements)} | roundtrip_bit_exact={meta['roundtrip_bit_exact']}")
    print(f"Mockup:    {mockup_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
