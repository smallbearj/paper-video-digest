# -*- coding: utf-8 -*-
"""Gmail SMTP(アプリパスワード)でメール送信。設定: config/mail.json = {"user","app_password","to"}
設定が無い/送信失敗のときは outbox/ に .eml を保存して例外を投げる(動画は失われない)。
"""
import json, pathlib, smtplib, ssl, re, html
from email.message import EmailMessage

ROOT = pathlib.Path(__file__).resolve().parent.parent
CFG = ROOT / "config" / "mail.json"
LIMIT_MB = 24


def md_to_html(md):
    out = []
    for ln in md.splitlines():
        e = html.escape(ln)
        e = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", e)
        e = re.sub(r"(https?://[^\s<)]+)", r'<a href="\1">\1</a>', e)
        if ln.startswith("#"):
            out.append(f"<h3>{e.lstrip('# ')}</h3>")
        elif re.match(r"^\s*[-・*] ", ln):
            out.append("<div style='margin-left:1em'>• " + re.sub(r"^\s*[-・*] ", "", e) + "</div>")
        elif ln.strip():
            out.append(f"<p style='margin:.4em 0'>{e}</p>")
    return "<div style='font-family:Meiryo,sans-serif;line-height:1.7;max-width:720px'>" + "\n".join(out) + "</div>"


def send(subject, body_md, attachments=(), to=None, html_body=None):
    msg = EmailMessage()
    cfg = json.loads(CFG.read_text(encoding="utf-8")) if CFG.exists() else {}
    msg["Subject"] = subject
    msg["From"] = cfg.get("user", "paper-digest@localhost")
    msg["To"] = to or cfg.get("to", "")
    note = ""
    atts = []
    for a in attachments:
        a = pathlib.Path(a)
        mb = a.stat().st_size / 1e6
        if mb > LIMIT_MB:
            note += f"\n\n(添付が{mb:.0f}MBで大きいため省略しました。ファイル: {a})"
        else:
            atts.append(a)
    msg.set_content(body_md + note)
    msg.add_alternative((html_body.replace("</body>", f"<p>{html.escape(note)}</p></body>") if html_body and note else html_body) or md_to_html(body_md + note), subtype="html")
    for a in atts:
        data = a.read_bytes()
        mt, st = ("video", "mp4") if a.suffix == ".mp4" else ("application", "octet-stream")
        msg.add_attachment(data, maintype=mt, subtype=st, filename=a.name)
    box = ROOT / "outbox"; box.mkdir(exist_ok=True)
    safe = re.sub(r"[^\w\-]+", "_", subject)[:50]
    if not cfg.get("app_password") or not cfg.get("user") or not cfg.get("to"):
        (box / f"{safe}.eml").write_bytes(bytes(msg))
        raise RuntimeError(f"メール未設定(config/mail.json)。outbox/{safe}.eml に保存しました")
    try:
        ctx = ssl.create_default_context()
        with smtplib.SMTP_SSL("smtp.gmail.com", 465, context=ctx, timeout=180) as s:
            s.login(cfg["user"], cfg["app_password"].replace(" ", ""))
            s.send_message(msg)
    except Exception:
        (box / f"{safe}.eml").write_bytes(bytes(msg))
        raise
