# -*- coding: utf-8 -*-
"""canvas: 自由配置の図解部品。台本(JSON)の elements を順に描く。
座標は画面の % (x:0-100, y:0-100)。y は上が0。字幕帯(下端 約14%)と見出し帯(上端 約13%)を避けて配置する。
各 element は at(step) 以降に表示。at==現在step のものは p(0→1) でアニメーション(カウントアップ、伸びる等)。
"""
import math
import numpy as np
from matplotlib.patches import FancyBboxPatch, Rectangle, Circle, Wedge, Polygon, FancyArrowPatch
import matplotlib.patheffects as pe

W, H = 1920, 1080
PX = 100 / 72.0
BG = "#0a0f1c"; PANEL = "#141c2e"; PANEL2 = "#1b2640"; LINE = "#3b4a68"; TEXT = "#e9edf5"; DIM = "#6f7f99"
ACC = "#e0b453"; RED = "#d9645a"; GREEN = "#6fb59a"; STEEL = "#8aa4cc"
COLS = {"text": TEXT, "acc": ACC, "dim": DIM, "red": RED, "green": GREEN, "steel": STEEL}
SIZES = {"s": 26, "m": 34, "l": 48, "xl": 76, "xxl": 120}
ELEMENT_TYPES = {"text", "chip", "num", "gauge", "bar", "people", "buildings", "boxes", "timeline", "flow", "quote",
                 "phone", "icon", "stairs", "line", "note", "seats"}
ICONS = {"person", "desk", "chair", "building", "doc", "bubble", "x", "check", "lamp", "money", "clock", "arrow"}


def px(v, axis):  # % -> px
    return v / 100.0 * (W if axis == "x" else H)


def C(c, d="text"):
    return COLS.get(c, c if isinstance(c, str) and c.startswith("#") else COLS[d])


def ease(p): return p * p * (3 - 2 * p)


def clen_w(s, size):
    return sum((1.0 if ord(ch) > 0x2E80 else 0.58) for ch in s) * size * PX


def wrapfit(s, size, maxw, maxh=10 ** 6, ls=1.4, min_size=14):
    sz = size
    while True:
        per = max(3, int(maxw / (sz * PX)))
        out = []
        for para in str(s).split("\n"):
            cur, w = "", 0.0
            for ch in para:
                cw = 1.0 if ord(ch) > 0x2E80 else 0.58
                if w + cw > per and cur:
                    out.append(cur); cur, w = "", 0.0
                cur += ch; w += cw
            out.append(cur)
        if len(out) * sz * PX * ls <= maxh or sz <= min_size:
            return "\n".join(out), sz
        sz -= 2


def T(ax, x, y, s, size=34, color=TEXT, ha="left", weight="normal", va="center", maxw=None, maxh=None, alpha=1.0, style="normal", ls=1.4):
    s = str(s)
    if maxw:
        s, size = wrapfit(s, size, maxw, maxh or 10 ** 6, ls=ls)
    return ax.text(x, y, s, size=size, color=color, ha=ha, va=va, weight=weight, alpha=alpha, style=style, linespacing=ls)


def card(ax, x, y, w, h, ec=LINE, fc=PANEL, lw=2.0, alpha=1.0, r=16):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle=f"round,pad=0,rounding_size={r}", fc=fc, ec=ec, lw=lw, alpha=alpha))


def person(ax, x, y, s, fc, ec="none", lw=0):
    """x,y = 足元の中心。s = 全身の高さ(px)"""
    r = s * 0.14
    ax.add_patch(Circle((x, y - s + r), r, fc=fc, ec=ec, lw=lw))
    ax.add_patch(FancyBboxPatch((x - s * 0.17, y - s + r * 2.35), s * 0.34, s * 0.62 - r * 0.2,
                                boxstyle=f"round,pad=0,rounding_size={s*0.1}", fc=fc, ec=ec, lw=lw))


def building(ax, x, y, w, h, fc, ec, lw=2.5, windows=True):
    ax.add_patch(Rectangle((x, y - h), w, h, fc=fc, ec=ec, lw=lw))
    if windows:
        cols, rows = 3, 3
        ww, wh = w / (cols * 2 + 1), h / (rows * 2 + 2)
        for r in range(rows):
            for c in range(cols):
                ax.add_patch(Rectangle((x + ww * (1 + 2 * c), y - h + wh * (1 + 2 * r)), ww, wh, fc="none", ec=ec, lw=1.2))
    ax.add_patch(Rectangle((x + w * 0.42, y - h * 0.22), w * 0.16, h * 0.22, fc="none", ec=ec, lw=1.5))


def p_of(e, step, p):
    at = e.get("at", 0)
    return p if at == step else 1.0


# ---- 各部品 ----
def e_text(ax, e, pp):
    size = SIZES.get(e.get("size", "m"), e.get("size", 34) if isinstance(e.get("size"), (int, float)) else 34)
    c = C(e.get("col", "text"))
    s = e["t"]
    if e.get("mark"):
        s = "✱ " + s
    ha = {"l": "left", "c": "center", "r": "right"}[e.get("align", "c")]
    T(ax, px(e["x"], "x"), px(e["y"], "y"), s, size, c, ha, "bold" if e.get("bold", True) else "normal",
      maxw=px(e.get("w", 70), "x"), maxh=px(e.get("h", 22), "y"), alpha=min(1, pp * 1.6))


def e_chip(ax, e, pp):
    w, h = px(e.get("w", 36), "x"), px(e.get("h", 14), "y")
    x, y = px(e["x"], "x") - w / 2, px(e["y"], "y") - h / 2
    c = ACC if e.get("acc") else LINE
    card(ax, x, y, w, h, ec=c, fc=PANEL2, lw=2.5 if e.get("acc") else 1.8, alpha=min(1, pp * 1.6))
    if e.get("label"):
        T(ax, x + 24, y + h * 0.2, e["label"], 20, ACC if e.get("acc") else DIM, weight="bold", alpha=min(1, pp * 1.6))
    T(ax, x + w / 2, y + h * (0.58 if e.get("label") else 0.5), e["t"], e.get("fs", 40), TEXT, "center", "bold",
      maxw=w - 50, maxh=h * 0.7, alpha=min(1, pp * 1.6))


def e_num(ax, e, pp):
    size = SIZES.get(e.get("size", "xl"), 76)
    c = C(e.get("col", "acc"))
    s = str(e["n"])
    if e.get("count", True) and pp < 1:
        try:
            v = float(s.replace(",", ""))
            dec = len(s.split(".")[1]) if "." in s else 0
            s = f"{v * ease(pp):,.{dec}f}" if "," in s else f"{v * ease(pp):.{dec}f}"
        except ValueError:
            pass
    x, y = px(e["x"], "x"), px(e["y"], "y")
    t = ax.text(x, y, s, size=size, color=c, ha="center", va="center", weight="bold", family="DejaVu Sans")
    # 単位は数字の右に
    if e.get("unit"):
        wpx = len(s) * size * PX * 0.62
        ax.text(x + wpx / 2 + 12, y + size * PX * 0.18, e["unit"], size=size * 0.38, color=TEXT, ha="left", va="center", weight="bold")
    if e.get("label"):
        T(ax, x, y + size * PX * 0.78, e["label"], e.get("lsize", 30), DIM if not e.get("lbright") else TEXT, "center", "bold", maxw=px(e.get("w", 40), "x"), maxh=120)


def e_gauge(ax, e, pp):
    x, y, r = px(e["x"], "x"), px(e["y"], "y"), px(e.get("r", 9), "x")
    pct = float(e["pct"]) * ease(pp)
    ax.add_patch(Wedge((x, y), r, 0, 360, width=r * 0.18, fc=PANEL2, ec="none"))
    ax.add_patch(Wedge((x, y), r, -90, -90 + 360 * pct / 100.0, width=r * 0.18, fc=C(e.get("col", "acc")), ec="none"))
    T(ax, x, y, f"{pct:.0f}%" if float(e["pct"]).is_integer() else f"{pct:.1f}%", 44, TEXT, "center", "bold")
    if e.get("label"):
        T(ax, x, y + r + 50, e["label"], 28, DIM, "center", "bold", maxw=px(30, "x"), maxh=100)


def e_bar(ax, e, pp):
    w, h = px(e.get("w", 55), "x"), 38
    x, y = px(e["x"], "x") - w / 2, px(e["y"], "y")
    pct = float(e["pct"])
    scale = float(e.get("max", 100))
    ax.add_patch(FancyBboxPatch((x, y - h / 2), w, h, boxstyle="round,pad=0,rounding_size=6", fc=PANEL2, ec="none"))
    fw = max(6, w * pct / scale * ease(pp))
    ax.add_patch(FancyBboxPatch((x, y - h / 2), fw, h, boxstyle="round,pad=0,rounding_size=6", fc=C(e.get("col", "acc")), ec="none"))
    T(ax, x + w + 24, y, e.get("val", f"{pct:g}%"), 46, TEXT, weight="bold", alpha=min(1, pp * 2))
    if e.get("label"):
        T(ax, x, y - h / 2 - 28, e["label"], 28, DIM, weight="bold", maxw=w, maxh=60)


def e_people(ax, e, pp):
    n, hit = int(e["n"]), float(e.get("hit", 0))
    w = px(e.get("w", 70), "x")
    per = int(e.get("per", n if n <= 25 else 25))
    rows = math.ceil(n / per)
    gx = w / per
    s = min(gx * 1.5, float(e.get("size", 120)))
    x0, y0 = px(e["x"], "x") - w / 2 + gx / 2, px(e["y"], "y")
    c = C(e.get("col", "acc"))
    k = math.ceil(hit * ease(pp) - 1e-9) if e.get("grow") else math.ceil(hit - 1e-9)
    for i in range(n):
        r, cc = divmod(i, per)
        on = i < k
        person(ax, x0 + cc * gx, y0 + r * s * 1.15, s, c if on else "#26324e")
    if e.get("label"):
        T(ax, px(e["x"], "x"), y0 + rows * s * 1.15 + 20, e["label"], 28, DIM, "center", "bold", maxw=w, maxh=80)


def e_buildings(ax, e, pp):
    n, hit = int(e["n"]), int(e.get("hit", 0))
    w = px(e.get("w", 70), "x")
    gx = w / n
    bw = min(gx * 0.7, 150)
    x0, y0 = px(e["x"], "x") - w / 2 + (gx - bw) / 2, px(e["y"], "y")
    for i in range(n):
        on = i < hit
        building(ax, x0 + i * gx, y0, bw, bw * 1.1, "#2a2a1a" if on else PANEL, ACC if on else LINE, 3.5 if on else 2)
    if e.get("label"):
        T(ax, px(e["x"], "x"), y0 + 50, e["label"], 28, DIM, "center", "bold", maxw=w, maxh=80)


def e_boxes(ax, e, pp):
    n, hit = int(e["n"]), int(e.get("hit", 0))
    cols = int(e.get("cols", 20 if n > 50 else 10))
    rows = math.ceil(n / cols)
    w = px(e.get("w", 45), "x")
    g = w / cols
    x0, y0 = px(e["x"], "x") - w / 2, px(e["y"], "y") - rows * g / 2
    k = math.ceil(hit * ease(pp) - 1e-9)
    for i in range(n):
        r, c = divmod(i, cols)
        on = i < k
        ax.add_patch(Rectangle((x0 + c * g + g * 0.1, y0 + r * g + g * 0.1), g * 0.8, g * 0.8, fc=ACC if on else "#26324e", ec="none"))


def e_timeline(ax, e, pp):
    x0, x1, y = px(e["x"] - e.get("w", 70) / 2, "x"), px(e["x"] + e.get("w", 70) / 2, "x"), px(e["y"], "y")
    ax.add_patch(FancyArrowPatch((x0, y), (x1, y), arrowstyle="-|>", mutation_scale=26, color=LINE, lw=3))
    for t in e.get("ticks", []):
        tx = x0 + (x1 - x0) * float(t["pos"]) / 100.0
        hl = t.get("hl"); col = ACC if hl else DIM
        if t.get("dash"):
            ax.plot([tx, tx], [y - 90, y], color=col, lw=2, ls=(0, (3, 3)))
        elif hl:
            ax.plot([tx, tx], [y - 190 * ease(pp), y], color=ACC, lw=8, solid_capstyle="butt")
        else:
            ax.plot([tx, tx], [y - 14, y + 14], color=LINE, lw=3)
        T(ax, tx, y - (205 if hl else 110) if t.get("up", True) else y + 50, t["label"], 40 if hl else 28, TEXT if hl else DIM, "center", "bold", maxw=px(14, "x"), maxh=100)
    if e.get("end"):
        card(ax, x1 - px(12, "x"), y - 38, px(12, "x"), 76, ec=LINE, fc=PANEL2)
        T(ax, x1 - px(6, "x"), y, e["end"], 32, TEXT, "center", "bold", maxw=px(11, "x"), maxh=60)


def e_flow(ax, e, pp):
    nodes = e["nodes"]; n = len(nodes)
    w = px(e.get("w", 80), "x"); gap = px(6, "x")
    bw = (w - gap * (n - 1)) / n; bh = px(e.get("h", 14), "y")
    x0, yc = px(e["x"], "x") - w / 2, px(e["y"], "y")
    for i, nd in enumerate(nodes):
        if nd.get("at", 0) > e.get("_step", 99) and nd.get("at") is not None:
            continue
        x = x0 + i * (bw + gap)
        hl = nd.get("hl")
        card(ax, x, yc - bh / 2, bw, bh, ec=ACC if hl else LINE, fc=PANEL2, lw=3 if hl else 1.8)
        T(ax, x + bw / 2, yc, nd["t"], 34, TEXT, "center", "bold", maxw=bw - 30, maxh=bh - 16)
        if i < n - 1:
            ax.add_patch(FancyArrowPatch((x + bw + 8, yc), (x + bw + gap - 8, yc), arrowstyle="-|>", mutation_scale=22, color=DIM, lw=2.5))
            if e.get("edges") and i < len(e["edges"]) and e["edges"][i]:
                T(ax, x + bw + gap / 2, yc - bh / 2 - 6, e["edges"][i], 22, DIM, "center", maxw=gap + 100, maxh=40)


def e_quote(ax, e, pp):
    w, h = px(e.get("w", 46), "x"), px(e.get("h", 20), "y")
    x, y = px(e["x"], "x") - w / 2, px(e["y"], "y") - h / 2
    card(ax, x, y, w, h, ec=LINE, fc=PANEL2, alpha=min(1, pp * 1.6))
    T(ax, x + w / 2, y + h / 2 - (14 if e.get("who") else 0), "「" + e["t"] + "」", 38, TEXT, "center", "bold", maxw=w - 60, maxh=h - 50, alpha=min(1, pp * 1.6), style="italic")
    if e.get("who"):
        T(ax, x + w - 30, y + h - 30, "—— " + e["who"], 22, DIM, "right", alpha=min(1, pp * 1.6))


def e_phone(ax, e, pp):
    w, h = px(e.get("w", 20), "x"), px(e.get("h", 52), "y")
    x, y = px(e["x"], "x") - w / 2, px(e["y"], "y") - h / 2
    card(ax, x, y, w, h, ec=TEXT, fc=BG, lw=3, r=36, alpha=min(1, pp * 1.6))
    T(ax, x + w / 2, y + 40, e.get("label", "相談"), 20, DIM, "center")
    T(ax, x + w / 2, y + h / 2, "「" + e["t"] + "」", 34, TEXT, "center", "bold", maxw=w - 50, maxh=h - 140, alpha=min(1, pp * 1.6))


def e_icon(ax, e, pp):
    name = e["name"]; x, y = px(e["x"], "x"), px(e["y"], "y"); s = float(e.get("size", 240))
    c = ACC if e.get("hl") else TEXT
    fc = "none"
    if name == "person":
        person(ax, x, y + s / 2, s, "none", c, 3)
    elif name == "desk":
        person(ax, x - s * 0.15, y + s * 0.5, s * 0.8, "none", c, 3)
        ax.add_patch(Rectangle((x - s * 0.1, y + s * 0.12), s * 0.9, s * 0.08, fc="none", ec=c, lw=3))
        ax.add_patch(Rectangle((x + s * 0.2, y - s * 0.12), s * 0.45, s * 0.24, fc="none", ec=c, lw=3))
    elif name == "chair":
        ax.add_patch(Rectangle((x - s * 0.2, y - s * 0.5), s * 0.4, s * 0.45, fc="none", ec=c, lw=3))
        ax.add_patch(Rectangle((x - s * 0.28, y - s * 0.05), s * 0.56, s * 0.08, fc="none", ec=c, lw=3))
        ax.plot([x - s * 0.2, x - s * 0.2], [y + s * 0.03, y + s * 0.5], color=c, lw=3)
        ax.plot([x + s * 0.2, x + s * 0.2], [y + s * 0.03, y + s * 0.5], color=c, lw=3)
    elif name == "building":
        building(ax, x - s * 0.3, y + s * 0.5, s * 0.6, s, "none", c, 3)
    elif name == "doc":
        ax.add_patch(FancyBboxPatch((x - s * 0.3, y - s * 0.4), s * 0.6, s * 0.8, boxstyle="round,pad=0,rounding_size=8", fc="#efe6cf" if e.get("hl") else PANEL2, ec=c, lw=3))
        for i in range(4):
            ax.plot([x - s * 0.18, x + s * 0.18], [y - s * 0.2 + i * s * 0.14] * 2, color="#7a6a40" if e.get("hl") else LINE, lw=3)
    elif name == "bubble":
        ax.add_patch(FancyBboxPatch((x - s * 0.7, y - s * 0.3), s * 1.4, s * 0.6, boxstyle="round,pad=0,rounding_size=20", fc=BG, ec=c, lw=3))
        ax.add_patch(Polygon([(x - s * 0.1, y + s * 0.3), (x + s * 0.1, y + s * 0.3), (x, y + s * 0.5)], fc=BG, ec=c, lw=3))
        T(ax, x, y, e.get("t", ""), 38, TEXT, "center", "bold", maxw=s * 1.3, maxh=s * 0.5)
    elif name == "x":
        ax.plot([x - s * 0.25, x + s * 0.25], [y - s * 0.25, y + s * 0.25], color=ACC if not e.get("red") else RED, lw=8)
        ax.plot([x - s * 0.25, x + s * 0.25], [y + s * 0.25, y - s * 0.25], color=ACC if not e.get("red") else RED, lw=8)
    elif name == "check":
        ax.plot([x - s * 0.25, x - s * 0.05, x + s * 0.3], [y, y + s * 0.22, y - s * 0.25], color=GREEN, lw=9)
    elif name == "lamp":
        ax.add_patch(Polygon([(x - s * 0.1, y - s * 0.4), (x + s * 0.1, y - s * 0.4), (x + s * 0.5, y + s * 0.6), (x - s * 0.5, y + s * 0.6)], fc="#e0b45322", ec="none"))
        ax.add_patch(Rectangle((x - s * 0.12, y - s * 0.46), s * 0.24, s * 0.08, fc=c, ec="none"))
    elif name == "money":
        ax.add_patch(Circle((x, y), s * 0.35, fc="none", ec=ACC, lw=4))
        T(ax, x, y, "¥", int(s * 0.3), ACC, "center", "bold")
    elif name == "clock":
        ax.add_patch(Circle((x, y), s * 0.35, fc="none", ec=c, lw=4))
        ax.plot([x, x], [y, y - s * 0.22], color=c, lw=4); ax.plot([x, x + s * 0.15], [y, y], color=c, lw=4)
    elif name == "arrow":
        ax.add_patch(FancyArrowPatch((x - s / 2, y), (x + s / 2, y), arrowstyle="-|>", mutation_scale=30, color=c, lw=4))
    if e.get("label"):
        T(ax, x, y + s * 0.62, e["label"], 28, ACC if e.get("hl") else DIM, "center", "bold", maxw=px(18, "x"), maxh=80)


def e_seats(ax, e, pp):
    labels = e["labels"]; n = len(labels); hl = e.get("hl", [])
    w = px(e.get("w", 84), "x"); gx = w / n
    x0, y0 = px(e["x"], "x") - w / 2 + gx / 2, px(e["y"], "y")
    for i, lb in enumerate(labels):
        on = i in hl
        cx = x0 + i * gx
        if on:
            ax.add_patch(Polygon([(cx - 22, y0 - 150), (cx + 22, y0 - 150), (cx + 95, y0 + 70), (cx - 95, y0 + 70)], fc="#e0b45318", ec="none"))
        c = ACC if on else LINE
        ax.add_patch(Rectangle((cx - 28, y0 - 95), 56, 62, fc="none", ec=c, lw=3))
        ax.add_patch(Rectangle((cx - 40, y0 - 33), 80, 12, fc="none", ec=c, lw=3))
        ax.plot([cx - 30, cx - 30], [y0 - 21, y0 + 40], color=c, lw=3); ax.plot([cx + 30, cx + 30], [y0 - 21, y0 + 40], color=c, lw=3)
        card(ax, cx - gx * 0.42, y0 - 190, gx * 0.84, 54, ec=LINE, fc=PANEL2, lw=1.5, r=8)
        T(ax, cx, y0 - 163, lb, 24, TEXT, "center", "bold", maxw=gx * 0.8, maxh=48)


def e_stairs(ax, e, pp):
    n, hl = int(e.get("n", 5)), int(e.get("hl", -1))
    w, h = px(e.get("w", 40), "x"), px(e.get("h", 34), "y")
    x0, y0 = px(e["x"], "x") - w / 2, px(e["y"], "y") + h / 2
    sw, sh = w / n, h / n
    xs, ys = [x0], [y0]
    for i in range(n):
        xs += [x0 + i * sw, x0 + (i + 1) * sw]; ys += [y0 - (i + 1) * sh, y0 - (i + 1) * sh]
    ax.plot(xs[1:], ys[1:], color=LINE, lw=4)
    for i in range(n):
        T(ax, x0 + (i + 0.5) * sw, y0 + 34, f"{i+1}年", 22, DIM, "center")
    if hl >= 0:
        person(ax, x0 + (hl + 0.5) * sw, y0 - (hl + 1) * sh - 6, 90, ACC)


def e_line(ax, e, pp):
    ax.plot([px(e["x0"], "x"), px(e["x1"], "x")], [px(e["y0"], "y"), px(e["y1"], "y")], color=C(e.get("col", "dim")), lw=e.get("lw", 3), ls=(0, (4, 4)) if e.get("dash") else "-")


def e_note(ax, e, pp):
    w = px(e.get("w", 58), "x")
    x, y = px(e["x"], "x") - w / 2, px(e["y"], "y")
    card(ax, x, y - 30, w, 60, ec=LINE, fc=PANEL, lw=1.5, r=8)
    ax.add_patch(Rectangle((x + 14, y - 15), 34, 30, fc=LINE, ec="none"))
    T(ax, x + 31, y, "注", 22, TEXT, "center", "bold")
    T(ax, x + 66, y, e["t"], 24, DIM, maxw=w - 90, maxh=50)


RENDER = {"text": e_text, "chip": e_chip, "num": e_num, "gauge": e_gauge, "bar": e_bar, "people": e_people,
          "buildings": e_buildings, "boxes": e_boxes, "timeline": e_timeline, "flow": e_flow, "quote": e_quote,
          "phone": e_phone, "icon": e_icon, "stairs": e_stairs, "line": e_line, "note": e_note, "seats": e_seats}

REQ = {"text": ["t", "x", "y"], "chip": ["t", "x", "y"], "num": ["n", "x", "y"], "gauge": ["pct", "x", "y"], "bar": ["pct", "x", "y"],
       "people": ["n", "x", "y"], "buildings": ["n", "x", "y"], "boxes": ["n", "x", "y"], "timeline": ["ticks", "x", "y"],
       "flow": ["nodes", "x", "y"], "quote": ["t", "x", "y"], "phone": ["t", "x", "y"], "icon": ["name", "x", "y"],
       "stairs": ["x", "y"], "line": ["x0", "y0", "x1", "y1"], "note": ["t", "x", "y"], "seats": ["labels", "x", "y"]}


def draw_canvas(fig, ax, sp, step, p):
    for e in sp.get("elements", []):
        at = e.get("at", 0)
        if step < at:
            continue
        e = dict(e); e["_step"] = step
        RENDER[e["type"]](ax, e, p_of(e, step, p))
