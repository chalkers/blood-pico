# Afterlight Metal — RP2350 measurements

Waveshare RP2350 Touch LCD 1.69. Full 240 × 280 RGB565, both M33 cores.
These are device frame counters, not the desktop preview or MP4 frame rate.

| World | Before FPS | After FPS | Gain | Sampled p95 frame time, before → after | Fixed-input render, before → after |
| --- | ---: | ---: | ---: | ---: | ---: |
| Solstice | 21.09 | 48.24 | +129% | 47.39 → 20.76 ms | 46.27 → 19.33 ms |
| Halo | 25.06 | 43.07 | +72% | 40.11 → 23.34 ms | 41.11 → 24.44 ms |
| Pelagic | 27.91 | 41.70 | +49% | 36.48 → 25.01 ms | 35.57 → 23.61 ms |
| Redline | 31.89 | 51.02 | +60% | 31.36 → 19.60 ms | 29.30 → 16.40 ms |
| Pulse | 31.89 | 51.02 | +60% | 31.36 → 19.60 ms | 30.56 → 15.83 ms |

The equal-weight mean of those five steady-state rates rose from 27.57 to
47.01 FPS (+70.5%). This is one run per build; the last decimal is not a
precision claim. The scene and input samples differ between the live and
fixed-input runs. The latter measure CPU work, not display throughput.

## Reproduce

```sh
./bp test                       # Blood tests, ARM builds and host reference frames
./bp load afterlight /path/to/RP2350  # 1.69-inch board in BOOTSEL only
python3 tools/metalctl.py verify
python3 tools/bench.py --render # 12 fixed camera/time/energy samples per scene
python3 tools/bench.py --out build/live.json
```

Leave the device still during live measurement. The script selects each
scene, waits 3.5 seconds to omit the transition and title, then samples the
counter for at least four seconds. FPS is the change in frame count divided
by host monotonic elapsed time. Median and p95 use the most recent device
frame time at each status poll, not a trace of every frame. Scene changes,
touch activity or touch errors invalidate a sample. Both commands resume
autoplay. On-device command `b` measures total render time, per-core band
time and the final single-core pass without waiting on the panel.

`tests/frames.sha256` records the original renderer's uncompressed RGB565
bytes across 50 poses per world. This includes motion extremes, the benchmark
poses and seeded random inputs. `metalctl.py verify` separately checks 15
on-device RGB565 checksums against the original reference. Neither verifies
physical signal integrity; look at the display after changing SPI timing.

## Where the time went

- Core 0 builds one 67,200-word scratch table per scene change. It is shared
  read-only by the workers until both join. No pre-recorded imagery. The
  cache does add one-time work on scene entry, outside the steady-state FPS.
- Solstice mirrors a sun-relative sky with both dither phases. Hill spans skip
  hidden layers. One water sample fills the existing two-pixel glint, then the
  shoreline clips each column independently.
- Halo bounds each ring scanline and caches integer roots, packed noise, gas,
  glow and palette values. The atlas preserves intermediate 24-bit colours.
- Pelagic computes 244 ray phases instead of 4,800 per strip. Its 976-byte
  beam scratchpad is local to each core. Redline caches road classifications,
  the skyline gradient, reflections and sheen. Pulse restores its procedural
  backdrop while all 5,700 particles still move in real time.
- The old 150 MHz CPU / 37.5 MHz SPI setup was display-bound in two worlds.
  PLL_SYS now feeds 144 MHz to the cores and 48 MHz to USB (÷3). PLL_USB
  feeds the peripheral clock at 120 MHz. SPI1 divides by two to 60 MHz
  (16.67 ns per bit, versus the ST7789V2 16 ns minimum write cycle). I²C
  counts were retuned. No CPU or voltage overclock.

## Cost and recovery

The linked image grew from 33,608 to 43,336 bytes. The additional 134,400
bytes of scratch SRAM are reused across all scenes, not per core or per
world. The 56 KiB linker region prevents code from overlapping that cache.
The two original display buffers are unchanged. These numbers describe the standalone RAM build,
not the historical Pico SDK prototype. Reset returns to the existing flash
firmware.
