# Zwei!! (PS2, SLPM-65663) reverse-engineering notes

All addresses are EE RAM addresses in `SLPM_656.63` (file offset = address - 0x100000 + 0x80). The ELF has no symbols.
Each finding is marked **verified** (how) or **guess**.

## Disc
- ISO9660: `SYSTEM.CNF`, `SLPM_656.63` (ELF), `IRX/*`, `ZWEI.VCD` (1.3 GB, everything else). **verified** (extracted)
- `ZWEI.VCD` (`tools/vcd.py`): header u32 0x100, u32 0, u32 data_base(0xD000) x2; @0x38 u32 ndirs(4). Dir entry 0x30 @0x40:
  name[32], u32 nfiles, u32 first_entry_offset/4. File entry 0x30: name[32], u32 size, u32 padded size (0x800 multiple),
  u32 offset relative to data_base, u32 0. Dirs: BGM (37 .ikm), PAK (353 .pak), PSS (10 .pss), SE (146 .gsd). **verified** (all files extract)
- `.pak` (`tools/pak.py`): u32 count, 12 pad; entry 0x1C: name[16], u32 offset, u32 size, u32 = 2 x sum(name bytes). **verified**

## Script text (`PAK/TEXT.pak`, 44 `.lzs` files)
- `.lzs` codec (`tools/lzs.py`, decompressor at 0x451E00): u32 header, bit31 = stored raw; else uncompressed size + LZSS,
  flags MSB first (1 = literal), u16 BE = ring position << 4 | (length - 2), position 0 = end, 4096 ring, write pos starts at 1.
  **verified** (all 44 files roundtrip through our compressor)
- Decompressed = chunks `u32 id, u32 len, text`. The loader 0x2A1C90(global id) maps a global message id to file + chunk
  (range table in code at 0x2A1450) and decompresses to 0x806780. 1,875 chunks, ~185k Japanese characters. **verified**
- A chunk is one script: Shift-JIS text mixed with ASCII letter commands (`N` new window, `Lnn` colour, `nNN` name,
  `R` newline, `K` wait key, `Xnn` close, `PP..PO..EE` leader-dependent blocks, ...). Interpreter loop at 0x151068
  (`lb` signed compare against each letter); default branch 0x14BC30 copies a 2-byte character to the message buffer
  (script object +0x2992, max 255 bytes); digits become fullwidth digits. **verified** (live patch)
- Before running, 0x2A23D0 copies the script to 0x6025B0 and scans byte pairs: `XX`/`YY`/`ZZ` are replaced by numbers,
  `PP`/`PO`/`EE` blocks are resolved. Script object: 16 slots of 0x2A9C at 0x612A00: +0xC length, +0x1C position,
  +0x28 active, +0x2C text (so a script must stay under ~10 KB). **verified** (RAM dump)
- Window: 0x14B530(window, ?, message) copies the message to window+0x58 (max 255 bytes, max 7 lines), counts lines
  assuming every character is 2 bytes; draw loop at 0x446F90 (segments flushed through 0x35B830). In the message,
  `Lnn` = colour, `\n` = newline, `s`, `+`, `-` are special (signed compares). **verified** (disassembly + live test)

## Fonts (`PAK/FONT.pak`)
- `.fi`: 0x100 header (u16 0x105 @0x40, cell w/h @0x42/0x43, data offset @0x4C), 4bpp cells 24x24 (288 bytes, low nibble = left pixel).
- `font20.fi` (dialogue, menus): 256 single-byte cells (cell index = byte value) + 47 JIS rows x 94. Single-byte
  characters draw at half advance (10 px). Loaded at 0x993580 (font object 0x8398A0, font manager 0x8397D0, current font index at 0x839970).
  **verified** (live glyph copy)
- `font18.fi`: 1,103 cells, a custom-ordered subset reached through a remap table at 0x580CC0. Where it is used: **guess** (large titles).
- String draw 0x44E660 / 0x44ECD0; single-byte glyph 0x44CBD0, double-byte 0x44CC60 (SJIS->JIS 0x44CCF0). Width 0x447C70.

## English text encoding (our design) **verified in-game**
- Every English character is stored as ASCII | 0x80 (0xA0-0xFF), one byte each, in scripts and in message buffers.
  Nothing that scans for ASCII command letters or `PP`/`XX` pairs can match it.
- Code changes (asm/main.asm + `LEAD_SITES` in tools/build.py): the default text branch copies one byte for bytes >= 0xA0;
  every inline "is SJIS lead byte" test has its second range (0xE0-0xFC) disabled (`slti x, c, 0xE0` -> `0x100`).
- Font: English glyphs live in font20 cells 0xA0-0xFF.

- Letters have their own widths (`tools/vwf.py`, `vwf_widths` in asm/main.asm). Plain space and plain `-` are spacers as wide
  as a digit; `-` is drawn blank by the game.

## Book records **verified**
- Item / monster / character records are built in code and copied with strncpy (0x127070, 0x3024D0): names 12 bytes, lines 30.
  `script/elf_limits.tsv` lists every limited string; the build fails when one is too long.
- "Known" bits: characters 0x608280, monsters 0x6082C0, items 0x6083C0 (bit = id). Pages are drawn at 0x524000-0x52A000.
- Element masks: 2 bits per entry of the name table 0x562CC0 (8 bytes a name): 1 = halve, 2 = block, 3 = absorb.

## Maps and menus by code **verified** (`tools/warp.py`)
- gp = 0x5E8DF0. Current map id: u16 at 0x5E1690. Map table: 0x579400, 64 bytes an entry (pak name, ..., ids at +0x18).
  400-411 = village and its houses (401 = home), 1 = overworld field, 298 = Salamander Village.
- 0x13FAE0(event) runs a global event: 0xC3B4 = go to the next map. 0x29FAC0(list) = shop, 0x29FAD0() = storage.
- Safe at home: script `F1551000 E03410` deposits, `F1551001 E03410` withdraws.

## QA harness
- PCSX2 2.6.3 copy in `tools/pcsx2/` (portable, own settings: `tools/pcsx2_setup.py`), driven by `tools/ps2.py`:
  PINE socket for memory, savestates for screenshots (`Screenshot.png` inside the .p2s zip) and RAM dumps (`eeMemory.bin`).
- Buttons: overwrite libpad's receive buffers at 0x83A740 / 0x83A7C0 (+2: active-low button word) for the press duration.
- `tools/livepatch.py` pushes the built ELF's changed bytes into the running game; `tools/livetext.py` swaps a line of the running script.
