#!/usr/bin/env python3
"""Render a folder of UI sounds with earshot, one WAV for each cue type in a cue sheet.

  python3 earshot_samples.py silent.cues.json samples
  python3 sound.py silent.mp4 silent.cues.json film.mp4 --samples samples

earshot is a separate project by Leon Lin (MIT). Install it first, see references/music.md.
Change a sound with --ask open="a wooden drawer sliding open, soft".
"""
import argparse
import json
import shutil
import subprocess as sp
import sys
from pathlib import Path

ASK = {
    'click': 'a soft mouse click', 'select': 'a soft tick', 'tick': 'a very soft short tick', 'open': 'a soft drawer opening, short',
    'close': 'a soft drawer closing, short', 'confirm': 'a soft success sound', 'resolve': 'a soft complete sound',
    'attention': 'a soft notification', 'blocked': 'a soft error sound',
}

p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
p.add_argument('cues', type=Path)
p.add_argument('folder', type=Path)
p.add_argument('--ask', action='append', default=[], metavar='TYPE=WORDS')
a = p.parse_args()
tool = shutil.which('earshot') or shutil.which('earshot', path=str(Path(sys.executable).parent))
if not tool:
    sys.exit('earshot is not installed. See references/music.md.')
sys.path.insert(0, str(Path(__file__).resolve().parent))
from sound import SAME

own = dict(x.split('=', 1) for x in a.ask if '=' in x)
data = json.loads(a.cues.read_text(encoding='utf-8'))
kinds = {c.get('voice', c['type']) for c in (data if isinstance(data, list) else data['cues'])}
a.folder.mkdir(parents=True, exist_ok=True)
for kind in sorted({k if k in own else SAME.get(k, k) for k in kinds}):
    words, target = own.get(kind, ASK.get(kind)), a.folder / f'{kind}.wav'
    if not words:
        print(f'{kind}: say what it sounds like with --ask {kind}="..."', file=sys.stderr)
    elif target.exists():
        print(f'{target} exists, kept')
    else:
        sp.run([tool, 'make', words, '-o', str(target)], check=True)
