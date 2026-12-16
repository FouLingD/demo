#!/usr/bin/env python3
"""Synthesize a crisp mechanical 35mm SLR camera shutter + film advance / rewind roll SFX.
Outputs: game/audio/sfx/sfx_mm_shutter_roll.ogg (~1.35s, 48kHz stereo, -1.5 dBFS peak).
"""
import os
import subprocess
import tempfile
import wave
from pathlib import Path
import numpy as np
from scipy import signal

OUT_OGG = Path("/Users/yangyusong/Documents/after-the-rooftop/game/audio/sfx/sfx_mm_shutter_roll.ogg")
SR = 48000
DUR = 1.35


def bandpass(x, lo, hi, sr=SR, order=3):
    sos = signal.butter(order, [lo, hi], btype="bandpass", fs=sr, output="sos")
    return signal.sosfilt(sos, x)


def highpass(x, cutoff, sr=SR, order=2):
    sos = signal.butter(order, cutoff, btype="highpass", fs=sr, output="sos")
    return signal.sosfilt(sos, x)


def lowpass(x, cutoff, sr=SR, order=3):
    sos = signal.butter(order, cutoff, btype="lowpass", fs=sr, output="sos")
    return signal.sosfilt(sos, x)


def add_burst(buf, t_sec, dur_sec, fn):
    i0 = max(0, int(round(t_sec * SR)))
    n = int(round(dur_sec * SR))
    i1 = min(len(buf), i0 + n)
    if i1 <= i0:
        return
    t = np.arange(i1 - i0, dtype=np.float64) / SR
    buf[i0:i1] += fn(t)


def main():
    rng = np.random.default_rng(1989)
    n_samples = int(round(DUR * SR))
    mono = np.zeros(n_samples, dtype=np.float64)

    # 1) 0.000s (~8ms): Crisp shutter button detent micro-click
    def detent(t):
        env = np.exp(-t / 0.0018) * (1.0 - np.exp(-t / 0.00025))
        n = bandpass(rng.normal(0.0, 1.0, len(t)), 3500, 7200)
        body = np.sin(2 * np.pi * 4100 * t) * 0.25
        return (n * 1.6 + body) * env * 0.38

    add_burst(mono, 0.000, 0.015, detent)

    # 2) 0.025s (~26ms): Mirror slap up (low mechanical thud 160-420 Hz) + first curtain metal snap (2.2-6.5 kHz)
    def mirror_first_curtain(t):
        thud_env = np.exp(-t / 0.009) * (1.0 - np.exp(-t / 0.0005))
        f_glide = 360.0 * np.exp(-t / 0.012) + 155.0
        thud = (np.sin(2 * np.pi * f_glide * t) + 0.45 * np.sin(2 * np.pi * 245.0 * t)) * thud_env
        thud_n = bandpass(rng.normal(0.0, 1.0, len(t)), 160, 520) * thud_env
        curtain_env = np.exp(-t / 0.0038) * (1.0 - np.exp(-t / 0.0002))
        curtain = bandpass(rng.normal(0.0, 1.0, len(t)), 2200, 6800) * curtain_env
        ring = np.sin(2 * np.pi * 3150 * t) * np.exp(-t / 0.0045) * 0.28
        return thud * 0.62 + thud_n * 0.48 + curtain * 1.45 + ring

    add_burst(mono, 0.024, 0.045, mirror_first_curtain)

    # 3) 0.095s (~28ms): Second curtain + mirror return classic SLR second click
    def mirror_return(t):
        thud_env = np.exp(-t / 0.0075) * (1.0 - np.exp(-t / 0.0004))
        thud = np.sin(2 * np.pi * (420.0 * np.exp(-t / 0.009) + 185.0) * t) * thud_env
        snap_env = np.exp(-t / 0.0032) * (1.0 - np.exp(-t / 0.00018))
        snap = bandpass(rng.normal(0.0, 1.0, len(t)), 2600, 7600) * snap_env
        ping = (0.35 * np.sin(2 * np.pi * 3950 * t) + 0.18 * np.sin(2 * np.pi * 5400 * t)) * np.exp(-t / 0.0038)
        return thud * 0.42 + snap * 1.55 + ping

    add_burst(mono, 0.095, 0.040, mirror_return)

    # 4) 0.260s - 1.180s: Film transport friction hiss + 15 accelerating/decelerating sprocket ratchet clicks
    roll_start, roll_end = 0.255, 1.185
    i0, i1 = int(roll_start * SR), int(roll_end * SR)
    tr = np.arange(i1 - i0, dtype=np.float64) / SR
    roll_dur = roll_end - roll_start
    roll_env = np.sin(np.pi * np.clip(tr / roll_dur, 0.0, 1.0)) ** 0.55
    film_slide = bandpass(rng.normal(0.0, 1.0, len(tr)), 650, 2500) * roll_env * 0.14
    motor_hum = (0.04 * np.sin(2 * np.pi * 138.0 * tr) + 0.02 * np.sin(2 * np.pi * 276.0 * tr)) * roll_env
    mono[i0:i1] += film_slide + motor_hum

    # Non-uniform sprocket ratchet timing: accelerate from 0.26s to mid-roll, gently decelerate near 1.16s
    u = np.linspace(0.0, 1.0, 15)
    # S-curve spacing with slight organic human jitter
    warped = 0.72 * u + 0.28 * (u ** 1.35)
    tick_times = roll_start + 0.02 + warped * 0.87 + rng.uniform(-0.004, 0.004, size=15)
    for k, tk in enumerate(tick_times):
        vel = 0.55 + 0.45 * np.sin(np.pi * (k / 14.0))
        freq_c = 1750.0 + (k % 3) * 280.0 + rng.uniform(-90.0, 90.0)

        def ratchet(t, fc=freq_c, v=vel):
            env = np.exp(-t / 0.0028) * (1.0 - np.exp(-t / 0.0002))
            tick_n = bandpass(rng.normal(0.0, 1.0, len(t)), max(700, fc - 700), min(7500, fc + 2200))
            wood_plastic = np.sin(2 * np.pi * fc * t) * 0.28
            return (tick_n * 1.1 + wood_plastic) * env * 0.34 * v

        add_burst(mono, float(tk), 0.016, ratchet)

    # 5) 1.165s: Soft mechanical frame-stop latch click
    def latch_stop(t):
        env = np.exp(-t / 0.0045) * (1.0 - np.exp(-t / 0.00025))
        click = bandpass(rng.normal(0.0, 1.0, len(t)), 1400, 4800) * env
        body = np.sin(2 * np.pi * 920 * t) * np.exp(-t / 0.006) * 0.35
        return (click * 1.1 + body) * 0.38

    add_burst(mono, 1.165, 0.030, latch_stop)

    # High-pass to eliminate sub-DC rumble, soft tape saturation, normalize to -1.5 dBFS
    mono = highpass(mono, 45.0)
    mono = np.tanh(mono * 1.15)
    peak = np.max(np.abs(mono)) + 1e-9
    target_peak = 10 ** (-1.5 / 20.0)  # ~0.8414
    mono = mono * (target_peak / peak)

    # Subtle stereo width via tiny Haas-free early reflection offset (2 samples + slight air tail)
    left = mono
    right = np.roll(mono, 3) * 0.98
    stereo = np.stack([left, right], axis=-1)
    pcm = np.clip(stereo * 32767.0, -32767, 32767).astype(np.int16)

    OUT_OGG.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tf:
        wav_path = tf.name
    try:
        with wave.open(wav_path, "wb") as wf:
            wf.setnchannels(2)
            wf.setsampwidth(2)
            wf.setframerate(SR)
            wf.writeframes(pcm.tobytes())
        subprocess.run(
            ["ffmpeg", "-y", "-v", "error", "-i", wav_path, "-c:a", "libopus", "-b:a", "192k", "-f", "ogg", str(OUT_OGG)],
            check=True,
        )
    finally:
        if os.path.exists(wav_path):
            os.remove(wav_path)

    print(f"Generated {OUT_OGG} ({OUT_OGG.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
