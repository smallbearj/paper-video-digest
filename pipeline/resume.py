# -*- coding: utf-8 -*-
"""動画を見ながら読むレジュメ(HTMLメール)を作る。
材料: video.json(章・判定・数字)、build2/meta.txt(各場面の開始時刻)、mail_body.md(要旨・限界・資料。Claudeが書く)、pick.json
使い方: python resume.py <run_dir>  →  <run_dir>/resume.html, resume.txt
"""
import json, re, sys, html, pathlib

INK, BLUE, GRAY, LINE, YEL, RED = "#12151C", "#2457FF", "#6B7280", "#E5E7EB", "#FFE98A", "#F0443A"


def mmss(sec):
    sec = int(sec)
    return f"{sec // 60}:{sec % 60:02d}"


def e(s):
    return html.escape(str(s))


def inline(s):
    s = e(s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)
    s = re.sub(r"(https?://[^\s<)]+)", r'<a href="\1" style="color:%s">\1</a>' % BLUE, s)
    return s


def scene_starts(run, v):
    """場面ID→開始秒。meta.txtの章は『線に最初に現れる順の場面』と対応する"""
    m = (run / "build2" / "meta.txt").read_text(encoding="utf-8")
    starts = [int(x) / 1000 for x in re.findall(r"START=(\d+)", m)]
    order = []
    for l in v["lines"]:
        if l["scene"] not in order:
            order.append(l["scene"])
    return {sid: starts[i] for i, sid in enumerate(order) if i < len(starts)}


def parse_mail_body(md):
    """mail_body.md を ①〜⑦ の見出しごとに分ける。{番号記号: (見出し, [行])}"""
    secs, cur, head = {}, None, ""
    for ln in md.splitlines():
        mm = re.match(r"^\*\*([①②③④⑤⑥⑦⑧⑨])\s*(.+?)\*\*\s*$", ln.strip())
        if mm:
            cur = mm.group(1); secs[cur] = (mm.group(2), []); continue
        if re.match(r"^\*\*今日の動画", ln.strip()):
            head = re.sub(r"\*\*", "", ln).replace("今日の動画:", "").strip(); continue
        if cur and ln.strip():
            secs[cur][1].append(ln.rstrip())
    return head, secs


def block(title, lines, accent=BLUE):
    rows = []
    for ln in lines:
        s = ln.strip()
        if re.match(r"^[-・*] ", s):
            rows.append(f"<div style='margin:6px 0 6px 4px;padding-left:14px;text-indent:-14px'>・{inline(s[2:])}</div>")
        elif re.match(r"^\d+\. ", s):
            n, rest = s.split(". ", 1)
            rows.append(f"<div style='margin:8px 0;padding-left:30px;text-indent:-30px'><span style='display:inline-block;width:24px;height:24px;line-height:24px;text-align:center;background:{accent};color:#fff;border-radius:12px;font-weight:bold;font-size:13px;margin-right:6px;text-indent:0'>{e(n)}</span>{inline(rest)}</div>")
        else:
            rows.append(f"<div style='margin:6px 0'>{inline(s)}</div>")
    return (f"<div style='margin:26px 0 0'><div style='font-size:13px;font-weight:bold;letter-spacing:.06em;color:{accent};margin-bottom:6px'>{e(title)}</div>"
            + "".join(rows) + "</div>")


def timeline(v, st):
    """章ごとの流れ: 時刻・章タイトル・判定・主な数字"""
    sc = v["scenes"]
    chapters = []   # [(start, title, items)]
    cur = None
    for sid in sorted(sc, key=int):
        s = sc[sid]; t = st.get(int(sid), 0)
        if s["kind"] == "chapter":
            cur = dict(t=t, n=s.get("n"), title=s.get("title", ""), items=[])
            chapters.append(cur); continue
        if cur is None:
            cur = dict(t=0, n=None, title="はじまり(問いと場面)", items=[]); chapters.append(cur)
        if s["kind"] == "verdict":
            cur["items"].append(("verdict", t, s))
        elif s["kind"] == "paper":
            cur["items"].append(("paper", t, s))
        elif s["kind"] == "canvas":
            for el in s.get("elements", []):
                if el.get("type") == "num" and el.get("n") not in (None, "") and el.get("label"):
                    cur["items"].append(("num", t, dict(n=el["n"], unit=el.get("unit", ""), label=el["label"], src=s.get("src", ""))))
    out = []
    for ch in chapters:
        head = (f"第{ch['n']}章 " if ch["n"] else "") + ch["title"]
        out.append(f"<div style='margin:18px 0 4px;padding:10px 12px;background:{INK};color:#fff;border-radius:4px'><span style='color:{YEL};font-weight:bold;margin-right:10px'>{mmss(ch['t'])}</span><b>{e(head)}</b></div>")
        shown = 0
        seen = set()
        for kind, t, d in ch["items"]:
            if kind == "num":
                k = (str(d["n"]), d["unit"])
                if k in seen: continue          # 同じ数字の重複は出さない
                seen.add(k)
            if kind == "paper":
                out.append(f"<div style='margin:8px 0 8px 6px;font-size:14px'><span style='color:{GRAY}'>{mmss(t)}</span>　<b>今日の論文</b>　{e(d.get('journal',''))}({e(d.get('year',''))}) {e(d.get('authors',''))}</div>")
            elif kind == "verdict":
                col = RED if d["verdict"] in ("誤り",) else BLUE
                out.append(f"<div style='margin:10px 0 10px 6px;padding:10px 12px;border-left:5px solid {col};background:#F5F7FA'>"
                           f"<div style='font-size:12px;color:{GRAY}'>{mmss(t)}　{e(d.get('cap','判定'))}</div>"
                           f"<div style='margin:2px 0'>仮説「{e(d['hypothesis'])}」</div>"
                           f"<div style='font-size:17px;font-weight:bold;color:{col}'>判定: {e(d['verdict'])}</div>"
                           f"<div style='font-size:14px'>{e(d.get('reason',''))}</div>"
                           f"<div style='font-size:13px;color:{RED}'>限界: {e(d.get('limit',''))}</div></div>")
            elif kind == "num" and shown < 5:
                shown += 1
                out.append(f"<div style='margin:4px 0 4px 6px;font-size:14px'><span style='color:{GRAY}'>{mmss(t)}</span>　<span style='background:{YEL};padding:0 4px;font-weight:bold'>{e(d['n'])}{e(d['unit'])}</span>　{e(d['label'])}"
                           + (f"<span style='color:{GRAY};font-size:12px'>　({e(d['src'])})</span>" if d["src"] else "") + "</div>")
    return "".join(out)


def build(run):
    run = pathlib.Path(run)
    v = json.loads((run / "video.json").read_text(encoding="utf-8"))
    pk = json.loads((run / "pick.json").read_text(encoding="utf-8"))
    info = json.loads((run / "build_info.json").read_text(encoding="utf-8")) if (run / "build_info.json").exists() else {}
    head, secs = parse_mail_body((run / "mail_body.md").read_text(encoding="utf-8")) if (run / "mail_body.md").exists() else ("", {})
    st = scene_starts(run, v)
    title = head or v.get("name", pk["title"])
    parts = []
    parts.append(f"<div style='font-size:12px;font-weight:bold;letter-spacing:.08em;color:{BLUE}'>今日の論文解説　{e(info.get('minutes',''))}分</div>"
                 f"<div style='font-size:24px;font-weight:900;line-height:1.35;margin:6px 0 10px'>{e(title)}</div>"
                 f"<div style='font-size:13px;color:{GRAY};line-height:1.6'>{e(pk['title'])}<br>{e(pk.get('authors',''))}　<b>{e(pk.get('journal',''))}</b>（{e(pk.get('year',''))}）<br>"
                 f"<a href='https://doi.org/{e(pk['doi'])}' style='color:{BLUE}'>https://doi.org/{e(pk['doi'])}</a></div>")
    for key in ("①", "②"):
        if key in secs:
            parts.append(block(secs[key][0] if key == "②" else "今日の問い", secs[key][1], BLUE))
    parts.append(f"<div style='margin:30px 0 0;font-size:13px;font-weight:bold;letter-spacing:.06em;color:{BLUE}'>動画の流れ(時刻つき。見ながら読めます)</div>" + timeline(v, st))
    for key in ("③", "④", "⑤", "⑥", "⑦"):
        if key in secs:
            parts.append(block(secs[key][0], secs[key][1], RED if key == "④" else BLUE))
    parts.append(f"<div style='margin:34px 0 0;padding-top:14px;border-top:1px solid {LINE};font-size:12px;color:{GRAY};line-height:1.7'>"
                 "音声: VOICEVOX:四国めたん、VOICEVOX:玄野武宏。台本と調査はAIが作りました。重要な数値は、原論文で確認してください。<br>"
                 "添付の動画の画面にも、各数字の出典を表示しています。</div>")
    body = (f"<div style='font-family:\"Hiragino Sans\",Meiryo,\"Noto Sans JP\",sans-serif;color:{INK};max-width:680px;margin:0 auto;padding:18px 16px;line-height:1.75;font-size:15px'>"
            + "".join(parts) + "</div>")
    doc = f"<!doctype html><html><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'></head><body style='margin:0;background:#fff'>{body}</body></html>"
    txt = re.sub(r"<[^>]+>", "", re.sub(r"</div>|<br>", "\n", body))
    (run / "resume.html").write_text(doc, encoding="utf-8")
    (run / "resume.txt").write_text(html.unescape(txt), encoding="utf-8")
    return f"【論文解説】{title[:60]}", doc, html.unescape(txt)


if __name__ == "__main__":
    s, d, t = build(sys.argv[1])
    print("OK", s, len(d))
