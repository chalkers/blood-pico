# Afterlight Metal / RP2350A

This is a board-specific bare-metal port, not a general target supported by
upstream Blood. It runs from SRAM on the Waveshare RP2350 Touch LCD 1.69.

## Play

Build with `./bp build afterlight` in the repo root. Hold BOOTSEL while
connecting the **1.69-inch board** and copy `build/afterlight/afterlight.uf2`
to the RP2350 volume. Tilt to steer, tap to advance, swipe either way to
navigate, or hold and drag to boost. Leave it idle for 15.5 seconds to
cycle. Reset to return to flash. The 2.8-inch model is wired differently.

## What executes

`./bp build afterlight` links three objects directly with LLD. There are no SDK objects,
C sources, libc, TinyUSB, OS, or Wasm interpreter in this target. The original
SDK experiments are not part of this repository. `arch/start.S` is the assembly
boundary: vectors and image metadata, VTOR setup, register I/O,
interrupt masks, DMB, SEV, worker address, ROM reboot, zero-fill and fault loop.
`arch/ram.ld` places the code and rejects implicit BSS. Nothing writes to flash.

Firmware modules live in `examples/afterlight/firmware/`.

| Blood module | Responsibility |
| --- | --- |
| `silicon.blood` | External primitives, 12 MHz crystal, 144/120 MHz PLLs, reset, timer, pad mux and GPIO |
| `main.blood` | Startup, watchdog, frame timing, scene selection, motion response and presentation |
| `cores.blood` | Boot ROM handshake, FIFO, strip ownership, particle barrier and checksums |
| `display.blood` | ST7789V2 initialization, 20-row offset, SPI1 and DREQ-paced 16-bit DMA |
| `input.blood` | I²C1, QMI8658, CST816, GPIO IRQ, event queue and gesture recognition |
| `overlay.blood` | Font, labels, per-channel RGB565 fade and iris transition |
| `usb.blood` | USB controller, EP0 descriptors and control transfers, bulk telemetry |
| `examples/afterlight/renderer/` | All five procedural worlds |

## Port boundary

Blood 0.0.21 emits 32-bit LLVM IR for wasm32. The build internalizes all but
fixed roots and removes the Wasm data layout and CPU attributes. `entries.py`
replaces the four hosted void(void) wrappers with calls to the same generated
Blood bodies: the hosted TLS and arena prologues cannot run here. It rejects
unrecognized wrapper shapes. `tools/renderer.py` removes the optional hosted
arena frame from the renderer exports, preserving both checked slice wrappers.
SRAM halfword accesses in the overlay are inlined by `tools/entries.py`;
peripheral register reads/writes still use assembly.
The address/count pairs supplied by `Bus.render` are the physical ARM
32-bit ABI representations of the destination and scene table slices. These are separately compiled
objects, not cross-target LTO. This technique is limited to the current
integer, fixed-size and stack-only subset. Do not assume arbitrary runtime
services, allocations, pointers, strings, exceptions or floats will port.

The USB implementation is a small local CDC ACM subset, not a certified USB
stack. One control packet per reply, one outstanding console command. It uses
the local prototype's existing USB VID/PID; arrange a suitable assignment
before distributing hardware. Commands are single ASCII bytes, no newline:
`?` status, `m` motion, `1`–`5` select a world, `p` stop auto-advance, `a`
resume, `b` runs the fixed-input render benchmark, `v`/`c`/`w` compute a reference checksum for raw/title/intro, `!`
return to BOOTSEL. Replies are `META` followed by eight hex digits per word
and LF. Use `python3 tools/metalctl.py` from the project root for a decoded view.

## SRAM and ownership

| Base | Use |
| --- | --- |
| `0x20000000` | Vectors, RP2350 image definition and code, constrained to 56 KiB |
| `0x2000e000` | 134,400 bytes of shared scene data, read-only while drawing |
| `0x20030000` | Explicitly cleared USB and input state; 16 touch records at +0x100 |
| `0x20034000` | First RGB565 buffer |
| `0x20055000` | Second RGB565 buffer |
| `0x20080000` | Core 1 stack, 4 KiB, descending from 0x20081000 |
| `0x20081000` | Core 0 stack, 4 KiB, descending from 0x20082000 |

When the scene changes, core 0 rebuilds the scratch table after both cores have joined and publishes it with a memory barrier. Core 0 sends six FIFO words per frame. Core 1 owns odd 20-row bands, core 0
even bands. A completion word and barriers precede the global particle and
caption passes. DMA reads the previous buffer during rendering. Core 0 waits
for both DMA and the SPI shifter before changing the display mode. If the
core 1 handshake fails, core 0 can render all strips. Check `metalctl.py` for
the actual core count. A 6-second watchdog covers stalled frames after setup.

The GPIO ISR reads the CST816 at the falling edge. Only the bank IRQ is masked
during foreground I²C sampling, not USB. Input timeouts keep an absent sensor
from stopping the animation. Touch reports cross into the render loop through
a 16-slot ring. The observation counters distinguish accepted contacts from
raw IRQ reports and failed reads.

## Verification

`./bp test` runs the Blood workspace tests and rejects unresolved symbols
and non-SRAM UF2 addresses. `python3 tools/metalctl.py verify` requests all 15 known
frames from the running device. `metalctl.py` stores the original desktop
renderer/SDK caption checksums at tick 1210, zero tilt and zero boost, captions
at 1500 ms. Change these references only after inspecting intentional artwork
changes. This comparison covers the framebuffer, not the LCD's physical output.
