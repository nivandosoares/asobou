#!/usr/bin/python3
"""Headless checks of geometry, pixel payload, and renderer negotiation."""
import base64
import io
import os
from pathlib import Path
import re
import sys
import unittest
import zlib

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from terminal_player import (GRAPHICS_QUERY, Keyboard, braille_frame, cell_frame,
                             choose_renderer, fitted_size, kitty_frame, sixel_frame, Image, ascii_character, sample_grid)


class Renderers(unittest.TestCase):
    def test_same_viewport_and_more_detail(self):
        # Both color text renderers keep the right column without more cells.
        pixels = bytes((0, 0, 0, 255, 255, 255))*4
        self.assertIn("▐".encode(), cell_frame(pixels, 2, 4, 1, 1, False))
        output = braille_frame(pixels, 2, 4, 1, 1)
        self.assertIn(chr(0x2800+8+16+32+128).encode(), output)
        self.assertEqual(fitted_size(480, 800, 80, 23), (28, 23))
        # All glyphs, including solid cells, must occupy the same grid.
        frame = bytes(480*800*3)
        for draw in (lambda *args: cell_frame(*args, False), braille_frame,
                     lambda *args: cell_frame(*args, True)):
            out = draw(frame, 480, 800, 80, 23)
            clear = re.sub(rb"\x1b\[[0-9;]*[A-Zm]", b"", out).decode()
            self.assertEqual([len(row) for row in clear.splitlines()], [28]*23)

    def test_area_samples_thin_details_and_ascii_retains_edge_direction(self):
        pixels = bytes((0,0,0,255,255,255))*4
        avg = sample_grid(pixels,2,4,1,1)
        self.assertEqual(avg,bytes((128,128,128)))
        black, white = (0,0,0), (255,255,255)
        self.assertEqual(ascii_character((black,white,black,white)),ord("|"))
        self.assertEqual(ascii_character((white,white,black,black)),ord("-"))
        self.assertEqual(ascii_character((black,white,white,black)),ord("/"))
        self.assertTrue(all(v<128 for v in cell_frame(pixels,2,4,1,1,True)))

    def test_graphics_preserves_every_source_pixel(self):
        pixels = bytes(range(256))*45
        data = kitty_frame(pixels, 64, 60, 80, 23)
        seq = re.findall(rb"\x1b_G([^;]*);([^\x1b]*)\x1b\\", data)
        self.assertIn(b"s=64,v=60", seq[1][0])
        self.assertGreater(len(seq), 1)
        self.assertEqual(zlib.decompress(base64.b64decode(b"".join(v for _,v in seq[1:]))), pixels)

    def test_probe_uses_capability_and_preserves_user_keys(self):
        for reply, expected in ((b"\x1b_Gi=31;OK\x1b\\", "graphic"),
                                (b"\x1b_Gi=31;EINVAL\x1b\\", "block"),
                                (b"", "block")):
            read, write = os.pipe()
            try:
                os.write(write, b"w"+reply+b"\x1b[?1;2ca")
                out = io.BytesIO()
                self.assertEqual(choose_renderer("auto", out, read)[:3], (expected, b"wa", None))
                self.assertEqual(out.getvalue(), GRAPHICS_QUERY)
            finally:
                os.close(read)
                os.close(write)
        self.assertEqual(choose_renderer("braille", io.BytesIO(), -1)[:3], ("braille", b"", None))

    @unittest.skipIf(Image is None, "Pillow is optional")
    def test_sixel_probe_and_pixel_payload(self):
        for replies, mode in (
            (b"\x1b[6;16;8t\x1b[?65;1;4;22c", "sixel"),
            (b"\x1b[6;16;8t\x1b[?65;1;2;22c", "block"),
            (b"\x1b[?65;1;4;22c", "block"),
            (b"\x1b_Gi=31;OK\x1b\\\x1b[6;16;8t\x1b[?65;1;4c", "graphic"),
        ):
            read, write = os.pipe()
            try:
                os.write(write, b"z" + replies)
                actual, keys, geometry, _ = choose_renderer("auto", io.BytesIO(), read)
                self.assertEqual((actual, keys), (mode, b"z"))
                self.assertEqual(geometry, (8, 16) if mode == "sixel" else None)
            finally:
                os.close(read)
                os.close(write)
        # A solid 2x7 source keeps its geometry and only sets bits for real rows.
        red = bytes((255, 0, 0)) * 14
        packet = sixel_frame(red, 2, 7, 80, 23, (8, 16))
        self.assertTrue(packet.startswith(b'\x1b[H\x1bP0;0;0q"1;1;2;7'))
        self.assertIn(b"#0;2;100;0;0#0~~-#0@@", packet)

    def test_late_fragmented_reply_does_not_emit_input(self):
        sink = io.BytesIO()
        keyboard = Keyboard(sink, 480, 800)
        self.assertTrue(keyboard.read(b"\x1b_Gi=31;"))
        self.assertTrue(keyboard.read(b"OK\x1b\\"))
        self.assertEqual(sink.getvalue(), b"")
        self.assertTrue(keyboard.read(b"w"))
        self.assertEqual(len(sink.getvalue()), 9)


if __name__ == "__main__":
    unittest.main()
