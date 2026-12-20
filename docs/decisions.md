# Decisions

- 2026-12-20, user: full English, drop honorifics, translate staff roll and graphics text, everything pre-approved.
- Names follow the official PC release; its script is not used.
- Proportional font instead of 10-px monospace: the fixed width cut item names and hints.
- Book records have fixed fields (12-byte names, 30-byte lines): text shortened, not relocated (`script/elf_limits.tsv`).
  Bestiary habitats drop the area prefix where the name alone is clear.
- Six elements or six ailments in one list are shown as "Elements" / "Ailments" (the full list is wider than the page).
- Zwei Shooting's how-to-play keeps the mouse and keyboard controls of the Japanese PS2 text.
- Debug tool is RAM only (`tools/warp.py`), never in the build.
