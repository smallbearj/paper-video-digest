# -*- coding: utf-8 -*-
"""新・動画生成(Skia描画 / 2話者 / 効果音)。使い方: python build_video2.py <video.json> <出力フォルダ> [--preview] [--noaudio]
出力: video.mp4(1080p30)、video.srt、build_info.json。メール用の圧縮は別(必要なとき)。
"""
import sys, os, json, hashlib, subprocess, pathlib, shutil, time, math, re, wave
import jp
from multiprocessing import Pool
import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
FFMPEG = shutil.which("ffmpeg") or r"C:\Users\Tac\AppData\Local\Microsoft\WinGet\Packages\Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe\ffmpeg-9.0.2-full_build\bin\ffmpeg.exe"
FPS = 30
SR = 24000
MH = hashlib.sha1((HERE / "motion.py").read_bytes()).hexdigest()[:8]


def run(cmd, **kw):
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", **kw)
    if r.returncode != 0:
        raise RuntimeError("コマンド失敗:\n" + " ".join(map(str, cmd))[:500] + "\n" + r.stderr[-1500:])
    return r


def chunk_sub(text, maxc=17):
    return jp.subtitle_chunks(text, maxc)


# ---------- クリップ描画(ワーカー) ----------
_V = {}


def render_clip(job):
    for k in range(3):                      # ffmpegのパイプが一時的に切れた場合は、そのクリップだけ再試行
        try:
            return _render_clip(job)
        except (OSError, RuntimeError):
            if k == 2: raise
            time.sleep(2)


def _render_clip(job):
    import motion
    vj = job["vj"]
    if vj not in _V:
        _V[vj] = json.load(open(vj, encoding="utf-8"))
    v = _V[vj]; line = v["lines"][job["idx"]]
    n = max(2, int(math.ceil(job["dur"] * FPS)))
    surf = motion.new_surface(); c = surf.getCanvas()
    cmd = [FFMPEG, "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgra", "-s", "1920x1080", "-r", str(FPS), "-i", "-",
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "17", "-pix_fmt", "yuv420p", "-g", str(FPS), "-an", job["out"]]
    pr = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    chunks = job["chunks"]
    for k in range(n):
        t = k / FPS
        ch, ct = "", 0.0
        for (a, b, tx) in chunks:
            if a <= t < b + 0.02 or (t >= b and tx is chunks[-1][2]):
                ch, ct = tx, t - a
        motion.draw_frame(c, v, line, t, job["dur"], ch, ct, job["first"])
        pr.stdin.write(motion.frame_bytes(surf))
    pr.stdin.close(); pr.wait()
    if pr.returncode != 0:
        raise RuntimeError("ffmpeg失敗 clip " + job["out"])
    return job["out"]


def preview(vj, out):
    import motion
    v = json.load(open(vj, encoding="utf-8"))
    pd = pathlib.Path(out) / "preview"; pd.mkdir(parents=True, exist_ok=True)
    surf = motion.new_surface(); c = surf.getCanvas(); errs = []
    import skia
    seen = set()
    for i, l in enumerate(v["lines"]):
        key = (l["scene"], l["step"])
        if key in seen: continue
        seen.add(key)
        try:
            motion.draw_frame(c, v, l, 3.0, 5.0, (l.get("sub") or "")[:16], 0.6, False)
            surf.makeImageSnapshot().save(str(pd / f"s{int(l['scene']):02d}_{l['step']}.png"), skia.kPNG)
        except Exception as e:
            errs.append(f"scene {l['scene']} step {l['step']} ({v['scenes'][str(l['scene'])].get('kind')}): {type(e).__name__}: {e}")
    return errs


def sfx_events(v, line, first, dur):
    sp = v["scenes"][str(line["scene"])]; ev = []
    if first:
        ev.append((0.0, "hit" if sp["kind"] == "chapter" else "whoosh"))
    if sp["kind"] == "canvas":
        k = 0
        for e in sp.get("elements", []):
            if e.get("at", 0) == line["step"] and e["type"] not in ("line", "note"):
                ev.append((0.18 + 0.12 * k, "pop")); k += 1
                if k >= 3: break
    if sp["kind"] == "verdict" and line["step"] == 1:
        ev.append((0.65, "stamp"))
    return ev


def read_wav(p):
    with wave.open(str(p)) as w:
        raw = w.readframes(w.getnframes()); sr = w.getframerate(); ch = w.getnchannels()
    a = np.frombuffer(raw, np.int16).astype(np.float32) / 32768
    if ch > 1: a = a.reshape(-1, ch).mean(axis=1)
    if sr != SR:
        raise RuntimeError(f"サンプリング周波数が {sr} (想定 {SR})")
    return a


def make_mail(src, dst, total, limit_mb=17.5):   # 添付はbase64で約1.37倍 → 25MB未満に収める
    """メール添付用(Gmail上限25MB未満)。フラットな図は低ビットレートでも崩れにくい。収まらなければ段階的に下げる"""
    ak = 48
    for vk in (300, 230, 170, 120, 80):
        kb = (vk + ak) * total / 8 / 1000 * 1.04           # 概算MB
        if kb > limit_mb and vk > 80:
            continue
        run([FFMPEG, "-y", "-i", str(src), "-vf", "scale=960:540,fps=24", "-c:v", "libx264", "-preset", "slow", "-tune", "animation",
             "-b:v", f"{vk}k", "-maxrate", f"{int(vk*1.4)}k", "-bufsize", f"{vk*2}k", "-pix_fmt", "yuv420p",
             "-c:a", "aac", "-b:a", f"{ak}k", "-ac", "1", "-ar", "24000", "-movflags", "+faststart", str(dst)])
        if pathlib.Path(dst).stat().st_size / 1e6 <= limit_mb:
            return
    return


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    vj = pathlib.Path(args[0]).resolve(); out = pathlib.Path(args[1]).resolve(); out.mkdir(parents=True, exist_ok=True)
    if "--preview" in sys.argv:
        errs = preview(str(vj), out)
        if errs:
            print("\n".join(errs)); sys.exit(2)
        print("PREVIEW_OK"); return
    import voice, tts, sfx
    t0 = time.time()
    v = json.load(open(vj, encoding="utf-8")); L = v["lines"]; scenes = v["scenes"]
    B = out / "build2"; (B / "audio").mkdir(parents=True, exist_ok=True); (B / "clips").mkdir(exist_ok=True)
    tts.ensure_engine()
    # 1) 音声
    tot_m, tot_s = 0, 0.0
    for i, l in enumerate(L):
        l["wav"], l["alen"], l["moras"], l["vp"] = voice.synth_line(l, B / "audio")
        tot_m += l["moras"]; tot_s += max(0.1, l["alen"] - 0.1)
    for i, l in enumerate(L):
        first = i == 0 or L[i - 1]["scene"] != l["scene"]
        g = voice.gap_after(L, i, scenes)
        l["first"] = first
        l["dur"] = round(max(l["alen"] + g, 1.5 if (first and scenes[str(l["scene"])]["kind"] != "canvas") else 1.2), 3)
    total = sum(l["dur"] for l in L)
    print(f"[1/4] 音声 {len(L)}行 {total/60:.1f}分 話速 {tot_m/tot_s:.1f}モーラ/秒(発話中) ({time.time()-t0:.0f}s)", flush=True)
    # 2) クリップ(並列)
    jobs = []
    for i, l in enumerate(L):
        chunks = chunk_sub(l.get("sub") or l["say"]); tc = sum(len(c) for c in chunks) or 1
        acc, cl_ = 0, []
        for tx in chunks:
            a = 0.05 + (l["alen"] - 0.05) * acc / tc; acc += len(tx); b = 0.05 + (l["alen"] - 0.05) * acc / tc
            cl_.append((round(a, 3), round(b, 3), tx))
        l["chunks"] = cl_
        key = hashlib.sha1(json.dumps([MH, i, scenes[str(l["scene"])], l["step"], l["dur"], cl_, l["first"],
                                       [x for x in v["scenes"] if int(x) <= l["scene"] and scenes[x].get("chapter") is not None and False]],
                                      ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:10]
        # 見出しの章は直前までのシーンに依存するので、そのシーン列も鍵に入れる
        chap = ""
        for k in sorted(scenes, key=int):
            if int(k) > l["scene"]: break
            if scenes[k].get("chapter") is not None: chap = scenes[k]["chapter"]
        key = hashlib.sha1((key + chap).encode()).hexdigest()[:10]
        o = B / "clips" / f"{i:03d}_{key}.mp4"
        jobs.append(dict(vj=str(vj), idx=i, dur=l["dur"], chunks=cl_, first=l["first"], out=str(o)))
    todo = [j for j in jobs if not pathlib.Path(j["out"]).exists()]
    if todo:
        with Pool(min(10, os.cpu_count() or 4)) as pool:
            for k, _ in enumerate(pool.imap_unordered(render_clip, todo), 1):
                if k % 20 == 0: print(f"   クリップ {k}/{len(todo)} ({time.time()-t0:.0f}s)", flush=True)
    print(f"[2/4] クリップ {len(jobs)}本 (新規{len(todo)}) ({time.time()-t0:.0f}s)", flush=True)
    # 3) 結合
    lst = B / "list.txt"; lst.write_text("".join(f"file '{pathlib.Path(j['out']).as_posix()}'\n" for j in jobs), encoding="utf-8")
    joined = B / "joined.mp4"
    run([FFMPEG, "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(joined)])
    # 4) 音声トラック(声 + 効果音) と字幕・チャプター
    n = int(total * SR) + SR
    voice_t = np.zeros(n, np.float32); sfx_t = np.zeros(n, np.float32)
    srt, meta, tcur, chap, ns = [], [";FFMETADATA1"], 0.0, {}, 0
    fmt = lambda x: f"{int(x//3600):02d}:{int(x%3600//60):02d}:{int(x%60):02d},{min(999,int(round((x%1)*1000))):03d}"
    for i, l in enumerate(L):
        a = read_wav(l["wav"]); s0 = int((tcur + 0.05) * SR)
        voice_t[s0:s0 + len(a)] += a[: max(0, n - s0)]
        sfx.mix_into(sfx_t, [(tcur + t, nm) for t, nm in sfx_events(v, l, l["first"], l["dur"])])
        for (ca, cb, tx) in l["chunks"]:
            ns += 1; srt.append(f"{ns}\n{fmt(tcur + ca)} --> {fmt(tcur + cb)}\n{tx}\n")
        chap.setdefault(l["scene"], [tcur, tcur])[1] = tcur + l["dur"]
        tcur += l["dur"]
    import soundfile as sf
    mixwav = B / "voice_sfx.wav"
    sf.write(str(mixwav), np.stack([voice_t, sfx_t], axis=1), SR, subtype="FLOAT")
    (out / "video.srt").write_text("\n".join(srt), encoding="utf-8")
    for sc, (a, b) in chap.items():
        scn = scenes[str(sc)]
        t = scn.get("cap") or scn.get("title") or scn.get("chapter") or scn["kind"]
        meta += ["[CHAPTER]", "TIMEBASE=1/1000", f"START={int(a*1000)}", f"END={int(b*1000)}", f"title={t}"]
    (B / "meta.txt").write_text("\n".join(meta) + "\n", encoding="utf-8")
    bgm = HERE.parent / "assets" / "bgm.wav"
    if not bgm.exists(): subprocess.run([sys.executable, str(HERE / "make_bgm.py")], check=True)
    final = out / "video.mp4"
    fc = ("[1:a]pan=mono|c0=c0[vo];[1:a]pan=mono|c0=c1[fx];"
          "[vo]aresample=48000,asplit=2[v1][v2];[fx]aresample=48000[fx2];"
          "[2:a]aresample=48000,volume=0.9[b0];[b0][v2]sidechaincompress=threshold=0.02:ratio=9:attack=15:release=500:makeup=1[bd];"
          "[bd]volume=0.11[bq];[v1][fx2][bq]amix=inputs=3:duration=first:normalize=0,loudnorm=I=-15:TP=-1.5:LRA=9[a]")
    run([FFMPEG, "-y", "-i", str(joined), "-i", str(mixwav), "-stream_loop", "-1", "-i", str(bgm), "-i", str(B / "meta.txt"),
         "-filter_complex", fc, "-map", "0:v", "-map", "[a]", "-map_metadata", "3", "-t", f"{total:.2f}", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
         "-movflags", "+faststart", str(final)])
    make_mail(final, out / "video_mail.mp4", total)
    info = dict(minutes=round(total / 60, 2), lines=len(L), mora_per_sec=round(tot_m / tot_s, 2), mb=round(final.stat().st_size / 1e6, 1), seconds=round(time.time() - t0))
    (out / "build_info.json").write_text(json.dumps(info, ensure_ascii=False), encoding="utf-8")
    print("[4/4] 完了", info, flush=True)


if __name__ == "__main__":
    main()
