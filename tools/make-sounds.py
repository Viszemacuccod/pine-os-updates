#!/usr/bin/env python3
"""Makes Pine OS's system sounds (pure Python, no dependencies):
  usr/share/sounds/pine/startup.wav       a soft rising bell run with a low glow, ~2.4 s
  usr/share/sounds/pine/notification.wav  two quick bell notes, ~0.9 s
  usr/share/sounds/pine/click.wav         a very soft tap, ~60 ms (Settings > Sound > Click and close sounds)
  usr/share/sounds/pine/close.wav         a soft falling blip, ~160 ms
Pentatonic notes in D (calm, never sour), bell-like partials with a slow decay and a faint echo.
Run: python3 tools/make-sounds.py"""
import math
import os
import struct
import wave

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "distro/config/includes.chroot/usr/share/sounds/pine")
RATE = 44100
D3, D5, FS5, A5, D6, FS6 = 146.83, 587.33, 739.99, 880.0, 1174.66, 1479.98


def bell(buf, start, freq, dur, gain):
    """One soft bell note: three partials, quick attack, exponential decay."""
    n0 = int(start * RATE)
    for i in range(int(dur * RATE)):
        if n0 + i >= len(buf):
            break
        t = i / RATE
        env = min(1.0, t / 0.012) * math.exp(-t * 3.2)
        s = (math.sin(2 * math.pi * freq * t) + 0.35 * math.sin(2 * math.pi * freq * 2.01 * t) * math.exp(-t * 4)
             + 0.12 * math.sin(2 * math.pi * freq * 3.02 * t) * math.exp(-t * 7))
        buf[n0 + i] += gain * env * s


def glow(buf, start, freq, dur, gain):
    """A low, slow swell under the bells."""
    n0 = int(start * RATE)
    for i in range(int(dur * RATE)):
        if n0 + i >= len(buf):
            break
        t = i / RATE
        env = math.sin(math.pi * min(1.0, t / dur)) ** 2
        buf[n0 + i] += gain * env * (math.sin(2 * math.pi * freq * t) + 0.4 * math.sin(2 * math.pi * freq * 2 * t))


def echo(buf, delay, gain):
    """A faint echo: feedback comb y[n] = x[n] + gain * y[n - d]."""
    d = int(delay * RATE)
    for i in range(d, len(buf)):
        buf[i] += gain * buf[i - d]


def save(name, buf, level=0.7, fade_s=0.15):
    peak = max(abs(x) for x in buf) or 1.0
    k = level / peak                                # 0.7: about -3 dB
    fade = int(fade_s * RATE)
    path = os.path.join(OUT, name)
    os.makedirs(OUT, exist_ok=True)
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        n = len(buf)
        frames = bytearray()
        for i, x in enumerate(buf):
            f = min(1.0, (n - i) / fade)
            frames += struct.pack("<h", int(max(-1, min(1, x * k * f)) * 32767))
        w.writeframes(bytes(frames))
    print(path, os.path.getsize(path) // 1024, "KB")


def tap(buf, start, freq, dur, decay, gain):
    """A short soft tap: a sine with a very fast decay and a faint second partial."""
    n0 = int(start * RATE)
    for i in range(int(dur * RATE)):
        if n0 + i >= len(buf):
            break
        t = i / RATE
        env = min(1.0, t / 0.0012) * math.exp(-t * decay)
        buf[n0 + i] += gain * env * (math.sin(2 * math.pi * freq * t) + 0.3 * math.sin(2 * math.pi * freq * 2.3 * t))


def blip(buf, start, f0, f1, dur, decay, gain):
    """A soft blip that falls from f0 to f1 (Hz)."""
    n0, phase = int(start * RATE), 0.0
    for i in range(int(dur * RATE)):
        if n0 + i >= len(buf):
            break
        t = i / RATE
        f = f0 + (f1 - f0) * min(1.0, t / dur)
        phase += 2 * math.pi * f / RATE
        buf[n0 + i] += gain * min(1.0, t / 0.004) * math.exp(-t * decay) * math.sin(phase)


def main():
    start = [0.0] * int(2.4 * RATE)
    glow(start, 0.0, D3, 1.6, 0.35)
    for i, (f, g) in enumerate(((D5, 0.55), (FS5, 0.5), (A5, 0.5), (D6, 0.55))):
        bell(start, 0.15 + i * 0.2, f, 1.6, g)
    bell(start, 1.0, FS6, 1.2, 0.18)
    echo(start, 0.26, 0.28)
    save("startup.wav", start)

    note = [0.0] * int(0.95 * RATE)
    bell(note, 0.0, A5, 0.7, 0.5)
    bell(note, 0.13, D6, 0.8, 0.55)
    echo(note, 0.2, 0.2)
    save("notification.wav", note)

    # interface sounds: quiet on purpose (about -14 dB), they come with every click
    click = [0.0] * int(0.07 * RATE)
    tap(click, 0.0, 2100, 0.06, 130, 0.6)
    tap(click, 0.0, 380, 0.06, 90, 0.5)
    save("click.wav", click, level=0.2, fade_s=0.012)
    close = [0.0] * int(0.19 * RATE)
    blip(close, 0.0, 880, 520, 0.16, 20, 0.6)
    save("close.wav", close, level=0.22, fade_s=0.03)


if __name__ == "__main__":
    main()
