import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from tools.cartridge import pack_cartridge, read_rom
from tools.uf2 import encode, check


class CartridgeTests(unittest.TestCase):
    def test_load_only_supported_headers(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / 'test.gb'
            data = bytearray(32768)
            data[0x14d] = 231
            path.write_bytes(data)
            self.assertEqual(read_rom(path), data)
            for off, value in [(0x143, 0xc0), (0x147, 0x19), (0x148, 1), (0x149, 3), (0x14d, 0)]:
                bad = data.copy()
                bad[off] = value
                if off != 0x14d:
                    bad[0x14d] = (231 - value) & 255
                path.write_bytes(bad)
                with self.subTest(offset=off), self.assertRaises(ValueError):
                    read_rom(path)

    def test_fixed_memory_layout_and_family(self):
        data = pack_cartridge(b'boot', bytes([17])*32768)
        self.assertEqual(len(data), 128*1024)
        self.assertEqual(data[4:0x18000], bytes(0x18000-4))
        self.assertEqual(data[0x18000:], bytes([17])*32768)
        image = encode('rp2350', data, cartridge=True)
        check('rp2350', image, cartridge=True)
        with self.assertRaises(ValueError):
            check('rp2350', image)
        with self.assertRaises(ValueError):
            encode('rp2040', data, cartridge=True)
        with self.assertRaises(ValueError):
            pack_cartridge(bytes(56*1024+1), bytes(32768))
