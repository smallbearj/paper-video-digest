# -*- coding: utf-8 -*-
"""VOICEVOX 音声合成。エンジンが落ちていれば自動起動する。クレジット: VOICEVOX:四国めたん"""
import hashlib, json, wave, requests, pathlib, subprocess, time, glob, os, re

HOST = os.environ.get("VOICEVOX_URL", "http://127.0.0.1:50021")
SPEAKER = 2
PARAMS = dict(speedScale=1.0, pitchScale=0.0, intonationScale=1.2, volumeScale=1.0,
              prePhonemeLength=0.1, postPhonemeLength=0.15, pauseLengthScale=1.25)
HERE = pathlib.Path(__file__).resolve().parent
_DICT = {}
_dp = HERE.parent / "config" / "readings.json"
if _dp.exists():
    _DICT = json.loads(_dp.read_text(encoding="utf-8"))


def ensure_engine(timeout=180):
    try:
        requests.get(HOST + "/version", timeout=3); return
    except Exception:
        pass
    if os.name != "nt":                      # クラウド(Linux): Dockerで動くエンジンの起動を待つ
        t0 = time.time()
        while time.time() - t0 < timeout:
            try:
                requests.get(HOST + "/version", timeout=3); return
            except Exception:
                time.sleep(3)
        raise RuntimeError("VOICEVOXエンジン(" + HOST + ")に接続できません")
    pats = glob.glob(os.path.expandvars(r"%APPDATA%\voicevox\vvpp-engines\*\run.exe"))
    if not pats:
        raise RuntimeError("VOICEVOXエンジン(run.exe)が見つかりません")
    subprocess.Popen([pats[0], "--port", "50021"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                     creationflags=0x08000000)
    t0 = time.time()
    while time.time() - t0 < timeout:
        try:
            requests.get(HOST + "/version", timeout=3); return
        except Exception:
            time.sleep(2)
    raise RuntimeError("VOICEVOXエンジンが起動しません")


def prep(text):
    for k, v in _DICT.items():
        text = text.replace(k, v)
    return text


def kana(text, speaker=SPEAKER):
    q = requests.post(f"{HOST}/audio_query", params=dict(text=text, speaker=speaker), timeout=60).json()
    return q, " / ".join("".join(m["text"] for m in ap["moras"]) + ("、" if ap.get("pause_mora") else "") for ap in q["accent_phrases"])


def synth(text, outdir, speaker=SPEAKER, params=PARAMS):
    outdir = pathlib.Path(outdir); outdir.mkdir(parents=True, exist_ok=True)
    text = prep(text)
    key = hashlib.sha1(json.dumps([text, speaker, params], ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:16]
    p = outdir / f"{key}.wav"
    if not p.exists():
        q, _ = kana(text, speaker)
        q.update(params)
        r = requests.post(f"{HOST}/synthesis", params=dict(speaker=speaker), json=q, timeout=300)
        r.raise_for_status()
        p.write_bytes(r.content)
    with wave.open(str(p)) as w:
        dur = w.getnframes() / w.getframerate()
    return p, dur
