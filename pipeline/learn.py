# -*- coding: utf-8 -*-
"""毎日の継続調査: テーマを順番に変えて「面白い解説動画の作り方」を徹底調査→ノウハウ集(docs/knowledge.md)に統合。
台本づくり(daily.py)は knowledge.md を読む。使い方: python learn.py [--date YYYY-MM-DD] [--theme id]
成果物: research/daily/<日付>/findings.md、docs/knowledge.md(更新)、research/daily/<日付>/.done
"""
import sys, os, json, shutil, pathlib, datetime, argparse, traceback

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import daily

KN = ROOT / "docs" / "knowledge.md"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", default=datetime.date.today().isoformat())
    ap.add_argument("--theme", default=None)
    a = ap.parse_args()
    run = ROOT / "research" / "daily" / a.date
    run.mkdir(parents=True, exist_ok=True)
    log = daily.Log(run / "learn_log.txt")
    if (run / ".done").exists():
        log("本日分は完了済み"); return 0
    lock = ROOT / "state" / "learn.lock"
    if lock.exists():
        try:
            if daily.pid_alive(int(lock.read_text().strip())):
                log("別の調査が実行中"); return 0
        except Exception: pass
    lock.write_text(str(os.getpid()))
    try:
        themes = json.loads((ROOT / "config" / "learn_themes.json").read_text(encoding="utf-8"))
        th = next((t for t in themes if t["id"] == a.theme), None) or themes[datetime.date.fromisoformat(a.date).toordinal() % len(themes)]
        (run / "theme.txt").write_text(f"[{th['id']}] {th['t']}", encoding="utf-8")
        shutil.copy(KN, run / "knowledge.md")
        past = sorted((ROOT / "research" / "daily").glob("*/findings.md"))[-14:]
        (run / "recent.txt").write_text("\n".join(p.parent.name + " " + (p.read_text(encoding="utf-8").splitlines() or [""])[0] for p in past if p.parent != run), encoding="utf-8")
        smp = sorted((ROOT / "runs").glob("*/video.json"))
        if smp: shutil.copy(smp[-1], run / "current_script_sample.json")
        if not (run / "findings.md").exists() or (run / "findings.md").stat().st_size < 300:
            log("調査:", th["id"])
            daily.claude("learn.md", run, log, timeout=3600, effort="high")
        if not (run / "findings.md").exists():
            raise RuntimeError("findings.md が作られませんでした")
        if not (run / "merged").exists():
            before = (run / "knowledge.md").read_text(encoding="utf-8")
            daily.claude("merge.md", run, log, timeout=1800, effort="medium")
            after = (run / "knowledge.md").read_text(encoding="utf-8")
            ok = len(after) > 800 and "ユーザーの評価" in after and after.count("\n") <= 220
            if ok:
                (run / "knowledge_before.md").write_text(before, encoding="utf-8")
                shutil.copy(run / "knowledge.md", KN)
                (run / "merged").write_text("ok")
                log("ノウハウ集を更新")
            else:
                log("統合結果が不正のため、ノウハウ集は更新しません")
        (run / ".done").write_text("ok")
        log("完了")
        return 0
    except Exception as e:
        log("失敗:", str(e)[:600]); log(traceback.format_exc()[-1200:])
        return 1
    finally:
        try: lock.unlink()
        except Exception: pass


if __name__ == "__main__":
    sys.exit(main())
