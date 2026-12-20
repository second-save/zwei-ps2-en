# Zwei!!: English translation (PS2, SLPM-65663)

A fan translation of *Zwei!!* (ツヴァイ!!, Nihon Falcom / Taito 2004) for the PlayStation 2, the console version of
Falcom's action RPG about Pokkle, Pipiro and their pet on the floating continent of Arges.

![Zwei!! in English](docs/media/zwei-en.gif)

| | | |
|---|---|---|
| ![](docs/media/01_title.png) | ![](docs/media/02_story.png) | ![](docs/media/03_area.png) |
| ![](docs/media/04_battle.png) | ![](docs/media/05_bestiary.png) | ![](docs/media/06_staff_roll.png) |

## Translation status

| Part | Status |
|---|---|
| Story and village dialogue, menus, items, shops, system and memory card messages | English |
| Bestiary, Item Catalog, Character Memo, Scorebook | English |
| Text drawn as graphics: menus, buttons, area names, battle shouts, mini-game screens | English (redrawn) |
| Staff roll | English |
| Name entry | Latin letters |

No honorifics. This is a new translation from the Japanese: names follow the spellings of the official PC release,
but its script is not used.

## Applying the patch

You need your own disc image of the Japanese PS2 version:

| | Size | MD5 | SHA-1 |
|---|---|---|---|
| Original `.iso` | 1,326,415,872 | `6c2a8975f6ae480243b80251a1cd62b1` | `77ec1be2e00155f71ca40982a0531eaf07383d95` |
| Patched `.iso` | 1,332,189,184 | `5dad70e60e6eec11d603e0c9b4bbb357` | `7c14e15283a51a9af4201455d9ef96a4559bc54d` |

Download the zip from the [Releases page](https://github.com/second-save/zwei-ps2-en/releases/latest) and apply
`zwei_en.xdelta` with [xdelta3](https://github.com/jmacd/xdelta) or
[Delta Patcher](https://github.com/marco-calautti/DeltaPatcher):

    xdelta3 -d -B 536870912 -s "Zwei!! (Japan).iso" zwei_en.xdelta "Zwei!! (English).iso"

Start from the title screen: emulator savestates made with the Japanese disc keep its old code and text. Memory card
saves from the Japanese version were not tested.

## Known issues

- Tested in PCSX2 2.6.3, not on a real console.
- Not played from start to finish. The opening, menus, shops, books, a battle, the staff roll and sampled scenes were
  checked in the game. Mona Mona, Zwei Shooting and the Time Attack results were not seen running. If a line
  overflows or reads wrong, please open an issue with a screenshot.
- Equipment with many different resistances can run past the edge of the "Gear Elements" panel.
- The how-to-play text of Zwei Shooting mentions a mouse and keyboard, as the Japanese PS2 version does.
- Some staff-roll name readings are best guesses from the kanji.

Support: [ko-fi.com/second_save](https://ko-fi.com/second_save)

## Credits

Original game: Nihon Falcom, Taito. Font: M PLUS Rounded 1c (SIL Open Font License, `fonts/`).
Unofficial fan work, not affiliated with or endorsed by the rights holders. No game data is distributed.

## Build from source

Python with Pillow and capstone, ffmpeg, xdelta3 and [armips](https://github.com/Kingcom/armips) (in `tools/armips/`).
Put your disc image at `rom/zwei.iso` and extract it to `work/` (`docs/re/README.md`), then:

    python -X utf8 tools/credits.py          # staff roll movie, once
    python -X utf8 tools/build.py            # build/zwei_en.iso
    python -X utf8 tools/release.py v1.0     # dist/*.zip
