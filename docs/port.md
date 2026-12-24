# The port

## Add a program

1. Copy the source and manifest from [blink](../examples/blink/) to
   `examples/mydemo/`. Change the namespace and package name to `mydemo`
   and the entry to `mydemo.main`.
2. Add `"examples/mydemo"` to the [workspace](../workspace.blood) members.
3. Add this table to [targets.toml](../targets.toml):

   ```toml
   [mydemo]
   chip = "rp2350"
   app = "mydemo"
   board = "Raspberry Pi Pico 2 (non-W)"
   ```

4. Edit the body of `boot`. Keep the no-argument `@export("blood_boot")` and
   the `provide { pico.Registers }` in `main`. Add tests for pure logic.
5. Run `./bp build mydemo`. The output is `build/mydemo/mydemo.uf2`. Use
   `./bp test` to check the workspace and build every registered target.

`pico.init()` selects the original or second-generation register map from
CPUID, releases the I/O and timer blocks, and starts the microsecond timebase.
The [package](../pico/) exposes GPIO, wrapping timer deltas, blocking delays,
SPI1 on GP10/11, and a write-only ST7789 panel. It assumes the board's 12 MHz
crystal. SPI clients must call `spi1_finish` before toggling D/C or CS. For
a panel, bracket exactly `240 * rows` RGB565 pixels with `begin` and `finish`.
The polling path needs no framebuffer. On RP2350, the alternative
[streaming path](../pico/stream.blood) takes exclusive ownership of both
PLLs, DMA channel 0 and SPI1. Call `panel.start_stream()` instead of
`panel.start()`. Submit a complete, halfword-aligned SRAM frame with
`panel.present(address, started)` (false on the first call only). Alternate
two disjoint buffers as in Prism. Do not mix this mode with the polling
driver or USB: the USB PLL is repurposed for the display.

## From source to BOOTSEL

1. Blood 0.0.21 checks the workspace and can emit 32-bit LLVM IR via its
   Wasm target. The build uses that IR, **not** Wasm machine code.
2. `opt` retains the exported entry and reachable helpers. The build
   strips target-specific attributes. [entries.py](../tools/entries.py)
   replaces the hosted export wrapper with a direct call to the generated
   Blood body. The Afterlight renderer uses a separate [slice adapter](../tools/renderer.py).
   This is deliberately specific to the pinned compiler's output.
3. Clang compiles for Cortex-M0+ or Cortex-M33 Thumb, soft float.
   [start.S](../arch/start.S) supplies the reset entry, raw memory operations,
   traps, and the extra interrupt and core-launch primitives for Afterlight.
   [ram.ld](../arch/ram.ld) reserves a maximum of 56 KiB for code and constants,
   leaving the rest of SRAM for explicit state. Nonempty implicit BSS is rejected.
4. LLD links the static image without a C runtime. Unresolved helpers fail the
   link. [uf2.py](../tools/uf2.py) packages consecutive 256-byte SRAM payloads,
   starting at 0x20000000, using family 0xe48bff56 (RP2040) or 0xe48bff59
   (RP2350 Arm Secure). No flash segments are allowed. Each target keeps the
   ELF, raw binary, IR, stack-usage reports and link map next to the UF2.

Blood Boy also reserves a cartridge region above the linked code. Its
explicit RP2350-only packing mode extends the **data** limit to 128 KiB,
not the code limit. See [the cartridge layout](../examples/blood-boy/README.md).

## Limits

This is not a full Blood backend. Use fixed-size data and integer arithmetic.
There is no allocator, scheduler, TLS, automatic BSS initialization, or system
library. Not all integer operations are available on the M0+; for example a
nonconstant divide may require a missing compiler helper. Unsupported library
calls, IR shard layouts or compiler versions can break the build. The host
entry is only a reachability root. Do not use `blood run` to test hardware
register access on a laptop.

Afterlight's device code lives in [firmware](../examples/afterlight/firmware/).
It has a separate, hardware-tested dual-core implementation and binds the
[renderer](../examples/afterlight/renderer/) through a checked slice ABI. See
[the memory map and USB protocol](afterlight.md) before changing those roots.
