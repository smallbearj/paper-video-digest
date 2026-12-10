# -*- coding: utf-8 -*-
"""著作権フリーの静かなアンビエントBGMを数式から生成(外部素材なし)。assets/bgm.wav(約96秒、ループ可)"""
import numpy as np, wave, pathlib
sr = 44100
out = pathlib.Path(__file__).resolve().parent.parent / "assets" / "bgm.wav"
def hz(m): return 440.0 * 2 ** ((m - 69) / 12)
chords = [[45, 52, 59, 64, 67], [41, 48, 57, 60, 64], [48, 55, 59, 64, 67], [43, 50, 59, 62, 67]]  # Am9, Fmaj7, Cmaj7, G6
seg = 12.0; n_rep = 2
T = seg * len(chords) * n_rep
t = np.arange(int(sr * T)) / sr
y = np.zeros_like(t)
for ci in range(len(chords) * n_rep):
    ch = chords[ci % len(chords)]
    t0 = ci * seg - 2.0
    for m in ch:
        f = hz(m)
        env = np.clip((t - t0) / 4.0, 0, 1) * np.clip((t0 + seg + 4.0 - t) / 4.0, 0, 1)
        env = np.where((t > t0) & (t < t0 + seg + 4.0), env, 0)
        vib = 1 + 0.002 * np.sin(2 * np.pi * 0.3 * t + m)
        y += env * (np.sin(2 * np.pi * f * vib * t) + 0.3 * np.sin(2 * np.pi * 2 * f * t) * (0.5 + 0.5 * np.sin(2 * np.pi * 0.05 * t + m)))
# ループ継ぎ目: 先頭と末尾をクロスフェード
fade = int(sr * 4)
y[:fade] = y[:fade] * np.linspace(0, 1, fade) + y[-fade:] * np.linspace(1, 0, fade)
y = y[:-fade]
y = y / np.max(np.abs(y)) * 0.8
st = np.stack([y, np.roll(y, int(sr * 0.012))], 1)
out.parent.mkdir(exist_ok=True)
with wave.open(str(out), "wb") as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(sr)
    w.writeframes((st * 32767).astype("<i2").tobytes())
print("bgm", out, round(len(y) / sr, 1), "s")
