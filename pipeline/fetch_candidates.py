# -*- coding: utf-8 -*-
"""Crossref から定義済みジャーナルの新着論文を集め、人事経済学/HRM/インサイダー関連度でスコア付けして
candidates.json を出力する。履歴にある論文は除外。
使い方: python fetch_candidates.py <出力candidates.json> [--days 60]
"""
import sys, json, re, time, datetime, pathlib, random, html
import requests

ROOT = pathlib.Path(__file__).resolve().parent.parent
CFG = json.loads((ROOT / "config" / "journals.json").read_text(encoding="utf-8"))
HIST = ROOT / "state" / "history.json"
UA = {"User-Agent": "paper-video-digest/1.0 (personal research digest)"}
SEL = "DOI,title,author,container-title,issued,published-online,published-print,abstract,type,URL,subject"


def get(url, params, tries=4):
    for k in range(tries):
        try:
            r = requests.get(url, params=params, headers=UA, timeout=60)
            if r.status_code == 200:
                return r.json()["message"]
            if r.status_code in (429, 500, 502, 503, 504):
                time.sleep(3 * (k + 1)); continue
            return None
        except Exception:
            time.sleep(3 * (k + 1))
    return None


def clean_abs(a):
    if not a: return ""
    a = re.sub(r"<[^>]+>", " ", a)
    a = html.unescape(re.sub(r"\s+", " ", a)).strip()
    return re.sub(r"^(Abstract|ABSTRACT)\s*", "", a)


def date_of(it):
    for k in ("published-online", "issued", "published-print"):
        d = it.get(k, {}).get("date-parts", [[None]])[0]
        if d and d[0]:
            return "-".join(f"{x:02d}" if i else str(x) for i, x in enumerate(d))
    return ""


def score(title, abstract):
    t = (title + " " + abstract).lower() + " "
    s = 0
    for w, kws in CFG["keywords"].items():
        for kw in kws:
            if kw in t:
                s += int(w) * (2 if kw in title.lower() else 1)
    return s


def main():
    out = pathlib.Path(sys.argv[1])
    days = int(sys.argv[sys.argv.index("--days") + 1]) if "--days" in sys.argv else 60
    since = (datetime.date.today() - datetime.timedelta(days=days)).isoformat()
    hist = json.loads(HIST.read_text(encoding="utf-8")) if HIST.exists() else {"picked": []}
    seen = {p["doi"].lower() for p in hist["picked"]}
    bad = CFG["exclude_title"]
    cands, report = [], []
    lanes = [dict(j, lane="journal") for j in CFG["journals"]] + \
            [dict(l, lane="WP", tier="WP", issn=[]) for l in CFG["preprint_lanes"]]
    for j in lanes:
        items, used = [], None
        if j["lane"] == "journal":
            for issn in j["issn"]:
                m = get(f"https://api.crossref.org/journals/{issn}/works",
                        dict(filter=f"from-created-date:{since},type:journal-article", rows=200, select=SEL, sort="created", order="desc"))
                if m and m["items"]:
                    items, used = m["items"], issn; break
        else:
            m = get("https://api.crossref.org/works",
                    dict(filter=f"prefix:{j['prefix']},from-created-date:{since}", rows=1000, select=SEL, sort="created", order="desc"))
            items = m["items"] if m else []
        report.append((j["name"], len(items)))
        for it in items:
            yr = (it.get("issued", {}).get("date-parts", [[None]])[0] or [None])[0]
            if yr and yr < datetime.date.today().year - 1:
                continue  # 過去論文の再登録を除く
            title = clean_abs((it.get("title") or [""])[0])
            if not title or any(b in title.lower() for b in bad):
                continue
            doi = it["DOI"].lower()
            if doi in seen:
                continue
            ab = clean_abs(it.get("abstract", ""))
            sc = score(title, ab)
            if j["lane"] == "WP" and sc < 4:
                continue
            au = ", ".join(f"{a.get('given','')} {a.get('family','')}".strip() for a in it.get("author", [])[:6])
            cands.append(dict(doi=it["DOI"], title=title, authors=au, journal=j["name"], tier=j["tier"], lane=j["lane"],
                              field=j.get("field", "econ"), date=date_of(it), abstract=ab[:1800], url=it.get("URL", ""),
                              score=sc + j.get("w", 1)))
        time.sleep(0.3)
    # 上位: スコア順80件 + 最上位誌(A)・WP から関連度が低くても新しい順に最大12件(意外性枠)
    cands.sort(key=lambda c: c["date"], reverse=True)
    cands.sort(key=lambda c: -c["score"])
    top = [c for c in cands if c["score"] >= 5][:80]
    ids = {c["doi"] for c in top}
    wild = [c for c in cands if c["tier"] == "A" and c["doi"] not in ids]
    random.Random(datetime.date.today().toordinal()).shuffle(wild)
    final = top + wild[:12]
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"since": since, "n_total": len(cands), "journals": report, "candidates": final},
                              ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"候補 {len(final)}件 (全{len(cands)}件, {since}以降)  取得できなかった誌: {[n for n, k in report if k == 0]}")


if __name__ == "__main__":
    main()
