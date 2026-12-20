# Status

Game: Zwei!! (PS2, Taito 2004, SLPM-65663). Goal: full English patch (text, staff roll, graphics). Started 2026-12-20.
No earlier English patch for the PS2 version was found (web search 2026-12-20). The PC original has an official
English release (XSEED, "Zwei: The Arges Adventure", 2018): its script is not used; names follow its romanizations.

## Done
- Phase 1 recon: disc, VCD, pak, lzs codec, script format, fonts, English encoding design. See `docs/re/README.md`.
- QA harness: project-local PCSX2 + PINE (`tools/ps2.py`), input injection, screenshots and RAM dumps through savestates.
- Engine spike proven live in RAM: English (ASCII | 0x80) draws in dialogue bubbles at half width (10 px, monospace),
  with `asm/main.asm` + the lead-byte patches. Savestate slot 1 = title screen, slot 2 = first dialogue (tools/pcsx2/sstates).

## Next (in order)
1. `tools/build.py`: identity rebuild of TEXT.pak / ZWEI.VCD / ISO as a test, then the patched build (ELF via armips,
   lead-byte sites, font cells 0xA0-0xFF in every copy of font20.fi: FONT.pak, boot1.pak, _boot1.pak).
2. Extract scripts to `script/*.json` (one file per .lzs, one entry per page), roundtrip test.
3. Window set-text loop 0x14B688 assumes 2-byte characters when counting lines: patch for single bytes.
4. ELF strings (~5,800 Japanese strings at 0x560000-0x5E2000: items, descriptions, area names, system messages):
   extract with their references (pointer words, lui/addiu pairs), relocate (needs extra space: move the heap start in crt0).
5. Graphics survey: `.ags/.rhg` (menus), `.tm2`, `.hik`, `.ch2`, `.mmv` (books), title/newgame/option/trade paks; FMVs (`PSS/*.pss`).
6. Name entry (girl / boy / pet, kana grid) needs a Latin grid and English default names.
7. Debug tool: warp to any script chunk (0x2A1C90 takes a global message id) for QA coverage.
8. Translate (parallel agents), insert, QA tour, release.

## Decisions so far (user: "everything is pre-approved", drop honorifics, translate everything incl. staff roll and graphics)
- Monospace half-width font (10 px per letter, about 38 letters per line, 7 lines and 255 bytes per bubble); the insert
  tool wraps and splits long pages into extra bubbles. A VWF is possible later polish, not planned.

## Open questions / risks
- `font18.fi` users unknown. `.pss` movies not yet checked for text. Voice: none seen so far.
