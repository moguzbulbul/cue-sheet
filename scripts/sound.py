#!/usr/bin/env python3
"""Put a sound on every action of a silent film. The picture is copied, never re-encoded.

  python3 sound.py silent.mp4 silent.cues.json film.mp4                      UI sounds only
  python3 sound.py silent.mp4 silent.cues.json film.mp4 --mix ambient        plus a still pad
  python3 sound.py silent.mp4 silent.cues.json film.mp4 --mix score          plus music written in code
  python3 sound.py silent.mp4 silent.cues.json film.mp4 --music song.mp3 --offset 12 --credit "Title, artist, licence, link"

Every built-in sound is synthesized here, so nothing needs a licence. An audio file named after a cue type in
--samples replaces that sound (click.wav, open.ogg ...). A cue is {"time": 1.2, "type": "click"} with optional gain_db, pan
(-1 to 1), offset (seconds) and voice. In a loop, tails wrap into the start so the seam is silent.
"""
import argparse
import json
import math
import re
import subprocess as sp
import sys
import tempfile
from pathlib import Path

import numpy as np
from scipy import signal as sg
from scipy.io import wavfile
from scipy.ndimage import median_filter

FS = 48000
TAU = 2 * math.pi


def db(x): return 10 ** (x / 20)
def axis(s): return np.arange(max(1, round(s * FS))) / FS
def level(x, v): return x * db(v) / (np.abs(x).max() + 1e-12)
def low(x, hz, n=2): return sg.sosfilt(sg.butter(n, hz, fs=FS, output='sos'), x, axis=0)
def band(x, a, b, n=2): return sg.sosfilt(sg.butter(n, [a, b], btype='bandpass', fs=FS, output='sos'), x, axis=0)
def note(m): return 440 * 2 ** ((m - 69) / 12)
def rms(x): return math.sqrt(float(np.mean(x ** 2)) + 1e-20)
def env(t, attack, decay): return (1 - np.exp(-t / attack)) * np.exp(-t / decay)


# --- UI voices. Short, dry and quiet. Peak levels are in dBFS before the final gain.

def voices(rng):
    def tap():
        t = axis(.03)
        x = band(rng.normal(size=len(t)), 1500, 4000) * np.exp(-t / .0028)
        return level((x + .35 * np.sin(TAU * 2200 * t) * np.exp(-t / .004)) * (1 - np.exp(-t / .0002)), -26)

    def tick(v):
        t = axis(.04)
        return level(np.sin(TAU * 3100 * t) * env(t, .0002, .005), v)

    def surface(f, v):
        t = axis(.09)
        sweep = f * (1 - .08 * (1 - np.exp(-t / .02)))
        x = np.sin(TAU * np.cumsum(sweep) / FS) * np.exp(-t / .016)
        return level((x + .25 * band(rng.normal(size=len(t)), 300, 1400) * np.exp(-t / .006)) * (1 - np.exp(-t / .0006)), v)

    def pair(a, b, v, gap=.06, decay=.03):
        t = axis(.3)
        x = np.zeros(len(t))
        for k, f in enumerate((a, b)):
            i = round(k * gap * FS)
            u = t[:len(t) - i]
            x[i:] += (1 - .25 * k) * (np.sin(TAU * f * u) + .12 * np.sin(2 * TAU * f * u)) * env(u, .002, decay)
        return level(x, v)

    def tone(f, decay, v, second):
        t = axis(decay * 5)
        return level((np.sin(TAU * f * t) + second * np.sin(2 * TAU * f * t)) * env(t, .004, decay), v)

    return {
        'click': tap(), 'select': tick(-30), 'tick': tick(-36), 'open': surface(520, -29), 'close': surface(440, -31),
        'confirm': pair(880, 1320, -24), 'resolve': pair(660, 990, -27, .08, .06),
        'attention': tone(1046.5, .045, -29, .18), 'blocked': tone(240, .07, -24, .3),
    }


SAME = {'tap': 'click', 'press': 'click', 'hover': 'tick', 'scrub': 'tick', 'toggle': 'select', 'in': 'open', 'out': 'close',
        'send': 'confirm', 'save': 'confirm', 'done': 'resolve', 'success': 'resolve', 'alert': 'attention', 'error': 'blocked'}
KEY_MOMENTS = {'confirm', 'resolve', 'attention', 'blocked'}
PAN = {'click': .06, 'select': .04, 'tick': .04, 'open': .08, 'close': .08, 'confirm': .1}


def put(buf, at, x, pan, wrap):
    """Mix one mono sound in. In a loop its tail continues at the start."""
    n, i = len(buf), round(at * FS)
    if not wrap:
        x = x[max(0, -i):]
        i = max(0, i)
        x = x[:max(0, n - i)]
    idx = (np.arange(len(x)) + i) % n
    for ch, side in enumerate((-1, 1)):
        np.add.at(buf[:, ch], idx, x * math.sqrt(1 + side * pan))


# --- beds

def seam(x, n, fade):
    """Fade the part after the end into the start with equal power."""
    u = np.linspace(0, 1, fade)[:, None] * math.pi / 2
    y = x[:n].copy()
    y[:fade] = x[:fade] * np.sin(u) + x[n:n + fade] * np.cos(u)
    return y


def pad(n, rng):
    """One open chord that never moves on, with a slow drift in brightness."""
    fade = min(round(1.5 * FS), n)
    t = np.arange(n + fade) / FS
    y = np.zeros((len(t), 2))
    for f, a in ((110, 1), (164.81, .7), (246.94, .45), (277.18, .35), (369.99, .22)):
        for ch, detune in enumerate((-.6, .6)):
            p = rng.uniform(0, TAU)
            y[:, ch] += a * (np.sin(TAU * (f + detune) * t + p) + .3 * np.sin(2 * TAU * (f + detune) * t + p))
    dark = low(y, 600)
    drift = .5 + .5 * np.sin(TAU * t / 9)
    return seam(dark + (y - dark) * (.5 * drift)[:, None], n, fade)


def room(n, rng):
    """Faint room tone, so silence does not sound like a fault."""
    fade = min(round(.8 * FS), n)
    return seam(low(low(rng.normal(size=(n + fade, 2)), 400, 1), 1000), n, fade)


# Each mood is four bars of (bass, chord). The tempo bends so that whole bars fill the film.
MOODS = {
    'warm': [(41, (57, 60, 64, 67)), (38, (57, 60, 65, 69)), (43, (55, 58, 62, 65)), (36, (55, 58, 64, 67))],
    'night': [(40, (55, 59, 62, 66)), (36, (55, 59, 64, 67)), (45, (55, 60, 64, 67)), (47, (54, 57, 62, 64))],
    'bright': [(43, (59, 62, 66, 69)), (40, (59, 62, 67, 69)), (36, (60, 64, 67, 71)), (38, (57, 60, 64, 66))],
}


def score(n, rng, mood, bpm, wrap):
    """Soft electric keys, a round bass and brushed noise. Written for the length of the film."""
    seconds = n / FS
    bars = max(1, round(seconds * bpm / 240))
    beat = seconds / (bars * 4)
    buf = np.zeros((n, 2))

    def hiss(t, a, b): return band(rng.normal(size=len(t)), a, b)

    def key(m, decay, v):
        t = axis(min(4, decay * 7))
        w = TAU * note(m) * t
        x = (.62 * np.sin(w + .28 * np.sin(2 * w) * np.exp(-t / .09)) + .38 * np.sin(1.0014 * w)) * env(t, .006, decay)
        x += .26 * np.sin(2.001 * w) * env(t, .004, decay * .6) + .11 * np.sin(3.007 * w) * env(t, .008, decay * .38)
        return level(x + .12 * hiss(t, 490, 3200) * env(t, .001, .018), v)

    changes = MOODS[mood]
    for bar in range(bars):
        at = bar * 4 * beat
        bass, chord = changes[bar % 4]
        for j, m in enumerate(chord):
            put(buf, at + .014 * j, key(m, .55 + .07 * j, -21 - .8 * j), (-.28, .33, -.08, .16)[j], wrap)
            t = axis(4.1 * beat)
            w = TAU * note(m) * t
            air = (np.sin(1.001 * w) + np.sin(.997 * w)) * np.sin(np.pi * t / t[-1]) ** 1.7
            put(buf, at, level(air, -34), .38 if j % 2 else -.38, wrap)
        t = axis(3.9 * beat)
        w = TAU * note(bass) * t
        put(buf, at, level((np.sin(w) + .4 * np.sin(2 * w + .25) + .12 * np.sin(3 * w)) * env(t, .03, .7), -17), 0, wrap)
        t = axis(.23)
        put(buf, at, level(np.sin(TAU * (53 * t - 1.8 * np.exp(-t / .022))) * env(t, .005, .056), -21), 0, wrap)
        put(buf, at + 2.01 * beat, level(hiss(t, 900, 5300) * env(t, .003, .024), -38), .09, wrap)
        for k in range(4):
            put(buf, at + (k + .53) * beat, level(hiss(t, 4200, 10200) * env(t, .002, .016), rng.uniform(-47, -41)), rng.uniform(-.4, .4), wrap)
        # A short answer in the upper octave, on chord tones, with one bar in four left open.
        if bar % 4 != 3:
            for beats in ((1.5, 2.75), (2.5,), (1.25, 3.0))[bar % 3]:
                m = chord[int(rng.integers(1, 4))] + (12 if rng.random() < .3 else 0)
                put(buf, at + beats * beat, key(m, rng.uniform(.4, .6), rng.uniform(-23, -20)), rng.uniform(-.2, .2), wrap)
                put(buf, at + (beats + .75) * beat, key(m, .4, -36), .45, wrap)
    print(f'score: {mood}, {60 / beat:.1f} BPM, {bars} bars')
    return buf


def song(path, offset, n, wrap, soften):
    fade = min(round(.6 * FS), n // 4) if wrap else 0
    need = n + fade
    r = sp.run(['ffmpeg', '-v', 'error', '-ss', str(offset), '-i', str(path), '-t', str(need / FS + .1), '-vn', '-ar', str(FS), '-ac', '2',
                '-f', 'f32le', '-'], stdout=sp.PIPE, check=True)
    x = np.frombuffer(r.stdout, '<f4').reshape(-1, 2).astype(float)[:need]
    if len(x) < need:
        raise SystemExit(f'The music ends too early: {need / FS:.1f} s needed after {offset} s, {len(x) / FS:.1f} s found.')
    if soften:
        # Drums compete with clicks. Turn down what is sudden, keep what is sustained.
        _, _, s = sg.stft(x, fs=FS, nperseg=2048, noverlap=1792, axis=0)
        m = np.sqrt((np.abs(s) ** 2).mean(axis=1))
        held, sudden = median_filter(m, (1, 23)), median_filter(m, (17, 1))
        mask = (1.3 * sudden) ** 2 / ((held + 1e-7) ** 2 + (1.3 * sudden) ** 2)
        x = sg.istft(s * (1 - .78 * mask)[:, None, :], fs=FS, nperseg=2048, noverlap=1792, time_axis=-1, freq_axis=0)[1][:, :need].T
        x = low(x, 8300)
    return seam(x, n, fade) if wrap else x


def duck(n, times, amount, wrap):
    """Lower the music a little around each action."""
    a = np.arange(n) / FS
    cut = np.zeros(n)
    for t in times:
        for u in ((t, t - n / FS, t + n / FS) if wrap else (t,)):
            cut = np.maximum(cut, amount * np.exp(-((a - u) / np.where(a < u, .1, .25)) ** 2))
    return db(-cut)[:, None]


# --- input, levels, output

def read_sheet(path, seconds):
    data = json.loads(path.read_text(encoding='utf-8'))
    cues, loop = (data, False) if isinstance(data, list) else (data.get('cues', []), bool(data.get('loop')))
    for i, c in enumerate(cues):
        t = c.get('time')
        if not isinstance(t, (int, float)) or not 0 <= t < seconds or not isinstance(c.get('type'), str):
            raise SystemExit(f'Cue {i} needs a type and a time inside the film: {c}')
        if not -1 <= c.get('pan', 0) <= 1 or not -60 <= c.get('gain_db', 0) <= 20:
            raise SystemExit(f'Cue {i}: pan is -1 to 1, gain_db is -60 to 20')
    return cues, loop


def read_samples(folder):
    found = {}
    for f in sorted(x for x in folder.iterdir() if x.suffix.lower() in ('.wav', '.ogg', '.mp3', '.flac')):
        r = sp.run(['ffmpeg', '-v', 'error', '-i', str(f), '-ar', str(FS), '-ac', '1', '-f', 'f32le', '-'], stdout=sp.PIPE, check=True)
        x = np.frombuffer(r.stdout, '<f4').astype(float)
        loud = np.flatnonzero(np.abs(x) > .05 * (np.abs(x).max() + 1e-12))
        if len(loud):  # start on the first audible moment, so the sound lands on the action
            found[f.stem] = x[max(0, loud[0] - round(.002 * FS)):]
    return found


def measure(path):
    r = sp.run(['ffmpeg', '-hide_banner', '-nostats', '-i', str(path), '-map', '0:a:0', '-af', 'ebur128=peak=true', '-f', 'null', '-'],
               stderr=sp.PIPE, text=True, check=True)
    tail = r.stderr.rsplit('Summary:', 1)[-1]
    return tuple(float(re.search(k + r':\s+(-?[\d.]+|-?inf)', tail)[1]) for k in ('I', 'Peak'))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('video', type=Path)
    p.add_argument('cues', type=Path)
    p.add_argument('output', type=Path)
    p.add_argument('--mix', choices=('native', 'ambient', 'minimal', 'score'), default='native')
    p.add_argument('--mood', choices=sorted(MOODS), default='warm', help='for --mix score')
    p.add_argument('--bpm', type=float, default=92, help='about this tempo, for --mix score')
    p.add_argument('--music', type=Path, help='a track you may use, instead of a generated bed')
    p.add_argument('--offset', type=float, default=0, help='where to start in the track, in seconds')
    p.add_argument('--credit', help='saved beside the film as <film>.credits.txt')
    p.add_argument('--keep-drums', action='store_true', help='leave the percussion of the track as it is')
    p.add_argument('--bed-db', type=float, help='music level against the UI sounds (default -12 score, -16 track, -19 pad)')
    p.add_argument('--samples', type=Path, help='folder of WAV, OGG, MP3 or FLAC files named after cue types')
    p.add_argument('--lufs', type=float, help='target level (default -18, or -15 with --loud)')
    p.add_argument('--loud', action='store_true', help='reach the target with a limiter, for phones and social feeds')
    p.add_argument('--seed', type=int, default=1207)
    a = p.parse_args()
    if a.output.exists() or a.output.suffix.lower() != '.mp4':
        p.error('Choose a new .mp4 name for the output')
    if a.music and a.mix != 'native':
        p.error('Use --music or --mix, not both')
    if not 40 <= a.bpm <= 200:
        p.error('--bpm is 40 to 200')
    streams = json.loads(sp.check_output(['ffprobe', '-v', 'error', '-show_entries', 'stream=codec_type,duration', '-of', 'json', str(a.video)]))['streams']
    if [s['codec_type'] for s in streams] != ['video']:
        p.error('The input must be a silent film with one video stream')
    seconds = float(streams[0]['duration'])
    cues, loop = read_sheet(a.cues, seconds)
    rng = np.random.default_rng(a.seed)
    n = round(seconds * FS)
    built_in, samples = voices(rng), read_samples(a.samples) if a.samples else {}

    ui, times, unknown = np.zeros((n, 2)), [], set()
    for c in cues:
        kind = c.get('voice', c['type'])
        base = SAME.get(kind, kind)
        if a.mix == 'minimal' and base not in KEY_MOMENTS:
            continue
        x = samples.get(kind, samples.get(base))
        if x is not None:
            x = level(x, 20 * math.log10(np.abs(built_in.get(base, built_in['click'])).max()))
        elif base in built_in:
            x = built_in[base]
        else:
            unknown.add(kind)
            continue
        at = c['time'] + c.get('offset', 0)
        put(ui, at, x * db(c.get('gain_db', 0)), c.get('pan', PAN.get(base, 0)), loop)
        times.append(at)
    if unknown:
        print('No sound for: ' + ', '.join(sorted(unknown)) + '. Known: ' + ', '.join(sorted([*built_in, *SAME])), file=sys.stderr)
    # Measured on the audible part only: a film with three clicks is mostly silence.
    heard = ui[np.abs(ui).max(axis=1) > 1e-4]
    reference = rms(heard) if len(heard) else db(-34)

    bed, default = None, 0
    if a.music:
        bed, default = song(a.music, a.offset, n, loop, not a.keep_drums), -16
    elif a.mix == 'score':
        bed, default = score(n, rng, a.mood, a.bpm, loop), -12
    elif a.mix == 'ambient':
        bed, default = pad(n, rng), -19
    elif a.mix == 'minimal':
        bed, default = room(n, rng), -30
    out = ui
    if bed is not None:
        bed = bed / rms(bed) * reference * db(default if a.bed_db is None else a.bed_db)
        if a.music or a.mix == 'score':
            bed *= duck(n, times, 2.4, loop)
        if not loop:
            t = np.arange(n) / FS
            bed *= (np.clip(t / min(.7, seconds / 4), 0, 1) * np.clip((seconds - t) / min(1.7, seconds / 3), 0, 1))[:, None]
        out = ui + bed
    peak = np.abs(out).max()
    if peak < 1e-7:
        raise SystemExit('Nothing to hear. Check the cue types and times.')

    with tempfile.TemporaryDirectory() as d:
        wav = Path(d) / 'mix.wav'
        wavfile.write(wav, FS, (out / peak * .5).astype(np.float32))
        loud, top = measure(wav)
        target = a.lufs if a.lufs is not None else -15 if a.loud else -18
        g, limit = target - loud if math.isfinite(loud) else 0, ''
        if a.loud:
            # The limiter takes some level away, so measure once and make up for it.
            limit = f',alimiter=limit={db(-2.5):.4f}:attack=1.5:release=60:level=false'
            for _ in range(2):
                trial = Path(d) / 'trial.wav'
                sp.run(['ffmpeg', '-v', 'error', '-y', '-i', str(wav), '-af', f'volume={g}dB{limit}', '-c:a', 'pcm_f32le', str(trial)], check=True)
                g += min(6, target - measure(trial)[0])
        else:
            # One constant gain, no limiter: quiet films stay quiet and clicks keep their shape.
            g = min(g, -1.6 - top)
        sp.run(['ffmpeg', '-v', 'error', '-n', '-i', str(a.video), '-i', str(wav), '-map', '0:v:0', '-map', '1:a:0', '-c:v', 'copy',
                '-af', f'volume={g}dB{limit},aresample={FS}', '-c:a', 'aac', '-b:a', '256k', '-ar', str(FS), '-movflags', '+faststart', str(a.output)], check=True)
    loud, top = measure(a.output)
    print(f'{len(times)} sounds on {len(cues)} cues · {loud:.1f} LUFS · peak {top:.1f} dBTP · {a.output}')
    if a.credit:
        a.output.with_suffix('.credits.txt').write_text(a.credit + '\n', encoding='utf-8')
    elif a.music:
        print('No --credit given. Write down the title, artist, licence and link of the track before you publish.', file=sys.stderr)


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, sp.CalledProcessError) as e:
        sys.exit(f'Sound failed: {e}')
