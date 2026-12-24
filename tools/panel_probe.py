"""Read Blood Boy's display registers; never reboot or inject game input."""
import argparse
from time import sleep
from serial import Serial
from serial.tools.list_ports import comports

MODES = ('GP12 SPI 5MHz pull-down', 'GP12 SPI 1MHz pull-down',
         'GP12 SPI 1MHz pull-up', 'GP12 SDO bit-bang', 'GP11 SDA bit-bang')


def ask(port, cmd):
    port.write(cmd.encode('ascii'))
    line = port.readline().strip()
    if not line.startswith(b'META') or len(line) != 60:
        raise SystemExit(f'No diagnostic response to {cmd}. Is the probe build running?')
    return [int(line[i:i+8], 16) for i in range(4, 60, 8)]


def status(port):
    shift, line, reads, waits, last, peak, errors = ask(port, 'q')
    state = f'locked, shift={shift}, line={line}' if shift <= 8 else 'no lock'
    print(f'{state}; {reads} samples, {waits} deferred, wait {last}/{peak} us last/peak, {errors} runtime faults')
    return shift


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--calibrate', action='store_true', help='Repeat the calibration on the live panel')
    parser.add_argument('--status', action='store_true', help='Only issue q (compatible with the first scanline build)')
    args = parser.parse_args()
    ports = [p.device for p in comports() if p.product == 'Blood Boy' and p.vid == 0x2e8a]
    if len(ports) != 1:
        raise SystemExit('Connect exactly one Blood Boy device')
    with Serial(ports[0], 115200, timeout=.6, exclusive=True) as port:
        sleep(.2)
        port.reset_input_buffer()
        shift = status(port)
        if args.status:
            return 0 if shift <= 8 else 1
        for i, mode in enumerate(MODES):
            power, fmt, a, b, c, dt1, dt2 = ask(port, chr(68+i))
            print(f'{mode:25} 0A={power:02x} 0C={fmt:02x} 45={a:06x} {b:06x} {c:06x}  dt={dt1},{dt2} us')
        mode, shift, *_ = ask(port, 'C' if args.calibrate else 'M')
        if shift <= 8 and mode < len(MODES):
            print(f'Selected: {MODES[mode]}')
        return 0 if status(port) <= 8 else 1


if __name__ == '__main__':
    raise SystemExit(main())
