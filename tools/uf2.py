"""Contiguous SRAM images only. Do not accept flash or mixed-family blocks."""
import struct
from pathlib import Path

RAM = 0x20000000
BLOCK = 512
PAYLOAD = 256
FAMILIES = {
    'rp2040': (0xe48bff56, 'RPI-RP2'),
    'rp2350': (0xe48bff59, 'RP2350'),  # ARM Secure
}
# Matches arch/ram.ld. Above this, the renderer has fixed scratch addresses.
CODE_LIMIT = 56 * 1024


def header(chip, i, count):
    return (0x0a324655, 0x9e5d5157, 0x2000, RAM + i * PAYLOAD,
            PAYLOAD, i, count, FAMILIES[chip][0])


def limit(chip, cartridge):
    if cartridge and chip != 'rp2350':
        raise ValueError('Cartridge layout requires RP2350')
    return 128 * 1024 if cartridge else CODE_LIMIT


def encode(chip, binary, *, cartridge=False):
    if not 0 < len(binary) <= limit(chip, cartridge):
        raise ValueError('Binary does not fit the SRAM code region')
    count = (len(binary) + PAYLOAD - 1) // PAYLOAD
    out = bytearray(count * BLOCK)
    for i in range(count):
        off = i * BLOCK
        struct.pack_into('<8I', out, off, *header(chip, i, count))
        part = binary[i * PAYLOAD:(i + 1) * PAYLOAD]
        out[off+32:off+32+len(part)] = part
        struct.pack_into('<I', out, off+508, 0x0ab16f30)
    return bytes(out)


def check(chip, data, *, cartridge=False):
    count, tail = divmod(len(data), BLOCK)
    if tail or not 1 <= count <= limit(chip, cartridge) // PAYLOAD:
        raise ValueError('Invalid UF2 length')
    for i in range(count):
        off = i * BLOCK
        if struct.unpack_from('<8I', data, off) != header(chip, i, count):
            raise ValueError(f'Wrong family, address or block order at block {i}')
        if struct.unpack_from('<I', data, off+508)[0] != 0x0ab16f30:
            raise ValueError(f'Bad footer at block {i}')


def load(chip, data, mount, *, cartridge=False):
    import os
    check(chip, data, cartridge=cartridge)
    mount = Path(mount).resolve()
    board = FAMILIES[chip][1]
    if not mount.is_mount() or f'Board-ID: {board}' not in (mount/'INFO_UF2.TXT').read_text().splitlines():
        raise ValueError(f'Expected mounted {board} BOOTSEL volume')
    with (mount/'BLOOD.UF2').open('xb') as uf2:
        uf2.write(data)
        uf2.flush()
        os.fsync(uf2.fileno())
