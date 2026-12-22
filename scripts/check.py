#!/usr/bin/env python3
"""Check a finished film: length, cadence, sound level, sync and loop seam. Saves a contact sheet of the actions.

  python3 check.py film.mp4 silent.cues.json proof.png

Exits with 1 if something needs a second look.
"""
import argparse
import json
import re
import subprocess as sp
import sys
from pathlib import Path


def run(*cmd):
    return sp.run(cmd, stdout=sp.PIPE, stderr=sp.PIPE, check=True)


def frame(path, index, size=''):
    return run('ffmpeg', '-v', 'error', '-i', path, '-map', '0:v:0', '-vf', f'select=eq(n\\,{index}){size},format=gray', '-frames:v', '1',
               '-f', 'rawvideo', '-').stdout


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('film', type=Path)
    p.add_argument('cues', type=Path)
    p.add_argument('proof', type=Path, help='new PNG or JPEG')
    p.add_argument('--columns', type=int, default=4)
    a = p.parse_args()
    if a.proof.exists():
        p.error('Choose a new name for the proof')
    film, notes = str(a.film), []
    streams = json.loads(run('ffprobe', '-v', 'error', '-count_frames', '-show_entries',
                             'stream=codec_type,codec_name,width,height,avg_frame_rate,nb_read_frames,duration,start_time,pix_fmt', '-of', 'json', film).stdout)['streams']
    video = next(s for s in streams if s['codec_type'] == 'video')
    audio = next((s for s in streams if s['codec_type'] == 'audio'), None)
    top, bottom = map(int, video['avg_frame_rate'].split('/'))
    fps, frames, length = top / bottom, int(video['nb_read_frames']), float(video['duration'])
    print(f"{video['width']}x{video['height']} {video['pix_fmt']} · {fps:g} fps · {frames} frames · {length:.3f} s · {a.film.stat().st_size / 1e6:.2f} MB")
    data = json.loads(a.cues.read_text(encoding='utf-8'))
    cues, loop = (data, False) if isinstance(data, list) else (data['cues'], data.get('loop', False))
    if isinstance(data, dict) and abs(data.get('seconds', length) - length) > 1 / fps:
        notes.append(f"The cue sheet is for {data['seconds']:.3f} s, the film is {length:.3f} s")
    late = [c for c in cues if not 0 <= c['time'] < length]
    if late:
        notes.append(f'{len(late)} cues fall outside the film')

    if audio:
        gap = float(audio['duration']) - length
        if abs(gap) > 1 / fps + .001 or abs(float(audio['start_time']) - float(video['start_time'])) > 1 / fps:
            notes.append(f'Sound and picture differ by {gap * 1000:.0f} ms')
        log = run('ffmpeg', '-hide_banner', '-nostats', '-i', film, '-map', '0:a:0', '-af', 'ebur128=peak=true', '-f', 'null', '-').stderr.decode().rsplit('Summary:', 1)[-1]
        loud, peak = (float(re.search(k + r':\s+(-?[\d.]+|-?inf)', log)[1]) for k in ('I', 'Peak'))
        print(f'{loud:.1f} LUFS · peak {peak:.1f} dBTP · {len(cues)} cues')
        if peak > -1:
            notes.append('The peak is above -1 dBTP')
        if peak < -60:
            notes.append('The sound is silent')
    else:
        notes.append('There is no sound')

    if loop and frames > 2:
        small = ',scale=160:-2'
        first, second, last = (frame(film, i, small) for i in (0, 1, frames - 1))
        diff = [sum(abs(x - y) for x, y in zip(first, other)) / len(first) for other in (last, second)]
        print(f'Loop seam: last to first frame {diff[0]:.2f}, first to second {diff[1]:.2f} (of 255)')
        if diff[0] > max(1.5, 3 * diff[1]):
            notes.append('The picture jumps where the loop restarts')

    picks = sorted({min(frames - 1, max(0, round((c['time'] + .1) * fps))) for c in cues if c not in late} or {0, frames - 1})
    if len(picks) > 24:
        picks = [picks[round(i * (len(picks) - 1) / 23)] for i in range(24)]
    chosen = '+'.join(f'eq(n\\,{i})' for i in picks)
    columns = min(a.columns, len(picks))
    run('ffmpeg', '-v', 'error', '-n', '-i', film, '-map', '0:v:0', '-vf',
        f'select={chosen},scale=400:-2,tile={columns}x{-(-len(picks) // columns)}:padding=8:margin=8:color=0x1c1c1c', '-fps_mode', 'passthrough', '-frames:v', '1', str(a.proof))
    print(f'{len(picks)} frames, each 0.1 s after a cue · {a.proof}')
    for n in notes:
        print('Look again: ' + n, file=sys.stderr)
    return bool(notes)


if __name__ == '__main__':
    try:
        sys.exit(main())
    except sp.CalledProcessError as e:
        sys.exit(f'Check failed: {e.stderr.decode()[-400:]}')
    except (OSError, ValueError, KeyError, StopIteration) as e:
        sys.exit(f'Check failed: {e!r}')
