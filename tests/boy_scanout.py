"""Exercise actual Blood Boy LCD transactions. Requires the 2048-gb UF2.

uv run --with unicorn tests/boy_scanout.py

Mock peripherals complete instantly; wire times are lower bounds, not panel
measurements. Replay the slide using actual SPI windows and DMA data.
"""
from pathlib import Path
from struct import pack, unpack_from
import unicorn as uc
from unicorn.arm_const import UC_CPU_ARM_CORTEX_M33, UC_ARM_REG_SP

RAM, SPI, DMA, SIO = 0x20000000, 0x40088000, 0x50000000, 0xd0000000
CLOCK, TIMER, REQUEST = 0x40010000, 0x400b0028, 0x20030010
LCD = 0x20034000


def main():
    path = Path(__file__).resolve().parents[1] / 'build/blood-boy/blood-boy.uf2'
    uf2 = path.read_bytes()
    binary = b''.join(uf2[i+32:i+288] for i in range(0, len(uf2), 512))
    assert binary[0x18134:0x1813b] == b'2048-gb'
    cpu = uc.Uc(uc.UC_ARCH_ARM, uc.UC_MODE_THUMB | uc.UC_MODE_MCLASS)
    cpu.ctl_set_cpu_model(UC_CPU_ARM_CORTEX_M33)
    for base, size in [(RAM, 0x82000), (0x40000000, 0x110000), (DMA, 0x120000),
                       (SIO, 4096), (0xe000e000, 4096)]:
        cpu.mem_map(base, size)
    cpu.mem_write(RAM, binary)
    sp, pc = unpack_from('<II', binary)
    cpu.reg_write(UC_ARM_REG_SP, sp)

    def put(a, v):
        cpu.mem_write(a, pack('<I', v))

    def get(a):
        return unpack_from('<I', cpu.mem_read(a, 4))[0]

    for a, v in [(0x40020008, 0x1fffffff), (0x40048004, 1 << 31), (SPI+12, 3),
                 (CLOCK+0x38, 1), (CLOCK+0x44, 1), (0x40098034, 512)]:
        put(a, v)
    panel = bytearray(240 * 320 * 2)
    data_mode = True
    cmd = 0
    params = []
    windows = {}
    positions = []
    cost = []
    frame = -1
    sent = 0
    offset = 0

    def read(machine, access, a, size, v, user):
        nonlocal frame, sent
        if a == TIMER:
            put(a, get(a) + 1000)
        elif a == REQUEST:
            if frame >= 0:
                assert panel == cpu.mem_read(LCD, len(panel)), f'stale pixels after frame {frame}'
                if frame >= 100 and sent:
                    cost.append(sent)
                if frame in (90, 125):
                    positions.append(bytes(panel[:207*480]))
            frame += 1
            sent = 0
            put(a, {30: ord('m'), 100: ord('d'), 128: ord('w'), 152: ord('a'), 176: ord('s')}.get(frame, 0))
            if frame == 205:
                cpu.emu_stop()
        else:
            put(a, 0)  # no pending touch edges

    def write(machine, access, a, size, v, user):
        nonlocal data_mode, cmd, params, offset, sent
        if a in (CLOCK+0x30, CLOCK+0x3c):
            put(a+8, 1 << (v & 3))
        elif a in (0x40050004, 0x40058004):
            put(a-4, get(a-4) | 0x80000000)
        elif a in (SIO+0x18, SIO+0x20) and v & (1 << 14):
            data_mode = a == SIO+0x18
        elif a == SPI+8:
            if not data_mode:
                cmd, params = v, []
                if cmd == 0x2c:
                    offset = 0
            elif cmd in (0x2a, 0x2b):
                params.append(v)
                if len(params)==4:
                    windows[cmd] = (params[0]*256+params[1], params[2]*256+params[3])
        elif a == DMA+12 and v & 1:
            assert data_mode and cmd == 0x2c and get(SPI) & 15 == 15
            assert get(DMA+4) == SPI+8
            x0,x1 = windows[0x2a]
            y0,y1 = windows[0x2b]
            assert 0 <= x0 <= x1 < 240 and 0 <= y0 <= y1 < 320
            n = get(DMA+8)
            width = x1-x0+1
            assert 0 < n <= width*(y1-y0+1)-offset
            src = get(DMA)
            sent += n
            while n:
                row,col = divmod(offset,width)
                count = min(n,width-col)
                dst = 2*((row+y0)*240+x0+col)
                panel[dst:dst+2*count] = cpu.mem_read(src,2*count)
                src += count*2
                offset += count
                n -= count

    for a in (TIMER, REQUEST, 0x40028238):
        cpu.hook_add(uc.UC_HOOK_MEM_READ, read, begin=a, end=a)
    for lo, hi in [(CLOCK,CLOCK+0x64), (0x40050000,0x40058010), (SIO+0x18,SIO+0x20),
                   (SPI+8,SPI+8), (DMA+12,DMA+12)]:
        cpu.hook_add(uc.UC_HOOK_MEM_WRITE, write, begin=lo,end=hi)
    cpu.emu_start(pc,0,count=250_000_000)
    assert frame==205 and len(set(positions))==2 and len(cost)>10, (frame,len(cost))
    print(f'{len(cost)} move updates, mean {sum(cost)/len(cost):.0f}, peak {max(cost)} pixels, peak {max(cost)*16/60000:.2f} ms on wire')
    assert max(cost)*16/60000 < 16.67, 'A tile move takes longer than an entire 60 Hz refresh'


if __name__=='__main__':
    main()
