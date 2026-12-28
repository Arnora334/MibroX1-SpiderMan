"""Unit tests for MibroX1-SpiderMan dial parser and Spidey Tracker generator."""

from __future__ import annotations

import hashlib
import struct
from pathlib import Path

import pytest

import parse_dial
import build_spidey_tracker_dial as spidey


def _build_synthetic_dial() -> bytes:
    count = 2
    table_size = 4 + count * 20
    pal0 = struct.pack("<2H", 0x0000, parse_dial.rgb888_to_rgb565_le(224, 30, 46))
    pix0 = bytes([1] * (360 * 360))
    off1_0 = table_size
    off2_0 = off1_0 + len(pal0)

    pal1 = struct.pack("<3H", 0x0000, 0xFFFF, 0x07FF)
    pix1 = bytes([0, 1, 1, 0, 1, 2, 2, 1, 1, 2, 2, 1, 0, 1, 1, 0])
    off1_1 = off2_0 + len(pix0)
    off2_1 = off1_1 + len(pal1)

    header = struct.pack("<I", count)
    desc0 = struct.pack("<4B4H2I", 0x09, 0x01, 0x00, 0x00, 0, 0, 360, 360, off1_0, off2_0)
    desc1 = struct.pack("<4B4H2I", 0x09, 0x01, 0x00, 0x00, 10, 20, 4, 4, off1_1, off2_1)
    return header + desc0 + desc1 + pal0 + pix0 + pal1 + pix1


def test_rgb565_roundtrip_spidey_crimson() -> None:
    w = parse_dial.rgb888_to_rgb565_le(224, 30, 46)
    r, g, b = parse_dial.rgb565_le_to_rgb888(w)
    assert 216 <= r <= 232 and 24 <= g <= 36 and 40 <= b <= 52


def test_parse_and_repack_synthetic_dial(tmp_path: Path) -> None:
    raw = _build_synthetic_dial()
    dial_path = tmp_path / "synth_dial.bin"
    dial_path.write_bytes(raw)
    before = hashlib.sha256(raw).hexdigest()

    pkg = parse_dial.parse_dial_file(dial_path)
    assert hashlib.sha256(dial_path.read_bytes()).hexdigest() == before
    assert parse_dial.repack_dial_exact(pkg) == raw


def test_parse_rejects_out_of_bounds_offsets() -> None:
    bad = bytearray(_build_synthetic_dial())
    struct.pack_into("<I", bad, 4 + 20 + 16, len(bad) + 100)
    with pytest.raises(parse_dial.DialFormatError):
        parse_dial.parse_dial_bytes(bytes(bad))


def test_build_spidey_tracker_static_and_animated() -> None:
    static_raw = spidey.build_spidey_tracker_binary(animated=False)
    assert 130_000 <= len(static_raw) <= 550_000
    pkg_s = parse_dial.parse_dial_bytes(static_raw)
    assert len(pkg_s.elements) == 25
    assert pkg_s.elements[5].type_bytes == (0x1B, 0x8A, 0x82, 0x00)
    assert parse_dial.repack_dial_exact(pkg_s) == static_raw

    anim_raw = spidey.build_spidey_tracker_binary(animated=True, anim_speed_div=8)
    assert 130_000 <= len(anim_raw) <= 550_000
    pkg_a = parse_dial.parse_dial_bytes(anim_raw)
    assert len(pkg_a.elements) == 26
    assert pkg_a.elements[-1].type_bytes == (0xFD, 0x8C, 0x00, 8)
    assert pkg_a.elements[-1].infer_frame_count() == 12
    assert parse_dial.repack_dial_exact(pkg_a) == anim_raw

    mockup = spidey.render_realistic_watch_mockup(anim_raw, anim_frame=2)
    assert mockup.size == (360, 360)

    with pytest.raises(ValueError):
        spidey.build_spidey_tracker_binary(animated=True, anim_speed_div=0)
