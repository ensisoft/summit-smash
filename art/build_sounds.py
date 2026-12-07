#!/usr/bin/env python3
"""Synthesizes the placeholder sound effects and music of the game (numpy + ffmpeg, the synth helpers are in build_stingers.py) and the audio graphs for them.
They're a starting point: replace the files (same names) with real sounds later and the graphs keep working.

  hit_ground      a ball lands on the terrain or the meadow            tile_collapse   a tile falls down (rubble)
  fx_collapse     hit effect stinger: collapse                          fx_combo        ... combo
  fx_cannon       ... cannon                                            fx_king         ... king
  king_death      the king dies (a sad trombone)
  income          the taxes come in (coins)                             strike_start    a strike starts (murmur and a sting)
  revolt_start    a revolt starts (a roar and drums)                    crowd_control   the police whistle
  office_open     the Office slides in                                  office_close    ... out
  click           a button is pressed                                   hover           the pointer is on a button
  buy_coin        something is bought                                   buy_repair      the castle is repaired (hammer)
  buy_cannon      a new cannon (clank and chain)                        buy_powder      gunpowder (pouring)
  buy_balls       cannon balls (clinking)                               denied          you can't do that
  spin_tick       the tax spin box                                      turn_change     the turn goes to the other side
  no_ammo         a dry click                                           victory         the game is won
  defeat          the game is lost                                      music_game      the music of the game (a loop)
  music_menu      the music of the menu (a loop)
  cannon_fire     a cannon fires                                        cannon_hit      a ball hits a cannon (clang and crunch)
  cannon_hit_wall a ball hits the wall of a castle (stone)
  rumble          the mountain crumbles (a landslide: a deep rumble with rolling rocks)
  nuke_whistle    the nuclear bomb falls        nuke_blast  the nuclear explosion        tv_static  the noise of a TV that lost its signal (a loop)

The audio graphs have the name of the file (a FileSource with all the arguments: a graph without type and loops crashes the audio thread). The
music graphs loop. The graphs cannon_fire and cannon_hit_wall keep the ids of the graphs that the editor made for the first sounds (downloaded files, since
deleted) so that nothing that refers to them changes.

usage: build_sounds.py <baller-dir> <out-json>
"""
import sys, os, json, subprocess, wave
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_stingers as st
from build_stingers import SR, Mix, adsr, lowpass, brass, pluck, kick, snare, hat, gong, hiss, midi

rng = st.rng

def tone(freq, dur, decay=8.0, partials=((1.0, 1.0),), attack=0.002):
    n = int(dur * SR); t = np.arange(n) / SR
    sig = sum(a * np.sin(2 * np.pi * freq * r * t) for r, a in partials)
    return sig * np.exp(-t * decay) * np.minimum(1.0, t / attack) * 0.4

def noise(dur, decay=10.0, highpass=False):
    n = int(dur * SR); t = np.arange(n) / SR
    x = rng.uniform(-1, 1, n)
    if highpass: x = np.diff(x, prepend=0.0)
    return x * np.exp(-t * decay)

def band(x, lo, hi):
    return lowpass(x, hi) - lowpass(x, lo)

def sweep_noise(dur, f0, f1):
    """Noise through a low pass whose cutoff moves from f0 to f1 (a whoosh)."""
    n = int(dur * SR); x = rng.uniform(-1, 1, n); cut = np.geomspace(f0, f1, n)
    a = 1.0 - np.exp(-2.0 * np.pi * cut / SR); y = np.empty(n); acc = 0.0
    for i in range(n):
        acc += a[i] * (x[i] - acc); y[i] = acc
    t = np.arange(n) / SR
    return y * np.sin(np.pi * t / dur) ** 1.5 * 1.8

def render(mix, name, out_dir, wet=0.0, fade=0.04, peak=0.7):
    sig = mix.buf
    if wet > 0:
        sig = np.stack([st.reverb(sig[:, 0], wet), st.reverb(sig[:, 1], wet)], axis=1)
    n = min(len(sig), int(fade * SR))
    if n > 0: sig[-n:] *= np.linspace(1, 0, n)[:, None]
    sig = sig / max(1e-6, np.abs(sig).max()) * peak
    wav = os.path.join(out_dir, name + '.wav')
    with wave.open(wav, 'wb') as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.clip(sig, -1, 1) * 32767).astype('<i2').tobytes())
    ogg = os.path.join(out_dir, name + '.ogg')
    subprocess.run(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', '-i', wav, '-map_metadata', '-1', '-ar', '44100', '-c:a', 'libvorbis', '-q:a', '5', ogg], check=True)
    os.remove(wav)

SOUNDS = {}
def sound(fn):
    SOUNDS[fn.__name__] = fn
    return fn

@sound
def hit_ground(o):
    m = Mix(0.7)
    n = int(0.4 * SR); t = np.arange(n) / SR
    m.add(np.sin(2 * np.pi * np.cumsum(40 + 60 * np.exp(-t * 30)) / SR) * np.exp(-t * 9) * 0.9, 0.0)
    m.add(lowpass(noise(0.5, 9.0), 700) * 2.2, 0.0)
    for k in range(5): m.add(noise(0.04, 80.0, True) * 0.35, 0.05 + k * 0.045 + rng.uniform(0, 0.02), pan=rng.uniform(-0.5, 0.5))
    return render(m, 'hit_ground', o)

@sound
def tile_collapse(o):
    m = Mix(1.6)
    m.add(lowpass(noise(1.4, 3.0), 260) * 2.6, 0.0)
    t = 0.0
    for k in range(34):
        m.add(band(noise(0.06, 55.0), 700, 3500) * 2.0, t, pan=rng.uniform(-0.6, 0.6), gain=rng.uniform(0.4, 1.0) * (1.0 - t / 1.6))
        t += rng.uniform(0.01, 0.045) * (1 + t * 1.5)
    return render(m, 'tile_collapse', o, wet=0.15)

@sound
def rumble(o):
    """The mountain crumbles: a deep rumble that swells, shakes (a slow tremolo) and dies down, with rocks rolling down in it and a few heavy thuds."""
    dur = 2.8
    m = Mix(dur + 0.4)
    n = int(dur * SR); t = np.arange(n) / SR
    env = np.minimum(1.0, t / 0.35) * np.exp(-np.maximum(0.0, t - 1.5) * 1.6)               # swells in, holds, dies down
    shake = 0.72 + 0.28 * np.sin(2 * np.pi * 9.0 * t + 0.6 * np.sin(2 * np.pi * 1.3 * t))     # the shaking
    body = lowpass(noise(dur, 0.0), 110) * 4.2 + np.sin(2 * np.pi * (36 + 5 * np.sin(2 * np.pi * 0.7 * t)) * t) * 0.9
    m.add(body * env * shake, 0.0)
    m.add(lowpass(noise(dur, 0.0), 420) * 1.6 * env * shake, 0.0)
    tt = 0.15
    while tt < 2.3:                                                                          # the rocks rolling down
        m.add(band(noise(0.07, 45.0), 500, 3000) * 1.6, tt, pan=rng.uniform(-0.7, 0.7), gain=rng.uniform(0.3, 1.0) * np.exp(-max(0.0, tt - 1.3) * 1.5))
        tt += rng.uniform(0.012, 0.06)
    for when in (0.05, 0.62, 1.15):                                                          # the heavy thuds
        k = int(0.45 * SR); kt = np.arange(k) / SR
        m.add(np.sin(2 * np.pi * np.cumsum(55 + 70 * np.exp(-kt * 14)) / SR) * np.exp(-kt * 6.0) * 1.1, when)
    return render(m, 'rumble', o, wet=0.2, fade=0.3)

@sound
def nuke_whistle(o):
    """The nuclear bomb falls: a whistle that gets shriller and louder as it comes down, with a rushing of air."""
    dur = 1.5
    m = Mix(dur + 0.2)
    n = int(dur * SR); t = np.arange(n) / SR
    f = 700.0 + 1900.0 * (t / dur) ** 1.6                                                     # the pitch rises
    whistle = np.sin(2 * np.pi * np.cumsum(f) / SR) * 0.5 + np.sin(2 * np.pi * np.cumsum(f * 1.5) / SR) * 0.18
    env = (t / dur) ** 1.4 * np.minimum(1.0, (dur - t) / 0.03)
    m.add(whistle * env * 0.8, 0.0)
    m.add(sweep_noise(dur, 400, 5000) * 0.7 * env, 0.0)
    return render(m, 'nuke_whistle', o, fade=0.02)

@sound
def nuke_blast(o):
    """The nuclear explosion: a huge boom with a crack, a deep rumble that rolls on for seconds and a long tail."""
    dur = 6.0
    m = Mix(dur + 0.6)
    n = int(dur * SR); t = np.arange(n) / SR
    m.add(np.sin(2 * np.pi * np.cumsum(90.0 * np.exp(-t * 0.9) + 22.0) / SR) * np.exp(-t * 0.55) * 1.6, 0.0)           # the sub boom
    m.add(lowpass(noise(dur, 0.45), 160) * 4.0, 0.0)                                                                 # the rumble
    m.add(lowpass(noise(2.5, 1.4), 900) * 2.6, 0.0)                                                                  # the roar
    m.add(noise(0.5, 14.0) * 1.6, 0.0)                                                                               # the crack
    tt = 0.3
    while tt < 4.5:                                                                                                  # debris falling
        m.add(band(noise(0.08, 45.0), 400, 3000) * 1.4, tt, pan=rng.uniform(-0.8, 0.8), gain=rng.uniform(0.2, 0.8) * np.exp(-tt * 0.5))
        tt += rng.uniform(0.02, 0.12)
    return render(m, 'nuke_blast', o, wet=0.35, fade=0.6, peak=0.9)

@sound
def tv_static(o):
    """The noise of a TV broadcast that has been cut off: hiss with a little hum. It loops (one second)."""
    dur = 1.0
    m = Mix(dur)
    n = int(dur * SR); t = np.arange(n) / SR
    hiss = rng.uniform(-1, 1, n) * 0.55 + band(rng.uniform(-1, 1, n), 2000, 7000) * 0.5
    hum = np.sin(2 * np.pi * 50.0 * t) * 0.05 + np.sin(2 * np.pi * 15734.0 * t) * 0.025   # the mains hum and the line frequency of a TV
    m.add(hiss + hum, 0.0)
    return render(m, 'tv_static', o, fade=0.0, peak=0.5)

def _sting(o, name, notes, length, extra=None, peak=0.7):
    m = Mix(length + 0.6)
    for i, (n, start, dur) in enumerate(notes):
        for k in (0, 7, 12):
            m.add(brass(midi(n + k), dur), start, gain=0.8 if k == 0 else 0.4)
    if extra: extra(m)
    return render(m, name, o, wet=0.2, fade=0.2, peak=peak)

@sound
def fx_collapse(o):
    return _sting(o, 'fx_collapse', [(67, 0.0, 0.14), (72, 0.14, 0.3)], 0.5, lambda m: m.add(snare(), 0.14, gain=0.6))

@sound
def fx_combo(o):
    def extra(m):
        m.add(hat(0.25), 0.4, gain=1.2)
        for k in range(3): m.add(snare(), k * 0.12, gain=0.5)
    return _sting(o, 'fx_combo', [(60, 0.0, 0.12), (64, 0.12, 0.12), (67, 0.24, 0.12), (72, 0.36, 0.5)], 0.9, extra)

@sound
def fx_cannon(o):
    def extra(m):
        m.add(kick(0.5), 0.0, gain=1.3); m.add(noise(0.4, 7.0) * 0.5, 0.0)
    return _sting(o, 'fx_cannon', [(55, 0.0, 0.5), (67, 0.05, 0.4)], 1.0, extra)

@sound
def fx_king(o):
    m = Mix(3.2)
    for n in (43, 50, 55, 58, 61):
        m.add(brass(midi(n), 2.4, vib=0.006), 0.15, gain=0.7)
    for k in range(10): m.add(kick(0.3), 0.0 + k * 0.045, gain=0.5 + k * 0.05)
    m.add(gong(), 0.1, gain=1.0)
    m.add(kick(0.6), 0.55, gain=1.3)
    return render(m, 'fx_king', o, wet=0.3, fade=0.6)

@sound
def king_death(o):
    m = Mix(3.2)
    for i, (n, s, d) in enumerate([(58, 0.0, 0.45), (57, 0.5, 0.45), (56, 1.0, 0.45), (55, 1.5, 1.2)]):
        sig = brass(midi(n), d, vib=0.012 if i == 3 else 0.004)
        if i == 3:                                            # the last note slides down
            nn = len(sig); t = np.arange(nn) / SR
            f = midi(n) * (1 - 0.12 * (t / d) ** 2)
            ph = 2 * np.pi * np.cumsum(f) / SR
            sig = sum(np.sin(k * ph) / k ** 0.75 for k in range(1, 12)) * adsr(nn, 0.02, 0.1, 0.7, 0.4) * 0.22
        m.add(sig, s, gain=1.0)
    return render(m, 'king_death', o, wet=0.25, fade=0.5)

@sound
def income(o):
    m = Mix(1.0)
    for i, f in enumerate((1318.5, 1568.0, 2093.0)):
        m.add(tone(f, 0.5, 7.0, ((1.0, 1.0), (2.0, 0.35), (3.01, 0.15))), i * 0.07, pan=(-0.2, 0.0, 0.2)[i])
    return render(m, 'income', o, wet=0.12, fade=0.2)

@sound
def strike_start(o):
    m = Mix(2.0)
    n = int(1.3 * SR); t = np.arange(n) / SR
    x = band(rng.uniform(-1, 1, n), 250, 1800)
    mod = 0.55 + 0.45 * np.sin(2 * np.pi * 3.1 * t) * np.sin(2 * np.pi * 1.3 * t + 1.0)
    m.add(x * mod * np.minimum(1.0, t * 3) * 2.2, 0.0)
    for k in range(3): m.add(tone(740 + 90 * k, 0.4, 14.0, ((1.0, 1.0), (2.76, 0.5))), 0.5 + k * 0.28, gain=0.9)     # a banging pot
    m.add(brass(midi(62), 0.5), 1.2, gain=0.8); m.add(brass(midi(61), 0.6), 1.5, gain=0.8)
    return render(m, 'strike_start', o, wet=0.2, fade=0.3)

@sound
def revolt_start(o):
    m = Mix(2.4)
    n = int(1.8 * SR); t = np.arange(n) / SR
    growl = band(rng.uniform(-1, 1, n), 120, 1400) * (0.6 + 0.4 * np.sin(2 * np.pi * 24 * t))
    m.add(growl * np.minimum(1.0, t * 1.5) * np.exp(-np.maximum(0, t - 1.2) * 5) * 2.8, 0.0)
    for k in range(8): m.add(kick(0.3), 0.2 + k * 0.2, gain=0.9)
    for k in (1, 3, 5, 7): m.add(snare(), 0.2 + k * 0.2, gain=0.8)
    m.add(brass(midi(38), 1.2), 1.2, gain=0.9); m.add(brass(midi(44), 1.2), 1.2, gain=0.8)    # a dissonant sting
    return render(m, 'revolt_start', o, wet=0.25, fade=0.5)

@sound
def crowd_control(o):
    m = Mix(1.4)
    for s, d in ((0.0, 0.32), (0.45, 0.55)):
        n = int(d * SR); t = np.arange(n) / SR
        trill = np.sin(2 * np.pi * (2900 + 120 * np.sin(2 * np.pi * 38 * t)) * t) * (0.6 + 0.4 * np.sign(np.sin(2 * np.pi * 38 * t)))
        m.add((trill + noise(d, 0.0, True) * 0.12) * adsr(n, 0.01, 0.02, 0.9, 0.05) * 0.5, s)
    return render(m, 'crowd_control', o, wet=0.12, fade=0.2)

@sound
def office_open(o):
    m = Mix(0.6)
    m.add(sweep_noise(0.4, 300, 3500), 0.0)
    m.add(tone(660, 0.2, 18.0), 0.38, gain=0.5)
    return render(m, 'office_open', o, fade=0.1, peak=0.55)

@sound
def office_close(o):
    m = Mix(0.5)
    m.add(sweep_noise(0.3, 3000, 250), 0.0)
    m.add(tone(440, 0.15, 25.0), 0.28, gain=0.5)
    return render(m, 'office_close', o, fade=0.1, peak=0.5)

@sound
def click(o):
    m = Mix(0.1); m.add(tone(1900, 0.05, 90.0), 0.0); m.add(noise(0.02, 120.0, True) * 0.4, 0.0)
    return render(m, 'click', o, fade=0.01, peak=0.5)

@sound
def hover(o):
    m = Mix(0.07); m.add(tone(2600, 0.04, 110.0), 0.0)
    return render(m, 'hover', o, fade=0.01, peak=0.3)

@sound
def buy_coin(o):
    m = Mix(0.9)
    for k in range(5):
        f = rng.uniform(2400, 4400)
        m.add(tone(f, 0.35, 12.0, ((1.0, 1.0), (2.32, 0.4), (4.1, 0.2))), k * 0.07 + rng.uniform(0, 0.02), pan=rng.uniform(-0.4, 0.4))
    return render(m, 'buy_coin', o, wet=0.1, fade=0.2)

@sound
def buy_repair(o):
    m = Mix(1.2)
    for k in range(3):
        m.add(noise(0.05, 60.0) * 0.8, k * 0.22)
        m.add(tone(880 + 40 * k, 0.5, 9.0, ((1.0, 1.0), (2.4, 0.6), (3.9, 0.4), (5.4, 0.2))), k * 0.22, gain=0.9)
    return render(m, 'buy_repair', o, wet=0.12, fade=0.25)

@sound
def buy_cannon(o):
    m = Mix(1.3)
    m.add(tone(130, 0.5, 9.0, ((1.0, 1.0), (2.1, 0.5), (3.3, 0.3))), 0.0, gain=1.2)
    m.add(noise(0.08, 40.0) * 0.7, 0.0)
    for k in range(14): m.add(tone(rng.uniform(1500, 3200), 0.06, 70.0), 0.3 + k * 0.035 + rng.uniform(0, 0.015), pan=rng.uniform(-0.5, 0.5), gain=0.5)   # chain
    m.add(tone(1568, 0.5, 8.0, ((1.0, 1.0), (2.0, 0.3))), 0.85, gain=0.6)
    return render(m, 'buy_cannon', o, wet=0.15, fade=0.3)

@sound
def buy_powder(o):
    m = Mix(1.0)
    n = int(0.8 * SR); t = np.arange(n) / SR
    m.add(band(rng.uniform(-1, 1, n), 400, 3500) * np.sin(np.pi * t / 0.8) ** 0.8 * 1.8, 0.0)
    return render(m, 'buy_powder', o, fade=0.1, peak=0.55)

@sound
def buy_balls(o):
    m = Mix(1.0)
    t = 0.0; gap = 0.16
    for k in range(7):
        m.add(tone(rng.uniform(2000, 3200), 0.2, 28.0, ((1.0, 1.0), (2.7, 0.3))), t, pan=rng.uniform(-0.3, 0.3), gain=1.0 - k * 0.1)
        t += gap; gap *= 0.78
    return render(m, 'buy_balls', o, wet=0.08, fade=0.15, peak=0.6)

@sound
def denied(o):
    m = Mix(0.5)
    for s, f in ((0.0, 130), (0.17, 98)):
        n = int(0.14 * SR); t = np.arange(n) / SR
        m.add(np.sign(np.sin(2 * np.pi * f * t)) * adsr(n, 0.005, 0.02, 0.9, 0.03) * 0.3, s)
    return render(m, 'denied', o, fade=0.05, peak=0.5)

@sound
def spin_tick(o):
    m = Mix(0.06); m.add(tone(1300, 0.03, 130.0), 0.0)
    return render(m, 'spin_tick', o, fade=0.01, peak=0.35)

@sound
def turn_change(o):
    m = Mix(1.0)
    m.add(tone(784, 0.6, 5.0, ((1.0, 1.0), (2.0, 0.4), (2.99, 0.2))), 0.0)
    m.add(tone(1046.5, 0.8, 4.5, ((1.0, 1.0), (2.0, 0.4), (2.99, 0.2))), 0.18)
    return render(m, 'turn_change', o, wet=0.15, fade=0.3, peak=0.55)

@sound
def dud(o):
    """The cannon doesn't fire: a short sputtering fizzle (the fuse burns out) and a dull thunk."""
    m = Mix(0.8)
    fizz = sweep_noise(0.34, 5200.0, 700.0) * 0.55
    n = len(fizz); t = np.arange(n) / SR
    fizz = fizz * (0.55 + 0.45 * np.sign(np.sin(2 * np.pi * 23.0 * t)))        # sputtering: the fizzle stutters
    m.add(fizz, 0.0)
    m.add(noise(0.012, 200.0, True) * 0.6, 0.30)                                  # the last spark
    m.add(tone(78, 0.28, 20.0, ((1.0, 1.0), (2.0, 0.3))), 0.36, gain=1.0)        # the dull thunk
    m.add(noise(0.05, 60.0) * 0.35, 0.36)
    return render(m, 'dud', o, fade=0.12, peak=0.6)

@sound
def no_ammo(o):
    m = Mix(0.4)
    for s in (0.0, 0.14):
        m.add(noise(0.03, 120.0, True) * 0.8, s); m.add(tone(240, 0.06, 60.0), s, gain=0.7)
    return render(m, 'no_ammo', o, fade=0.1, peak=0.5)

def fanfare(o, name, notes, chord, length):
    m = Mix(length + 0.8)
    for n, s, d in notes:
        m.add(brass(midi(n), d), s, gain=1.0); m.add(brass(midi(n - 12), d, bright=0.8), s, gain=0.6)
    for n in chord:
        m.add(brass(midi(n), length - notes[-1][1] + 0.4), notes[-1][1], gain=0.7)
    return m

@sound
def victory(o):
    m = fanfare(o, 'victory', [(60, 0.0, 0.3), (64, 0.35, 0.3), (67, 0.7, 0.3), (72, 1.05, 0.6), (67, 1.7, 0.25), (72, 2.0, 1.4)], (60, 64, 67, 72, 76), 3.4)
    for k in range(8): m.add(snare(), 1.7 + k * 0.045, gain=0.4)
    m.add(kick(0.6), 2.0, gain=1.2)
    return render(m, 'victory', o, wet=0.25, fade=0.8)

@sound
def defeat(o):
    m = fanfare(o, 'defeat', [(57, 0.0, 0.5), (55, 0.6, 0.5), (53, 1.2, 0.5), (52, 1.8, 1.6)], (45, 48, 52), 3.4)
    m.add(gong(), 1.8, gain=0.8)
    return render(m, 'defeat', o, wet=0.3, fade=0.9)

def music(o, name, bpm, chords, melody_steps, drums, peak=0.45, wet=0.0):
    """A loop: for every bar a chord (bass note, arpeggio notes), the plucks and the drums. No reverb tail and no fade: it has to loop."""
    beat = 60.0 / bpm; bar = beat * 4
    m = Mix(bar * len(chords))
    for b, (bass, arp) in enumerate(chords):
        t0 = b * bar
        for k in (0, 2):
            m.add(pluck(midi(bass), beat * 1.9, damping=0.9985, bright=0.4), t0 + k * beat, gain=1.0)
        for i in range(8):
            n = arp[(i * melody_steps) % len(arp)]
            m.add(pluck(midi(n), beat * 0.9, damping=0.996, bright=0.7), t0 + i * beat * 0.5, pan=0.25 * (1 if i % 2 else -1), gain=0.55)
        if drums:
            for k in (0, 2): m.add(kick(0.25), t0 + k * beat, gain=0.8)
            for k in (1, 3): m.add(snare(0.15), t0 + k * beat, gain=0.35)
            for i in range(8): m.add(hat(0.04), t0 + i * beat * 0.5, pan=0.3, gain=0.5)
    m.buf = m.buf[:int(bar * len(chords) * SR)]
    return render(m, name, o, wet=wet, fade=0.01, peak=peak)

@sound
def music_game(o):
    # A minor, F, C, G (two bars each): a steady march with a plucked arpeggio
    return music(o, 'music_game', 100, [(45, (57, 60, 64, 69)), (45, (57, 60, 64, 69)), (41, (53, 57, 60, 65)), (41, (53, 57, 60, 65)),
                                        (48, (55, 60, 64, 67)), (48, (55, 60, 64, 67)), (43, (55, 59, 62, 67)), (43, (55, 59, 62, 67))], 1, True)

@sound
def music_menu(o):
    # a slower, calmer loop in D major: no drums
    return music(o, 'music_menu', 72, [(38, (62, 66, 69, 74)), (43, (62, 67, 71, 74)), (47, (66, 69, 74, 78)), (45, (64, 69, 73, 76))], 1, False, peak=0.4)

@sound
def ball_whoosh(o):
    """The cannon ball in flight (played when the ball is born, killed when it lands: the flights are 1.5 - 3.5 s, the sound is 4 s and fades out): a swoosh at the
    launch (the air torn open: a band of noise that opens up from dark to bright and closes again) and then the airy hiss of a fast ball with a faint whistle under it
    and a slow breathing of the volume."""
    length = 4.0
    m = Mix(length)
    n = int(length * SR); t = np.arange(n) / SR
    # the launch: noise through a low pass that opens from 300 Hz to 3.2 kHz and back down, in about 0.9 s
    dur = 0.9; nl = int(dur * SR); tl = np.arange(nl) / SR
    x = rng.uniform(-1, 1, nl)
    cut = np.exp(np.interp(tl, [0.0, 0.28, dur], np.log([300.0, 3200.0, 700.0])))
    a_ = 1.0 - np.exp(-2.0 * np.pi * cut / SR); y = np.empty(nl); acc = 0.0
    for i in range(nl):
        acc += a_[i] * (x[i] - acc); y[i] = acc
    swoosh = y * np.minimum(1.0, tl / 0.06) * np.exp(-((tl - 0.3) / 0.38) ** 2) * 2.4
    m.add(swoosh, 0.0, gain=1.0)
    # the air: band limited noise, a soft attack, a slow wobble and a long fade
    air = band(rng.uniform(-1, 1, n), 650.0, 2600.0)
    wobble = 0.75 + 0.25 * np.sin(2 * np.pi * 0.65 * t + 1.1) + 0.1 * np.sin(2 * np.pi * 1.7 * t)
    env = np.minimum(1.0, t / 0.35) * (0.55 * np.exp(-t * 0.18) + 0.2) * np.minimum(1.0, (length - t) / 0.7)
    m.add(air * wobble * env * 2.6, 0.0, gain=1.0)
    # a very faint whistle that falls a little while the ball flies
    freq = 1250.0 - 220.0 * np.minimum(1.0, t / 3.0)
    whistle = np.sin(2 * np.pi * np.cumsum(freq) / SR) * np.minimum(1.0, t / 0.5) * np.minimum(1.0, (length - t) / 0.7) * (0.5 + 0.5 * np.sin(2 * np.pi * 0.45 * t))
    m.add(whistle * 0.07, 0.0, gain=1.0)
    return render(m, 'ball_whoosh', o, fade=0.5, peak=0.5)

@sound
def cannon_fire(o):
    m = Mix(2.0)
    n = int(0.9 * SR); t = np.arange(n) / SR
    m.add(np.sin(2 * np.pi * np.cumsum(32 + 85 * np.exp(-t * 14)) / SR) * np.exp(-t * 4.5) * 1.1, 0.0)          # the boom
    m.add(lowpass(noise(1.2, 3.5), 900) * 2.6, 0.0)                                                          # the blast
    m.add(noise(0.12, 30.0, True) * 0.9, 0.0)                                                                # the crack
    m.add(lowpass(noise(1.6, 1.8), 160) * 1.5, 0.15)                                                         # the rumble that follows
    return render(m, 'cannon_fire', o, wet=0.25, fade=0.4)

@sound
def cannon_hit(o):
    m = Mix(1.4)
    m.add(kick(0.4), 0.0, gain=0.9)
    m.add(noise(0.25, 14.0) * 0.8, 0.0)                                                                      # the crunch of the wood
    for k, f in enumerate((310, 470, 690)):                                                                  # the clang of the iron
        m.add(tone(f, 0.9, 5.0 + k * 2.0, ((1.0, 1.0), (2.45, 0.6), (3.8, 0.35), (5.6, 0.2))), 0.0, gain=0.8)
    for k in range(6): m.add(noise(0.05, 60.0) * 0.5, 0.08 + k * 0.05 + rng.uniform(0, 0.03), pan=rng.uniform(-0.5, 0.5))      # the splinters
    return render(m, 'cannon_hit', o, wet=0.2, fade=0.3)

@sound
def cannon_hit_wall(o):
    m = Mix(1.2)
    n = int(0.4 * SR); t = np.arange(n) / SR
    m.add(np.sin(2 * np.pi * np.cumsum(60 + 70 * np.exp(-t * 35)) / SR) * np.exp(-t * 10) * 1.1, 0.0)           # the thud
    m.add(band(noise(0.3, 22.0), 600, 3500) * 2.2, 0.0)                                                      # the crack of the stone
    for k in range(9):                                                                                       # the chips that fly off
        m.add(band(noise(0.05, 70.0), 900, 4500) * 1.6, 0.04 + k * 0.05 + rng.uniform(0, 0.03), pan=rng.uniform(-0.6, 0.6), gain=1.0 - k * 0.08)
    return render(m, 'cannon_hit_wall', o, wet=0.15, fade=0.25)

LOOPING = ('music_game', 'music_menu', 'tv_static')
# the ids of the graphs that were there before the sounds were generated: (the graph, its FileSource)
KEEP_IDS = {'cannon_fire': ('jHHw9ya0A4', '86PS5fzfNY'), 'cannon_hit_wall': ('mdUIiaJH96', 'oaLQzwyL5o')}

def graph(name, uri, loops, caching):
    gid, elem = 'SS' + name, 'SS' + name + 'Src'
    return {'elements': [{'arg_file': uri, 'arg_file_caching': caching, 'arg_io_strategy': 'Default', 'arg_loops': loops, 'arg_pcm_caching': caching,
                          'arg_type': 'Float32', 'id': elem, 'name': name, 'type': 'FileSource'}],
            'id': gid, 'name': name, 'resource_id': gid, 'resource_name': name, 'resource_ver': 1, 'src_elem_id': elem, 'src_elem_port': 'out'}

def main(d, out):
    sounds = os.path.join(d, 'sounds')
    graphs = []
    for name, fn in SOUNDS.items():
        fn(sounds)
        looping = name in LOOPING
        g = graph(name, 'ws://sounds/%s.ogg' % name, 0 if looping else 1, looping)
        if name in KEEP_IDS:
            gid, elem = KEEP_IDS[name]
            g.update({'id': gid, 'resource_id': gid, 'src_elem_id': elem}); g['elements'][0]['id'] = elem
        graphs.append(g)
    json.dump({'audio_graphs': graphs}, open(out, 'w'), indent=1)

if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
