"""Afterlight Metal's USB CDC console. This is host code, not firmware."""
import argparse
import time
from serial import Serial
from serial.tools.list_ports import comports

WORLDS = ('Solstice', 'Halo', 'Pelagic', 'Redline', 'Pulse')
# Snapshots of all 67,200 RGB565 words at t=1210, x=y=energy=0. Captured
# independently from the native Blood library and original caption compositor.
REFERENCE = {
    'v': (0x8b3ebd31, 0x199cf1e5, 0xb8906814, 0x83c060eb, 0x9a3bd1b2),
    'c': (0x421627f0, 0xc66c827c, 0xbebe6869, 0x196d6944, 0x53c9eae6),
    'w': (0x8fd95407, 0x2e78f70f, 0xbe2044a6, 0xd3378d13, 0xdba57a4e),
}

def decode(line):
    if not line.startswith('META') or len(line) not in (20, 60):
        raise ValueError(f'Invalid Afterlight Metal response: {line!r}')
    return tuple(int(line[i:i+8], 16) for i in range(4, len(line), 8))

def describe(line):
    scene, cores, frame, dt, chips, contacts, errors = decode(line)
    return (f'Afterlight Metal | {WORLDS[scene]} | {cores} cores | frame {frame} | '
            f'{dt/1000:.1f} ms | QMI 0x{chips>>8:02x} CST 0x{chips&255:02x} | '
            f'{contacts} contacts, {errors} touch errors')

def ask(s, cmd):
    s.write(cmd.encode('ascii'))
    return s.readline().decode('ascii').strip()

def verify(s):
    remaining = {(i, cmd) for i in range(5) for cmd in REFERENCE}
    try:
        for attempt in range(15):
            if not remaining:
                break
            target = min(remaining)[0]
            s.write(str(target + 1).encode('ascii'))
            time.sleep(.19)
            for cmd, values in REFERENCE.items():
                # Physical gestures can change the scene while testing. Compare
                # the actual frame, then revisit any missing combinations.
                i, result = decode(ask(s, cmd))
                if result != values[i]:
                    raise SystemExit(f'{WORLDS[i]} {cmd}: {result:08x} != {values[i]:08x}')
                remaining.discard((i, cmd))
        if remaining:
            raise SystemExit(f'Could not reach all scenes, stop swiping and retry: {remaining}')
        print('15/15 RGB565 checksums match: 5 raw frames, 5 titles, 5 intro overlays.')
    finally:
        s.write(b'a')

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('cmd', nargs='?', default='status',
                        choices=['status', 'verify', 'auto', 'pause', '1','2','3','4','5'])
    cmd = parser.parse_args().cmd
    ports = [p.device for p in comports() if p.product == 'Afterlight Metal' and p.vid == 0x2e8a]
    if len(ports) != 1:
        raise SystemExit('Expected one Afterlight Metal board. See docs/afterlight.md for BOOTSEL instructions.')
    with Serial(ports[0], 115200, timeout=1, exclusive=True) as s:
        time.sleep(.15)
        s.reset_input_buffer()
        if cmd == 'verify':
            verify(s)
        elif cmd != 'status':
            s.write(cmd[0].encode('ascii'))
        time.sleep(.2)
        print(describe(ask(s, '?')))
        if cmd == 'status':
            data = decode(ask(s, 'm'))
            x, y, spin, tx, ty, irq, energy = (v if v < 2**31 else v-2**32 for v in data)
            print(f'Tilt ({x},{y}) spin {spin}, last touch ({tx},{ty}), {irq} reports, boost {energy}')

if __name__ == '__main__':
    main()
