# -*- coding: utf-8 -*-
"""video.json → VOICEVOX音声 → スライド → ffmpeg → mp4(1080p) と メール用mp4(720p, 20MB以下) を生成。
使い方: python build_video.py <video.json> <出力フォルダ> [--preview]
 --preview : 音声なしで全シーン最終ステップを描画して preview/ に保存(描画エラーの検出用)
"""
import sys, os, json, hashlib, subprocess, pathlib, shutil, time, math
from multiprocessing import Pool, cpu_count

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import paperkit, tts

FFMPEG = shutil.which("ffmpeg") or r"C:\Users\Tac\AppData\Local\Microsoft\WinGet\Packages\Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe\ffmpeg-9.0.2-full_build\bin\ffmpeg.exe"
FFPROBE = shutil.which("ffprobe") or str(pathlib.Path(FFMPEG).with_name("ffprobe.exe"))
ANIM_FPS = 15
RHASH = hashlib.sha1((HERE / "paperkit.py").read_bytes()).hexdigest()[:8]


def chunk_sub(text, maxc=17):
    """字幕を短いフレーズに分ける(読点・句点で切り、短いものは結合、長いものは分割)"""
    import re
    parts = [p for p in re.findall(r"[^、。！？!?]+[、。！？!?]?", text) if p.strip()]
    out = []
    for p_ in parts:
        if out and len(out[-1]) + len(p_) <= maxc and not out[-1].endswith(("。", "！", "？")):
            out[-1] += p_
        else:
            out.append(p_)
    res = []
    for c in out:
        while len(c) > maxc * 1.5:
            cut = max([c.rfind(x, 0, int(maxc * 1.3)) for x in "はがをにでとのも"] + [maxc]) + 1
            res.append(c[:cut]); c = c[cut:]
        res.append(c)
    return res


def run(cmd, **kw):
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", **kw)
    if r.returncode != 0:
        raise RuntimeError("コマンド失敗:\n" + " ".join(map(str, cmd))[:600] + "\n" + r.stderr[-1500:])
    return r


def frame_task(a):
    return paperkit.render(a)


def preview(vj, out):
    v = json.load(open(vj, encoding="utf-8"))
    pd = pathlib.Path(out) / "preview"; pd.mkdir(parents=True, exist_ok=True)
    maxstep = {}
    for ln in v["lines"]:
        maxstep[str(ln["scene"])] = max(maxstep.get(str(ln["scene"]), 0), ln["step"])
    errs = []
    for sid in sorted(v["scenes"], key=int):
        for st in sorted({l["step"] for l in v["lines"] if str(l["scene"]) == sid}):
            try:
                paperkit.render((str(pd / f"s{int(sid):02d}_{st}.png"), str(vj), sid, st, 1.0, 0, 1))
            except Exception as e:
                errs.append(f"scene {sid} step {st} ({v['scenes'][sid].get('kind')}): {type(e).__name__}: {e}")
    return errs


def main():
    vj = pathlib.Path(sys.argv[1]).resolve()
    out = pathlib.Path(sys.argv[2]).resolve(); out.mkdir(parents=True, exist_ok=True)
    if "--preview" in sys.argv:
        errs = preview(vj, out)
        if errs:
            print("\n".join(errs)); sys.exit(2)
        print("PREVIEW_OK"); return
    t0 = time.time()
    v = json.load(open(vj, encoding="utf-8"))
    L = v["lines"]; total = len(L)
    B = out / "build"; (B / "audio").mkdir(parents=True, exist_ok=True)
    (B / "frames").mkdir(exist_ok=True); (B / "clips").mkdir(exist_ok=True)
    tts.ensure_engine()
    # 1) 音声
    for s in L:
        s["wav"], s["alen"] = tts.synth(s["say"], B / "audio")
        s["dur"] = round(s["alen"] + float(s.get("gap", 0.45)) + 0.15, 3)
    print(f"[1/5] 音声 {total}文 {sum(s['dur'] for s in L):.0f}秒 ({time.time()-t0:.0f}s)", flush=True)
    # 2) フレーム
    tasks, plan = [], []
    for i, s in enumerate(L):
        sh = hashlib.sha1((RHASH + json.dumps(v["scenes"][str(s["scene"])], ensure_ascii=False, sort_keys=True)
                           + v.get("tag", "")).encode()).hexdigest()[:8]
        d = B / "frames" / f"{i:03d}_{sh}_{s['step']}"
        if s.get("anim"):
            n = max(2, math.ceil(s["dur"] * ANIM_FPS)); d.mkdir(exist_ok=True)
            for k in range(n):
                o = d / f"f{k:04d}.png"
                if not o.exists():
                    tasks.append((str(o), str(vj), s["scene"], s["step"], k / (n - 1), i, total))
            plan.append(("seq", str(d / "f%04d.png")))
        else:
            o = d.with_suffix(".png")
            if not o.exists():
                tasks.append((str(o), str(vj), s["scene"], s["step"], 1.0, i, total))
            plan.append(("img", str(o)))
    with Pool(max(1, min(6, cpu_count() - 1))) as pool:
        for _ in pool.imap_unordered(frame_task, tasks, chunksize=2):
            pass
    print(f"[2/5] 描画 {len(tasks)}枚 ({time.time()-t0:.0f}s)", flush=True)
    # 3) クリップ
    clips = []
    for i, (s, (kind, src)) in enumerate(zip(L, plan)):
        key = hashlib.sha1(json.dumps([RHASH, i, s["wav"].name, s["dur"], kind, src]).encode()).hexdigest()[:10]
        o = B / "clips" / f"{i:03d}_{key}.mp4"
        if not o.exists():
            inp = ["-framerate", str(ANIM_FPS), "-i", src] if kind == "seq" else ["-loop", "1", "-framerate", "30", "-i", src]
            run([FFMPEG, "-y", *inp, "-i", str(s["wav"]), "-vf", "scale=1920:1080,format=yuv420p",
                 "-af", f"aresample=48000,apad=whole_dur={s['dur']}", "-t", str(s["dur"]),
                 "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-r", "30",
                 "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2", str(o)])
        clips.append(o)
    print(f"[3/5] クリップ {len(clips)}本 ({time.time()-t0:.0f}s)", flush=True)
    # 4) 結合・字幕・チャプター
    lst = B / "list.txt"
    lst.write_text("".join(f"file '{c.as_posix()}'\n" for c in clips), encoding="utf-8")
    joined = B / "joined.mp4"
    run([FFMPEG, "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(joined)])
    fmt = lambda x: f"{int(x//3600):02d}:{int(x%3600//60):02d}:{int(x%60):02d},{min(999,int(round((x%1)*1000))):03d}"
    srt, meta, tcur, chap, n_srt = [], [";FFMETADATA1"], 0.0, {}, 0
    for k, s in enumerate(L):
        chunks = chunk_sub(s["sub"])
        tot = sum(len(c) for c in chunks) or 1
        ts = tcur + 0.05; span = s["alen"] + 0.1
        acc = 0
        for c in chunks:
            a0 = ts + span * acc / tot; acc += len(c); a1 = ts + span * acc / tot
            n_srt += 1
            srt.append(f"{n_srt}\n{fmt(a0)} --> {fmt(a1)}\n{c}\n")
        chap.setdefault(s["scene"], [tcur, tcur])[1] = tcur + s["dur"]
        tcur += s["dur"]
    (B / "subs.srt").write_text("\n".join(srt), encoding="utf-8")
    for sc, (a, b) in chap.items():
        scn = v["scenes"][str(sc)]
        t = scn.get("cap") or scn.get("title") or scn.get("chapter") or scn["kind"]
        meta += ["[CHAPTER]", "TIMEBASE=1/1000", f"START={int(a*1000)}", f"END={int(b*1000)}", f"title={t}"]
    open(B / "meta.txt", "w", encoding="utf-8", newline="\n").write("\n".join(meta) + "\n")
    final = out / "video.mp4"
    mix = B / "mix.mp4"
    bgm = HERE.parent / "assets" / "bgm.wav"
    if not bgm.exists():
        subprocess.run([sys.executable, str(HERE / "make_bgm.py")], check=True)
    run([FFMPEG, "-y", "-i", str(joined), "-i", str(B / "meta.txt"), "-stream_loop", "-1", "-i", str(bgm),
         "-filter_complex", "[2:a]volume=0.035[b];[0:a][b]amix=inputs=2:duration=first:normalize=0,loudnorm=I=-16:TP=-1.5:LRA=11[a]",
         "-map", "0:v", "-map", "[a]", "-map_metadata", "1", "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-ar", "48000",
         "-movflags", "+faststart", str(mix)])
    shutil.copy(B / "subs.srt", out / "video.srt")
    run([FFMPEG, "-y", "-i", str(mix), "-map", "0:v", "-map", "0:a", "-map_metadata", "0", "-map_chapters", "0",
         "-vf", "subtitles=subs.srt:force_style='FontName=BIZ UDGothic,FontSize=14,Bold=1,PrimaryColour=&H00FFFFFF,OutlineColour=&HE0000000,BorderStyle=1,Outline=2.2,Shadow=0,MarginV=16,Alignment=2'",
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-c:a", "copy", "-movflags", "+faststart", str(final)], cwd=str(B))
    print(f"[4/5] video.mp4 {tcur/60:.1f}分 ({time.time()-t0:.0f}s)", flush=True)
    mail = out / "video_mail.mp4"
    for crf in (27, 31, 35):
        run([FFMPEG, "-y", "-i", str(final), "-map", "0:v", "-map", "0:a", "-map_chapters", "0", "-vf", "scale=1280:720",
             "-c:v", "libx264", "-preset", "veryfast", "-crf", str(crf), "-c:a", "aac", "-b:a", "96k", "-ac", "1",
             "-movflags", "+faststart", str(mail)])
        mb = mail.stat().st_size / 1e6
        if mb <= 20:
            break
    print(f"[5/5] メール用 {mb:.1f}MB crf={crf} ({time.time()-t0:.0f}s)", flush=True)
    json.dump({"minutes": round(tcur / 60, 2), "mail_mb": round(mb, 1)}, open(out / "build_info.json", "w"))


if __name__ == "__main__":
    main()
