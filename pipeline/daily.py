# -*- coding: utf-8 -*-
"""毎日1回実行: 候補収集 → 論文選定 → 調査 → 台本 → 査読 → 検証 → 描画確認 → 動画 → メール → 履歴更新。
各ステップは成果物があればスキップ(再実行しても壊れない)。失敗時は修復→再試行→(最後は)失敗通知メール。
使い方:
  python daily.py                 今日の分を実行
  python daily.py --date 2026-12-08 --from script   指定日・指定ステップから再実行
  python daily.py --no-mail       メール送信なし(動画までテスト)
  python daily.py --doi 10.xxxx   論文を指定(選定をスキップ)
"""
import sys, os, json, shutil, subprocess, pathlib, datetime, time, traceback, argparse

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import validate, mailer

CLAUDE = shutil.which("claude.cmd") or shutil.which("claude") or r"C:\Users\Tac\AppData\Roaming\npm\claude.cmd"
TOOLS = "WebSearch WebFetch Read Write Edit"
LOCAL_TOOLS = "Read Write Edit"   # 手元の資料だけで済む査読・修正用(ウェブ検索なし)
STEPS = ["fetch", "pick", "research", "script", "review", "check", "build", "mail"]


class Log:
    def __init__(self, p): self.p = p
    def __call__(self, *a):
        line = f"[{datetime.datetime.now():%H:%M:%S}] " + " ".join(str(x) for x in a)
        print(line, flush=True)
        with open(self.p, "a", encoding="utf-8") as f: f.write(line + "\n")


class LimitHit(RuntimeError):
    """利用上限(5時間枠など)に当たった。すぐ再試行しても失敗するだけなので、retry は繰り返さない。"""


def _usage_line(prompt_file, j):
    """--output-format json の結果から使用量を1行にまとめる"""
    u = j.get("usage") or {}
    return (f"使用量 {prompt_file}: ターン={j.get('num_turns')} 入力={u.get('input_tokens', 0)} 出力={u.get('output_tokens', 0)} "
            f"キャッシュ読込={u.get('cache_read_input_tokens', 0)} キャッシュ作成={u.get('cache_creation_input_tokens', 0)} "
            f"時間={round((j.get('duration_ms') or 0) / 60000, 1)}分 API換算=${j.get('total_cost_usd')}")


def claude(prompt_file, run, log, extra="", timeout=2400, effort="high", tools=TOOLS):
    """headless Claude Code を1回実行。作業ディレクトリ=run。"""
    prompt = (ROOT / "prompts" / prompt_file).read_text(encoding="utf-8") + "\n\n" + extra
    cmd = [CLAUDE, "-p", "--effort", effort, "--allowedTools", tools, "--permission-mode", "acceptEdits",
           "--no-session-persistence", "--output-format", "json"]
    log(f"claude実行: {prompt_file} (effort={effort})")
    pr = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                          encoding="utf-8", errors="replace", cwd=str(run))
    try:
        out, err = pr.communicate(prompt, timeout=timeout)
    except subprocess.TimeoutExpired:
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(pr.pid)], capture_output=True)  # 孫プロセスごと止める
        try: pr.communicate(timeout=30)
        except Exception: pass
        raise RuntimeError(f"claudeが時間切れ({timeout}秒): {prompt_file}")
    r = subprocess.CompletedProcess(cmd, pr.returncode, out, err)
    (run / f"log_{prompt_file}.txt").write_text((r.stdout or "") + "\n--- stderr ---\n" + (r.stderr or ""), encoding="utf-8")
    text = r.stdout or ""
    try:   # 使用量の記録(JSONで返らなかったときは素の出力のまま扱う)
        j = json.loads(text)
        text = str(j.get("result") or "")
        log(_usage_line(prompt_file, j))
        with open(run / "usage.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps(dict(step=prompt_file, effort=effort, time=datetime.datetime.now().isoformat(timespec="seconds"),
                                    num_turns=j.get("num_turns"), duration_ms=j.get("duration_ms"), usage=j.get("usage"),
                                    model_usage=j.get("modelUsage"), cost_usd=j.get("total_cost_usd"), is_error=j.get("is_error")),
                               ensure_ascii=False) + "\n")
        if j.get("is_error") and r.returncode == 0:
            r = subprocess.CompletedProcess(cmd, 1, out, err)
    except Exception:
        pass
    if r.returncode != 0:
        msg = (r.stderr or "").strip() + " " + text
        msg = msg.strip()[-500:]
        if "hit your" in msg and "limit" in msg:
            raise LimitHit(f"claude失敗 rc={r.returncode}: {msg}")
        raise RuntimeError(f"claude失敗 rc={r.returncode}: {msg}")
    return text


def need(run, name):
    p = run / name
    if not p.exists() or p.stat().st_size < 20:
        raise RuntimeError(f"成果物がありません: {name}")
    return p


def retry(fn, n, log, what):
    last = None
    for k in range(n):
        try:
            return fn(k)
        except Exception as e:
            last = e
            log(f"{what} 失敗({k+1}/{n}): {str(e)[:400]}")
            if isinstance(e, LimitHit):
                log("利用上限のため再試行しません")
                break
            time.sleep(20)
    raise last


def load_hist():
    p = ROOT / "state" / "history.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {"picked": []}


def pid_alive(pid):
    try:
        import ctypes
        h = ctypes.windll.kernel32.OpenProcess(0x1000, False, int(pid))
        if not h: return False
        code = ctypes.c_ulong(); ctypes.windll.kernel32.GetExitCodeProcess(h, ctypes.byref(code)); ctypes.windll.kernel32.CloseHandle(h)
        return code.value == 259
    except Exception:
        return False


def keep_awake():
    """実行中はスリープさせない(プロセス終了で自動解除)"""
    try:
        import ctypes
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000001)
    except Exception:
        pass


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", default=datetime.date.today().isoformat())
    ap.add_argument("--from", dest="start", default="fetch", choices=STEPS)
    ap.add_argument("--no-mail", action="store_true")
    ap.add_argument("--doi")
    a = ap.parse_args()
    run = ROOT / "runs" / a.date; run.mkdir(parents=True, exist_ok=True)
    log = Log(run / "daily_log.txt")
    lock = ROOT / "state" / "lock"; (ROOT / "state").mkdir(exist_ok=True)
    if lock.exists() and pid_alive(lock.read_text().strip()) and time.time() - lock.stat().st_mtime < 8 * 3600:
        log("別の実行が進行中のため終了"); return 0
    if lock.exists():
        log("前回の実行が途中で止まっていた(電源断など)。続きから再開する")
    lock.write_text(str(os.getpid()))
    keep_awake()
    if (run / ".mailed").exists() and not a.no_mail and a.start == "fetch":
        log("この日は送信済みのため終了"); lock.unlink(); return 0
    step = "init"
    try:
        if not a.no_mail:
            for d in sorted((ROOT / "runs").iterdir()):
                if d.name < a.date and d.name[:2] == "20" and (d / "mail_final.md").exists() and (d / "video_mail.mp4").exists() and not (d / ".mailed").exists():
                    try:
                        mailer.send((d / "mail_subject.txt").read_text(encoding="utf-8") + f"（{d.name}分・再送）", (d / "mail_final.md").read_text(encoding="utf-8"), [d / "video_mail.mp4"])
                        (d / ".mailed").write_text("ok"); log("未送信分を再送:", d.name)
                    except Exception as e:
                        log("再送失敗:", d.name, str(e)[:150])
        s0 = STEPS.index(a.start)
        # 成果物の置き場(プロンプトが読む参照ファイル)
        shutil.copy(ROOT / "docs" / "03_新・動画設計_調査型.md", run / "criteria.md")
        shutil.copy(ROOT / "docs" / "02_分析_人気解説動画のエッセンス.md", run / "analysis.md")
        shutil.copy(ROOT / "docs" / "04_改善方針_音声・映像・デザイン.md", run / "design.md")
        shutil.copy(ROOT / "docs" / "example_video.json", run / "example_video.json")
        if (ROOT / "docs" / "knowledge.md").exists():
            shutil.copy(ROOT / "docs" / "knowledge.md", run / "knowledge.md")
        shutil.copy(ROOT / "prompts" / "schema.md", run / "schema.md")
        shutil.copy(ROOT / "state" / "history.json", run / "history.json") if (ROOT / "state" / "history.json").exists() else (run / "history.json").write_text('{"picked":[]}', encoding="utf-8")
        for i, step in enumerate(STEPS):
            if i < s0:
                continue
            log(f"=== {step} ===")
            if step == "fetch":
                if not (run / "candidates.json").exists():
                    retry(lambda k: subprocess.run([sys.executable, str(HERE / "fetch_candidates.py"), str(run / "candidates.json")],
                                                   check=True, capture_output=True, text=True, encoding="utf-8", timeout=1800), 3, log, "候補取得")
                log("候補", len(json.loads((run / "candidates.json").read_text(encoding="utf-8"))["candidates"]), "件")
            elif step == "pick":
                if a.doi:
                    (run / "pick_request.txt").write_text(a.doi)
                if not (run / "pick.json").exists():
                    extra = f"\n今日は{a.date}です。" + (f"\n論文は DOI {a.doi} に指定されています。選定はせず、この論文の pick.json を作ってください。" if a.doi else "")
                    def do(k):
                        claude("pick.md", run, log, extra, timeout=1800)
                        json.loads(need(run, "pick.json").read_text(encoding="utf-8"))
                    try:
                        retry(do, 2, log, "論文選定")
                    except Exception:
                        # フォールバック: 抄録付きの最高得点候補
                        c = json.loads((run / "candidates.json").read_text(encoding="utf-8"))["candidates"]
                        c = [x for x in c if x["abstract"]] or c
                        x = c[0]
                        log("フォールバック選定:", x["title"])
                        (run / "pick.json").write_text(json.dumps(dict(
                            doi=x["doi"], title=x["title"], authors=x["authors"], journal=x["journal"], year=int(x["date"][:4] or 0),
                            lane=x["lane"], field=x["field"], topic_tags=[], why_selected="自動フォールバック(最高得点)",
                            access={"level": "抄録のみ", "urls": [x["url"]]}, video_angle=""), ensure_ascii=False, indent=1), encoding="utf-8")
                pk = json.loads((run / "pick.json").read_text(encoding="utf-8"))
                log("選定:", pk.get("journal"), "|", pk.get("title"))
            elif step == "research":
                if not (run / "dossier.md").exists():
                    retry(lambda k: (claude("research.md", run, log, timeout=4200, effort="max"), need(run, "dossier.md")), 2, log, "調査")
            elif step == "script":
                if not (run / "video.json").exists():
                    def do(k):
                        claude("script.md", run, log, timeout=3000, effort="high")
                        need(run, "video.json")
                        json.loads((run / "video.json").read_text(encoding="utf-8"))
                    retry(do, 2, log, "台本")
            elif step == "review":
                if not (run / "review.md").exists():
                    try:
                        claude("review.md", run, log, timeout=3000, effort="max", tools=LOCAL_TOOLS)
                    except Exception as e:
                        log("査読スキップ(失敗):", str(e)[:200])
            elif step == "check":
                # 検証→(NGなら)Claudeに修正させる→描画プレビューで描画エラー確認
                for k in range(4):
                    v = json.loads((run / "video.json").read_text(encoding="utf-8"))
                    errs = validate.check(v)
                    if not errs:
                        r = subprocess.run([sys.executable, str(HERE / "build_video2.py"), str(run / "video.json"), str(run), "--preview"],
                                           capture_output=True, text=True, encoding="utf-8")
                        if r.returncode == 0:
                            log("検証OK・描画OK"); break
                        errs = ["描画エラー:"] + r.stdout.strip().splitlines()[-10:]
                    log("検証NG:", " / ".join(errs)[:600])
                    if k == 3:
                        raise RuntimeError("台本の検証が通りません:\n" + "\n".join(errs))
                    claude("review.md", run, log, "\n# 追加の修正依頼\n`video.json` に次の機械検証エラーがあります。これだけを直してください(ファイルを直接Editし、他は変えない)。review.md は書かなくてよい。\n"
                           + "\n".join("- " + e for e in errs), timeout=1800, effort="medium", tools=LOCAL_TOOLS)
            elif step == "build":
                if not (run / "video_mail.mp4").exists():
                    retry(lambda k: subprocess.run([sys.executable, str(HERE / "build_video2.py"), str(run / "video.json"), str(run)],
                                                   check=True, capture_output=True, text=True, encoding="utf-8", timeout=7200), 2, log, "動画生成")
                log("動画:", json.loads((run / "build_info.json").read_text()))
            elif step == "mail":
                pk = json.loads((run / "pick.json").read_text(encoding="utf-8"))
                body = (run / "mail_body.md").read_text(encoding="utf-8") if (run / "mail_body.md").exists() else \
                    f"**{pk['title']}**\n{pk.get('journal','')} ({pk.get('year','')}) {pk.get('authors','')}\nDOI: https://doi.org/{pk['doi']}\n"
                body = f"# {pk['title']}\n{pk.get('journal','')}（{pk.get('year','')}）｜{pk.get('authors','')}\nhttps://doi.org/{pk['doi']}\n\n" + body
                body += "\n\n---\n音声: VOICEVOX:四国めたん、VOICEVOX:玄野武宏 ／ 台本・調査はAI生成です。重要な数値は原論文で確認してください。\n"
                h = load_hist()
                if not any(p["doi"].lower() == pk["doi"].lower() for p in h["picked"]):
                    h["picked"].append(dict(date=a.date, doi=pk["doi"], title=pk["title"], journal=pk.get("journal"),
                                            tags=pk.get("topic_tags", []), field=pk.get("field")))
                    (ROOT / "state" / "history.json").write_text(json.dumps(h, ensure_ascii=False, indent=1), encoding="utf-8")
                (run / "mail_subject.txt").write_text(f"【論文解説】{pk['title'][:60]}", encoding="utf-8")
                (run / "mail_final.md").write_text(body, encoding="utf-8")
                import resume
                try:
                    subj, rhtml, rtxt = resume.build(run)
                except Exception as ex:   # レジュメ生成に失敗しても、従来の本文で送る
                    log("レジュメ生成失敗(従来の本文で送信):", str(ex)[:300]); subj, rhtml, rtxt = f"【論文解説】{pk['title'][:60]}", None, body
                if not a.no_mail:
                    mailer.send(subj, rtxt, [run / "video_mail.mp4"], html_body=rhtml)
                    (run / ".mailed").write_text("ok")
                    log("メール送信完了")
                else:
                    log("--no-mail: 送信せず")
        log("完了")
        return 0
    except Exception as e:
        log("失敗 step=" + step + ":", str(e)[:800])
        log(traceback.format_exc()[-1500:])
        try:
            if not a.no_mail:
                mailer.send(f"【論文解説】{a.date} 生成に失敗しました({step})",
                            f"ステップ `{step}` で失敗しました。\n\n{str(e)[:1500]}\n\nログ: {run / 'daily_log.txt'}\n(翌日の実行で再試行されます。手動: python pipeline/daily.py --date {a.date} --from {step})")
        except Exception as e2:
            log("失敗通知も送れず:", str(e2)[:200])
        return 1
    finally:
        try: lock.unlink()
        except Exception: pass


if __name__ == "__main__":
    # 日付を指定しない通常実行: 直近2日の未完了の回(電源断などで止まった分)を先に再開し、そのあと今日の分を実行
    if "--date" not in sys.argv:
        today = datetime.date.today()
        rc = 0
        for back in (2, 1):
            d = ROOT / "runs" / (today - datetime.timedelta(days=back)).isoformat()
            if (d / "pick.json").exists() and not (d / ".mailed").exists():
                sys.argv = [sys.argv[0], "--date", d.name] + sys.argv[1:]
                rc = main() or rc
                sys.argv = [sys.argv[0]] + sys.argv[3:]
        sys.exit(main() or rc)
    sys.exit(main())
