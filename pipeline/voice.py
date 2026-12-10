# -*- coding: utf-8 -*-
"""音声v2: 2話者(A=解説役 / B=聞き手)、行ごとに話速・抑揚を変える、文脈で間を変える。
クレジット: VOICEVOX:四国めたん / VOICEVOX:玄野武宏 (話者は config/voices.json で差し替え可)
"""
import hashlib, json, re, wave, pathlib, requests
import tts

HERE = pathlib.Path(__file__).resolve().parent
DEFAULT = {
    "A": {"speaker": 2, "name": "四国めたん", "speed": 1.14, "pitch": 0.0, "inton": 1.28},
    "B": {"speaker": 11, "name": "玄野武宏", "speed": 1.10, "pitch": 0.0, "inton": 1.25},
}
_cfg = HERE.parent / "config" / "voices.json"
VOICES = json.loads(_cfg.read_text(encoding="utf-8")) if _cfg.exists() else DEFAULT


def line_params(line, voice):
    """行の性質から話速・抑揚を決める(緩急)。台本の speed / inton で上書きできる"""
    v = VOICES[voice]
    sp, it, pt = v["speed"], v["inton"], v.get("pitch", 0.0)
    say, sub = line["say"], line.get("sub", "")
    n = len(say)
    if "？" in say or "?" in say:
        it += 0.12; pt += 0.015                                  # 問いは抑揚を大きく
    if re.search(r"[0-9]", sub) or re.search(r"[一二三四五六七八九十百千万]+(?:てん|パーセント|人|社|ポイント|ドル|割)", say):
        sp -= 0.10                                              # 数字はゆっくり
    if n <= 12:
        sp -= 0.05; it += 0.08                                  # 短い決め台詞は間を持たせて強く
    elif n >= 44:
        sp += 0.06                                              # 長い説明は少し速く
    if re.search(r"判定|半分|誤り|正しい", say) and n <= 30:
        sp -= 0.10; it += 0.10; pt -= 0.015                     # 判定は低く遅く
    if line.get("speed") is not None: sp = float(line["speed"])
    if line.get("inton") is not None: it = float(line["inton"])
    return dict(speedScale=round(cl(sp, 0.85, 1.35), 3), pitchScale=round(pt, 3), intonationScale=round(cl(it, 0.9, 1.6), 3),
                volumeScale=1.0, prePhonemeLength=0.04, postPhonemeLength=0.06, pauseLengthScale=0.8)


def cl(x, a, b): return max(a, min(b, x))


def synth_line(line, outdir):
    voice = line.get("who", "A")
    params = line_params(line, voice)
    p, dur = tts.synth(line["say"], outdir, speaker=VOICES[voice]["speaker"], params=params)
    # モーラ数(話速の実測用)
    q = requests.post(f"{tts.HOST}/audio_query", params=dict(text=tts.prep(line["say"]), speaker=VOICES[voice]["speaker"]), timeout=60).json()
    moras = sum(len(ap["moras"]) for ap in q["accent_phrases"])
    return p, dur, moras, params


def gap_after(lines, i, scenes):
    """行の後ろの無音(秒)。文脈で変える"""
    l = lines[i]
    if l.get("gap") is not None:
        return cl(float(l["gap"]) * 0.7, 0.1, 1.0)
    nxt = lines[i + 1] if i + 1 < len(lines) else None
    if nxt is None: return 0.8
    g = 0.2
    if nxt["scene"] != l["scene"]:
        g = 0.34
        k = scenes[str(nxt["scene"])]["kind"]
        if k == "chapter": g = 0.55
        if k == "verdict": g = 0.6
    if "？" in l["say"]: g = max(g, 0.34)
    if l.get("who", "A") != nxt.get("who", "A"): g = max(g, 0.16)
    if scenes[str(nxt["scene"])]["kind"] == "verdict" and nxt["step"] == 1: g = max(g, 0.7)   # 判定の直前は溜める
    if scenes[str(l["scene"])]["kind"] == "chapter": g = max(g, 0.35)
    return g
