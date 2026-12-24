# blood-pico

**Bare-metal [Blood](https://github.com/anomalyco/blood) on Raspberry Pi Pico and Pico 2.** Start with a blinking LED, stream pixels to a display, or explore a dual-core renderer with its own USB stack.

![Five frames rendered by Afterlight: a sunset, a ringed planet, jellyfish, a neon highway and a particle heart](docs/afterlight.png)

All application code and peripheral drivers are Blood. The firmware links no C, C++, Pico SDK, TinyUSB, OS or Wasm runtime. A small [Arm startup file](arch/start.S) supplies the reset path and CPU primitives. The [host tools](tools/) use Python and LLVM, with a [linker script](arch/ram.ld) for SRAM layout. **This is an experimental port, not an official Blood compiler target.**

[MIT licensed](LICENSE) · [Board wiring](docs/boards.md) · [How the port works](docs/port.md)

## First build

Tested on Linux x86-64 with Python 3.11+, GitHub CLI, and LLVM 23 (`clang`, `opt`, `ld.lld`, `llvm-nm`, `llvm-objcopy` on `PATH`).

```sh
./bp setup               # fetch and verify Blood 0.0.21 in .tools/
./bp list
./bp build pico-blink    # or pico2-blink for a Pico 2
```

Hold **BOOTSEL** while connecting the matching board. Copy `build/pico-blink/pico-blink.uf2` to `RPI-RP2`, or `build/pico2-blink/pico2-blink.uf2` to `RP2350`. Look for two short pulses followed by a pause. These examples run from **SRAM**. Reset or power-cycle to return to the firmware in flash.

You can also use `./bp load pico-blink /path/to/RPI-RP2` to rebuild, validate and copy an image to a mounted BOOTSEL volume. **BOOTSEL identifies the chip, not the board wiring.** Select the correct target yourself. Build and test commands never access a connected board.

## Targets

| `./bp build …` | Board | What it does | Verification |
| --- | --- | --- | --- |
| [`pico-blink`](examples/blink/main.blood) | Pico · RP2040 | GPIO 25 double blink | Cross-built |
| [`pico2-blink`](examples/blink/main.blood) | Pico 2 · RP2350 | Same source, Cortex-M33 | Cross-built |
| [`prism`](examples/prism/main.blood) | Waveshare RP2350-Touch-LCD-2.8 | 240 × 320 procedural colour field over SPI1 + DMA | Hardware verified |
| [`blood-boy`](examples/blood-boy/) | Waveshare RP2350-Touch-LCD-2.8 | DMG emulator with on-screen controls; supply a 32 KiB ROM | ARM core tested under Unicorn |
| [`afterlight`](docs/afterlight.md) | Waveshare RP2350-Touch-LCD-1.69 | Five interactive scenes, touch, motion, DMA and USB | Hardware verified |

Blink targets are for **non-W** boards. The wireless variants use a different LED controller. Prism is display-only; it does not assume a touch-controller revision. See [board wiring and limits](docs/boards.md).

## Blood Boy

`./bp build blood-boy --rom /path/to/2048.gb` builds a RAM-only handheld.
The cartridge stays local. See [Blood Boy](examples/blood-boy/README.md)
for the homebrew source, touchscreen controls, optional user-supplied button
effect and emulator limits. Without a ROM the build only compiles the core.

## Writing Blood

The [blink example](examples/blink/main.blood) uses the same [pico package](pico/) on both chips. The application chooses a pin and a pattern; the package handles the register map and timer.

```rust
let chip = pico.init()
pico.output(chip, 25, false)
for tick in 0i32..16i32 {
    pico.write(chip, 25, tick == 0 || tick == 2)
    pico.delay_ms(chip, 100)
}
```

[Add an example](docs/port.md) by copying `examples/blink`, renaming its package and namespace, and registering it in `workspace.blood` and `targets.toml`.

## Afterlight

The showcase is a self-contained firmware and renderer pair. It uses a board-specific dual-core fast path and a USB console. Tilt to steer, swipe to change worlds, or hold the screen to scatter the heart into 5,700 particles.

On the 1.69″ board, the steady-state rate ranged from **41.7 to 51.0 FPS** at 240 × 280. The linked image is **43,336 bytes**, excluding framebuffers and scratch SRAM. [Architecture](docs/afterlight.md) · [Benchmarks and tradeoffs](docs/performance.md)

```sh
./bp test                        # Blood + UF2 tests, all Arm builds, 250 reference frames
./bp preview                     # build/worlds.png (optional: Pillow)
python3 tools/metalctl.py        # live Afterlight telemetry (optional: pyserial)
python3 tools/metalctl.py verify # compare 15 on-device reference checksums
```

The build uses a pinned compiler and a narrow LLVM IR adapter. Read [how the port works](docs/port.md) before changing toolchains or adding allocations, interrupts or new ABI types.
