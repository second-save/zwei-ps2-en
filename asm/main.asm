; Zwei!! (PS2, SLPM-65663) English patch: code hooks. Assembled by tools/build.py with armips into build/SLPM_656.63.
; English text is stored as ASCII | 0x80 (0xA0-0xFF), one byte per letter, so the script's own
; letter commands and its PP/PO/EE, XX/YY/ZZ pair scans never see it.
.ps2
.open "build/SLPM_656.63", 0xFFF80

; --- Script interpreter, default (text) branch at 0x14BC30 -------------------------------------
; Original: copy 2 bytes to the message buffer. New: bytes >= 0xA0 are single-byte letters.
; a0 = script object, v1 = current byte (signed). +4 skip flag, +0x18 message length, +0x1C script pos,
; +0x2C script text, +0x2992 message buffer.
.org 0x14BCC0
    lw      v0, 4(a0)
    bnez    v0, @@advance
    andi    t0, v1, 0xff
    lw      v0, 0x18(a0)
    addu    t1, v0, a0
    sb      v1, 0x2992(t1)
    addiu   v0, v0, 1
    sltiu   t2, t0, 0xa0
    beqz    t2, @@finish
    nop
    lw      t3, 0x1c(a0)
    addu    t3, t3, a0
    lb      t3, 0x2d(t3)
    addu    t1, v0, a0
    sb      t3, 0x2992(t1)
    addiu   v0, v0, 1
@@finish:
    sw      v0, 0x18(a0)
    addu    t1, v0, a0
    sb      zero, 0x2992(t1)
@@advance:
    lw      v0, 0x1c(a0)
    sltiu   t2, t0, 0xa0
    addiu   t2, t2, 1
    addu    v0, v0, t2
    sw      v0, 0x1c(a0)
    jr      ra
    addiu   v0, zero, 1
.if org() > 0x14BD28
    .error "text handler overflows its slot"
.endif

; --- crt0: the heap used to start at the end of bss; it now starts after our new segment --------
.org 0x100180
    lui     a0, (SEG_ADDR + SEG_SIZE + 0x8000) >> 16
.org 0x100188
    addiu   a0, a0, ((SEG_ADDR + SEG_SIZE) & 0xFFFF) - (((SEG_ADDR + SEG_SIZE) & 0x8000) << 1)
.org 0x55E6D4                       ; sbrk's heap pointer, initialised to the end of bss
    .word   SEG_ADDR + SEG_SIZE

; --- Name entry (0x50DD10): one byte per letter ---------------------------------------------------
; The character tables at 0x57DC40 / 0x57DEC0 (2 bytes per cell) are rewritten by tools/build.py with
; letter | 0x80 in the first byte. Cursor = -0x74f0(gp), name = 0x66EF00.
.org 0x50E128                       ; page 0 insert: second byte store and second cursor step
    nop
.org 0x50E134
    nop
.org 0x50E478                       ; page 1 insert
    nop
.org 0x50E484
    nop
.org 0x50E550                       ; backspace: drop the last byte
    lb      v1, -0x74f0(gp)
    blez    v1, 0x50E5C8
    addiu   v1, v1, -1
    sb      v1, -0x74f0(gp)
    lui     a2, 0x67
    addu    a2, a2, v1
    b       0x50E5C8
    sb      zero, -0x1100(a2)

; --- Window set-text (0x14B530): the line counter stepped 2 bytes per character -----------------
.org 0x14B6D0
    j       linecount_step
    addiu   s3, s3, 1

; --- Numbers the game writes as full-width digits (0x82, 0x4F + n) -------------------------------
; Same two bytes per digit, now a 1-px spacer (0xFF) and an English digit. The sign is copied to a buffer
; first and the digits go to byte 2 of it, so it must stay two bytes long.
.macro @digits,@@lead,@@reg,@@digit,@@nought
    .org @@lead
        addiu   @@reg, zero, -1
    .org @@digit
        addiu   v0, v0, 0xB0
    .org @@nought
        addiu   v0, zero, -1        ; the number 0 has its own path
    .org @@nought + 8
        addiu   v0, zero, 0xB0
.endmacro
    @digits 0x147314, a1, 0x147340, 0x147394    ; signed, 0x1472A0
    @digits 0x1474B4, a3, 0x1474E0, 0x147534    ; 0x147490
    @digits 0x2A0F54, a3, 0x2A0F80, 0x2A0FD4    ; 0x2A0F30
.org 0x58FDC0
    .byte 0xAD, 0xFF, 0             ; "-"
    .byte 0xAB, 0xFF, 0             ; "+"

; Gear hint "ATK+1 DEF+2": the number was written over byte 2 of a 2-byte label; labels now have 3 letters
.org 0x15F3B4
    addiu   a0, sp, 0x243
.org 0x15F3F4
    addiu   a0, s0, 3
.org 0x15F434
    addiu   a0, s0, 3
.org 0x15F454
    lui     a1, (label_luck + 0x8000) >> 16
.org 0x15F45C
    addiu   a1, a1, label_luck & 0xFFFF
.org 0x15F474
    addiu   a0, s1, 3

; Bestiary page: HP / Attack / Resists / Weakness values start after the longest English label
.org 0x525838
    addiu   a1, zero, 148           ; was 123
.org 0x525888
    addiu   a1, zero, 148
.org 0x5259F0
    addiu   a1, zero, 148
.org 0x525B28
    addiu   a1, zero, 148

; Lists of elements and ailments (gear panel, Bestiary, Item Catalog, 0x540xxx): one kanji each became words
.macro @elem,@@site
    .org @@site
        jal     elem_cat            ; was jal 0x126738 (strcat)
.endmacro
    @elem 0x177538
    @elem 0x1775B0
    @elem 0x177670
    @elem 0x177730
    @elem 0x1777F0
    @elem 0x177848
    @elem 0x1778A0
    @elem 0x525910
    @elem 0x525968
    @elem 0x5259C0
    @elem 0x525A48
    @elem 0x525AA0
    @elem 0x525AF8
    @elem 0x527288
    @elem 0x5272E0
    @elem 0x527338
    @elem 0x5273E0
    @elem 0x527438
    @elem 0x527490
    @elem 0x527538
    @elem 0x527590
    @elem 0x5275E8
    @elem 0x540C08
    @elem 0x540CF8
    @elem 0x540DE8
    @elem 0x540ED8
    @elem 0x540F38
    @elem 0x540F98

; --- Proportional English font (VWF) ------------------------------------------------------------
; A single-byte character used to take half the font width. It now takes its own width from vwf_widths
; (tools/vwf.py: 256 bytes for the 20-px font, then 256 for the 18-px font).

; Glyph lookup 0x44CBD0, 18-px font: cell = (c & 0x7F) - 0x20, so English letters use the ASCII cells
.org 0x44CBF8
    andi    v1, a1, 0x7f            ; was andi v1, a1, 0xff

; String draw 0x44E660 (float advance f21, f20 = single-byte advance, 0xb0(sp) = source width)
.org 0x44EAB8
    jal     vwf_glyph_a             ; was jal 0x44cbd0 (single-byte glyph lookup)
.org 0x44EAD4
    nop                             ; was div.s f20, f21, f1 (f1 = 2.0)

; String draw 0x44ECD0 (integer advance in 0xb0(sp))
.org 0x44F104
    jal     vwf_glyph_b             ; was jal 0x44cbd0

; Window text loop 0x446F90, default single-byte character: s0 += advance
.org 0x44739C
    andi    a0, a0, 0xff
    jal     vwf_adv
    addiu   s5, s5, 1
    addiu   s4, s4, 1
    b       0x4473E8
    addu    s0, s0, v1

; Its two copies (speech bubbles 0x447470, plain 0x4478E0): s0 = source, s4 = segment buffer, s1 += advance.
; The advance places what follows a colour change, so a fixed one leaves gaps around every coloured word.
.macro @segment_adv,@@site,@@next
    .org @@site
        andi    a0, a0, 0xff
        jal     vwf_adv
        addiu   s0, s0, 1
        addiu   s4, s4, 1
        b       @@next
        addu    s1, s1, v1
.endmacro
    @segment_adv 0x447814, 0x447860
    @segment_adv 0x447BAC, 0x447BF8

; Text width 0x447C70, default single-byte character: v0 += advance (s3 = current character)
.org 0x447DE8
    jal     vwf_adv
    lbu     a0, (s3)
    b       0x447E24
    nop

; === New segment ================================================================================
.headersize SEG_ADDR - SEG_FILE
.org SEG_ADDR
.area SEG_CODE
    .fill 0x10                      ; crt0's bss clear loop zeroes one 16-byte block past the end of bss

; v1 = current message byte (signed), s5 = index. Step 1 for bytes >= 0xA0, else 2.
linecount_step:
    andi    t0, v1, 0xff
    sltiu   t0, t0, 0xa0
    addiu   s5, s5, 1
    j       0x14B6D8
    addu    s5, s5, t0

; a0 = character byte -> v1 = advance in pixels for the current font.
; Uses only a0, a1, v1, at (what the replaced code used); keeps v0.
vwf_adv:
    lui     a1, 0x84
    lw      v1, -0x6690(a1)         ; current font index
    sll     at, v1, 1
    addu    at, at, v1
    sll     at, at, 2
    addu    at, at, v1
    sll     at, at, 4               ; * 0xD0
    addu    a1, a1, at
    lw      a1, -0x6830+0xc0(a1)    ; font width (18 or 20)
    xori    a1, a1, 20
    sltu    a1, zero, a1
    sll     a1, a1, 8               ; second table for the 18-px font
    addu    a0, a0, a1
    lui     at, vwf_widths >> 16
    ori     at, at, vwf_widths & 0xFFFF
    addu    at, at, a0
    jr      ra
    lbu     v1, (at)

; a0 = font object, a1 = character -> v1 = advance. Uses only v1, a2 (0x44CBD0 clobbers both anyway).
.macro vwf_width
    lw      v1, 0xc0(a0)
    xori    v1, v1, 20
    sltu    v1, zero, v1
    sll     v1, v1, 8               ; second table for the 18-px font
    andi    a2, a1, 0xff
    addu    v1, v1, a2
    lui     a2, vwf_widths >> 16
    ori     a2, a2, vwf_widths & 0xFFFF
    addu    a2, a2, v1
    lbu     v1, (a2)
.endmacro

; Sets the source width and f20 (advance), then does the glyph lookup.
vwf_glyph_a:
    vwf_width
    sw      v1, 0xb0(sp)
    mtc1    v1, f0
    cvt.s.w f0, f0
    lw      a2, 0xc0(a0)
    mtc1    a2, f1
    cvt.s.w f1, f1
    mul.s   f0, f0, f21
    j       0x44CBD0
    div.s   f20, f0, f1

; Sets the advance / source width in 0xb0(sp), then does the glyph lookup.
vwf_glyph_b:
    vwf_width
    j       0x44CBD0
    sw      v1, 0xb0(sp)

; strcat(a0, a1) for element / ailment names: adds a space after the name, then shortens a complete set of six
; to one word (elem_sets, written by tools/build.py: two records of length, 44 bytes names, 16 bytes short word).
; The nops keep the loops longer than the EE's short-loop bug.
elem_cat:
    move    t0, a0
@@end:
    lbu     t1, (t0)
    nop
    nop
    nop
    nop
    bnez    t1, @@end
    addiu   t0, t0, 1
    addiu   t0, t0, -1
@@copy:
    lbu     t1, (a1)
    addiu   a1, a1, 1
    sb      t1, (t0)
    nop
    nop
    bnez    t1, @@copy
    addiu   t0, t0, 1
    addiu   t1, zero, 0xA0
    sb      t1, -1(t0)
    sb      zero, (t0)              ; t0 = end of the list
    lui     t2, elem_sets >> 16
    ori     t2, t2, elem_sets & 0xFFFF
    addiu   t3, zero, 2
@@set:
    lw      t4, (t2)
    subu    t5, t0, t4              ; the set would start here
    sltu    t1, t5, a0
    bnez    t1, @@next
    move    t6, t5
    addiu   t7, t2, 4
@@compare:
    lbu     t1, (t6)
    lbu     t8, (t7)
    addiu   t6, t6, 1
    addiu   t7, t7, 1
    bne     t1, t8, @@next
    nop
    bnez    t1, @@compare
    nop
    addiu   t7, t2, 48
@@short:
    lbu     t1, (t7)
    addiu   t7, t7, 1
    sb      t1, (t5)
    nop
    nop
    bnez    t1, @@short
    addiu   t5, t5, 1
    jr      ra
    nop
@@next:
    addiu   t3, t3, -1
    bnez    t3, @@set
    addiu   t2, t2, 64
    jr      ra
    nop

    .align 4
elem_sets:
    .incbin "build/elem_sets.bin"

vwf_widths:
    .incbin "build/vwf_widths.bin"

label_luck:
    .byte 0xCC, 0xC3, 0xCB, 0       ; "LCK"

.endarea

.close
