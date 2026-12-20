# Zwei!! (PS2) English translation

English patch for **Zwei!!** (PlayStation 2, Taito 2004, SLPM-65663), the PS2 version of Falcom's action RPG.

- All dialogue, menus, items, books and system messages
- Text drawn as graphics: title screen, buttons, area banners, score cards, sort badges
- The staff roll
- A proportional English font and Latin name entry

This is a new translation from the Japanese. Names follow the spellings of the official PC release; its script is not used.

## Apply the patch

You need your own disc image of the Japanese PS2 version:

| | |
|---|---|
| Size | 1,326,415,872 bytes |
| MD5 | `6c2a8975f6ae480243b80251a1cd62b1` |
| SHA-1 | `77ec1be2e00155f71ca40982a0531eaf07383d95` |

Apply `zwei_en.xdelta` with Delta Patcher (Windows, Linux), MultiPatch (Mac), or on the command line:

    xdelta3 -d -s "Zwei!! (Japan).iso" zwei_en.xdelta "Zwei!! (English).iso"

The result has SHA-1 `8bb570fed12bc5ac6b4119c12ef3fc670649d41c`.

Start a new game: PCSX2 savestates from the Japanese version carry its old code and text.

## Known limits

- Tested in PCSX2 2.6.3, not on a real console.
- Not played from start to finish. Menus, shops, books, the opening and sampled scenes were checked in the game.
- Equipment with many different resistances can run past the edge of the "Gear Elements" panel.
- The how-to-play text of Zwei Shooting mentions a mouse and keyboard, as the Japanese PS2 version does.

## Build from source

Needs Python with Pillow and capstone, ffmpeg, xdelta3 and armips (in `tools/armips/`). Put the disc image at `rom/zwei.iso`,
extract it to `work/` (`docs/re/README.md`), then:

    python -X utf8 tools/credits.py     # staff roll movie, once
    python -X utf8 tools/build.py       # build/zwei_en.iso
    python -X utf8 tools/release.py     # dist/*.zip

## Credits

Original game: Nihon Falcom, Taito. Font: M PLUS Rounded 1c (SIL Open Font License, `fonts/`).
Unofficial fan work, not affiliated with or endorsed by the rights holders.
