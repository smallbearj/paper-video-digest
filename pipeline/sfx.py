# -*- coding: utf-8 -*-
"""機能的な効果音(合成)。出てくる図の「ぽん」、場面転換の「しゅっ」、判定の「どん」だけ。SR=24000"""
import numpy as np

SR = 24000
_rng = np.random.default_rng(7)


def env(n, a=0.003, d=0.08):
    t = np.arange(n) / SR
    return np.minimum(1, t / a) * np.exp(-t / d)


def pop():
    n = int(SR * 0.16); t = np.arange(n) / SR
    f = 520 + 380 * np.exp(-t / 0.03)
    return (np.sin(2 * np.pi * np.cumsum(f) / SR) * env(n, 0.002, 0.05) * 0.5).astype(np.float32)


def tick():
    n = int(SR * 0.04)
    return (_rng.standard_normal(n) * env(n, 0.0005, 0.006) * 0.25).astype(np.float32)


def whoosh(long=False):
    d = 0.5 if long else 0.32
    n = int(SR * d); x = _rng.standard_normal(n); t = np.arange(n) / SR
    # 帯域をゆっくり上げる(移動平均の窓を縮める)
    out = np.zeros(n, np.float32); k = 1
    y = np.cumsum(x); 
    for i in range(0, n, 256):
        w = int(np.interp(i / n, [0, 1], [90, 6]))
        seg = x[i:i + 256]
        out[i:i + 256] = np.convolve(x[max(0, i - w):i + 256], np.ones(w) / w, "same")[-len(seg):] if len(seg) else seg
    shape = np.sin(np.pi * np.clip(t / d, 0, 1)) ** 2
    return (np.clip(out * shape * 1.2, -0.8, 0.8)).astype(np.float32)


def stamp():
    n = int(SR * 0.45); t = np.arange(n) / SR
    low = np.sin(2 * np.pi * (70 + 60 * np.exp(-t / 0.05)) * t) * env(n, 0.002, 0.12)
    nz = _rng.standard_normal(n) * env(n, 0.001, 0.02) * 0.35
    return np.clip((low * 0.9 + nz) * 0.7, -0.8, 0.8).astype(np.float32)


def hit():
    n = int(SR * 0.7); t = np.arange(n) / SR
    f = 110 * np.exp(-t / 0.4)
    return (np.sin(2 * np.pi * np.cumsum(f) / SR) * env(n, 0.004, 0.22) * 0.8).astype(np.float32)


SOUNDS = {"pop": pop, "tick": tick, "whoosh": lambda: whoosh(False), "stamp": stamp, "hit": hit}
_cache = {}


def get(name):
    if name not in _cache: _cache[name] = SOUNDS[name]()
    return _cache[name]


def mix_into(track, events, gain=0.28):
    """events=[(秒, 名前)]。trackは float32 配列(SR)に加算"""
    for t, name in events:
        s = get(name); i = int(t * SR)
        if i >= len(track): continue
        j = min(len(track), i + len(s)); track[i:j] += s[: j - i] * gain
    return track
