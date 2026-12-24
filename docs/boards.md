# Board wiring

Use the exact board name. `RPI-RP2` means RP2040, and `RP2350` means RP2350.
Neither USB volume tells us what is wired to a GPIO. The loader checks the
chip ID and RAM addresses but cannot identify a panel or wireless module.

## Pico and Pico 2

The stock, non-wireless boards have a 12 MHz crystal and an active-high LED
on GPIO 25. Both targets share [one blink program](../examples/blink/main.blood).
The startup code differs: RP2040 jumps to the first SRAM instruction;
RP2350 boots through a vector table and image definition. Only the Arm
cores are supported. Pico W and Pico 2 W route their LED through the radio.

## Waveshare RP2350-Touch-LCD

| Signal | [2.8″ Prism][large] | [1.69″ Afterlight][small] |
| --- | --- | --- |
| Controller | ST7789T3 | ST7789V2 |
| Visible pixels | 240 × 320 | 240 × 280 |
| RAM row offset | 0 | 20 |
| SPI1 SCK / MOSI | GP10 / GP11 | GP10 / GP11 |
| Chip select | GP13 | GP9 |
| Data / command | GP14 | GP8 |
| Reset | GP15 | GP13 |
| Backlight | GP16 | GP25 |
| Touch | Not used | CST816, I²C1 0x15, IRQ GP21, reset GP22 |
| Motion | Not used | QMI8658, I²C1 0x6B or 0x6A |

[Prism](../examples/prism/main.blood) is a display test based on the
[2.8″ schematic][schematic]. Its original blocking build displayed the colour
field on hardware. The accelerated build uses the same pins with a 150 MHz
CPU, 120 MHz peripheral clock and 60 MHz SPI1. One DMA transfer carries all
76,800 RGB565 pixels, while the CPU draws into a second buffer. The raw bus
limit is 48.8 FPS before overhead, not a hardware frame-rate measurement.
Waveshare lists CST328 and CST3530 touch controllers for different revisions.
Prism does not initialize touch, storage or audio.

[Afterlight](afterlight.md) uses I²C1 on GP6/GP7 and the 1.69″ panel's own
pin assignments. Its framebuffer dimensions, clipping, allocation and
transitions are tied to 240 × 280. Do not load it on the 2.8″ display.

[large]: https://www.waveshare.com/wiki/RP2350-Touch-LCD-2.8
[small]: https://www.waveshare.com/wiki/RP2350-Touch-LCD-1.69
[schematic]: https://files.waveshare.com/wiki/RP2350-Touch-LCD-2.8/RP2350-Touch-LCD-2.8-Schematic.pdf
