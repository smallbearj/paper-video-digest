# -*- coding: utf-8 -*-
"""新・描画エンジン(Skia)。時間tを受け取って1フレームを描く。台本JSON(scenes/lines)は従来のまま読める。
デザイン: 明るい無彩色の背景＋太い黒の書体＋青1色＋黄色の蛍光ペン。角丸カード・枠・グロー・グリッドは使わない。
"""
import math, re, sys, pathlib, json
import numpy as np
import skia
import jp

W, H = 1920, 1080
FONTDIR = pathlib.Path(__file__).resolve().parent.parent / "assets" / "fonts"   # Noto Sans JP(OFL)を同梱
if not (FONTDIR / "NotoSansJP-Black.otf").exists():
    FONTDIR = pathlib.Path("C:/Windows/Fonts")
BG, INK, BLUE, YEL, RED, GREEN, AMBER = "#F2F4F7", "#12151C", "#2457FF", "#FFD43B", "#F0443A", "#16A06A", "#F2A100"
GRAY, GRAY2, SUB = "#CBD1DB", "#8A94A6", "#4A5160"
WHITE = "#FFFFFF"
COLS = {"text": INK, "ink": INK, "acc": BLUE, "blue": BLUE, "dim": GRAY2, "red": RED, "green": GREEN, "steel": SUB,
        "orange": AMBER, "yellow": YEL, "white": WHITE, "gray": GRAY}

_tf = {}


def tf(kind):
    if kind not in _tf:
        f = {"black": "NotoSansJP-Black.otf", "bold": "NotoSansJP-Bold.otf", "med": "NotoSansJP-Medium.otf"}[kind]
        _tf[kind] = skia.Typeface.MakeFromFile(str(FONTDIR / f))
    return _tf[kind]


def col(c, d=INK):
    c = COLS.get(c, c) if isinstance(c, str) else d
    if not (isinstance(c, str) and c.startswith("#")):
        c = d
    return c


def sk(c, a=1.0):
    c = c.lstrip("#")
    return skia.Color(int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16), int(255 * max(0, min(1, a))))


def P(c=INK, a=1.0, style="fill", sw=0, cap=None):
    p = skia.Paint(AntiAlias=True, Color=sk(c, a))
    if style == "stroke":
        p.setStyle(skia.Paint.kStroke_Style); p.setStrokeWidth(sw)
        p.setStrokeCap(cap or skia.Paint.kRound_Cap); p.setStrokeJoin(skia.Paint.kRound_Join)
    return p


# ---------- 補間 ----------
def num(x, d=0.0):
    try:
        return float(str(x).replace("%", "").replace(",", "").strip())
    except Exception:
        return d


def cl(x, a=0.0, b=1.0): return max(a, min(b, x))
def prog(t, d, delay=0.0): return cl((t - delay) / d) if d > 0 else 1.0
def e_out(p): return 1 - (1 - p) ** 3
def e_io(p): return p * p * (3 - 2 * p)
def e_back(p, s=1.70158):
    p = p - 1
    return p * p * ((s + 1) * p + s) + 1
def e_exp(p): return 1 - 2 ** (-10 * p) if p < 1 else 1.0


# ---------- テキスト ----------
_fc = {}


def font(kind, size):
    k = (kind, int(size))
    if k not in _fc:
        _fc[k] = skia.Font(tf(kind), int(size))
    return _fc[k]


_twc = {}


def tw(s, kind, size):
    k = (s, kind, int(size))
    if k not in _twc:
        _twc[k] = font(kind, size).measureText(s)
    return _twc[k]


_TOK = re.compile(r"[A-Za-z0-9][A-Za-z0-9'’.,:;()/&\-]*\s*|\s+|.", re.S)
_wc = {}


def wrap(s, kind, size, maxw):
    key = (s, kind, int(size), int(maxw))
    if key in _wc:
        return _wc[key]
    out = []
    for para in str(s).split("\n"):
        out.extend(jp.pack(para, maxw, lambda t: tw(t, kind, size)) or [""])
    _wc[key] = out
    return out


_fitc = {}


def fit(s, kind, size, maxw, maxh, lh=1.28, minsize=22):
    key = (s, kind, size, int(maxw), int(maxh), lh)
    if key not in _fitc:
        _fitc[key] = _fit(s, kind, size, maxw, maxh, lh, minsize)
    return _fitc[key]


def _fit(s, kind, size, maxw, maxh, lh=1.28, minsize=22):
    while size > minsize:
        ls = wrap(s, kind, size, maxw)
        if len(ls) * size * lh <= maxh:
            return ls, size
        size -= 2
    return wrap(s, kind, minsize, maxw), minsize


def text(c, s, x, y, size, color=INK, kind="bold", align="l", maxw=None, maxh=None, a=1.0, lh=1.28, stroke=None, anchor="top"):
    """y=上端(anchor=top)か中心(anchor=mid)。複数行対応。戻り値=(幅,高さ)"""
    if maxw:
        ls, size = fit(s, kind, size, maxw, maxh or 10 ** 6, lh)
    else:
        ls = str(s).split("\n")
    f = font(kind, size)
    hh = len(ls) * size * lh
    y0 = y - hh / 2 if anchor == "mid" else y
    mw = 0
    for i, ln in enumerate(ls):
        w = f.measureText(ln); mw = max(mw, w)
        xx = x if align == "l" else (x - w / 2 if align == "c" else x - w)
        by = y0 + i * size * lh + size * 0.95
        if stroke:
            c.drawString(ln, xx, by, f, P(stroke[0], a, "stroke", stroke[1]))
        c.drawString(ln, xx, by, f, P(color, a))
    return mw, hh


def marker(c, x, y, w, h, p, color=YEL, a=1.0):
    if p <= 0: return
    c.drawRect(skia.Rect.MakeXYWH(x, y, w * e_out(p), h), P(color, a))


def px(v, ax): return v / 100.0 * (W if ax == "x" else H)


# ---------- 部品(t=その部品が現れてからの秒) ----------
SZ = {"s": 44, "m": 60, "l": 84, "xl": 124, "xxl": 180}


def fade_rise(t, d=0.45, rise=36, delay=0.0):
    p = e_out(prog(t, d, delay))
    return p, (1 - p) * rise


def r_text(c, e, t, ctx):
    size = SZ.get(e.get("size", "m"), 60) if isinstance(e.get("size", "m"), str) else e.get("size", 60)
    color = col(e.get("col", "text"))
    w = px(e.get("w", 80), "x"); x, y = px(e["x"], "x"), px(e["y"], "y")
    al = {"l": "l", "c": "c", "r": "r"}.get(e.get("align", "c"), "c")
    a, dy = fade_rise(t)
    ls, sz = fit(e["t"], "black", size, w, px(e.get("h", 36), "y"))
    f = font("black", sz)
    wid = max(f.measureText(l) for l in ls); hh = len(ls) * sz * 1.28
    x0 = x - wid / 2 if al == "c" else (x if al == "l" else x - wid)
    if e.get("hl") or e.get("mark"):
        marker(c, x0 - 14, y + dy - hh / 2 + sz * 0.46, wid + 28, sz * 0.62, prog(t, 0.5, 0.15))
    for i, ln in enumerate(ls):
        lw = f.measureText(ln)
        xx = x0 + (wid - lw) / 2 if al == "c" else x0
        c.drawString(ln, xx, y + dy - hh / 2 + i * sz * 1.28 + sz * 0.95, f, P(color, a))


def r_chip(c, e, t, ctx):
    x, y = px(e["x"], "x"), px(e["y"], "y")
    w = px(e.get("w", 46), "x")
    a, dy = fade_rise(t)
    ls, sz = fit(e["t"], "black", 58, w, 170)
    f = font("black", sz); wid = max(f.measureText(l) for l in ls); hh = len(ls) * sz * 1.28
    top = y + dy - hh / 2
    if e.get("label"):
        lf = font("bold", 26); lw = lf.measureText(e["label"]) + 28
        c.drawRect(skia.Rect.MakeXYWH(x - wid / 2, top - 46, lw, 38), P(BLUE if e.get("acc") else INK, a))
        c.drawString(e["label"], x - wid / 2 + 14, top - 17, lf, P(WHITE, a))
    if e.get("acc"):
        marker(c, x - wid / 2 - 12, top + sz * 0.42, wid + 24, hh - sz * 0.5, prog(t, 0.5, 0.12))
    for i, ln in enumerate(ls):
        c.drawString(ln, x - f.measureText(ln) / 2, top + i * sz * 1.28 + sz * 0.95, f, P(INK, a))
    if not e.get("acc"):
        p2 = e_out(prog(t, 0.5, 0.1))
        c.drawRect(skia.Rect.MakeXYWH(x - wid / 2, top + hh + 4, wid * p2, 8), P(BLUE, a))


def r_num(c, e, t, ctx):
    x, y = px(e["x"], "x"), px(e["y"], "y")
    size = {"l": 140, "xl": 200, "xxl": 270}.get(e.get("size", "xl"), 200) if isinstance(e.get("size", "xl"), str) else e["size"]
    color = col(e.get("col", "acc"), BLUE)
    s = str(e["n"]); m = re.fullmatch(r"([\d,]+)(\.\d+)?", s)
    p = e_out(prog(t, 0.95))
    if m and e.get("count", True):
        dec = len(m.group(2)) - 1 if m.group(2) else 0
        v = float(s.replace(",", "")) * p
        shown = f"{v:,.{dec}f}" if "," in s else f"{v:.{dec}f}"
    else:
        shown = s
    a, dy = fade_rise(t, 0.3, 24)
    pop = 1 + 0.06 * math.sin(cl((t - 0.95) / 0.25) * math.pi) if t > 0.95 else 1
    f = font("black", size); uf = font("black", int(size * 0.38))
    unit = e.get("unit", "")
    nw = f.measureText(shown); uw = uf.measureText(unit) if unit else 0
    full = f.measureText(s) + uw
    x0 = x - full / 2
    c.save(); c.translate(x, y + dy); c.scale(pop, pop); c.translate(-x, -(y + dy))
    c.drawString(shown, x0, y + dy + size * 0.36, f, P(color, a))
    if unit:
        c.drawString(unit, x0 + nw + 6, y + dy + size * 0.36, uf, P(color, a))
    c.restore()
    if e.get("label"):
        text(c, e["label"], x, y + size * 0.52 + 10, 42, INK, "bold", "c", maxw=px(e.get("w", 34), "x"), maxh=110, a=a)


def person(c, cx, cy, s, color, a=1.0):
    c.drawCircle(cx, cy - s * 0.30, s * 0.17, P(color, a))
    path = skia.Path()
    path.moveTo(cx - s * 0.24, cy + s * 0.46); path.lineTo(cx - s * 0.24, cy - s * 0.02)
    path.quadTo(cx - s * 0.24, cy - s * 0.10, cx - s * 0.14, cy - s * 0.10); path.lineTo(cx + s * 0.14, cy - s * 0.10)
    path.quadTo(cx + s * 0.24, cy - s * 0.10, cx + s * 0.24, cy - s * 0.02); path.lineTo(cx + s * 0.24, cy + s * 0.46); path.close()
    c.drawPath(path, P(color, a))


def grid_items(c, e, t, ctx, glyph):
    n = int(e["n"]); hit = float(e.get("hit", 0)); per = int(e.get("per", min(n, 10) if n > 10 else n))
    per = max(1, per); rows = math.ceil(n / per)
    size = e.get("size", 110); w = px(e.get("w", 40), "x")
    gap = min(size, w / per)
    cx0, cy0 = px(e["x"], "x"), px(e["y"], "y")
    stag = min(0.05, 0.9 / max(n, 1))
    allin = n * stag + 0.3
    for i in range(n):
        r, k = divmod(i, per)
        x = cx0 - (per - 1) * gap / 2 + k * gap
        y = cy0 - (rows - 1) * gap * 0.62 / 2 + r * gap * 0.62 + (gap * 0.18 if rows > 1 else 0)
        p = prog(t, 0.35, i * stag)
        if p <= 0: continue
        sc = e_back(p) * 1.0
        ishit = i < hit
        hp = e_back(prog(t, 0.45, allin + 0.1 + i * 0.07)) if ishit else 0
        colr = GRAY
        if ishit and hp > 0.05:
            colr = BLUE
        c.save(); c.translate(x, y); s2 = sc * (1 + 0.28 * math.sin(cl(hp) * math.pi) if ishit else 1); c.scale(s2, s2); c.translate(-x, -y)
        glyph(c, x, y, gap * 0.86, colr, p)
        c.restore()
    if e.get("label"):
        a, dy = fade_rise(t, 0.4, 20, allin)
        text(c, e["label"], cx0, cy0 + rows * gap * 0.62 / 2 + gap * 0.55 + dy, 40, INK, "bold", "c", maxw=px(max(e.get("w", 40), 36), "x"), maxh=100, a=a)


def r_people(c, e, t, ctx): grid_items(c, e, t, ctx, lambda c, x, y, s, colr, a: person(c, x, y, s, colr, a))


def building(c, x, y, s, colr, a=1.0):
    c.drawRect(skia.Rect.MakeXYWH(x - s * 0.3, y - s * 0.42, s * 0.6, s * 0.84), P(colr, a))
    for i in range(3):
        for j in range(3):
            c.drawRect(skia.Rect.MakeXYWH(x - s * 0.2 + j * s * 0.15, y - s * 0.32 + i * s * 0.22, s * 0.08, s * 0.12), P(BG, a))


def r_buildings(c, e, t, ctx): grid_items(c, e, t, ctx, building)


def r_boxes(c, e, t, ctx):
    n = int(e["n"]); hit = float(e.get("hit", 0)); cols = int(e.get("cols", 10 if n > 20 else n))
    rows = math.ceil(n / cols); w = px(e.get("w", 30), "x"); cell = min(w / cols, 70); gap = cell * 0.12
    cx0, cy0 = px(e["x"], "x"), px(e["y"], "y")
    for i in range(n):
        r, k = divmod(i, cols)
        p = prog(t, 0.3, i * min(0.02, 1.0 / n))
        if p <= 0: continue
        x = cx0 - cols * cell / 2 + k * cell; y = cy0 - rows * cell / 2 + r * cell
        hp = prog(t, 0.3, 1.0 + i * 0.012) if i < hit else 0
        colr = BLUE if hp > 0.3 else GRAY
        s = e_back(p)
        c.drawRect(skia.Rect.MakeXYWH(x + (cell - (cell - gap) * s) / 2, y + (cell - (cell - gap) * s) / 2, (cell - gap) * s, (cell - gap) * s), P(colr))
    if e.get("label"):
        text(c, e["label"], cx0, cy0 + rows * cell / 2 + 16, 38, INK, "bold", "c", maxw=px(max(w / 19.2, 34), "x"), maxh=90, a=e_out(prog(t, 0.4, 1.0)))


def r_gauge(c, e, t, ctx):
    x, y = px(e["x"], "x"), px(e["y"], "y"); r = px(e.get("r", 9), "y") * 1.9
    colr = col(e.get("col", "acc"), BLUE); pct = num(e["pct"])
    p = e_out(prog(t, 1.0))
    c.drawCircle(x, y, r, P(GRAY, 1, "stroke", r * 0.22))
    rect = skia.Rect.MakeXYWH(x - r, y - r, 2 * r, 2 * r)
    c.drawArc(rect, -90, 360 * pct / 100 * p, False, P(colr, 1, "stroke", r * 0.22, skia.Paint.kButt_Cap))
    text(c, f"{pct * p:.0f}%", x, y, int(r * 0.66), INK, "black", "c", anchor="mid")
    if e.get("label"):
        text(c, e["label"], x, y + r * 1.3, 40, INK, "bold", "c", maxw=px(26, "x"), maxh=100, a=e_out(prog(t, 0.4, 0.5)))


def r_bar(c, e, t, ctx):
    x, y = px(e["x"], "x"), px(e["y"], "y"); w = px(e.get("w", 40), "x"); h = 46
    mx = num(e.get("max", 100), 100) or 100; val = num(e.get("val", e["pct"])); colr = col(e.get("col", "acc"), BLUE)
    p = e_out(prog(t, 0.8))
    if e.get("label"):
        text(c, e["label"], x - w / 2, y - 80, 40, INK, "bold", "l", maxw=w, maxh=60, a=e_out(prog(t, 0.3)))
    c.drawRect(skia.Rect.MakeXYWH(x - w / 2, y - h / 2, w, h), P(GRAY))
    c.drawRect(skia.Rect.MakeXYWH(x - w / 2, y - h / 2, w * cl(val / mx) * p, h), P(colr))
    lab = f"{num(e['pct']) * p:.1f}%"
    text(c, lab, x + w / 2 + 24, y, 52, INK, "black", "l", anchor="mid", a=e_out(prog(t, 0.3, 0.4)))


def r_icon(c, e, t, ctx):
    x, y = px(e["x"], "x"), px(e["y"], "y"); s = e.get("size", 200) * 0.9; nm = e["name"]
    colr = BLUE if e.get("hl") else INK
    a, dy = fade_rise(t, 0.4, 30); sc = 0.8 + 0.2 * e_back(prog(t, 0.45))
    c.save(); c.translate(x, y + dy); c.scale(sc, sc); c.translate(-x, -(y + dy)); y += dy
    if nm == "person":
        person(c, x, y, s, colr, a)
    elif nm == "desk":
        c.drawRect(skia.Rect.MakeXYWH(x - s * 0.5, y - s * 0.1, s, s * 0.1), P(colr, a))
        c.drawRect(skia.Rect.MakeXYWH(x - s * 0.44, y, s * 0.07, s * 0.4), P(colr, a)); c.drawRect(skia.Rect.MakeXYWH(x + s * 0.37, y, s * 0.07, s * 0.4), P(colr, a))
    elif nm == "chair":
        c.drawRect(skia.Rect.MakeXYWH(x - s * 0.2, y - s * 0.45, s * 0.07, s * 0.5), P(colr, a)); c.drawRect(skia.Rect.MakeXYWH(x - s * 0.2, y, s * 0.4, s * 0.07), P(colr, a))
        c.drawRect(skia.Rect.MakeXYWH(x - s * 0.2, y, s * 0.06, s * 0.42), P(colr, a)); c.drawRect(skia.Rect.MakeXYWH(x + s * 0.14, y, s * 0.06, s * 0.42), P(colr, a))
    elif nm == "building":
        building(c, x, y, s, colr, a)
    elif nm == "doc":
        c.drawRect(skia.Rect.MakeXYWH(x - s * 0.3, y - s * 0.42, s * 0.6, s * 0.84), P(WHITE, a)); c.drawRect(skia.Rect.MakeXYWH(x - s * 0.3, y - s * 0.42, s * 0.6, s * 0.84), P(colr, a, "stroke", 6))
        for i in range(4): c.drawLine(x - s * 0.18, y - s * 0.22 + i * s * 0.16, x + s * 0.18, y - s * 0.22 + i * s * 0.16, P(colr, a, "stroke", 6))
    elif nm == "bubble":
        bw, bh = s * 1.0, s * 0.6
        c.drawRoundRect(skia.Rect.MakeXYWH(x - bw / 2, y - bh / 2, bw, bh), 24, 24, P(INK, a))
        pth = skia.Path(); pth.moveTo(x - bw * 0.15, y + bh / 2 - 2); pth.lineTo(x - bw * 0.3, y + bh / 2 + s * 0.2); pth.lineTo(x + bw * 0.02, y + bh / 2 - 2); pth.close(); c.drawPath(pth, P(INK, a))
        if e.get("t"): text(c, e["t"], x, y, int(s * 0.26), WHITE, "black", "c", maxw=bw * 0.86, maxh=bh * 0.8, anchor="mid", a=a)
    elif nm in ("x", "check"):
        colr2 = RED if nm == "x" else GREEN
        c.drawCircle(x, y, s * 0.4, P(colr2, a))
        if nm == "x":
            c.drawLine(x - s * 0.17, y - s * 0.17, x + s * 0.17, y + s * 0.17, P(WHITE, a, "stroke", s * 0.1)); c.drawLine(x - s * 0.17, y + s * 0.17, x + s * 0.17, y - s * 0.17, P(WHITE, a, "stroke", s * 0.1))
        else:
            pth = skia.Path(); pth.moveTo(x - s * 0.18, y); pth.lineTo(x - s * 0.04, y + s * 0.14); pth.lineTo(x + s * 0.2, y - s * 0.14); c.drawPath(pth, P(WHITE, a, "stroke", s * 0.1))
    elif nm == "lamp":
        pth = skia.Path(); pth.moveTo(x - s * 0.1, y - s * 0.3); pth.lineTo(x + s * 0.1, y - s * 0.3); pth.lineTo(x + s * 0.26, y - s * 0.02); pth.lineTo(x - s * 0.26, y - s * 0.02); pth.close(); c.drawPath(pth, P(colr, a))
        c.drawLine(x, y - s * 0.02, x, y + s * 0.4, P(colr, a, "stroke", 8)); c.drawLine(x - s * 0.2, y + s * 0.4, x + s * 0.2, y + s * 0.4, P(colr, a, "stroke", 10))
        pth = skia.Path(); pth.moveTo(x - s * 0.22, y); pth.lineTo(x + s * 0.22, y); pth.lineTo(x + s * 0.4, y + s * 0.4); pth.lineTo(x - s * 0.4, y + s * 0.4); pth.close(); c.drawPath(pth, P(YEL, 0.35 * a))
    elif nm == "money":
        c.drawCircle(x, y, s * 0.36, P(YEL, a)); c.drawCircle(x, y, s * 0.36, P(INK, a, "stroke", 6)); text(c, "¥", x, y, int(s * 0.5), INK, "black", "c", anchor="mid", a=a)
    elif nm == "clock":
        c.drawCircle(x, y, s * 0.38, P(WHITE, a)); c.drawCircle(x, y, s * 0.38, P(colr, a, "stroke", 8))
        c.drawLine(x, y, x, y - s * 0.24, P(colr, a, "stroke", 8)); c.drawLine(x, y, x + s * 0.16, y + s * 0.06, P(colr, a, "stroke", 8))
    elif nm == "arrow":
        c.drawLine(x - s * 0.4, y, x + s * 0.34, y, P(colr, a, "stroke", 14)); pth = skia.Path(); pth.moveTo(x + s * 0.2, y - s * 0.18); pth.lineTo(x + s * 0.42, y); pth.lineTo(x + s * 0.2, y + s * 0.18); c.drawPath(pth, P(colr, a, "stroke", 14))
    c.restore()
    if e.get("label"):
        text(c, e["label"], x, y + s * 0.52, 36, INK, "bold", "c", maxw=px(20, "x"), maxh=80, a=a)


def r_timeline(c, e, t, ctx):
    x, y = px(e["x"], "x"), px(e["y"], "y"); w = px(e.get("w", 80), "x")
    p = e_out(prog(t, 0.7))
    c.drawLine(x - w / 2, y, x - w / 2 + w * p, y, P(INK, 1, "stroke", 8))
    for i, tk in enumerate(e["ticks"]):
        tx = x - w / 2 + w * tk["pos"] / 100
        tp = prog(t, 0.4, 0.3 + i * 0.25)
        if tp <= 0 or tk["pos"] / 100 > p + 0.02: continue
        hl = tk.get("hl")
        h = (110 if hl else 44) * e_back(tp)
        if tk.get("dash"):
            for k in range(6): c.drawLine(tx, y - h * (k / 6), tx, y - h * (k / 6) + h / 12, P(GRAY2, 1, "stroke", 5))
        else:
            c.drawLine(tx, y, tx, y - h, P(BLUE if hl else INK, 1, "stroke", 12 if hl else 6))
        text(c, tk["label"], tx, y - h - 66, 52 if hl else 42, BLUE if hl else INK, "black" if hl else "bold", "c", a=e_out(tp))
    if e.get("end"):
        ep = e_back(prog(t, 0.4, 1.2))
        ew = tw(e["end"], "black", 40) + 44
        c.drawRect(skia.Rect.MakeXYWH(x + w / 2 - ew * ep, y - 34, ew * ep, 68), P(BLUE))
        if ep > 0.9: c.drawString(e["end"], x + w / 2 - ew + 22, y + 14, font("black", 40), P(WHITE))


def r_flow(c, e, t, ctx):
    x, y = px(e["x"], "x"), px(e["y"], "y"); w = px(e.get("w", 80), "x"); ns = e["nodes"]; n = len(ns)
    bw = min(w / n * 0.7, 420); bh = 110; gap = (w - bw * n) / max(1, n - 1) if n > 1 else 0
    for i, nd in enumerate(ns):
        p = e_back(prog(t, 0.4, i * 0.35)); a = e_out(prog(t, 0.3, i * 0.35))
        bx = x - w / 2 + i * (bw + gap) + (w - n * bw - (n - 1) * gap) / 2
        c.save(); c.translate(bx + bw / 2, y); c.scale(p, p); c.translate(-(bx + bw / 2), -y)
        c.drawRect(skia.Rect.MakeXYWH(bx, y - bh / 2, bw, bh), P(BLUE if nd.get("hl") else INK, a))
        text(c, nd["t"], bx + bw / 2, y, 40, WHITE, "black", "c", maxw=bw - 30, maxh=bh - 16, anchor="mid", a=a)
        c.restore()
        if i < n - 1:
            ap = e_out(prog(t, 0.35, i * 0.35 + 0.3)); x0 = bx + bw + 10; x1 = x0 + (gap - 20) * ap
            c.drawLine(x0, y, x1, y, P(INK, 1, "stroke", 8))
            if ap > 0.9:
                pth = skia.Path(); pth.moveTo(x1 - 14, y - 14); pth.lineTo(x1 + 4, y); pth.lineTo(x1 - 14, y + 14); c.drawPath(pth, P(INK, 1, "stroke", 8))
            ed = e.get("edges", [])
            if i < len(ed): text(c, ed[i], (x0 + x1) / 2, y - 60, 30, SUB, "bold", "c", a=ap)


def r_seats(c, e, t, ctx):
    x, y = px(e["x"], "x"), px(e["y"], "y"); w = px(e.get("w", 80), "x"); ls = e["labels"]; n = len(ls); hl = e.get("hl", [])
    step = w / n
    for i, lb in enumerate(ls):
        cx = x - w / 2 + step * (i + 0.5); p = e_back(prog(t, 0.4, i * 0.12)); a = e_out(prog(t, 0.3, i * 0.12))
        colr = BLUE if i in hl else GRAY2
        c.save(); c.translate(cx, y); c.scale(p, p); c.translate(-cx, -y)
        c.drawRect(skia.Rect.MakeXYWH(cx - 32, y - 70, 12, 80), P(colr, a)); c.drawRect(skia.Rect.MakeXYWH(cx - 32, y, 64, 12), P(colr, a))
        c.drawRect(skia.Rect.MakeXYWH(cx - 32, y, 10, 62), P(colr, a)); c.drawRect(skia.Rect.MakeXYWH(cx + 22, y, 10, 62), P(colr, a))
        c.restore()
        text(c, lb, cx, y - 150, 36, BLUE if i in hl else INK, "black" if i in hl else "bold", "c", maxw=step - 14, maxh=80, a=a)


def r_stairs(c, e, t, ctx):
    x, y = px(e["x"], "x"), px(e["y"], "y"); w = px(e.get("w", 40), "x"); h = px(e.get("h", 36), "y"); n = int(e.get("n", 5)); hl = int(e.get("hl", n - 1))
    sw, sh = w / n, h / n; p = e_out(prog(t, 0.9))
    pth = skia.Path(); pth.moveTo(x - w / 2, y + h / 2)
    for i in range(n):
        pth.lineTo(x - w / 2 + i * sw, y + h / 2 - (i + 1) * sh); pth.lineTo(x - w / 2 + (i + 1) * sw, y + h / 2 - (i + 1) * sh)
    c.save(); c.clipRect(skia.Rect.MakeXYWH(x - w / 2 - 10, y - h / 2 - 200, (w + 20) * p, h + 400)); c.drawPath(pth, P(INK, 1, "stroke", 9)); c.restore()
    if p > 0.95:
        person(c, x - w / 2 + hl * sw + sw / 2, y + h / 2 - (hl + 1) * sh - 34, 70, BLUE)
    for i in range(n):
        text(c, f"{i + 1}年", x - w / 2 + i * sw + sw / 2, y + h / 2 + 18, 30, SUB, "bold", "c", a=p)


def r_quote(c, e, t, ctx):
    x, y = px(e["x"], "x"), px(e["y"], "y"); w = px(e.get("w", 56), "x"); h = px(e.get("h", 22), "y")
    a, dy = fade_rise(t, 0.5, 30); y += dy
    c.drawRect(skia.Rect.MakeXYWH(x - w / 2, y - h / 2, 14 * e_out(prog(t, 0.4)), h), P(BLUE, a))
    text(c, "“", x - w / 2 + 40, y - h / 2 - 28, 150, BLUE, "black", "l", a=a)
    text(c, e["t"], x - w / 2 + 50, y - h / 2 + 90, 60, INK, "black", "l", maxw=w - 60, maxh=h - 130, a=a)
    if e.get("who"): text(c, "― " + e["who"], x + w / 2, y + h / 2 - 12, 32, SUB, "bold", "r", maxw=w, a=a)


def r_phone(c, e, t, ctx):
    x, y = px(e["x"], "x"), px(e["y"], "y"); w = px(e.get("w", 22), "x"); h = px(e.get("h", 55), "y")
    a, dy = fade_rise(t, 0.5, 40); y += dy
    c.drawRoundRect(skia.Rect.MakeXYWH(x - w / 2, y - h / 2, w, h), 44, 44, P(INK, a))
    c.drawRoundRect(skia.Rect.MakeXYWH(x - w / 2 + 14, y - h / 2 + 14, w - 28, h - 28), 32, 32, P(WHITE, a))
    if e.get("label"): text(c, e["label"], x, y - h / 2 + 50, 28, SUB, "bold", "c", a=a)
    c.drawRoundRect(skia.Rect.MakeXYWH(x - w / 2 + 34, y - 60, w - 68, 130), 22, 22, P(BLUE, a))
    text(c, e["t"], x, y + 5, 36, WHITE, "black", "c", maxw=w - 100, maxh=120, anchor="mid", a=a)


def r_note(c, e, t, ctx):
    x, y = px(e["x"], "x"), px(e["y"], "y"); w = px(e.get("w", 40), "x")
    a, dy = fade_rise(t, 0.4, 16, 0.2)
    c.drawRect(skia.Rect.MakeXYWH(x - w / 2, y - 22 + dy, 40, 44), P(RED, a)); c.drawString("注", x - w / 2 + 6, y + 12 + dy, font("black", 30), P(WHITE, a))
    text(c, e["t"], x - w / 2 + 56, y - 24 + dy, 32, SUB, "bold", "l", maxw=w - 60, maxh=90, a=a)


def r_line(c, e, t, ctx):
    p = e_out(prog(t, 0.5)); x0, y0, x1, y1 = px(e["x0"], "x"), px(e["y0"], "y"), px(e["x1"], "x"), px(e["y1"], "y")
    c.drawLine(x0, y0, x0 + (x1 - x0) * p, y0 + (y1 - y0) * p, P(col(e.get("col", "ink")), 1, "stroke", 6))


R = {"text": r_text, "chip": r_chip, "num": r_num, "gauge": r_gauge, "bar": r_bar, "people": r_people, "buildings": r_buildings, "boxes": r_boxes,
     "timeline": r_timeline, "flow": r_flow, "quote": r_quote, "phone": r_phone, "icon": r_icon, "stairs": r_stairs, "line": r_line, "note": r_note, "seats": r_seats}


# ---------- シーン種別 ----------
def sc_canvas(c, sp, step, t, ctx):
    for e in sp.get("elements", []):
        at = e.get("at", 0)
        if at > step: continue
        if e.get("type") == "note" and getattr(ctx, "skip_notes", False): continue
        tt = t - 0.0 if at == step else 99.0
        R[e["type"]](c, e, tt, ctx)


def sc_chapter(c, sp, step, t, ctx):
    a, dy = fade_rise(t, 0.6, 50, 0.1)
    n = str(sp.get("n", 1)).zfill(2)
    f = font("black", 420)
    c.drawString(n, 130, 560 + dy, f, P(WHITE, 0.16 * a))
    c.drawString(n, 130, 560 + dy, f, P(WHITE, 0.9 * a, "stroke", 5))
    text(c, f"第{int(sp.get('n', 1))}章", 150, 600 + dy, 44, WHITE, "bold", "l", a=a)
    c.drawRect(skia.Rect.MakeXYWH(150, 668, 560 * e_out(prog(t, 0.7, 0.2)), 8), P(YEL))
    text(c, sp.get("title", ""), 150, 710 + dy, 104, WHITE, "black", "l", maxw=1640, maxh=260, a=a)


VCOL = lambda v: RED if ("誤" in v or "違" in v) else (BLUE if v.strip() in ("正しい", "成り立つ") else AMBER)


def sc_verdict(c, sp, step, t, ctx):
    a, dy = fade_rise(t, 0.5, 30)
    text(c, "仮説", 120, 150, 40, WHITE, "bold", "l", a=a) if False else None
    tag = font("bold", 30); c.drawRect(skia.Rect.MakeXYWH(120, 150 + dy, 96, 46), P(INK, a)); c.drawString("仮説", 140, 185 + dy, tag, P(WHITE, a))
    hy = 220 + dy
    mw, hh = text(c, sp["hypothesis"], 120, hy, 88, INK, "black", "l", maxw=1680, maxh=240, a=a)
    if step >= 1 and ("誤" in sp["verdict"]):
        c.drawRect(skia.Rect.MakeXYWH(110, hy + hh / 2, (mw + 20) * e_out(prog(t if step == 1 else 9, 0.4, 0.0)), 10), P(RED))
    if step >= 1:
        tt = t if step == 1 else 9.0
        p = e_back(prog(tt, 0.5, 0.15)); colr = VCOL(sp["verdict"])
        c.save(); c.translate(960, 600); c.rotate(-4); c.scale(p, p)
        s = sp["verdict"]; fz = 170 if len(s) <= 6 else 120
        wid = tw(s, "black", fz) + 120
        c.drawRect(skia.Rect.MakeXYWH(-wid / 2, -130, wid, 260), P(colr, 0.12))
        c.drawRect(skia.Rect.MakeXYWH(-wid / 2, -130, wid, 260), P(colr, 1, "stroke", 14))
        text(c, s, 0, 0, fz, colr, "black", "c", anchor="mid")
        c.restore()
    if step >= 2:
        tt = t if step == 2 else 9.0
        a2, dy2 = fade_rise(tt, 0.4, 24)
        text(c, sp.get("reason", ""), 120, 800 + dy2, 52, INK, "bold", "l", maxw=1680, maxh=100, a=a2)
        if sp.get("limit"):
            c.drawRect(skia.Rect.MakeXYWH(120, 900 + dy2, 40, 44), P(RED, a2)); c.drawString("注", 126, 934 + dy2, font("black", 30), P(WHITE, a2))
            text(c, sp["limit"], 176, 898 + dy2, 36, SUB, "bold", "l", maxw=1560, maxh=90, a=a2)
    elif step >= 1 and sp.get("reason"):
        a2, dy2 = fade_rise(t if step == 1 else 9, 0.4, 24, 0.7)
        text(c, sp["reason"], 120, 800 + dy2, 52, INK, "bold", "l", maxw=1680, maxh=100, a=a2)


def sc_paper(c, sp, step, t, ctx):
    a, dy = fade_rise(t, 0.6, 40)
    c.drawRect(skia.Rect.MakeXYWH(0, 0, 30, H), P(BLUE))
    text(c, "今日の論文", 120, 150, 36, BLUE, "black", "l", a=a)
    text(c, sp.get("journal", ""), 120, 220 + dy, 132, INK, "black", "l", maxw=1700, maxh=330, a=a)
    marker(c, 112, 520, 360, 14, prog(t, 0.6, 0.3), BLUE)
    text(c, str(sp.get("year", "")), 520, 484, 52, BLUE, "black", "l", a=a)
    a2, dy2 = fade_rise(t, 0.6, 40, 0.25)
    text(c, sp.get("title", ""), 120, 580 + dy2, 50, INK, "bold", "l", maxw=1640, maxh=170, a=a2)
    a3, dy3 = fade_rise(t, 0.6, 30, 0.45)
    text(c, sp.get("authors", ""), 120, 790 + dy3, 40, SUB, "bold", "l", maxw=1640, maxh=60, a=a3)
    text(c, "DOI " + sp.get("doi", ""), 120, 860 + dy3, 30, GRAY2, "med", "l", a=a3)
    if sp.get("scope"):
        c.drawRect(skia.Rect.MakeXYWH(120, 920 + dy3, 40, 44), P(RED, a3)); c.drawString("注", 126, 954 + dy3, font("black", 30), P(WHITE, a3))
        text(c, sp["scope"], 176, 918 + dy3, 32, SUB, "bold", "l", maxw=1580, maxh=70, a=a3)


def sc_bars(c, sp, step, t, ctx):
    a, dy = fade_rise(t, 0.5, 24)
    text(c, sp.get("title", ""), 120, 150 + dy, 56, INK, "black", "l", maxw=1680, maxh=130, a=a)
    vals = sp["values"]; labs = sp["labels"]; n = len(vals); hl = sp.get("highlight", [])
    mx = max(vals) * 1.15 if vals else 1
    x0, x1, yb, yt = 220, 1700, 860, 330
    c.drawLine(x0 - 30, yb, x1 + 30, yb, P(INK, 1, "stroke", 5))
    bw = (x1 - x0) / n * 0.62; stepx = (x1 - x0) / n
    for i, (v, lb) in enumerate(zip(vals, labs)):
        cx = x0 + stepx * (i + 0.5); p = e_out(prog(t, 0.8, 0.15 + i * 0.12)); hh = (yb - yt) * v / mx * p
        colr = BLUE if i in hl else GRAY
        c.drawRect(skia.Rect.MakeXYWH(cx - bw / 2, yb - hh, bw, hh), P(colr))
        text(c, f"{v * p:.1f}{sp.get('unit', '')}", cx, yb - hh - 70, 54, INK, "black", "c", a=e_out(prog(t, 0.3, 0.5 + i * 0.12)))
        text(c, lb, cx, yb + 24, 36, INK, "bold", "c", maxw=stepx - 20, maxh=100)
    if sp.get("schematic") or sp.get("source"):
        text(c, ("イメージ図　" if sp.get("schematic") else "") + (sp.get("source") or ""), 120, 960, 28, SUB, "bold", "l", maxw=1680, maxh=60)


def sc_lines(c, sp, step, t, ctx):
    a, dy = fade_rise(t, 0.5, 24)
    text(c, sp.get("title", ""), 120, 150 + dy, 56, INK, "black", "l", maxw=1680, maxh=130, a=a)
    ser = sp["series"]; allx = [x for s in ser for x in s["x"]]; ally = [y for s in ser for y in s["y"]]
    xa, xb = min(allx), max(allx)
    xb = xb if xb > xa else xa + 1
    ya = min(0, min(ally)); yb_ = max(max(ally), 0.0001) * 1.15 if max(ally) > 0 else 0.0
    X0, X1, Y0, Y1 = 220, 1720, 860, 330
    c.drawLine(X0, Y0, X1, Y0, P(INK, 1, "stroke", 5)); c.drawLine(X0, Y0, X0, Y1, P(INK, 1, "stroke", 5))
    p = e_io(prog(t, 1.6, 0.1))
    for s in ser:
        pts = [(X0 + (x - xa) / (xb - xa) * (X1 - X0), Y0 - (y - ya) / (yb_ - ya) * (Y0 - Y1)) for x, y in zip(s["x"], s["y"])]
        pth = skia.Path(); pth.moveTo(*pts[0])
        for q in pts[1:]: pth.lineTo(*q)
        c.save(); c.clipRect(skia.Rect.MakeXYWH(X0 - 10, 0, (X1 - X0 + 20) * p, H)); c.drawPath(pth, P(col(s.get("col", "acc"), BLUE), 1, "stroke", 10)); c.restore()
    vl = sp.get("vline")
    if vl and p > 0.5:
        vx = X0 + (vl["x"] - xa) / (xb - xa) * (X1 - X0)
        for k in range(14): c.drawLine(vx, Y0 - k * (Y0 - Y1) / 14, vx, Y0 - (k + 0.55) * (Y0 - Y1) / 14, P(RED, 1, "stroke", 5))
        text(c, vl["label"], vx, Y1 - 60, 40, RED, "black", "c", a=e_out(prog(t, 0.4, 1.0)))
    text(c, sp.get("xlabel", ""), (X0 + X1) / 2, Y0 + 24, 34, SUB, "bold", "c")
    text(c, sp.get("ylabel", ""), X0 + 10, Y1 - 100, 34, SUB, "bold", "l")
    if sp.get("schematic") or sp.get("source"):
        text(c, ("イメージ図　" if sp.get("schematic") else "") + (sp.get("source") or ""), 120, 960, 28, SUB, "bold", "l", maxw=1680, maxh=60)


def sc_summary(c, sp, step, t, ctx):
    a, dy = fade_rise(t, 0.5, 24)
    text(c, sp.get("cap", "まとめ"), 120, 120 + dy, 64, INK, "black", "l", a=a)
    c.drawRect(skia.Rect.MakeXYWH(120, 214, 220 * e_out(prog(t, 0.6)), 10), P(BLUE))
    for i, pt in enumerate(sp["points"]):
        p = e_back(prog(t, 0.5, 0.3 + i * 0.3)); a2 = e_out(prog(t, 0.4, 0.3 + i * 0.3))
        y = 300 + i * 150
        c.save(); c.translate(180, y + 40); c.scale(p, p); c.translate(-180, -(y + 40))
        c.drawCircle(180, y + 40, 52, P(BLUE, a2)); text(c, str(i + 1), 180, y + 40, 64, WHITE, "black", "c", anchor="mid", a=a2)
        c.restore()
        text(c, pt, 270, y + 4, 58, INK, "black", "l", maxw=1560, maxh=130, a=a2)
    if sp.get("next"):
        b = e_out(prog(t, 0.6, 1.4))
        c.drawRect(skia.Rect.MakeXYWH(0, 780, W * b, 200), P(INK))
        if b > 0.6:
            lab = sp.get("next_label", "コメントで")
            c.drawRect(skia.Rect.MakeXYWH(120, 804, tw(lab, "black", 30) + 40, 46), P(YEL)); c.drawString(lab, 140, 840, font("black", 30), P(INK))
            text(c, sp["next"], 120, 866, 46, WHITE, "bold", "l", maxw=1680, maxh=110)


def sc_fallback(c, sp, step, t, ctx):
    text(c, sp.get("cap", sp.get("title", "")), 120, 400, 80, INK, "black", "l", maxw=1680, maxh=300)


SC = {"canvas": sc_canvas, "chapter": sc_chapter, "verdict": sc_verdict, "paper": sc_paper, "bars": sc_bars, "lines": sc_lines, "summary": sc_summary}


# ---------- 共通の枠(見出し・出典・字幕・転換) ----------
class Ctx: pass


def header(c, chapter, src, t):
    a = e_out(prog(t, 0.4))
    if chapter:
        c.drawRect(skia.Rect.MakeXYWH(60, 46, 14, 14), P(BLUE, a))
        text(c, chapter, 88, 32, 30, INK, "bold", "l", maxw=1300, maxh=44, a=a)
    if src:
        text(c, "出典  " + src, 60, 84, 26, SUB, "bold", "l", maxw=1500, maxh=40, a=a)


def split_digits(s):
    return re.findall(r"[0-9０-９][0-9０-９,.，．%％]*|[^0-9０-９]+", s)


def subtitle(c, chunk, t_in):
    if not chunk: return
    size = 64
    f = font("black", size)
    while f.measureText(chunk) > 1720 and size > 40:
        size -= 2; f = font("black", size)
    wd = f.measureText(chunk); x0 = (W - wd) / 2; y = BAND_Y + (H - BAND_Y) / 2 + size * 0.34
    a = e_out(prog(t_in, 0.12))
    x = x0
    for seg in split_digits(chunk):
        sw = f.measureText(seg)
        if re.match(r"[0-9０-９]", seg):
            c.drawRect(skia.Rect.MakeXYWH(x - 4, y - size * 0.80, sw + 8, size * 0.98), P(YEL, a))
        x += sw
    c.drawString(chunk, x0, y, f, P(INK, a))


BAND_Y = 944          # これより下は字幕の帯。図はこの上に収める
CS = 0.88             # canvas以外の図の縮小率(上端基準)
_fitcache = {}
_msurf = None


def content_box(sp, step):
    """canvas場面の図(注記を除く)の最終状態の範囲 (x0,y0,x1,y1) を、縮小描画で測る"""
    global _msurf
    key = (json.dumps(sp, sort_keys=True, ensure_ascii=False), step)
    if key in _fitcache:
        return _fitcache[key]
    if _msurf is None:
        _msurf = skia.Surface(480, 270)
    cv = _msurf.getCanvas()
    cv.clear(skia.ColorSetRGB(0xF2, 0xF4, 0xF7))
    cv.save(); cv.scale(0.25, 0.25)
    ctx = Ctx(); ctx.skip_notes = True
    try:
        sc_canvas(cv, sp, step, 99.0, ctx)
    finally:
        cv.restore()
    img = _msurf.makeImageSnapshot()
    arr = np.frombuffer(img.tobytes(), np.uint8).reshape(270, 480, 4)[:, :, :3].astype(int)
    diff = np.abs(arr - np.array([0xF7, 0xF4, 0xF2])).sum(axis=2)    # BGRA順
    ys, xs = np.where(diff > 24)
    box = None if len(xs) == 0 else (xs.min() * 4, ys.min() * 4, (xs.max() + 1) * 4, (ys.max() + 1) * 4)
    _fitcache[key] = box
    return box


def has_note(sp, step):
    return any(e.get("type") == "note" and e.get("at", 0) <= step for e in sp.get("elements", []))


def draw_frame(c, v, line, t, dur, chunk, chunk_t, first_of_scene, prev_bg=None):
    sid = str(line["scene"]); sp = v["scenes"][sid]; step = line["step"]
    ctx = Ctx(); ctx.skip_notes = False
    full = sp["kind"] == "chapter"
    c.drawRect(skia.Rect.MakeXYWH(0, 0, W, H), P(BG))
    if full:
        c.drawRect(skia.Rect.MakeXYWH(0, 0, W, BAND_Y), P(BLUE))
    zp = 1.0 + 0.02 * cl(t / max(dur, 0.1))
    if sp["kind"] == "canvas":
        notes = has_note(sp, step)
        box = content_box(sp, step)
        top, bot = 128, BAND_Y - (120 if notes else 36)
        c.save()
        if box:
            bw, bh = max(box[2] - box[0], 1), max(box[3] - box[1], 1)
            sc_ = max(0.9, min(1.45, 1700 / bw, (bot - top) / bh))
            cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
            tx, ty = W / 2, (top + bot) / 2
            c.translate(tx, ty); c.scale(sc_ * zp, sc_ * zp); c.translate(-cx, -cy)
        ctx.skip_notes = True
        sc_canvas(c, sp, step, t, ctx)
        c.restore()
        for e in sp.get("elements", []):                    # 注記は下の帯の直上に固定
            if e.get("type") == "note" and e.get("at", 0) <= step:
                tt = t if e.get("at", 0) == step else 99.0
                e2 = dict(e, x=50, y=(BAND_Y - 58) / H * 100, w=88)
                r_note(c, e2, tt, ctx)
    else:
        z = CS * zp
        c.save(); c.translate(W / 2, 0); c.scale(z, z); c.translate(-W / 2, 0)
        SC.get(sp["kind"], sc_fallback)(c, sp, step, t, ctx)
        c.restore()
    if not full:
        chap = ""
        for k in sorted(v["scenes"], key=int):
            if int(k) > int(sid): break
            cc = v["scenes"][k].get("chapter")
            if cc is not None: chap = cc
        header(c, chap, sp.get("src", ""), t)
    c.drawRect(skia.Rect.MakeXYWH(0, BAND_Y, W, H - BAND_Y), P(WHITE))
    c.drawRect(skia.Rect.MakeXYWH(0, BAND_Y, W, 3), P(BLUE if full else GRAY))
    subtitle(c, chunk, chunk_t)
    if full and first_of_scene and t < 0.3:
        p = e_io(t / 0.3)
        c.drawRect(skia.Rect.MakeXYWH(W * p, 0, W * (1 - p), BAND_Y), P(INK, 1.0))


def new_surface():
    return skia.Surface(W, H)


_buf = None


def frame_bytes(surface):
    """BGRAの生バイト列(ffmpegへパイプ用)。surface.readPixels は0.5ms"""
    global _buf
    import numpy as np
    if _buf is None:
        _buf = np.empty((H, W, 4), np.uint8)
    info = skia.ImageInfo.Make(W, H, skia.kBGRA_8888_ColorType, skia.kPremul_AlphaType)
    surface.readPixels(info, _buf, W * 4, 0, 0)
    return _buf.tobytes()
