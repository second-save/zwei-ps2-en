# Gotchas for the translate-retro-game skill

- (new) references/platform-ps2.md: the skill has no PS2 support. What worked: PCSX2 + PINE for memory, pad input by writing
  libpad's receive buffers, screenshots and RAM dumps taken from savestates (`tools/ps2.py`, `tools/tour.py`).
- platform-ps2: PCSX2 savestates are tied to the ELF CRC: every new build needs a scripted replay to get back to a usable state.
- platform-ps2: hook the function every script passes through to run any script, open any menu or jump to any map (`tools/warp.py`).
- platform-ps2: keep loops longer than 6 instructions (EE short-loop bug), pad with nops.
- pipeline.md: plain spaces from `%8d` must stay as wide as a digit in a VWF, else right-aligned numbers slide onto their labels.
- pipeline.md: trace `strncpy` sizes; fixed record fields cut English silently and no RAM search shows it.
- graphics.md: replace duplicated images by content hash, not by name + hash: one copy had another file name.
- armips: macro parameters need `@@`.
