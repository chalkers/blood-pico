# Blood Boy

An experimental monochrome handheld emulator for the **Waveshare RP2350-Touch-LCD-2.8**. All emulator and board logic runs in Blood. No boot ROM, commercial game, or sound clip is bundled. This is not an official Nintendo product.

## Build and run

From the repository root, supply a compatible, legally obtained, music-free homebrew cartridge. The reference game is [2048-gb by Sanqui](https://github.com/Sanqui/2048-gb), with graphics by beware, distributed under [its own zlib license](https://github.com/Sanqui/2048-gb/blob/master/LICENSE). The [author's assembled ROM](https://sanqui.net/etc/2048.gb) used for testing has SHA-256 `3ea2376b15b34bd26b10e6b31d2753bf8b086098dbdb5ee84d9c0f03d66d3d7f`. The game is not part of blood-pico's MIT license. Keep the generated UF2 local: it contains the cartridge.

```sh
./bp setup
./bp build blood-boy --rom /path/to/2048.gb
uv run --with unicorn --with pillow tests/bloodboy.py
uv run --with unicorn tests/boy_scanout.py
```

The optional test runs the actual Cortex-M33 emulator function under Unicorn and compares guest state and pixels with desktop Blood for 192 frames. It injects START and four directions by screen coordinate, then writes `build/blood-boy/preview.png`. The test is specific to 2048-gb and does not simulate the physical touch controller or I²S output.

Hold BOOTSEL while connecting the board. Copy `build/blood-boy/blood-boy.uf2` to the RP2350 drive, or run `./bp load blood-boy /path/to/RP2350 --rom /path/to/2048.gb`. Do not copy to the MCUJS filesystem. Reset restores flash firmware. Cartridge RAM and scores are volatile.

Tap **START** or **A**, then use the D-pad to slide tiles. The emulator also maps B and SELECT. The input driver reads the first contact only. It attempts CST328 at 0x1A, falling back to the CST3530 protocol at 0x58. Physical controls and speaker require verification on your board.

The scanout test replays four moves on the compiled ARM firmware, reconstructs LCD contents from SPI windows and DMA submissions, and checks each frame against the framebuffer. It models a rolling scan (default 60 Hz, 344 total lines); use `--hz 55` or `--readback stuck` to exercise other timing and fallback cases. This is a timing model, not a measurement of the actual panel. Send `v` over USB to get the update count, last pixel count, last scanout time in microseconds, peak since the previous query (excluding startup), frame count, touch report count and input error count.

The USB CDC device is named `Blood Boy`. At 115200 baud, send one byte at a time: `w/a/s/d` for directions, `j/k` for A/B, `n/m` for SELECT/START, `r` for guest reset, `!` for BOOTSEL. `?` returns `META` followed by seven hexadecimal 32-bit words: frame count, guest PC, touch address, report count, packed last touch, error count, last frame result. A negative signed result indicates a guest fault.

## Speaker

The default image is silent. To play your own short nonmusical button effect, add `--click /path/to/button.wav` to the build or load command. It accepts 16 kHz, mono, signed PCM16 WAV, at most 8191 samples. It routes a quarter-level copy into both channels. The experimental playback path uses PIO0 SM0, DMA1, GP2 BCLK, GP3 LRCLK and GP4 data. Without a clip the pins are untouched. There is no guest APU or music playback.

## Scope and memory

The [core](core/) decodes LR35902 instructions, simulates interrupts and timers, JOYP and OAM DMA, then renders background/window tiles and sprites in four shades. It starts at PC 0x0100 with post-boot registers. Timing is approximate: there is no HALT bug emulation, cycle-accurate PPU, serial link, or CGB support. This first version accepts 32 KiB DMG-compatible ROMs with a flat address space and at most one 8 KiB RAM bank. Not a general cartridge compatibility claim.

The 56 KiB firmware limit is unchanged. The optional PCM slot starts at `0x20010000`, the cartridge at `0x20018000`, and the guest's writable memory immediately after that. The packed SRAM image ends at `0x2001ffff`. The board uses `0x20030000` for USB state and `0x20034000` for the 240 × 320 RGB565 framebuffer. A second surface at `0x2005a000` shadows the panel. After startup, only changed spans in eight-row bands are sent, merging adjacent bands with matching extents. The blocking DMA window writer drains SPI before returning, so the next emulated frame cannot overwrite a transfer in flight. The guest never addresses physical board registers directly.

### Scanline scheduling

Blood Boy samples ST7789T3 GSCAN (`0x45`) before updating changed regions. Calibration tries GP12 (SDO) at 5 MHz and 1 MHz, then a different pull bias and slower software-clocked reads on GP12 and GP11 (bidirectional SDA). Three advancing samples select the mode and dummy-clock alignment. The driver releases GP11 during readback and restores 60 MHz writes. If the panel is scanning the affected band, it defers the update until the scan clears it. Invalid readback or an 18 ms timeout falls back to immediate partial updates. This is not a hardware TE signal or a guarantee of vertical sync.

On the tested 2.8″ board, GP12 followed the pull bias (all zeroes or all ones). GP11 returned `0x9c` for power, `0x05` for pixel format and one dummy bit before the scanline. The first GSCAN after a gap returned the previous command's latched position. The SDA driver primes the read before collecting calibration samples or scheduling an update. Reproduce this case using `uv run --with unicorn tests/boy_scanout.py --readback sda-latched`.

Run `python3 tools/panel_probe.py` with pyserial to inspect readings without restarting the current game. Use `--calibrate` to retry on a warmed-up display, or `--status` for the original `q` status only. Commands `D` through `H` request the five modes above; each reports power (`0x0A`), pixel format (`0x0C`, expected `0x55`), three raw GSCAN samples and two elapsed times in microseconds. `M` reports the selected mode and `C` recalibrates. A reading that follows the pin's pull bias suggests a floating return line. A valid pixel format alone does not establish scanline support.

Send `q` to inspect the seven `META` fields: alignment (`0`, `7`, or `8` is active, `ffffffff` is fallback, `fffffffe` is unprobed), last scanline, read count, deferred update count, latest wait in microseconds, maximum wait, and runtime failures. Timing reported by `v` includes these waits.
