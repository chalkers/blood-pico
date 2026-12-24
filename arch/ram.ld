ENTRY(reset)
MEMORY { CODE (rwx) : ORIGIN = 0x20000000, LENGTH = 56K }
SECTIONS {
    .text : { KEEP(*(.vectors)) *(.text*) *(.rodata*) } > CODE
    .data : { *(.data*) } > CODE
    .bss : { *(.bss*) *(COMMON) } > CODE
    /DISCARD/ : { *(.ARM.exidx*) *(.ARM.extab*) *(.comment) }
}
ASSERT(SIZEOF(.bss) == 0, "No implicit zero-initialization on SRAM boot")
