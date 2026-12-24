"""Measure Afterlight Metal on the RP2350. No simulation or FPS inferred from SPI."""
import argparse
import json
import statistics
from time import monotonic, sleep
from metalctl import Serial, WORLDS, ask, comports, decode


def measure(s, i, seconds):
    s.write(str(i+1).encode('ascii'))
    sleep(3.5)  # omit the iris and title fade
    def status():
        reply = decode(ask(s, '?'))
        return monotonic(), reply
    start, first = status()
    samples = []
    while True:
        sleep(.1)
        now, last = status()
        if last[0] != i or first[0] != i or first[5:] != last[5:]:
            raise RuntimeError('Scene or contact changed; leave the device stationary and retry')
        samples.append(last[3])
        if now-start >= seconds:
            break
    frames = (last[2]-first[2]) & 0xffffffff
    return dict(frames=frames, duration_s=round(now-start,4), fps=round(frames/(now-start),2),
                median_ms=round(statistics.median(samples)/1000,2),
                p95_ms=round(statistics.quantiles(samples,n=20,method='inclusive')[18]/1000,2),
                cores=last[1])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--seconds', type=float, default=4)
    parser.add_argument('--render', action='store_true',help='fixed-input render-only test on instrumented builds')
    parser.add_argument('--out')
    args = parser.parse_args()
    ports = [p.device for p in comports() if p.product=='Afterlight Metal' and p.vid==0x2e8a]
    if len(ports)!=1 or args.seconds<1:
        raise SystemExit('Need one Afterlight Metal device and at least one second')
    results={}
    with Serial(ports[0],115200,timeout=3,exclusive=True) as s:
        sleep(.2)
        try:
            for i,name in enumerate(WORLDS):
                if args.render:
                    s.write(str(i+1).encode('ascii'))
                    sleep(.2)
                    scene,cores,avg,worst,first,second,post=decode(ask(s,'b'))
                    if scene!=i: raise RuntimeError('scene changed')
                    r=dict(cores=cores,mean_us=avg,max_us=worst,core0_us=first,core1_us=second,post_us=post)
                else:
                    r=measure(s,i,args.seconds)
                results[name]=r
                print(name,r,flush=True)
        finally:
            s.write(b'a')
    if args.out:
        with open(args.out, 'w') as f: json.dump(results,f,indent=2)

if __name__=='__main__': main()
