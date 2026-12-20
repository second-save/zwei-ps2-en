"""Write the QA settings into the project-local PCSX2 (tools/pcsx2/inis/PCSX2.ini): PINE on, muted, no prompts.
The user's own PCSX2 config is only read (BIOS folder), never written."""
import os, re

ROOT = os.path.dirname(os.path.abspath(__file__))
INI = os.path.join(ROOT, 'pcsx2', 'inis', 'PCSX2.ini')
SET = {
    ('Folders', 'Bios'): os.path.expanduser('~/Library/Application Support/PCSX2/bios'),
    ('EmuCore', 'EnablePINE'): 'true',
    ('EmuCore', 'EnableDiscordPresence'): 'false',
    ('EmuCore', 'SaveStateOnShutdown'): 'false',
    ('EmuCore', 'BackupSavestate'): 'false',
    ('EmuCore', 'SavestateCompressionType'): '1',   # zip/deflate: readable with zipfile
    ('EmuCore', 'EnableCheats'): 'true',
    ('UI', 'ConfirmShutdown'): 'false',
    ('UI', 'PauseOnFocusLoss'): 'false',
    ('UI', 'StartFullscreen'): 'false',
    ('UI', 'SetupWizardIncomplete'): 'false',
    ('SPU2/Output', 'OutputMuted'): 'true',
    ('Hotkeys', 'ToggleVideoCapture'): 'Keyboard/F12',   # tools/trailer.py records clips with it
    ('EmuCore/GS', 'VideoCaptureAutoResolution'): 'true',
    ('EmuCore/GS', 'OsdShowVideoCapture'): 'false',
    ('EmuCore/GS', 'OsdMessagesPos'): '0',
    ('AutoUpdater', 'CheckAtStartup'): 'false',
    ('Achievements', 'Enabled'): 'false',
}
lines = open(INI, encoding='utf-8').read().split('\n')
sec = None; seen = set(); out = []
for ln in lines:
    m = re.match(r'\[(.+)\]$', ln)
    if m:
        for (s, k), v in SET.items():      # keys missing from the section just closed
            if s == sec and (s, k) not in seen: out.insert(len(out) - (1 if out and out[-1] == '' else 0), f'{k} = {v}'); seen.add((s, k))
        sec = m.group(1)
    else:
        k = ln.split('=')[0].strip()
        if (sec, k) in SET: ln = f'{k} = {SET[(sec, k)]}'; seen.add((sec, k))
    out.append(ln)
for (s, k), v in SET.items():
    if (s, k) not in seen: out += [f'[{s}]', f'{k} = {v}', '']
open(INI, 'w', encoding='utf-8', newline='\n').write('\n'.join(out))
print('ok', INI)
