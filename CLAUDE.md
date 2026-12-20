# Zwei!! (PS2) English translation

Skill: translate-retro-game; `python3 tools/skill.py` prints its folder. Read its SKILL.md before ROM, text or QA work.
PS2 is not covered by the skill's `emu.py`: QA goes through `tools/ps2.py` (PCSX2 + PINE) instead.

## Commands (run from repo root; Python = `.venv/bin/python -X utf8`, it has capstone + Pillow)
- Build:   `.venv/bin/python -X utf8 tools/build.py`  -> `build/zwei_en.iso` (checks `rom.sha1` first)
- Check:   `.venv/bin/python -X utf8 tools/check.py`   (tests + lint; pre-commit hook runs it)
- Release: `.venv/bin/python -X utf8 tools/release.py VERSION`  -> `dist/*.zip` (patch + README, patch re-applied as a check)
- Emulator: `python3 tools/ps2.py start [ISO]` / `press circle wait:2 ...` / `shot OUT.png` / `ram OUT.bin` / `save N` / `load N` / `stop`
- Live experiments: `tools/livepatch.py` (push built ELF changes into RAM), `tools/livetext.py` (swap a running script line)
- Disassembly: `.venv/bin/python tools/mips.py dis ADDR [N]` / `calls ADDR`; whole-ELF listing in `work/all.asm`

## Paths
- Original disc: `rom/zwei.iso` (symlink to `Zwei (Japan)/Zwei!! (Japan).iso`, gitignored). Extracted: `work/iso/`, `work/vcd/PAK/`, `work/text/`.
- Emulator: `tools/pcsx2/PCSX2.app` (copy of PCSX2 2.6.3, portable, settings by `tools/pcsx2_setup.py`; BIOS read from the user's
  PCSX2 folder). Assembler: `tools/armips/build/armips` (built from github.com/Kingcom/armips).
- Code hooks: `asm/main.asm`. RE notes: `docs/re/README.md`. Status: `docs/status.md`. Glossary: `glossary.md`.

## Rulings
- Edit source files only with the file-edit tool, never sed/heredoc/`.replace()` scripts.
- User rulings (2026-12-20): full English, drop honorifics, translate staff roll and graphics text, everything pre-approved
  (keep going through checkpoints, report at the end). Publishing still needs the user's say-so.
- Never write to the user's own PCSX2 folder (`~/Library/Application Support/PCSX2`): saves and settings there are theirs.
- English text bytes are ASCII | 0x80; never put plain ASCII letters in script text (they are script commands).
- Stop only the PCSX2 this repo started (`tools/ps2.py stop`, pid in `work/pcsx2.pid`).
