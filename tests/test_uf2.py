"""Test the same UF2 output path used by ./bp build and ./bp load."""
import struct
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from tools.uf2 import CODE_LIMIT, check, encode, load


class RamImageTests(unittest.TestCase):
    def setUp(self):
        self.raw = bytes(range(256)) + b'Pico'
        self.uf2 = encode('rp2350', self.raw)

    def test_wire_format_and_final_padding(self):
        self.assertEqual(len(self.uf2), 1024)
        for i in (0, 1):
            off = i * 512
            self.assertEqual(struct.unpack_from('<8I', self.uf2, off), (
                0x0a324655, 0x9e5d5157, 0x2000, 0x20000000 + i * 256,
                256, i, 2, 0xe48bff59))
            self.assertEqual(self.uf2[off+508:off+512], bytes.fromhex('30 6f b1 0a'))
        self.assertEqual(self.uf2[32:288], self.raw[:256])
        self.assertEqual(self.uf2[544:800], b'Pico' + bytes(252))

    def test_both_families(self):
        for chip, family in [('rp2040', 0xe48bff56), ('rp2350', 0xe48bff59)]:
            data = encode(chip, bytes(CODE_LIMIT))
            check(chip, data)
            self.assertEqual(struct.unpack_from('<I', data, 28)[0], family)
        with self.assertRaises(ValueError):
            check('rp2040', self.uf2)

    def test_reject_bad_sizes(self):
        for raw in [b'', bytes(CODE_LIMIT + 1)]:
            with self.assertRaises(ValueError):
                encode('rp2040', raw)
        for data in [b'', self.uf2[:-1], self.uf2[:512], self.uf2 * 2]:
            with self.assertRaises(ValueError):
                check('rp2350', data)

    def test_reject_wrong_flags_flash_gaps_reordering_and_bad_footer(self):
        for off, value in [(8, 0), (12, 0x10000000), (524, 0x20000200),
                           (532, 0), (540, 0xe48bff56), (1020, 0)]:
            data = bytearray(self.uf2)
            struct.pack_into('<I', data, off, value)
            with self.subTest(off=off), self.assertRaises(ValueError):
                check('rp2350', data)

    def test_load_only_on_matching_boot_volume_and_never_overwrite(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            marker = root / 'INFO_UF2.TXT'
            output = root / 'BLOOD.UF2'
            marker.write_text('Board-ID: RP2350\n')
            with self.assertRaises(ValueError):
                load('rp2350', self.uf2, root)
            with patch.object(Path, 'is_mount', return_value=True):
                marker.write_text('Board-ID: RPI-RP2\n')
                with self.assertRaises(ValueError):
                    load('rp2350', self.uf2, root)
                self.assertFalse(output.exists())
                marker.write_text('Board-ID: RP2350\r\n')
                load('rp2350', self.uf2, root)
                self.assertEqual(output.read_bytes(), self.uf2)
                with self.assertRaises(FileExistsError):
                    load('rp2350', self.uf2, root)
