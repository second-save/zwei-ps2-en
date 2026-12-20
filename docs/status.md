# Status

Zwei!! (PS2, SLPM-65663), full English patch. Started 2026-12-20. **v1.0 published 2026-12-20** (user's request) at
https://github.com/second-save/zwei-ps2-en. Trailer: `dist/zwei-ps2-en-trailer.mp4` + `dist/youtube.txt` (the YouTube upload is
the user's step).

## Done
- All 16,909 text entries translated and reviewed; `tools/check.py` clean.
- Proportional font, Latin name entry, English numbers, element lists as words (`asm/main.asm`).
- Graphics: still pictures (`gfx/png`), area banners (`gfx/raw`), staff roll (`docs/staff-roll.tsv` -> `build/pss/str.pss`).
- Patch verified: applying it gives the exact build (`tools/release.py`).
- README media and trailer: `tools/trailer.py`, from clips recorded with `tools/tour.py` (`rec:`).

## Seen in the game (PCSX2)
Title, name entry, opening, village, save/load lists, status, items, options, map page, shop (buy), storage, safe, Item Catalog,
Bestiary, Character Memo, Scorebook (empty), gear elements panel, sampled dialogue, lines with a coloured word, a battle (shouts,
CRITICAL!, Hit Combo), banners Home / Gnome Village / Salamander Village / Sylph Woods / Lake Tripoca / Mt. St. Kenopi /
Mysterious Passage / Caiaphas Woods, staff roll.

## Not seen in the game
- Mona Mona and Zwei Shooting running, the Time Attack result table, the ending picture, the music menu picture,
  a filled Scorebook, the other area banners (same format as the ones seen).
- No start-to-finish playthrough, no real console, no Japanese memory card save loaded.

## Known limits
- The gear elements panel is 120 px wide: more than three separate elements on one line run into the next window.
- Uncertain readings: several staff names (`docs/staff-roll.tsv`), モナリー = "Monary".

## Next
Playtest reports.
