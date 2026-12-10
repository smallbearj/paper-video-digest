# -*- coding: utf-8 -*-
"""論文解説動画の描画部品。video.json のシーン仕様(JSON)から 1920x1080 のスライドを描く。
自動で折り返し・縮小して、はみ出しを防ぐ。色は名前で指定する。
"""
import math
import numpy as np
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import canvas
import matplotlib.patheffects as pe
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
from matplotlib.patches import FancyBboxPatch, Rectangle, FancyArrowPatch

for f in ("BIZ-UDGothicR.ttc", "BIZ-UDGothicB.ttc"):
    try:
        fm.fontManager.addfont(rf"C:\Windows\Fonts\{f}")
    except Exception:
        pass
plt.rcParams.update({"font.family": ["BIZ UDGothic", "Yu Gothic", "DejaVu Sans"], "mathtext.fontset": "cm",
                     "axes.unicode_minus": False})

BG, PANEL, TEXT, DIM = "#0a0f1c", "#141c2e", "#e9edf5", "#6f7f99"
COL = {"blue": "#8aa4cc", "orange": "#e0b453", "red": "#d9645a", "purple": "#a597cf",
       "green": "#6fb59a", "yellow": "#e0b453", "dim": "#6f7f99", "text": "#e9edf5", "acc": "#e0b453", "steel": "#8aa4cc"}
W, H = 1920, 1080
PX = 100 / 72.0  # 1pt = 1.389px (dpi=100)

KINDS = {"hook", "big", "bullets", "compare", "stat", "bars", "lines", "quiz", "flow", "paper", "summary",
         "scene", "evidence", "dots", "numcompare", "verdict", "canvas", "chapter"}


def col(c, default="dim"):
    return COL.get(c, c if isinstance(c, str) and c.startswith("#") else COL[default])


def clen(s):
    """見た目の幅(全角=1, 半角=0.55)"""
    return sum(1.0 if ord(ch) > 0x2E80 else 0.58 for ch in s)


def wrap(s, size, maxw):
    """maxw(px)に収まるよう文字数で折り返す(日本語は禁則を簡易処理)"""
    per = max(4, int(maxw / (size * PX)))
    out = []
    for para in str(s).split("\n"):
        cur, w = "", 0.0
        for ch in para:
            cw = 1.0 if ord(ch) > 0x2E80 else 0.58
            if w + cw > per and cur:
                if ch in "、。，．）」』】!?！？・:：%％" and len(cur) > 1:
                    cur += ch; out.append(cur); cur, w = "", 0.0; continue
                out.append(cur); cur, w = "", 0.0
            cur += ch; w += cw
        out.append(cur)
    return "\n".join(out)


def fit(s, size, maxw, maxh, min_size=16, ls=1.35):
    """幅と高さに収まる最大のフォントサイズ(<=size)と、折り返し済み文字列を返す"""
    sz = size
    while True:
        t = wrap(s, sz, maxw)
        n = t.count("\n") + 1
        if n * sz * PX * ls <= maxh or sz <= min_size:
            return t, sz
        sz -= 2


def T(ax, x, y, s, size=28, color=TEXT, ha="left", weight="normal", va="center", maxw=None, maxh=None, ls=1.35, **kw):
    s = str(s)
    if maxw:
        s, size = fit(s, size, maxw, maxh or 10 ** 6, ls=ls)
    return ax.text(x, y, s, size=size, color=color, ha=ha, va=va, weight=weight, linespacing=ls, **kw)


def card(ax, x, y, w, h, ec=DIM, fc=PANEL, lw=2.5, alpha=1.0):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=22", fc=fc, ec=ec, lw=lw, alpha=alpha))


def ease(p):
    return p * p * (3 - 2 * p)


def base(idx, total, cap, tag, nocap=False, chapter="", src=""):
    fig = plt.figure(figsize=(W / 100, H / 100), dpi=100, facecolor=BG)
    ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, W); ax.set_ylim(H, 0); ax.axis("off")
    ax.add_patch(Rectangle((0, 0), W, H, fc=BG, ec="none"))
    # 薄い格子
    for gx in range(0, W, 120):
        ax.plot([gx, gx], [0, H], color="#10172a", lw=1, zorder=0)
    for gy in range(0, H, 120):
        ax.plot([0, W], [gy, gy], color="#10172a", lw=1, zorder=0)
    if chapter:
        T(ax, 60, 44, chapter, 20, DIM, maxw=1400, maxh=40)
    if src:
        T(ax, 60, 90, "✱ " + src, 24, COL["acc"], weight="bold", maxw=1500, maxh=40)
    T(ax, W - 60, 44, "VOICEVOX:四国めたん", 14, "#4a5873", ha="right")
    if cap and not nocap:
        T(ax, 80, 140, cap, 38, TEXT, weight="bold", maxw=1760, maxh=60)
        ax.plot([80, W - 80], [190, 190], color="#27324c", lw=2)
    ax.add_patch(Rectangle((0, H - 6), W * (idx + 1) / max(1, total), 6, fc=COL["acc"], ec="none", alpha=0.7))
    return fig, ax


def s_chapter(ax, sp, step, p):
    c = COL["acc"]
    n = str(sp.get("n", 1)).zfill(2)
    t = ax.text(W - 200, 330, n, size=190, color="none", ha="right", va="center", weight="bold")
    t.set_path_effects([pe.withStroke(linewidth=2.5, foreground=c)])
    T(ax, 160, 520, sp.get("kicker", "調査ノート"), 24, DIM)
    ax.plot([160, W - 160], [560, 560], color=c, lw=2.5)
    ax.add_patch(plt.matplotlib.patches.FancyArrowPatch((W - 160, 560), (W - 180, 560), arrowstyle="-|>", mutation_scale=22, color=c))
    T(ax, 160, 620, f"第{int(sp.get('n', 1))}章", 34, c, weight="bold")
    T(ax, 160, 730, sp.get("title", ""), 64, TEXT, weight="bold", maxw=1600, maxh=220)


def s_canvas(fig, ax, sp, step, p):
    canvas.draw_canvas(fig, ax, sp, step, p)


# ---------------- シーン ----------------
def s_hook(ax, sp, step, p):
    kick = sp.get("kicker", "")
    if kick:
        T(ax, W / 2, 250, kick, 28, col(sp.get("col", "yellow")), "center", "bold")
    if sp.get("num"):
        T(ax, W / 2, 440, sp["num"], 150, col(sp.get("col", "yellow")), "center", "bold", maxw=1700, maxh=220)
        T(ax, W / 2, 640, sp.get("big", ""), 54, TEXT, "center", "bold", maxw=1600, maxh=200)
    else:
        T(ax, W / 2, 470, sp.get("big", ""), 76, TEXT, "center", "bold", maxw=1620, maxh=420, ls=1.45)
    if step >= 1 and sp.get("sub"):
        T(ax, W / 2, 830, sp["sub"], 36, col("yellow"), "center", "bold", maxw=1600, maxh=140)


def s_big(ax, sp, step, p):
    lines = sp["lines"]
    y = sp.get("y0", 330)
    for i, ln in enumerate(lines):
        if step >= ln.get("at", i):
            T(ax, W / 2, y, ln["t"], ln.get("size", 52), col(ln.get("col", "text"), "text"), "center", "bold",
              maxw=1640, maxh=ln.get("h", 160))
        y += ln.get("dy", 140)


def s_bullets(ax, sp, step, p):
    items = sp["items"]; n = len(items)
    top, bottom, gap = 215, 975, 18
    h = min(210, (bottom - top - gap * (n - 1)) / n)
    for i, it in enumerate(items):
        at = it.get("at", i)
        if step < at:
            continue
        y = top + i * (h + gap)
        c = col(it.get("col", "dim"))
        card(ax, 80, y, 1760, h, ec=c, lw=6 if step == at else 3)
        if it.get("b"):
            T(ax, 120, y + h * 0.28, it["h"], 32, c, weight="bold", maxw=1680, maxh=h * 0.4)
            T(ax, 120, y + h * 0.68, it["b"], 27, TEXT, maxw=1680, maxh=h * 0.42)
        else:
            T(ax, 120, y + h / 2, it["h"], 34, TEXT, weight="bold", maxw=1680, maxh=h * 0.8)


def s_compare(ax, sp, step, p):
    for k, side in enumerate(("left", "right")):
        if step < k:
            continue
        d = sp[side]; c = col(d.get("col", "blue" if k == 0 else "orange"))
        x = 80 + k * 920
        card(ax, x, 225, 840, 620, ec=c, lw=6 if step == k else 3)
        T(ax, x + 420, 290, d["title"], 38, c, "center", "bold", maxw=780, maxh=80)
        items = d.get("items", [])
        for j, it in enumerate(items[:5]):
            T(ax, x + 50, 400 + j * 110, "・" + it, 30, TEXT, maxw=740, maxh=100)
    if step >= 1:
        T(ax, W / 2, 595, "vs", 30, DIM, "center", "bold", bbox=dict(boxstyle="circle", fc=BG, ec=DIM))


def s_stat(ax, sp, step, p):
    c = col(sp.get("col", "green"))
    if sp.get("label_top"):
        T(ax, W / 2, 270, sp["label_top"], 36, DIM, "center", "bold", maxw=1600, maxh=100)
    T(ax, W / 2, 470, sp["num"], 170, c, "center", "bold", maxw=1700, maxh=260)
    T(ax, W / 2, 680, sp["label"], 44, TEXT, "center", "bold", maxw=1600, maxh=160)
    if step >= 1 and sp.get("vs"):
        card(ax, 260, 790, 1400, 160, ec=col("yellow"), lw=4)
        T(ax, W / 2, 870, sp["vs"], 34, TEXT, "center", "bold", maxw=1300, maxh=130)


def _chart_axes(fig, sp):
    a = fig.add_axes([0.08, 0.17, 0.86, 0.60])
    a.set_facecolor("#111d31")
    for s in a.spines.values():
        s.set_color("#3a4d6b")
    a.tick_params(colors=DIM, labelsize=20)
    a.set_axisbelow(True)
    a.grid(axis="y", color="#22324d", lw=1)
    return a


def _chart_footer(ax, sp):
    if sp.get("schematic"):
        T(ax, 80, 1030, "※ 説明用のイメージ図です（実データではありません）", 20, col("red"))
    elif sp.get("source"):
        T(ax, 80, 1030, "出典: " + sp["source"], 20, DIM, maxw=1700, maxh=34)


def s_bars(fig, ax, sp, step, p):
    T(ax, 80, 215, sp.get("title", ""), 32, TEXT, weight="bold", maxw=1760, maxh=50)
    a = _chart_axes(fig, sp)
    labels, vals = sp["labels"], [float(v) for v in sp["values"]]
    hi = set(sp.get("highlight", []))
    cs = [col(sp.get("hcol", "green")) if i in hi else col("blue") for i in range(len(vals))]
    k = ease(min(1, max(0, p)))
    bars = a.bar(range(len(vals)), [v * k for v in vals], color=cs, width=0.55)
    a.set_xticks(range(len(vals))); a.set_xticklabels(labels, color=TEXT, fontsize=22)
    lo = min(0, min(vals)); up = max(0, max(vals))
    pad = (up - lo) * 0.18 or 1
    a.set_ylim(lo - (pad if lo < 0 else 0), up + pad)
    if lo < 0: a.axhline(0, color=DIM, lw=1.5)
    unit = sp.get("unit", "")
    if k > 0.98:
        for i, v in enumerate(vals):
            a.text(i, v + (pad * 0.12 if v >= 0 else -pad * 0.25), f"{v:g}{unit}", ha="center", color=TEXT, fontsize=26, weight="bold")
    if sp.get("ylabel"):
        a.set_ylabel(sp["ylabel"], color=DIM, fontsize=20)
    _chart_footer(ax, sp)


def s_lines(fig, ax, sp, step, p):
    T(ax, 80, 215, sp.get("title", ""), 32, TEXT, weight="bold", maxw=1760, maxh=50)
    a = _chart_axes(fig, sp)
    cs = ["blue", "orange", "green", "purple"]
    k = ease(min(1, max(0, p)))
    for i, s in enumerate(sp["series"]):
        x = np.array(s["x"], float); y = np.array(s["y"], float)
        xe = x.min() + (x.max() - x.min()) * k
        m = x <= xe + 1e-9
        c = col(s.get("col", cs[i % 4]))
        a.plot(x[m], y[m], color=c, lw=5, marker="o", ms=9, label=s.get("name", ""))
    if sp.get("vline") is not None:
        v = sp["vline"]
        a.axvline(v["x"], color=col("red"), lw=3, ls="--")
        a.text(v["x"], a.get_ylim()[1], " " + v.get("label", ""), color=col("red"), fontsize=22, va="top")
    if len(sp["series"]) > 1:
        a.legend(facecolor=PANEL, edgecolor="#3a4d6b", labelcolor=TEXT, fontsize=22, loc="best")
    if sp.get("xlabel"): a.set_xlabel(sp["xlabel"], color=DIM, fontsize=22)
    if sp.get("ylabel"): a.set_ylabel(sp["ylabel"], color=DIM, fontsize=22)
    _chart_footer(ax, sp)


def s_quiz(ax, sp, step, p):
    T(ax, W / 2, 285, sp["q"], 50, TEXT, "center", "bold", maxw=1640, maxh=200, ls=1.4)
    opts = sp["options"]; n = len(opts)
    bw = (1760 - 40 * (n - 1)) / n
    for i, o in enumerate(opts):
        x = 80 + i * (bw + 40)
        ok = step >= 1 and i == sp.get("answer", 0)
        dim = step >= 1 and not ok
        c = col("green") if ok else (col("dim") if dim else col(["blue", "orange", "purple", "yellow"][i % 4]))
        card(ax, x, 520, bw, 280, ec=c, lw=8 if ok else 3, alpha=0.45 if dim else 1.0)
        T(ax, x + bw / 2, 590, "ABCD"[i], 44, c, "center", "bold")
        T(ax, x + bw / 2, 700, o, 32, TEXT, "center", "bold", maxw=bw - 60, maxh=170)
    if step >= 1 and sp.get("explain"):
        T(ax, W / 2, 900, sp["explain"], 34, col("yellow"), "center", "bold", maxw=1640, maxh=120)
    elif step < 1:
        T(ax, W / 2, 900, "あなたの予想は？（少しだけ考えてみてください）", 30, DIM, "center")


def s_flow(ax, sp, step, p):
    boxes = sp["boxes"]; n = len(boxes); gap = 70
    bw = (1760 - gap * (n - 1)) / n
    y, h = sp.get("y", 360), 280
    for i, b in enumerate(boxes):
        at = b.get("at", i)
        if step < at:
            continue
        x = 80 + i * (bw + gap)
        c = col(b.get("col", "blue"))
        card(ax, x, y, bw, h, ec=c, lw=6 if step == at else 3)
        T(ax, x + bw / 2, y + h * (0.32 if b.get("sub") else 0.5), b["t"], 34, c, "center", "bold", maxw=bw - 40, maxh=h * 0.45)
        if b.get("sub"):
            T(ax, x + bw / 2, y + h * 0.70, b["sub"], 26, TEXT, "center", maxw=bw - 40, maxh=h * 0.4)
        if i < n - 1 and step > at:
            T(ax, x + bw + gap / 2, y + h / 2, "▶", 30, DIM, "center")


def s_paper(ax, sp, step, p):
    card(ax, 120, 230, 1680, 700, ec=col("blue"), lw=4)
    T(ax, 180, 300, sp.get("journal", "") + (f"（{sp['year']}）" if sp.get("year") else ""), 32, col("blue"), weight="bold", maxw=1560, maxh=60)
    T(ax, 180, 460, sp.get("title", ""), 44, TEXT, weight="bold", maxw=1560, maxh=240, ls=1.35)
    T(ax, 180, 650, sp.get("authors", ""), 32, TEXT, maxw=1560, maxh=100)
    if sp.get("doi"):
        T(ax, 180, 780, "DOI: " + sp["doi"], 26, DIM, maxw=1560, maxh=40)
    T(ax, 180, 860, "この動画で確認した範囲: " + sp.get("scope", ""), 26, col("yellow"), maxw=1560, maxh=40)


def s_summary(ax, sp, step, p):
    pts = sp["points"]; n = len(pts)
    h = min(150, 560 / max(1, n))
    for i, t in enumerate(pts):
        if step >= i:
            c = col(["blue", "orange", "green", "purple", "yellow"][i % 5])
            y = 215 + i * (h + 14)
            card(ax, 80, y, 1760, h, ec=c, lw=6 if step == i else 3)
            T(ax, 130, y + h / 2, str(i + 1), 44, c, weight="bold")
            T(ax, 220, y + h / 2, t, 32, TEXT, weight="bold" if step == i else "normal", maxw=1560, maxh=h * 0.85)
    if step >= n and sp.get("next"):
        y = 215 + n * (h + 14) + 6
        card(ax, 80, y, 1760, 975 - y, ec=col("yellow"), lw=6)
        T(ax, 120, y + 40, sp.get("next_label", "次に考えたい問い"), 24, col("yellow"), weight="bold")
        T(ax, 120, y + (975 - y) * 0.62, sp["next"], 32, TEXT, weight="bold", maxw=1680, maxh=(975 - y) * 0.6)


ETYPE_COL = {"統計": "blue", "研究": "purple", "事例": "orange", "推測": "yellow", "不在": "red", "会社の言い分": "green"}


def s_scene(ax, sp, step, p):
    """場面描写: 二人称・現在形の短い行を、1行ずつ静かに出す"""
    L = sp["lines"]; n = len(L)
    ax.add_patch(Rectangle((140, 250), 8, 640, fc=col("yellow"), ec="none", alpha=0.8))
    dy = min(150, 620 / max(1, n))
    for i, t in enumerate(L):
        at = sp.get("ats", list(range(n)))[i] if sp.get("ats") else i
        if step < at:
            continue
        a = 1.0 if step == at else 0.55
        c = col("text") if step == at else DIM
        T(ax, 200, 300 + i * dy, t, 46, c, weight="bold", maxw=1500, maxh=dy * 0.9, alpha=a)


def s_evidence(ax, sp, step, p):
    et = sp.get("etype", "統計"); c = col(ETYPE_COL.get(et, "blue"))
    card(ax, 80, 225, 1760, 730, ec=c, lw=5)
    ax.add_patch(FancyBboxPatch((120, 255), 230, 64, boxstyle="round,pad=0,rounding_size=14", fc=c, ec="none"))
    T(ax, 235, 288, et, 32, BG, "center", "bold")
    T(ax, 380, 288, sp.get("source", ""), 30, DIM, maxw=1400, maxh=60)
    if sp.get("num"):
        T(ax, 120, 400, sp.get("claim", ""), 38, TEXT, weight="bold", maxw=1680, maxh=160, ls=1.4)
    else:
        T(ax, 120, 560, sp.get("claim", ""), 56, TEXT, weight="bold", maxw=1640, maxh=420, ls=1.5)
    if sp.get("num"):
        T(ax, 480, 640, sp["num"], 130, c, "center", "bold", maxw=800, maxh=190)
    if step >= 1 and sp.get("plain"):
        T(ax, 1300, 640, sp["plain"], 56, col("yellow"), "center", "bold", maxw=800, maxh=190)
        T(ax, 880, 640, "つまり", 30, DIM, "center")
    if step >= 2 and sp.get("compare"):
        T(ax, W / 2, 850, sp["compare"], 34, TEXT, "center", maxw=1640, maxh=90)


def s_dots(ax, sp, step, p):
    n = int(sp["n_total"]); k = float(sp["n_hit"])
    c = col(sp.get("col", "orange"))
    per = 10 if n > 10 else n
    rows = math.ceil(n / per)
    size = min(110, 1000 / per) if n <= 10 else 58
    gx = 1600 / per if n <= 10 else 80
    x0 = (W - gx * (per - 1)) / 2
    y0 = 380 if rows == 1 else 300
    rs = size * 1.45 if n <= 10 else 52
    hit = k if step >= 1 else 0
    for i in range(n):
        r, cc = divmod(i, per)
        x, y = x0 + cc * gx, y0 + r * (rs if rows > 1 else 0)
        on = i < math.ceil(hit - 1e-9)
        fc = c if on else "#2a3b57"
        rad = size * (0.28 if n <= 10 else 0.19)
        ax.add_patch(plt.Circle((x, y - rad * 1.25), rad, fc=fc, ec="none"))
        ax.add_patch(FancyBboxPatch((x - rad * 1.2, y - rad * 0.5), rad * 2.4, rad * 2.2, boxstyle="round,pad=0,rounding_size=%f" % (rad * 0.8), fc=fc, ec="none"))
    T(ax, W / 2, 215, sp.get("title", ""), 34, DIM, "center", maxw=1700, maxh=60)
    T(ax, W / 2, 800 if rows == 1 else 850, sp.get("label", ""), 44, TEXT, "center", "bold", maxw=1700, maxh=130)
    if step >= 1 and sp.get("label_hit"):
        T(ax, W / 2, 900 if rows == 1 else 935, sp["label_hit"], 36, c, "center", "bold", maxw=1700, maxh=80)
    if sp.get("source"):
        T(ax, 80, 1030, "出典: " + sp["source"], 20, DIM, maxw=1700, maxh=34)


def s_numcompare(ax, sp, step, p):
    for k, side in enumerate(("left", "right")):
        if step < k:
            continue
        d = sp[side]; c = col(d.get("col", "blue" if k == 0 else "orange"))
        x = 80 + k * 920
        card(ax, x, 240, 840, 640, ec=c, lw=6 if step == k else 3)
        T(ax, x + 420, 330, d["label"], 38, c, "center", "bold", maxw=780, maxh=100)
        T(ax, x + 420, 560, d["num"], 150, TEXT, "center", "bold", maxw=780, maxh=230)
        if d.get("plain"):
            T(ax, x + 420, 770, d["plain"], 34, col("yellow"), "center", "bold", maxw=780, maxh=100)
    if step >= 1:
        T(ax, W / 2, 560, "vs", 30, DIM, "center", "bold", bbox=dict(boxstyle="circle", fc=BG, ec=DIM))
    if step >= 2 and sp.get("note"):
        T(ax, W / 2, 960, sp["note"], 32, TEXT, "center", "bold", maxw=1700, maxh=70)
    if sp.get("source"):
        T(ax, 80, 1030, "出典: " + sp["source"], 20, DIM, maxw=1700, maxh=34)


VERDICT_COL = {"正しい": "green", "半分正しい": "yellow", "誤り": "red", "分からない": "dim", "条件つきで正しい": "yellow"}


def s_verdict(ax, sp, step, p):
    card(ax, 80, 225, 1760, 210, ec=col("blue"), lw=3)
    T(ax, 120, 262, "仮説", 26, col("blue"), weight="bold")
    T(ax, 120, 355, sp["hypothesis"], 42, TEXT, weight="bold", maxw=1680, maxh=130)
    if step >= 1:
        vc = col(VERDICT_COL.get(sp["verdict"], "yellow"))
        ax.add_patch(FancyBboxPatch((560, 480), 800, 170, boxstyle="round,pad=0,rounding_size=24", fc="none", ec=vc, lw=10))
        T(ax, W / 2, 565, "判定：" + sp["verdict"], 72, vc, "center", "bold", maxw=760, maxh=130)
        if sp.get("reason"):
            T(ax, W / 2, 735, sp["reason"], 36, TEXT, "center", "bold", maxw=1640, maxh=130)
    if step >= 2 and sp.get("limit"):
        card(ax, 80, 830, 1760, 130, ec=col("red"), lw=3)
        T(ax, 120, 862, "ただし", 24, col("red"), weight="bold")
        T(ax, 120, 920, sp["limit"], 30, TEXT, maxw=1680, maxh=70)


def draw(fig, ax, sp, step, p):
    k = sp["kind"]
    if k in ("bars", "lines"):
        {"bars": s_bars, "lines": s_lines}[k](fig, ax, sp, step, p)
    elif k == "canvas":
        s_canvas(fig, ax, sp, step, p)
    elif k == "chapter":
        s_chapter(ax, sp, step, p)
    else:
        {"hook": s_hook, "big": s_big, "bullets": s_bullets, "compare": s_compare, "stat": s_stat,
         "quiz": s_quiz, "flow": s_flow, "paper": s_paper, "summary": s_summary,
         "scene": s_scene, "evidence": s_evidence, "dots": s_dots, "numcompare": s_numcompare, "verdict": s_verdict}[k](ax, sp, step, p)


def render(task):
    """task = (out_png, video_json_path, scene_id, step, p, idx, total)"""
    import json
    out, vj, sid, step, p, idx, total = task
    v = json.load(open(vj, encoding="utf-8"))
    sp = v["scenes"][str(sid)]
    chapter = ""
    for k in sorted(v["scenes"], key=int):
        if int(k) > int(sid):
            break
        c = v["scenes"][k].get("chapter")
        if c is not None:
            chapter = c
    nocap = sp["kind"] in ("hook", "paper", "scene", "canvas", "chapter") or sp.get("nocap")
    fig, ax = base(idx, total, sp.get("cap", ""), v.get("tag", ""), nocap, "" if sp["kind"] == "chapter" else chapter, sp.get("src", ""))
    draw(fig, ax, sp, step, p)
    fig.savefig(out, dpi=100, facecolor=BG)
    plt.close(fig)
    return out
