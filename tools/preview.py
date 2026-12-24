"""Render the actual Blood code on the host, not a Python imitation."""
import ctypes as c
from functools import lru_cache
from pathlib import Path

root = Path(__file__).resolve().parents[1]
lib = c.CDLL(str(root/'build/preview.so'))
lib.blood_thread_enter()
lib.afterlight.restype = None
lib.afterlight.argtypes = [c.c_void_p, c.c_size_t] + [c.c_int32]*6 + [c.c_void_p, c.c_size_t]
lib.prepare_world.restype = None
lib.prepare_world.argtypes = [c.c_void_p, c.c_size_t, c.c_int32]

@lru_cache(maxsize=5)
def prepare(scene):
    table = (c.c_uint16 * (240*280))()
    lib.prepare_world(table, len(table), scene)
    assert lib.blood_last_trap_code() == 0
    return table

def pixels(scene, tick, x=0, y=0, boost=0):
    buf = (c.c_uint16 * (240*280))()
    table = prepare(scene)
    for base in range(0, 280, 20):
        lib.afterlight(c.byref(buf, base*480), 4800, base, scene, tick, x, y, boost, table, len(table))
        assert lib.blood_last_trap_code() == 0
    if scene == 4:
        lib.afterlight(buf, 240*280, -1, scene, tick, x, y, boost, table, len(table))
        assert lib.blood_last_trap_code() == 0
    return buf

def image(*args):
    from PIL import Image
    return Image.frombytes('RGB', (240,280), bytes(pixels(*args)), 'raw', 'BGR;16')

if __name__ == '__main__':
    from PIL import Image
    sheet = Image.new('RGB', (5*244+4, 2*284+4), '#050511')
    for scene in range(5):
        for j, state in enumerate([(1210,0,0,0),(2178,62,-35,183)]):
            sheet.paste(image(scene,*state), (4+244*scene, 4+284*j))
    sheet.save(root/'build/worlds.png')
