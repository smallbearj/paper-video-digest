# -*- coding: utf-8 -*-
"""video.json の検証。違反は全部まとめて返す(Claudeに修正させるため、メッセージは具体的に)。
使い方: python validate.py video.json  →  OKなら終了コード0、NGならエラー一覧を出力して1
"""
import json, re, sys, pathlib

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from paperkit import KINDS, COL, ETYPE_COL, VERDICT_COL
from canvas import ELEMENT_TYPES, ICONS, REQ as EREQ

REQ = {
    "hook": ["big"], "big": ["lines"], "bullets": ["items"], "compare": ["left", "right"],
    "stat": ["num", "label"], "bars": ["labels", "values"], "lines": ["series"],
    "quiz": ["q", "options", "answer"], "flow": ["boxes"], "paper": ["title", "journal", "authors"],
    "summary": ["points"],
    "scene": ["lines"], "evidence": ["etype", "source", "claim"], "dots": ["n_total", "n_hit", "label"],
    "numcompare": ["left", "right"], "verdict": ["hypothesis", "verdict"],
    "canvas": ["elements"], "chapter": ["n", "title"],
}
MIN_CHARS, MAX_CHARS = 4200, 5800
ASCII = re.compile(r"[A-Za-z]")


def check(v):
    E = []
    for k in ("name", "tag", "scenes", "lines"):
        if k not in v:
            E.append(f"トップレベルに '{k}' がない")
    if E:
        return E
    sc = v["scenes"]
    if not (30 <= len(sc) <= 100):
        E.append(f"シーン数は30〜100個にする(現在{len(sc)})。4〜6秒ごとに画面を変える")
    if sorted(map(int, [k for k in sc if str(k).isdigit()])) != list(range(1, len(sc) + 1)):
        E.append("シーンのキーは \"1\" から始まる連番にする")
    for sid, s in sc.items():
        k = s.get("kind")
        if k not in KINDS:
            E.append(f"scene {sid}: kind '{k}' は不正。使えるのは {sorted(KINDS)}"); continue
        for r in REQ[k]:
            if r not in s:
                E.append(f"scene {sid}({k}): 必須項目 '{r}' がない")
        if k not in ("hook", "paper", "scene", "canvas", "chapter") and not s.get("cap"):
            E.append(f"scene {sid}({k}): 章タイトル 'cap' がない")
        if k in ("bars", "lines") and not (s.get("schematic") or s.get("source")):
            E.append(f"scene {sid}({k}): グラフには 'source'(論文のどの表・図か) か 'schematic':true(説明用イメージ図) が必要。実データを捏造しない")
        if k == "bars" and len(s.get("labels", [])) != len(s.get("values", [])):
            E.append(f"scene {sid}: labels と values の長さが違う")
        if k == "bars" and len(s.get("labels", [])) > 8:
            E.append(f"scene {sid}: 棒は8本まで")
        if k == "lines":
            for ss in s.get("series", []):
                if len(ss.get("x", [])) != len(ss.get("y", [])) or len(ss.get("x", [])) < 2:
                    E.append(f"scene {sid}: series の x と y の長さが違う、または2点未満")
        if k == "evidence" and s.get("etype") not in ETYPE_COL:
            E.append(f"scene {sid}: evidence の etype は {list(ETYPE_COL)} のいずれか")
        if k == "verdict" and s.get("verdict") not in VERDICT_COL:
            E.append(f"scene {sid}: verdict は {list(VERDICT_COL)} のいずれか")
        if k == "dots" and not (isinstance(s.get("n_total"), int) and s["n_total"] in (5, 10, 20, 50, 100) and 0 <= float(s.get("n_hit", -1)) <= s["n_total"]):
            E.append(f"scene {sid}: dots の n_total は 5/10/20/50/100、n_hit は 0〜n_total")
        if k == "scene" and not (2 <= len(s.get("lines", [])) <= 5):
            E.append(f"scene {sid}: scene(場面)は 2〜5 行")
        if k == "canvas":
            els = s.get("elements", [])
            if not (1 <= len(els) <= 12):
                E.append(f"scene {sid}: canvas の elements は1〜12個(現在{len(els)})")
            seen = {}
            for j, e in enumerate(els):
                t = e.get("type")
                if t not in ELEMENT_TYPES:
                    E.append(f"scene {sid} element {j}: type '{t}' は不正。{sorted(ELEMENT_TYPES)}"); continue
                for r in EREQ[t]:
                    if r not in e:
                        E.append(f"scene {sid} element {j}({t}): 必須項目 '{r}' がない")
                for ax_ in ("x", "y"):
                    if ax_ in e and not (isinstance(e[ax_], (int, float)) and 3 <= e[ax_] <= 97):
                        E.append(f"scene {sid} element {j}({t}): {ax_} は 3〜97 (%)。字幕帯(下端)と見出し帯(上端)を避け y は 14〜84 を目安に")
                if t == "icon" and e.get("name") not in ICONS:
                    E.append(f"scene {sid} element {j}: icon の name は {sorted(ICONS)}")
                if t in ("people", "boxes", "buildings") and not (isinstance(e.get("n"), int) and 1 <= e["n"] <= 100):
                    E.append(f"scene {sid} element {j}({t}): n は1〜100の整数")
                if t in ("people", "boxes", "buildings") and float(e.get("hit", 0)) > e.get("n", 0):
                    E.append(f"scene {sid} element {j}({t}): hit が n より大きい")
                if t == "text" and len(str(e.get("t", ""))) > 60:
                    E.append(f"scene {sid} element {j}: text は60字以内(画面はキーワードのみ)")
                key = (e.get("at", 0), round(e.get("x", 0) / 6), round(e.get("y", 0) / 6))
                if t != "line" and key in seen:
                    E.append(f"scene {sid}: element {seen[key]} と {j} の位置が近すぎて重なる(x,yをずらす)")
                seen[key] = j
            if s.get("etype") and s["etype"] not in ETYPE_COL:
                E.append(f"scene {sid}: canvas の etype は {list(ETYPE_COL)}")
        if k == "quiz":
            n = len(s.get("options", []))
            if not (2 <= n <= 4) or not isinstance(s.get("answer"), int) or not (0 <= s["answer"] < max(n, 1)):
                E.append(f"scene {sid}: quiz は選択肢2〜4個、answer は 0 始まりの添字")
        if k == "bullets" and len(s.get("items", [])) > 5:
            E.append(f"scene {sid}: bullets は5項目まで(1スライド1メッセージ)")
        if k == "compare":
            for side in ("left", "right"):
                if len(s.get(side, {}).get("items", [])) > 5:
                    E.append(f"scene {sid}: compare の項目は5個まで")
        for c in [s.get("col")] + [i.get("col") for i in s.get("items", []) if isinstance(i, dict)]:
            if c and c not in COL and not str(c).startswith("#"):
                E.append(f"scene {sid}: 色 '{c}' は不正。{list(COL)} から選ぶ")
    ids = sorted(sc, key=int)
    if ids and sc[ids[0]].get("kind") not in ("hook", "scene", "canvas"):
        E.append("最初のシーンは kind=canvas か scene か hook(冒頭の問い／場面)にする")
    kinds = [s.get("kind") for s in sc.values()]
    if kinds.count("chapter") < 4:
        E.append(f"章カード(kind=chapter)を4つ以上(現在{kinds.count('chapter')})。導入のあと『第1章…』と区切る")
    for sid2 in ids[:-1]:
        if sc[sid2].get("kind") == "chapter":
            nxt = sc[str(int(sid2) + 1)] if str(int(sid2) + 1) in sc else {}
            if not nxt.get("chapter"):
                E.append(f"章カード scene {sid2} の次のシーンに chapter(例:'第{sc[sid2].get('n')}章 ○○。')を付ける")
    if kinds.count("scene") + sum(1 for s in sc.values() if s.get("kind") == "canvas" and s.get("is_scene")) < 2:
        E.append("場面描写(kind=scene)を最低2つ入れる(冒頭と、冒頭への回収)")
    if kinds.count("verdict") < 2:
        E.append("仮説→判定(kind=verdict)を最低2回入れる")
    ev = [s for s in sc.values() if s.get("kind") == "evidence" or (s.get("kind") == "canvas" and s.get("etype"))]
    if len(ev) < 6:
        E.append(f"証拠のシーン(evidence、または etype 付き canvas)は最低6枚(現在{len(ev)})。統計・研究・事例など種類を変える")
    if len({e.get("etype") for e in ev}) < 3:
        E.append("証拠の etype は3種類以上(統計/研究/事例/推測/不在/会社の言い分)")
    if not any(e.get("etype") in ("不在", "推測") for e in ev):
        E.append("証拠に etype=不在 か 推測 を最低1つ入れる(分からないことを分からないと言う)")
    vis = {"people", "boxes", "buildings", "gauge", "bar"}
    if not any(k in ("dots", "numcompare") for k in kinds) and not any(e.get("type") in vis for s in sc.values() if s.get("kind") == "canvas" for e in s.get("elements", [])):
        E.append("数字を体感させる図(people/boxes/buildings/gauge/bar、または dots/numcompare)を最低1つ入れる")
    GRAPHIC = {"num", "gauge", "bar", "people", "buildings", "boxes", "timeline", "flow", "quote", "phone", "icon", "stairs", "seats"}
    cvs = [s for s in sc.values() if s.get("kind") == "canvas"]
    textonly = [s for s in cvs if not any(e.get("type") in GRAPHIC for e in s.get("elements", []))]
    if cvs and len(textonly) > 0.15 * len(cvs):
        E.append(f"文字だけの画面(図の部品が1つもない canvas)が多い({len(textonly)}/{len(cvs)})。15%以下にする。数字・人・時間軸・矢印・椅子・階段・スマホ等の図で見せる")
    for sid_, s_ in sc.items():
        for e_ in s_.get("elements", []):
            lim = 24 if e_.get("type") == "text" else 28
            if e_.get("type") in ("text", "chip") and len(str(e_.get("t", ""))) > lim:
                E.append(f"scene {sid_}: 画面の文字は{lim}字以内(ナレーションの文を写さない): {str(e_.get('t'))[:20]}…")
    nsrc = sum(1 for s in sc.values() if s.get("kind") == "canvas" and s.get("src"))
    if nsrc < 6:
        E.append(f"出典つき canvas(src を付けた図)が少ない({nsrc})。数字の図には src(機関・調査名・年)を付ける")
    pid = next((int(i) for i in ids if sc[i].get("kind") == "paper"), None)
    if pid is None:
        E.append("論文カード(kind=paper)がない。論文紹介パート(掲載誌・要旨・新規性・限界)を入れる")
    else:
        pos = ids.index(str(pid)) / max(1, len(ids) - 1)
        if pos > 0.7:
            E.append("論文カードが後ろすぎる。論文紹介パートはC区間の頭(全体の25〜55%付近)に置く")
        alltext = "".join(l.get("say", "") for l in v["lines"])
        for w_, why in (("新し", "新規性(この論文が新しい点)"), ("従来", "従来研究との差"), ("限界", "限界"), ("掲載", "掲載誌(どの雑誌か)")):
            if w_ not in alltext and not (w_ == "限界" and ("言い切れ" in alltext or "言えない" in alltext)):
                E.append(f"論文紹介パートに「{w_}」を含む台詞がない: {why}を言う")
    L = v["lines"]
    total = 0
    used = set()
    for i, ln in enumerate(L):
        tag = f"lines[{i}]"
        if str(ln.get("scene")) not in sc:
            E.append(f"{tag}: scene {ln.get('scene')} は存在しない"); continue
        used.add(str(ln["scene"]))
        if not isinstance(ln.get("step"), int):
            E.append(f"{tag}: step は整数")
        say, sub = ln.get("say", ""), ln.get("sub", "")
        if not say or not sub:
            E.append(f"{tag}: say(読み上げ用)と sub(字幕)の両方が必要"); continue
        if ASCII.search(say):
            m = ASCII.findall(say)
            E.append(f"{tag}: say にアルファベット {''.join(m[:6])} が残っている。カタカナ/ひらがなにする(例: DID→ディーアイディー)")
        if len(say) > 90:
            E.append(f"{tag}: say が長すぎる({len(say)}字)。1行は90字以内、できれば20〜40字の短文にする")
        who = ln.get("who", "A")
        if who not in ("A", "B"):
            E.append(f"{tag}: who は A(解説役)か B(聞き手)")
        if who == "B" and len(say) > 30:
            E.append(f"{tag}: 聞き手(B)の台詞は30字以内の短い問いにする({len(say)}字)")
        total += len(say)
    nb = sum(1 for l in L if l.get("who") == "B")
    if not (0.10 * len(L) <= nb <= 0.28 * len(L)):
        E.append(f"聞き手(B)の台詞は全体の10〜28%({int(0.10*len(L))}〜{int(0.28*len(L))}行)。現在{nb}行。深い問い(なぜ/本当か/もし違ったら)と引用の読み上げに使う")
    nq = sum(1 for l in L if l.get("who") == "B" and ("？" in l.get("say", "")))
    if nb and nq < nb * 0.5:
        E.append("聞き手(B)の台詞の半分以上は問い(？で終わる)にする")
    if L and L[0].get("who") == "B":
        E.append("最初の台詞は解説役(A)にする")
    for sid in sc:
        if sid not in used:
            E.append(f"scene {sid} に台詞(lines)が1つもない")
    allsay = "".join(l.get("say", "") for l in L)
    if allsay.count("つまり") < 8:
        E.append(f"『つまり』による数字の言い換えが少ない({allsay.count('つまり')}回)。数字ごとに自然頻度(10人に1人など)へ言い換える")
    if len(re.findall(r"ところが|しかし|ただし", allsay)) < 5:
        E.append("『ところが/しかし/ただし』による反転・限定が少ない(5回以上)")
    if len(L) < 70:
        E.append(f"lines が少ない({len(L)})。1文ずつ区切って70行以上にする")
    if total < MIN_CHARS:
        E.append(f"ナレーション合計 {total}字 は短い(目安 {MIN_CHARS}〜{MAX_CHARS}字、12〜18分)")
    if total > MAX_CHARS:
        E.append(f"ナレーション合計 {total}字 は長い(目安 {MIN_CHARS}〜{MAX_CHARS}字)")
    # 台詞は scene の昇順で並ぶこと
    seq = [int(l["scene"]) for l in L if str(l.get("scene")).isdigit()]
    if seq != sorted(seq):
        E.append("lines は scene 番号の昇順に並べる")
    return E


if __name__ == "__main__":
    v = json.load(open(sys.argv[1], encoding="utf-8"))
    errs = check(v)
    if errs:
        print("\n".join("- " + e for e in errs))
        sys.exit(1)
    print("OK")
