# -*- coding: utf-8 -*-
"""日本語の文節単位の分割(BudouX)。字幕・スライドの折り返しで、語の途中で切らないために使う"""
import re
try:
    import budoux
    _P = budoux.load_default_japanese_parser()
except Exception:  # 未導入でも動く(文字単位に落ちる)
    _P = None

_ASCII = re.compile(r"[A-Za-z0-9][A-Za-z0-9'’.,:;()/&%\-]*")


def phrases(s):
    """文節のリスト。英数字の語は分割しない。句読点は直前の文節に付く"""
    s = str(s)
    if not s:
        return []
    ph = _P.parse(s) if _P else list(s)
    out = []
    for p in ph:                        # 英数字の語が割れていたら戻す
        if out and (_ASCII.fullmatch(p[:1]) or p[:1] in "0123456789") and out[-1][-1:].isascii() and out[-1][-1:].isalnum():
            out[-1] += p
        elif out and p[0] in "、。，．）」』！？!?%":
            out[-1] += p
        else:
            out.append(p)
    return out


def pack(s, maxc, measure=len, slack=0.0):
    """文節を詰めて行にする。measure(文字列)>maxc になる前で改行。
    句点・読点の直後を優先して切り、1文節が長すぎる時だけ文字で割る"""
    lines, cur = [], ""
    for p in phrases(s):
        if cur and len(cur) > 2 and measure(cur + p) > maxc:
            lines.append(cur); cur = p
        else:
            cur += p
        while measure(cur) > maxc * (1 + slack) and len(cur) > 1:   # 1文節が幅を超える時だけ文字割り
            k = len(cur)
            while k > 1 and measure(cur[:k]) > maxc:
                k -= 1
            lines.append(cur[:k]); cur = cur[k:]
    if cur:
        lines.append(cur)
    return lines


def balance(lines, maxc, measure=len):
    """最後の行が極端に短い(孤立)ときに、前の行の末尾の文節を送って釣り合わせる"""
    if len(lines) >= 2 and len(lines[-1]) <= 2:
        ph = phrases(lines[-2])
        if len(ph) >= 2:
            lines[-2] = "".join(ph[:-1]); lines[-1] = ph[-1] + lines[-1]
    return lines


def subtitle_chunks(text, maxc=17):
    """字幕の分割: 文末で必ず切る→長い文は文節境界で、できれば読点で等分気味に"""
    sents = [t for t in re.findall(r"[^。！？!?]+[。！？!?]?", text) if t.strip()]
    out = []
    for st in sents:
        if len(st) <= maxc + 2:
            out.append(st); continue
        lines = pack(st, maxc)
        # 読点を挟んで短く残る行は、直前と結合できれば結合
        merged = []
        for ln in lines:
            if merged and len(merged[-1]) + len(ln) <= maxc + 2:
                merged[-1] += ln
            else:
                merged.append(ln)
        out.extend(balance(merged, maxc))
    # 短い断片(読点だけの短文など)を前と結合
    res = []
    for c in out:
        if res and len(c) <= 4 and len(res[-1]) + len(c) <= maxc + 3 and not res[-1].endswith(("。", "！", "？")):
            res[-1] += c
        else:
            res.append(c)
    return res
