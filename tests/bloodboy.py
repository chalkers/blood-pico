"""Optional differential test using the user's 32 KiB ROM and the real ARM object.
After building Blood Boy with --rom, run: uv run --with unicorn --with pillow tests/bloodboy.py
"""
import ctypes as c
from pathlib import Path
from struct import pack
import subprocess
import sys
from PIL import Image
import unicorn as uc
from unicorn.arm_const import (UC_CPU_ARM_CORTEX_M33, UC_ARM_REG_SP, UC_ARM_REG_LR,
                               UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3)

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from tools.uf2 import check


def main():
    directory = root / 'build/blood-boy'
    uf2 = (directory / 'blood-boy.uf2').read_bytes()
    check('rp2350', uf2, cartridge=True)
    payload = b''.join(uf2[i+32:i+288] for i in range(0, len(uf2), 512))
    assert len(payload) == 0x20000
    assert payload.startswith((directory / 'blood-boy.bin').read_bytes()), 'repackage after rebuilding'
    subprocess.run([root/'.tools/blood', 'build', 'dmg', '--emit', 'cdylib', '-o', directory/'native.so'],
                   cwd=root, check=True)
    lib = c.CDLL(str(directory/'native.so'))
    lib.blood_thread_enter()
    lib.boy_frame.argtypes = [c.c_void_p, c.c_size_t, c.c_void_p, c.c_size_t, c.c_int32, c.c_int32]
    ram = (c.c_uint8*65792)()
    ram[:32768] = payload[-32768:]
    pixels = (c.c_uint16*76800)()
    base, mem, lcd = 0x20000000, 0x20018000, 0x20034000
    cpu = uc.Uc(uc.UC_ARCH_ARM, uc.UC_MODE_THUMB | uc.UC_MODE_MCLASS)
    cpu.ctl_set_cpu_model(UC_CPU_ARM_CORTEX_M33)
    cpu.mem_map(base, 0x82000)
    cpu.mem_write(base, payload)
    symbols = subprocess.check_output(['llvm-nm',directory/'blood-boy.elf'], text=True)
    entry = int(next(line.split()[0] for line in symbols.splitlines() if line.endswith(' T boy_frame')),16)
    sp, end = 0x20081ff8, 0x20017ff0
    shots = []
    # Use physical control positions, not CPU key masks.
    for t in range(192):
        keys = 0
        for start,x,y in [(30,151,297),(100,76,268),(124,48,239),(148,20,268),(172,48,295)]:
            if start <= t < start+3:
                keys = 0x10000000 | (x << 12) | y
        status = lib.boy_frame(ram, len(ram), pixels, len(pixels), keys, t==0)
        assert status >= 0 and lib.blood_last_trap_code()==0, (t,status)
        for reg,value in [(UC_ARM_REG_R0,mem),(UC_ARM_REG_R1,len(ram)),(UC_ARM_REG_R2,lcd),
                          (UC_ARM_REG_R3,len(pixels)),(UC_ARM_REG_SP,sp),(UC_ARM_REG_LR,end|1)]:
            cpu.reg_write(reg,value)
        cpu.mem_write(sp,pack('<II',keys,t==0))
        cpu.emu_start(entry|1,end,count=15000000)
        assert cpu.reg_read(UC_ARM_REG_R0)==status, f'return value at frame {t}'
        assert cpu.mem_read(mem,len(ram))==bytes(ram), f'DMG state at frame {t}'
        assert cpu.mem_read(lcd,153600)==bytes(pixels), f'LCD at frame {t}'
        if t in (22,90,101,191):
            shots.append(Image.frombytes('RGB',(240,320),bytes(pixels),'raw','BGR;16'))
    assert shots[0].crop((10,9,230,207)).tobytes()!=shots[1].crop((10,9,230,207)).tobytes()
    assert shots[1].crop((10,9,230,207)).tobytes()!=shots[3].crop((10,9,230,207)).tobytes()
    sheet=Image.new('RGB',(960,320))
    for i,pic in enumerate(shots):
        sheet.paste(pic,(240*i,0))
    sheet.save(directory/'preview.png')
    print('192/192 ARM frames match desktop Blood, including guest memory and RGB565 panel.')


if __name__ == '__main__':
    main()
