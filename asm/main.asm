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

.close
