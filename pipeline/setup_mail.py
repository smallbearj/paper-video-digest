# -*- coding: utf-8 -*-
"""メール設定(1回だけ)。Gmailの『アプリ パスワード』(16桁)を使う。通常のパスワードは使えない。
手順: Googleアカウント→セキュリティ→2段階認証を有効化→『アプリ パスワード』で作成。
使い方(Claude Codeのプロンプトで):  ! python pipeline/setup_mail.py
"""
import json, getpass, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
ROOT = pathlib.Path(__file__).resolve().parent.parent
DEFAULT = ""   # 公開リポジトリのため既定の宛先は空にした
user = input(f"送信に使うGmailアドレス(空欄なら {DEFAULT}): ").strip() or DEFAULT
to = input(f"送り先(空欄なら {user}): ").strip() or user
pw = "".join(getpass.getpass("アプリ パスワード16桁(スペースは入れても可。入力は表示されません): ").split())
if len(pw) != 16 or not pw.isalnum():
    print(f"パスワードが{len(pw)}文字でした。アプリパスワードは英小文字16文字です(例: abcdefghijklmnop)。")
    print("https://myaccount.google.com/apppasswords で作った16桁を、コピーしなおして実行してください。(保存はしていません)")
    sys.exit(1)
(ROOT / "config").mkdir(exist_ok=True)
(ROOT / "config" / "mail.json").write_text(json.dumps({"user": user, "app_password": pw, "to": to}, ensure_ascii=False, indent=1), encoding="utf-8")
print("保存しました。テスト送信します…")
import mailer
mailer.send("【論文解説動画】テスト送信", "このメールが届けば設定は完了です。")
print("送信しました。受信箱を確認してください。")
