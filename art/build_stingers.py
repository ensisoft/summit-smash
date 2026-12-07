#!/usr/bin/env python3
"""Synthesizes the signature stingers of the four leaders (original short motifs in the style of each leader, nothing is copied from any song):

  sounds/stinger_slam.ogg    Uncle Slam      a brassy funk stab riff on a G dominant 9th over a swing beat (108 bpm)
  sounds/stinger_medved.ogg  Tsar Medved     a minor key brass march in D minor with stomping drums and a balalaika tremolo (112 bpm)
  sounds/stinger_panda.ogg   Chairman Panda  a plucked D major pentatonic line (guzheng like) after a gong
  sounds/stinger_sisu.ogg    Marshal Sisu    an original hard rock stinger: a palm muted riff in A minor, power chord stabs and a big choir chord on A major with a crash
  sounds/stinger_shah.ogg    Shah Saffron    a hammered dulcimer line on a Hijaz scale (D Eb F# G A) over a drone and a frame drum, and a meow at the end

and the audio graphs (a FileSource for each, with all the arguments) in the import JSON, named stinger_slam, stinger_medved, stinger_panda and
stinger_sisu. Everything is synthesized with numpy (additive brass, Karplus-Strong plucks, simple drums, a small reverb) and encoded with ffmpeg.

usage: build_stingers.py <baller-dir> <out-json>
"""
import sys, os, json, subprocess, wave
import numpy as np

SR = 44100
rng = np.random.default_rng(7)

def midi(n): return 440.0 * 2.0 ** ((n - 69) / 12.0)

class Mix:
    def __init__(self, seconds):
        self.buf = np.zeros((int(seconds * SR), 2))
    def add(self, sig, start, pan=0.0, gain=1.0):
        i = int(start * SR)
        n = min(len(sig), len(self.buf) - i)
        if n <= 0: return
        l, r = gain * (1.0 - max(0.0, pan)), gain * (1.0 + min(0.0, pan))
        self.buf[i:i + n, 0] += sig[:n] * l
        self.buf[i:i + n, 1] += sig[:n] * r

def adsr(n, a, d, s, r):
    env = np.ones(n)
    na, nd, nr = int(a * SR), int(d * SR), int(r * SR)
    na = max(1, min(na, n)); env[:na] = np.linspace(0, 1, na)
    nd = min(nd, n - na)
    if nd > 0: env[na:na + nd] = np.linspace(1, s, nd)
    env[na + nd:] = s
    nr = min(nr, n)
    if nr > 0: env[n - nr:] *= np.linspace(1, 0, nr)
    return env

def lowpass(x, cutoff):
    a = 1.0 - np.exp(-2.0 * np.pi * cutoff / SR)
    y = np.empty_like(x); acc = 0.0
    for i in range(len(x)):
        acc += a * (x[i] - acc); y[i] = acc
    return y

def brass(freq, dur, vib=0.004, bright=1.0):
    n = int(dur * SR); t = np.arange(n) / SR
    f = freq * (1.0 + vib * np.sin(2 * np.pi * 5.2 * t) * np.minimum(1.0, t * 4))
    phase = 2 * np.pi * np.cumsum(f) / SR
    sig = np.zeros(n)
    for k in range(1, 16):
        if freq * k > 9000: break
        sig += np.sin(k * phase) / (k ** (0.75 / bright))
    return sig * adsr(n, 0.015, 0.09, 0.72, 0.09) * 0.22

def pluck(freq, dur, damping=0.996, bright=0.5):
    n = int(dur * SR); period = max(2, int(SR / freq))
    ring = rng.uniform(-1, 1, period) * bright + rng.uniform(-1, 1, period) * (1 - bright) * 0.3
    ring = lowpass(ring, 5000)
    out = np.empty(n)
    for i in range(n):
        j = i % period
        out[i] = ring[j]
        ring[j] = damping * 0.5 * (ring[j] + ring[(j + 1) % period])
    return out * 0.9

def kick(dur=0.28):
    n = int(dur * SR); t = np.arange(n) / SR
    f = 45 + 90 * np.exp(-t * 28)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 11) * 0.9

def snare(dur=0.22):
    n = int(dur * SR); t = np.arange(n) / SR
    return (rng.uniform(-1, 1, n) * np.exp(-t * 24) * 0.55 + np.sin(2 * np.pi * 190 * t) * np.exp(-t * 30) * 0.35)

def hat(dur=0.06):
    n = int(dur * SR); t = np.arange(n) / SR
    noise = rng.uniform(-1, 1, n); noise = np.diff(noise, prepend=0.0)
    return noise * np.exp(-t * 70) * 0.28

def gong(dur=2.6):
    n = int(dur * SR); t = np.arange(n) / SR
    sig = np.zeros(n)
    for ratio, amp, decay in ((1.0, 1.0, 1.2), (1.51, 0.6, 1.5), (2.03, 0.5, 1.9), (2.76, 0.35, 2.3), (3.7, 0.2, 3.0)):
        sig += amp * np.sin(2 * np.pi * 196 * ratio * t + 0.3 * np.sin(2 * np.pi * 3 * t)) * np.exp(-t * decay)
    return sig * 0.35 * np.minimum(1.0, t * 80)

def hiss(dur=0.7):
    n = int(dur * SR); t = np.arange(n) / SR
    noise = rng.uniform(-1, 1, n); noise = np.diff(noise, prepend=0.0)
    return noise * (np.minimum(1.0, t * 12) * np.exp(-t * 4.0)) * 0.22

def reverb(x, wet=0.25):
    out = x.copy()
    for delay, fb in ((0.0297, 0.62), (0.0371, 0.58), (0.0411, 0.55), (0.0437, 0.5)):
        d = int(delay * SR); y = np.zeros_like(x)
        for i in range(d, len(x)):
            y[i] = x[i - d] * 0.5 + fb * y[i - d]
        out += wet * y * 0.5
    return out

def finish(mix, name, out_dir, fade=0.35):
    sig = mix.buf
    sig = np.stack([reverb(sig[:, 0]), reverb(sig[:, 1])], axis=1)
    n = int(fade * SR); sig[-n:] *= np.linspace(1, 0, n)[:, None]
    sig /= max(1e-6, np.abs(sig).max()); sig *= 0.7
    wav = os.path.join(out_dir, name + '.wav')
    with wave.open(wav, 'wb') as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.clip(sig, -1, 1) * 32767).astype('<i2').tobytes())
    ogg = os.path.join(out_dir, name + '.ogg')
    subprocess.run(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', '-i', wav, '-map_metadata', '-1', '-ar', '44100', '-c:a', 'libvorbis', '-q:a', '6', ogg], check=True)
    os.remove(wav)
    return ogg

def slam(out_dir):
    """Brassy funk stabs on a G dominant 9th (B3 F4 A4 + a top note), a bass on G, kick, snare and a hat shuffle. 16 steps of 108 bpm."""
    step = 60.0 / 108 / 4.0
    m = Mix(16 * step + 1.4)
    chord = (59, 65, 69)
    stabs = [(0, 74, 0.7), (3, 74, 0.7), (6, 77, 0.7), (10, 79, 0.7), (12, 74, 0.7), (14, 81, 2.4)]
    for s, top, length in stabs:
        dur = length * step * 1.6 if s < 14 else 1.5
        for n in chord + (top,):
            m.add(brass(midi(n), dur), s * step, pan=0.0, gain=0.9)
        m.add(brass(midi(top - 12), dur), s * step, gain=0.5)
    for s in (0, 6, 12):
        m.add(brass(midi(43), step * 3, vib=0.0, bright=0.5), s * step, gain=1.1)
    for s in (0, 6, 10, 14): m.add(kick(), s * step, gain=1.0)
    for s in (4, 12): m.add(snare(), s * step, gain=0.9)
    for s in range(0, 16, 2): m.add(hat(), (s + (0.25 if s % 4 == 2 else 0.0)) * step, pan=0.3, gain=0.7)
    return finish(m, 'stinger_slam', out_dir)

def medved(out_dir):
    """A D minor brass march: the melody doubled a fourth below, a stomp on every beat, the snare on the off beats, a balalaika tremolo at the end."""
    beat = 60.0 / 112
    m = Mix(6 * beat + 1.2)
    melody = [(62, 0, 0.75), (62, 0.75, 0.25), (65, 1, 1), (69, 2, 0.75), (67, 2.75, 0.25), (65, 3, 0.5), (64, 3.5, 0.5), (62, 4, 2)]
    for note, start, length in melody:
        dur = length * beat * (1.1 if length < 1.5 else 1.0)
        m.add(brass(midi(note), dur), start * beat, gain=1.0)
        m.add(brass(midi(note - 5), dur, bright=0.8), start * beat, gain=0.7)
    m.add(brass(midi(38), 6 * beat, vib=0.0, bright=0.4), 0.0, gain=0.8)             # the D drone
    for b in range(6): m.add(kick(0.3), b * beat, gain=1.0)
    for b in (1, 3, 5): m.add(snare(), b * beat, gain=0.95)
    for k in range(10):                                                             # the balalaika tremolo on D5 / A4
        m.add(pluck(midi(74 if k % 3 else 69), 0.35, damping=0.994, bright=0.7), (4 + k * 0.2) * beat, pan=-0.3, gain=0.55)
    return finish(m, 'stinger_medved', out_dir)

def panda(out_dir):
    """A gong, then a plucked line on the D major pentatonic (D E G A), like a guzheng."""
    gap = 0.34
    notes = [74, 76, 79, 81, 79, 76, 74, 69]
    m = Mix(len(notes) * gap + 2.4)
    m.add(gong(), 0.0, gain=0.9)
    for i, n in enumerate(notes):
        m.add(pluck(midi(n), 1.4, damping=0.997, bright=0.9), 0.5 + i * gap, pan=0.25 * (1 if i % 2 else -1), gain=0.85)
        if i % 4 == 0: m.add(pluck(midi(n - 12), 1.6, damping=0.998, bright=0.6), 0.5 + i * gap, gain=0.6)
    return finish(m, 'stinger_panda', out_dir, fade=0.6)

def highpass(x, cutoff):
    return x - lowpass(x, cutoff)

def guitar(freqs, dur, muted=False):
    """A distorted electric guitar: plucked strings (a power chord is the root, the fifth and the octave) through a hard clipper. Muted: a short chug."""
    n = int(dur * SR)
    sig = np.zeros(n)
    for f in freqs:
        s = pluck(f, dur, damping=0.985 if muted else 0.9985, bright=0.85)
        sig += s[:n]
    sig = np.tanh(sig * (7.0 if muted else 5.0) / max(1.0, len(freqs)))
    sig = lowpass(sig, 4200)
    env = np.exp(-np.arange(n) / SR * (22.0 if muted else 1.1)) if muted else np.minimum(1.0, np.arange(n) / SR / 0.004) * np.exp(-np.arange(n) / SR * 0.55)
    return sig * env * 0.55

def crash(dur=2.4):
    n = int(dur * SR); t = np.arange(n) / SR
    return highpass(rng.uniform(-1, 1, n), 3500) * np.minimum(1.0, t / 0.004) * (0.65 * np.exp(-t * 2.2) + 0.2 * np.exp(-t * 0.8)) * 0.55

def choir(freqs, dur, voices=4):
    """A choir singing 'ah': many detuned voices with a slow vibrato, the harmonics weighted by the formants of the vowel (about 700, 1100 and 2600 Hz)."""
    n = int(dur * SR); t = np.arange(n) / SR
    sig = np.zeros(n)
    for f in freqs:
        for v in range(voices):
            detune = 1.0 + 0.004 * (v - (voices - 1) / 2.0) + rng.uniform(-0.0015, 0.0015)
            vib = 1.0 + 0.007 * np.sin(2 * np.pi * (5.0 + 0.5 * v) * t + v)
            phase = 2 * np.pi * np.cumsum(f * detune * vib) / SR
            for k in range(1, 28):
                fk = f * k
                if fk > 7000: break
                amp = (np.exp(-((fk - 700.0) / 260.0) ** 2) + 0.7 * np.exp(-((fk - 1100.0) / 300.0) ** 2) + 0.35 * np.exp(-((fk - 2600.0) / 500.0) ** 2) + 0.04) / k ** 0.35
                sig += amp * np.sin(k * phase)
    return sig * adsr(n, 0.12, 0.2, 0.85, 0.9) * 0.05 / np.sqrt(len(freqs) * voices / 4.0)

def sisu(out_dir):
    """Marshal Sisu, Finland: an original hard rock stinger (in the spirit of the 2006 Eurovision winner, no melody of any song): a palm muted riff
    in A minor with a double kick, three power chord stabs and then a big choir chord ('ahh') on A major with a crash."""
    bpm = 144.0; beat = 60.0 / bpm; eighth = beat / 2.0
    m = Mix(5.2)
    riff = [45, 45, 45, 48, 45, 45, 43, 45]                       # A2 A2 A2 C3 A2 A2 G2 A2: eight chugs
    for i, note in enumerate(riff):
        t = i * eighth
        m.add(guitar([midi(note), midi(note) * 1.5, midi(note) * 2.0], eighth * 0.9, muted=True), t, pan=-0.2, gain=1.0)
        m.add(guitar([midi(note), midi(note) * 1.5, midi(note) * 2.0], eighth * 0.9, muted=True), t, pan=0.2, gain=0.8)
        m.add(kick(), t, gain=0.8)
        if i % 2 == 0:
            m.add(hat(), t + 0.003, pan=0.3, gain=0.7)
    for b in (1, 3):
        m.add(snare(), b * beat, gain=0.95)
    t0 = 8 * eighth                                                # the stabs: F5, G5 and then A5 that rings
    for k, (note, dur) in enumerate(((41, beat * 0.9), (43, beat * 0.9))):
        t = t0 + k * beat
        for pan in (-0.3, 0.3):
            m.add(guitar([midi(note), midi(note) * 1.5, midi(note) * 2.0], dur), t, pan=pan, gain=0.8)
        m.add(kick(), t, gain=0.9); m.add(snare(), t, gain=0.7)
    t_big = t0 + 2 * beat
    for pan in (-0.35, 0.35):
        m.add(guitar([midi(45), midi(45) * 1.5, midi(45) * 2.0, midi(45) * 3.0], 2.6), t_big, pan=pan, gain=0.85)
    m.add(kick(0.4), t_big, gain=1.0); m.add(snare(), t_big, gain=1.0); m.add(crash(), t_big, gain=0.9)
    m.add(choir([midi(57), midi(64), midi(69), midi(73), midi(76)], 2.5), t_big, gain=2.2)     # A major: A3 E4 A4 C#5 E5
    m.add(lowpass(brass(midi(33), 2.5, vib=0.0, bright=0.6), 600), t_big, gain=1.0)             # the bass: A1
    return finish(m, 'stinger_sisu', out_dir, fade=0.8)

def meow(dur=0.55):
    """A synthesized meow: a voice that glides up and down (a sawtooth with a few harmonics), with a nasal wobble."""
    n = int(dur * SR); t = np.arange(n) / SR; u = t / dur
    f0 = 430.0 + 520.0 * np.sin(np.pi * np.clip(u * 1.1, 0, 1)) ** 0.8 - 120.0 * u
    phase = 2 * np.pi * np.cumsum(f0 + 6.0 * np.sin(2 * np.pi * 30 * t)) / SR
    sig = sum(np.sin(k * phase) / k for k in range(1, 9))
    sig *= 0.65 + 0.35 * np.sin(2 * np.pi * 7 * t)                       # the wobble
    sig *= adsr(n, 0.06, 0.1, 0.8, 0.22)
    return lowpass(sig, 3600) * 0.9

def shah(out_dir):
    """A hammered dulcimer line on the Hijaz scale (D Eb F# G A Bb C), a drone, a frame drum, and a meow."""
    gap = 0.2
    notes = [74, 75, 78, 79, 81, 79, 78, 75, 74, 75, 74]
    m = Mix(len(notes) * gap + 2.6)
    m.add(pluck(midi(50), 2.8, damping=0.9985, bright=0.5), 0.0, gain=0.7)        # the drone
    m.add(pluck(midi(57), 2.8, damping=0.9985, bright=0.5), 0.05, gain=0.45)
    for i, nt in enumerate(notes):
        t = 0.15 + i * gap
        for k, off in enumerate((0.0, 0.012)):                                    # a dulcimer is hit with two mallets
            m.add(pluck(midi(nt), 1.0, damping=0.996, bright=0.95), t + off, pan=(-0.3 if k == 0 else 0.3), gain=0.55)
        if i % 4 == 0: m.add(kick(), t, gain=0.7)                                 # dum
        elif i % 4 == 2: m.add(hat(), t, gain=0.5)                                # tek
    end = 0.15 + len(notes) * gap
    m.add(kick(), end, gain=0.8)
    m.add(meow(), end + 0.1, gain=0.8)
    return finish(m, 'stinger_shah', out_dir, fade=0.5)

def main(d, out):
    sounds = os.path.join(d, 'sounds')
    files = [slam(sounds), medved(sounds), panda(sounds), sisu(sounds), shah(sounds)]
    graphs = []
    for f in files:
        name = os.path.splitext(os.path.basename(f))[0]
        gid, elem = 'SS' + name, 'SS' + name + 'Src'
        graphs.append({
            'elements': [{'arg_file': 'ws://sounds/' + os.path.basename(f), 'arg_file_caching': False, 'arg_io_strategy': 'Default', 'arg_loops': 1,
                          'arg_pcm_caching': False, 'arg_type': 'Float32', 'id': elem, 'name': name, 'type': 'FileSource'}],
            'id': gid, 'name': name, 'resource_id': gid, 'resource_name': name, 'resource_ver': 1, 'src_elem_id': elem, 'src_elem_port': 'out'})
    json.dump({'audio_graphs': graphs}, open(out, 'w'), indent=1)

if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
