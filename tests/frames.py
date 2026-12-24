"""Regression check for exact RGB565 output from 250 animated/interactive frames."""
import hashlib
from pathlib import Path
import random
import sys

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root/'tools'))
from preview import pixels


def poses():
    yield 1210,0,0,0
    yield 0,-90,70,255
    yield 1048575,89,-70,0
    for i in range(12):
        yield 850+i*187, i*29%151-75, i*61%131-65, (i*43)&255
    rng=random.Random(2350)
    for _ in range(35):
        yield rng.randrange(1048576),rng.randrange(-90,90),rng.randrange(-70,70),rng.randrange(256)


def checks():
    for i,name in enumerate(('Solstice','Halo','Pelagic','Redline','Pulse')):
        h=hashlib.sha256()
        for pose in poses():
            h.update(bytes(pixels(i,*pose)))
        yield f'{name} {h.hexdigest()}'

if __name__=='__main__':
    expected=Path(__file__).with_name('frames.sha256').read_text().splitlines()
    actual=list(checks())
    if actual != expected:
        raise SystemExit('RGB565 regression: '+str([r for r in actual if r not in expected]))
    print('250/250 reference frames: identical RGB565 output')
