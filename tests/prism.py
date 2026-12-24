"""Optional Arm smoke test: ./bp build prism && uv run --with unicorn tests/prism.py

Run the linked binary with instant PLL locks, SPI and DMA completions. Check
what the CPU submitted, not cycle timing or physical display behaviour.
"""
import hashlib
from pathlib import Path
from struct import pack, unpack, unpack_from
import unicorn as uc
from unicorn.arm_const import UC_CPU_ARM_CORTEX_M33, UC_ARM_REG_SP

RAM, CLOCKS, SPI, DMA, SIO = 0x20000000, 0x40010000, 0x40088000, 0x50000000, 0xd0000000
TIMER = 0x400b0028
# First two frames from the original polling driver in SPI wire order.
GOLDEN = ('a9cf073e73426fe9d58436a44cde4cca6c950f74d11bc434a1a20497fd0fdaa7',
          '2ff7a5a998fc1a56f43898b976ca575aa9808fd671d23ec26982ec9c0697fcce')


def main():
    binary = (Path(__file__).resolve().parents[1] / 'build/prism/prism.bin').read_bytes()
    cpu = uc.Uc(uc.UC_ARCH_ARM, uc.UC_MODE_THUMB | uc.UC_MODE_MCLASS)
    cpu.ctl_set_cpu_model(UC_CPU_ARM_CORTEX_M33)
    for base, size in [(RAM, 0x82000), (0x40000000, 0x110000), (DMA, 4096),
                       (SIO, 4096), (0xe000e000, 4096)]:
        cpu.mem_map(base, size)
    cpu.mem_write(RAM, binary)
    sp, pc = unpack_from('<II', binary)
    cpu.reg_write(UC_ARM_REG_SP, sp)

    def put(a, v):
        cpu.mem_write(a, pack('<I', v))

    def get(a):
        return unpack('<I', cpu.mem_read(a, 4))[0]

    for a, v in [(0xe000ed00, 0x410fd213), (0x40020008, 0x1fffffff),
                 (0x40048004, 1 << 31), (SPI+12, 3), (CLOCKS+0x38, 1), (CLOCKS+0x44, 1)]:
        put(a, v)
    buffers = []
    data_mode = True
    writing = False

    def tick(machine, access, a, size, v, user):
        put(a, get(a) + 1000)

    def write(machine, access, a, size, v, user):
        nonlocal data_mode, writing
        if a in (CLOCKS+0x30, CLOCKS+0x3c):
            put(a+8, 1 << (v & 3))
        elif a in (0x40050004, 0x40058004):
            put(a-4, get(a-4) | 0x80000000)
        elif a in (SIO+0x18, SIO+0x20) and v & (1 << 14):
            data_mode = a == SIO+0x18
        elif a == SPI+8:
            assert not (writing and data_mode), 'CPU is streaming pixels individually'
            if not data_mode:
                writing = v == 0x2c
        elif a == DMA+12 and v & 1:
            assert data_mode and writing and get(SPI) & 15 == 15
            assert v == (26 << 17) | 0x15 and get(DMA+4) == SPI+8
            assert get(DMA+8) == 240*320
            addr = get(DMA)
            assert all(abs(addr - old) >= 153600 for old in buffers)
            frame = cpu.mem_read(addr, 153600)
            frame[::2], frame[1::2] = frame[1::2], frame[::2]
            assert hashlib.sha256(frame).hexdigest() == GOLDEN[len(buffers)]
            buffers.append(addr)
            writing = False
            if len(buffers) == 2:
                cpu.emu_stop()

    cpu.hook_add(uc.UC_HOOK_MEM_READ, tick, begin=TIMER, end=TIMER)
    for low, high in [(CLOCKS, CLOCKS+0x64), (0x40050000, 0x40058010),
                      (SIO+0x18, SIO+0x20), (SPI+8, SPI+8), (DMA+12, DMA+12)]:
        cpu.hook_add(uc.UC_HOOK_MEM_WRITE, write, begin=low, end=high)
    cpu.emu_start(pc, 0, count=12_000_000)
    assert len(buffers) == 2, 'no second scanout within CPU instruction budget'
    assert get(CLOCKS+0x48) == 0x840 and get(CLOCKS+0x4c) == 1 << 16
    assert get(0x40058008) == 100 and get(0x4005800c) == 0x52000
    assert get(SPI+16) == 2 and get(SPI) >> 8 == 0
    print('Prism: two matching 240x320 frames, alternating DMA buffers, 60 MHz SPI configuration')


if __name__ == '__main__':
    main()
