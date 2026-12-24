.syntax unified
.thumb
#ifdef RP2040
.cpu cortex-m0plus
/* RP2040 BOOTSEL jumps to the first instruction of the SRAM image. */
.section .vectors,"ax",%progbits
.global reset
.thumb_func
reset:
    cpsid i
    ldr r0, =0x20042000
    mov sp, r0
    bl blood_boot
    b fault
    .ltorg
#else
.cpu cortex-m33
.section .vectors,"a",%progbits
.balign 512
.word 0x20082000, reset
#if defined(AFTERLIGHT) || defined(BLOOD_BOY)
.rept 28
.word fault
.endr
.word blood_usb_irq  /* IRQ 14 */
.rept 6
.word fault
.endr
#ifdef BLOOD_BOY
.word fault
#else
.word blood_touch_irq /* IRQ 21 */
#endif
.rept 30
.word fault
.endr
#else
.rept 66
.word fault
.endr
#endif

/* RP2350 SRAM image definition: ARM-S executable, VTOR, end, self-loop. */
.word 0xffffded3, 0x10210142, 0x203, 0x20000000
.word 0x3ff, 0, 0xab123579
#endif

.text
.macro entry name
.global \name
.type \name,%function
.thumb_func
\name:
.endm

#ifndef RP2040
entry reset
    cpsid i
    ldr r0, =0xe000ed08
    ldr r1, =0x20000000
    str r1, [r0]
    dsb
    isb
    bl blood_boot
    b fault
#endif

entry mm_read
    ldr r0, [r0]
    bx lr
entry mm_write
    str r1, [r0]
    bx lr
entry mm_fence
    dmb
    bx lr
#ifdef AFTERLIGHT
entry mm_sev
    sev
    bx lr
#endif
#if defined(AFTERLIGHT) || defined(BLOOD_BOY)
entry mm_irq_on
    cpsie i
    bx lr
entry mm_irq_off
    cpsid i
    bx lr
#ifdef AFTERLIGHT
entry mm_worker_address
    ldr r0, =blood_worker
    bx lr
#endif
/* The only firmware service used after boot: return to the ROM USB loader. */
entry mm_bootsel
    push {r4,lr}
    movs r2, #0x16
    ldrh r2, [r2]
    movw r0, #0x4252
    movs r1, #4
    blx r2
    mov r4, r0
    movs r0, #2
    movs r1, #100
    movs r2, #0
    movs r3, #0
    blx r4
    pop {r4,pc}
#endif

/* LLVM lowers zero-filled fixed arrays to this AAPCS primitive. */
entry __aeabi_memclr
entry __aeabi_memclr4
    movs r2, #0
#ifdef RP2040
    cmp r1, #0
    beq 2f
1:  strb r2, [r0]
    adds r0, #1
#else
    cbz r1, 2f
1:  strb r2, [r0], #1
#endif
    subs r1, #1
    bne 1b
2:  bx lr

entry __blood_trap_assertion_failed_id
entry __blood_trap_bounds_check_id
entry __blood_trap_division_by_zero_id
entry __blood_trap_integer_overflow_id
entry __blood_trap_shift_out_of_bounds_id
entry fault
    cpsid i
    b fault
