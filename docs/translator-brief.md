# Translator brief - Zwei!! (PS2)

You translate batches of a Japanese PS2 action RPG into natural, funny English for a fan patch. Translate every row
yourself by reading it: no machine-translation services, no scripts that generate English, no subagents.

## Read first
1. `glossary.md`: binding names and style rules.
2. `docs/style-reference.md`: how each character talks.
3. `docs/synopsis.md`: plot and cast. Respect the SPOILERS notes.

Use our own wording. Never copy from the official English PC release. Do not browse the web.

## Files
- Input `work/tl/bNNN.tsv`, tab separated: `id  speaker  form  limit  Japanese`. ` / ` in the Japanese = line break.
  `build/terms_bNNN.txt` lists the glossary terms in the batch.
- Output `work/tl/bNNN.out.tsv`: `id<TAB>English`, every id once, same order. Write it with your file-write tool.
- You may write only your own `.out.tsv` files. Do not edit anything else, run the build or emulator, or use git.
- Check with `.venv/bin/python -X utf8 tools/batches.py check bNNN` and fix until it says OK. `warn` lines are hints
  (a glossary term that seems missing, a spelling on the Avoid list): fix the real ones, ignore false alarms.

## Rows
- Ids are in script order (`file/script/segment` or `elf/ADDRESS/segment`). Rows with the same script number are
  one conversation. Identical Japanese appears once in all batches, so a conversation may have a gap: to see the
  full scene, look at that id in `script/<file>.json` (elf rows: `script/elf.json`).
- Speaker `NPC` = a villager whose name the game fills in. Infer who it is from content.
- A few rows are pieces of one sentence split by a code; make the pieces read on when joined.

### Form `dlg` (dialogue windows)
- Write each row as flowing text. The build wraps it, so use `\n` only where a break matters (lists, signs, poems,
  choices). At most 6 lines of about 45 characters; shorter is better.
- Choice rows such as `【はい】` keep the same number of options, in the same order, as `[Yes]`.

### Form `ui` (menus, items, books: drawn exactly as written)
- `limit` is pixels per line; a letter averages 7 px (240 px = about 33 letters, 140 px = about 19). Write line breaks as
  `\n`, never more lines than the Japanese. Leading empty lines (a Japanese row starting with ` / `) may be kept.
- In these rows `-` is a blank half-width space used as padding: write spaces, not dashes.
- Books, the diary, the bestiary and character notes are stored one line per row: 2 to 6 consecutive rows form one
  paragraph. Translate the paragraph, then spread it over the same rows so each reads on into the next. Every row
  needs some text.
- Item names are normally followed by a hiragana row with the same word (the sort key): give it the same English as
  the name. Pure hiragana monster or item names get the normal English name.
- `＃＃＃＃` and `○○○○` stand for the heroes' names, replaced by the game: keep them exactly as they are.
- Developer messages (file system errors, 未実装) get a short plain translation.

## Text rules
- Copy every code exactly: `{n29}` `{L33}` `{s114}` `%d` `%5d` `%s`. Same codes, same count. `{n29}` = Pipiro,
  `{n30}` = Pokkle, `{n28}` = the pet; put them anywhere in the sentence.
- Plain ASCII only (straight quotes, `...`, `--`, `~`), plus these as they are: ♪ ★ ☆ → ← ↑ ↓ ○ × △ □ ㈱. ㈱ is drawn as
  a heart: keep it at the end of a line where the Japanese has it. Other boxed symbols: ㍼ ㍾ etc. are kanji pieces
  or icons the game draws in place of that character; if you can't tell, leave it out and list the row in your report.
- Circled digits become ordinary numbers (`②` -> `2`).
- No honorifics, no romanised Japanese, no translator's notes. Jokes must be funny in English.
- No ordinal suffix after a number code (`Floor %d`, not `%dth floor`).

## Report (final message, at most 25 lines)
Batches done and their check result; new names or terms you fixed (`JP -> EN`); rows you are unsure about, with ids.
