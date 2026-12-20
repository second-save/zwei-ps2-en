# Gotchas for the translate-retro-game skill

- (new) references/platform-ps2.md: the skill has no PS2 support. What worked: PCSX2 + PINE for memory, pad input by writing
  libpad's receive buffers, screenshots and RAM dumps taken from savestates (`tools/ps2.py`, `tools/tour.py`).
- platform-ps2: PCSX2 savestates are tied to the ELF CRC: every new build needs a scripted replay to get back to a usable state.
- platform-ps2: hook the function every script passes through to run any script, open any menu or jump to any map (`tools/warp.py`).
- platform-ps2: keep loops longer than 6 instructions (EE short-loop bug), pad with nops.
- pipeline.md: plain spaces from `%8d` must stay as wide as a digit in a VWF, else right-aligned numbers slide onto their labels.
- pipeline.md: trace `strncpy` sizes; fixed record fields cut English silently and no RAM search shows it.
- graphics.md: replace duplicated images by content hash, not by name + hash: one copy had another file name.
- pipeline.md: with a VWF, find every copy of the "advance by half the font width" code, not only the one the first test hits:
  text after a mid-line colour change was misplaced in ~110 lines because the bubble loop was a second copy.
- platform-ps2: PCSX2's own video capture can be toggled without focus (CGEventPostToPid of its hotkey): clips with sound.
- publish: ffmpeg's palettegen drops small colour areas; Pillow's MAXCOVERAGE palette keeps them.
- armips: macro parameters need `@@`.
