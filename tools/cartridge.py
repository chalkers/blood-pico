"""Blood Boy supports flat, 32 KiB monochrome cartridges with one RAM bank."""
from pathlib import Path


def read_rom(path):
    data = Path(path).read_bytes()
    if len(data) != 32768 or data[0x148] != 0 or data[0x143] == 0xc0:
        raise ValueError('Expected a 32 KiB DMG-compatible ROM')
    if data[0x147] not in (0, 1, 2, 3) or data[0x149] not in (0, 1, 2):
        raise ValueError('Only ROM-only or unbanked 32 KiB MBC1 images with up to 8 KiB RAM')
    if (-25 - sum(data[0x134:0x14d])) & 255 != data[0x14d]:
        raise ValueError('Cartridge header checksum mismatch')
    return data


def pack_cartridge(code, rom, click=None):
    import struct
    import wave
    if not 0 < len(code) <= 56 * 1024 or len(rom) != 32768:
        raise ValueError('Invalid Blood Boy layout')
    payload = bytearray(0x18000)
    payload[:len(code)] = code
    if click:
        with wave.open(str(click), 'rb') as wav:
            if wav.getparams()[:3] != (1, 2, 16000) or not 1 <= wav.getnframes() <= 8191:
                raise ValueError('Use 16 kHz 16-bit mono WAV, up to 8191 samples')
            pcm = wav.readframes(wav.getnframes())
            if len(pcm) != wav.getnframes() * 2:
                raise ValueError('Truncated PCM effect')
        # Route the same supplied sample to both channels at reduced volume.
        struct.pack_into('<I', payload, 65536, len(pcm)//2)
        for i, (sample,) in enumerate(struct.iter_unpack('<h', pcm)):
            struct.pack_into('<hh', payload, 65540+4*i, sample//4, sample//4)
    return bytes(payload) + rom
