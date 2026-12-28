"""Read-only parser, PNG extractor, preview renderer, and bit-exact repacker
for Mibro Watch X1 (XPAW005 / OnMicro HS6621) *_dial.bin watchface packages.

Confirmed binary layout:
- 0x00..0x03: uint32 LE `element_count`
- 0x04..(4 + 20*N): N * 20-byte element descriptors:
    - type_bytes: 4 bytes (b0, b1, b2, b3)
    - x, y, width, height: 4 * uint16 LE
    - off1, off2: 2 * uint32 LE
- For standard sprite/strip elements (b0 != 0x1A):
    - [off1 : off2] = Little-Endian RGB565 palette ((off2 - off1) // 2 colors, <= 256)
    - [off2 : off2 + width * height] = 8-bit palette-indexed pixels (row-major)
- For pre-rotated analog hand elements (b0 == 0x1A):
    - [off1 : off2] = compressed/packed hand pixel data
    - [off2 : off2 + width * 128] = rotation scanline lookup table
"""

from __future__ import annotations

import argparse
import hashlib
import json
import struct
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw

KNOWN_WIDGET_TYPES: dict[int, str] = {
    0x00: "hour_digit",
    0x01: "minute_digit",
    0x02: "day_digit",
    0x03: "month_digit",
    0x06: "weekday_strip_7frame",
    0x08: "am_pm_label",
    0x09: "static_image",
    0x0B: "battery_digit_or_11frame_bar",
    0x0E: "steps_digit",
    0x0F: "calories_digit",
    0x10: "heart_rate_digit",
    0x13: "sleep_duration_digit",
    0x14: "distance_digit",
    0x1A: "analog_hand_rotated",
    0x1B: "second_digit",
    # [CONFIRMED] firmware 0x12031280: b0&3 -> anim mode, b1&0x7F -> frames, b3 -> tick divisor
    0xFC: "anim_once_hold",
    0xFD: "anim_loop",
    0xFE: "anim_pingpong",
    0xFF: "anim_static",
}


class DialFormatError(ValueError):
    """Raised when a *_dial.bin file fails structural bounds validation."""


def rgb565_le_to_rgb888(word: int) -> tuple[int, int, int]:
    """Convert a 16-bit RGB565 integer to 8-bit (R, G, B)."""
    r5 = (word >> 11) & 0x1F
    g6 = (word >> 5) & 0x3F
    b5 = word & 0x1F
    r8 = (r5 << 3) | (r5 >> 2)
    g8 = (g6 << 2) | (g6 >> 4)
    b8 = (b5 << 3) | (b5 >> 2)
    return (r8, g8, b8)


def rgb888_to_rgb565_le(r: int, g: int, b: int) -> int:
    """Convert 8-bit (R, G, B) to a 16-bit RGB565 word."""
    return ((r >> 3) << 11) | ((g >> 2) << 5) | (b >> 3)


@dataclass(frozen=True)
class DialElement:
    index: int
    type_bytes: tuple[int, int, int, int]
    role_guess: str
    x: int
    y: int
    width: int
    height: int
    off1: int
    off2: int
    data1: bytes  # Palette (for sprites) or packed hand data (for 0x1A)
    data2: bytes  # Indexed pixels (for sprites) or w*128 table (for 0x1A)

    @property
    def is_analog_hand(self) -> bool:
        return self.type_bytes[0] == 0x1A

    @property
    def palette_colors(self) -> list[tuple[int, int, int]]:
        if self.is_analog_hand:
            return []
        count = len(self.data1) // 2
        words = struct.unpack_from(f"<{count}H", self.data1, 0)
        return [rgb565_le_to_rgb888(w) for w in words]

    def infer_frame_count(self) -> int:
        """Return strip frame count.

        [CONFIRMED] firmware 0x120312A0: if b1 bit7 is set, height is divided by
        (b1 & 0x7F) frames. Otherwise the element is a single frame.
        """
        if self.is_analog_hand:
            return 1
        b1 = self.type_bytes[1]
        if b1 & 0x80:
            frames = b1 & 0x7F
            if frames > 0 and self.height % frames == 0:
                return frames
        return 1


@dataclass(frozen=True)
class DialPackage:
    source_name: str
    sha256: str
    size_bytes: int
    elements: list[DialElement]


def parse_dial_bytes(raw: bytes, *, source_name: str = "<memory>") -> DialPackage:
    """Parse and bounds-check a *_dial.bin buffer."""
    if len(raw) < 24:
        raise DialFormatError(f"Dial buffer too small ({len(raw)} bytes)")

    (count,) = struct.unpack_from("<I", raw, 0)
    table_end = 4 + count * 20
    if count == 0 or count > 512 or table_end > len(raw):
        raise DialFormatError(f"Invalid element count {count} for size {len(raw)}")

    elements: list[DialElement] = []
    for idx in range(count):
        b0, b1, b2, b3, x, y, w, h, off1, off2 = struct.unpack_from(
            "<4B4H2I", raw, 4 + idx * 20
        )
        if off1 < table_end or off2 < off1 or off2 > len(raw):
            raise DialFormatError(
                f"Element {idx} invalid offsets off1=0x{off1:X} off2=0x{off2:X}"
            )
        if b0 == 0x1A:
            end2 = off2 + w * 128
        else:
            pal_len = off2 - off1
            if pal_len % 2 != 0 or pal_len == 0 or pal_len > 512:
                raise DialFormatError(
                    f"Element {idx} invalid RGB565 palette byte length {pal_len}"
                )
            end2 = off2 + w * h

        if end2 > len(raw):
            raise DialFormatError(
                f"Element {idx} data end 0x{end2:X} exceeds file size 0x{len(raw):X}"
            )

        elements.append(
            DialElement(
                index=idx,
                type_bytes=(b0, b1, b2, b3),
                role_guess=KNOWN_WIDGET_TYPES.get(b0, f"unknown_0x{b0:02X}"),
                x=x,
                y=y,
                width=w,
                height=h,
                off1=off1,
                off2=off2,
                data1=raw[off1:off2],
                data2=raw[off2:end2],
            )
        )

    return DialPackage(
        source_name=source_name,
        sha256=hashlib.sha256(raw).hexdigest(),
        size_bytes=len(raw),
        elements=elements,
    )


def parse_dial_file(path: Path) -> DialPackage:
    """Read a *_dial.bin file strictly read-only and parse it."""
    with path.open("rb") as fh:
        raw = fh.read()
    return parse_dial_bytes(raw, source_name=path.name)


def repack_dial_exact(pkg: DialPackage) -> bytes:
    """Reassemble a DialPackage using recorded offsets (verifies bit-exact layout)."""
    out = bytearray(pkg.size_bytes)
    struct.pack_into("<I", out, 0, len(pkg.elements))
    for el in pkg.elements:
        struct.pack_into(
            "<4B4H2I",
            out,
            4 + el.index * 20,
            *el.type_bytes,
            el.x,
            el.y,
            el.width,
            el.height,
            el.off1,
            el.off2,
        )
        out[el.off1 : el.off2] = el.data1
        out[el.off2 : el.off2 + len(el.data2)] = el.data2
    return bytes(out)


def element_to_image(el: DialElement, *, transparent_zero: bool = True) -> Image.Image:
    """Render a non-analog DialElement into an RGBA Pillow Image."""
    if el.is_analog_hand:
        raise ValueError("Analog hand (0x1A) elements use pre-rotated table format")
    palette = el.palette_colors
    is_full_bg = el.index == 0 and el.x == 0 and el.y == 0 and el.width == 360 and el.height == 360
    use_alpha_zero = transparent_zero and not is_full_bg

    rgba = bytearray(el.width * el.height * 4)
    for px_idx, color_idx in enumerate(el.data2):
        if color_idx < len(palette):
            r, g, b = palette[color_idx]
        else:
            r, g, b = (255, 0, 255)
        alpha = 0 if (use_alpha_zero and color_idx == 0) else 255
        base = px_idx * 4
        rgba[base : base + 4] = bytes((r, g, b, alpha))

    return Image.frombytes("RGBA", (el.width, el.height), bytes(rgba))


def render_composite_preview(pkg: DialPackage) -> Image.Image:
    """Render a 360x360 preview using sample digit frames on top of background."""
    canvas = Image.new("RGBA", (360, 360), (0, 0, 0, 255))
    sample_digits = [1, 0, 0, 8, 2, 7, 5, 3, 4, 9]

    for idx, el in enumerate(pkg.elements):
        if el.is_analog_hand:
            # Mark analog pivot lightly on preview if analog hands exist
            draw = ImageDraw.Draw(canvas)
            draw.ellipse((el.x - 4, el.y - 4, el.x + 4, el.y + 4), outline=(255, 180, 0, 200))
            continue

        sprite = element_to_image(el, transparent_zero=True)
        frames = el.infer_frame_count()
        if frames > 1:
            frame_h = el.height // frames
            pick = sample_digits[idx % len(sample_digits)] % frames
            frame = sprite.crop((0, pick * frame_h, el.width, (pick + 1) * frame_h))
        else:
            frame = sprite
        canvas.alpha_composite(frame, dest=(el.x, el.y))

    return canvas


def extract_dial_to_dir(pkg: DialPackage, out_dir: Path) -> dict[str, Any]:
    """Export all decoded sprites, a 360x360 composite preview, and metadata.json."""
    out_dir.mkdir(parents=True, exist_ok=True)
    sprites_dir = out_dir / "sprites"
    sprites_dir.mkdir(parents=True, exist_ok=True)

    exported_offsets: set[tuple[int, int]] = set()
    manifest_elements: list[dict[str, Any]] = []

    for el in pkg.elements:
        type_hex = "".join(f"{b:02x}" for b in el.type_bytes)
        sprite_file: str | None = None
        if not el.is_analog_hand:
            sprite_name = (
                f"{el.index:02d}_{el.role_guess}_{type_hex}_"
                f"x{el.x}_y{el.y}_{el.width}x{el.height}.png"
            )
            sprite_path = sprites_dir / sprite_name
            if (el.off1, el.off2) not in exported_offsets:
                img = element_to_image(el)
                img.save(sprite_path)
                exported_offsets.add((el.off1, el.off2))
            else:
                # Still save individual copy or reference shared asset; save for easy viewing
                element_to_image(el).save(sprite_path)
            sprite_file = f"sprites/{sprite_name}"

        manifest_elements.append(
            {
                "index": el.index,
                "type_hex": type_hex,
                "role_guess_hypothesis": el.role_guess,
                "x": el.x,
                "y": el.y,
                "width": el.width,
                "height": el.height,
                "inferred_frames": el.infer_frame_count(),
                "palette_offset": f"0x{el.off1:06X}",
                "pixel_offset": f"0x{el.off2:06X}",
                "palette_colors": len(el.palette_colors),
                "is_analog_hand": el.is_analog_hand,
                "sprite_png": sprite_file,
            }
        )

    preview_path = out_dir / "preview_360x360.png"
    render_composite_preview(pkg).save(preview_path)

    repacked = repack_dial_exact(pkg)
    repack_sha256 = hashlib.sha256(repacked).hexdigest()

    meta = {
        "source_name": pkg.source_name,
        "source_sha256": pkg.sha256,
        "repack_sha256": repack_sha256,
        "roundtrip_bit_exact": (repack_sha256 == pkg.sha256),
        "size_bytes": pkg.size_bytes,
        "element_count": len(pkg.elements),
        "preview_png": "preview_360x360.png",
        "elements": manifest_elements,
    }
    (out_dir / "metadata.json").write_text(
        json.dumps(meta, indent=2) + "\n", encoding="utf-8"
    )
    return meta


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Read-only Mibro X1 *_dial.bin parser and PNG extractor."
    )
    parser.add_argument("inputs", nargs="+", type=Path, help="Input *_dial.bin file(s).")
    parser.add_argument(
        "--out-dir",
        type=Path,
        required=True,
        help="Output directory for extracted PNG sprites and previews.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    for inp in args.inputs:
        pkg = parse_dial_file(inp)
        stem = inp.stem
        meta = extract_dial_to_dir(pkg, args.out_dir / stem)
        print(
            f"{pkg.source_name}: elements={meta['element_count']} | "
            f"roundtrip_bit_exact={meta['roundtrip_bit_exact']} | "
            f"out={args.out_dir / stem}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
