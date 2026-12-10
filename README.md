# 論文解説動画の毎日配信システム

人事経済学・インサイダー計量経済学・HRMの新着論文を毎日1本選び、解説動画を作ってメール送信する。

## 流れ（pipeline/daily.py）
1. **fetch** Crossref から config/journals.json の46誌(+NBER WP)の新着を取得し、関連度でスコア付け（約90候補）
2. **pick** Claude(headless)が候補を採点して1本選定。入手可能な本文/抄録をWebで確認
3. **research** 論文の事実ファイル dossier.md を作成（数値は出典付き、未確認は明記）
4. **script** 設計メモ plan.md → 台本 video.json（docs/01 の10原則に従う）＋メール本文
5. **review** 独立の査読(ファクトチェック)で台本を直接修正
6. **check** 機械検証(validate.py)＋全シーン描画確認。NGならClaudeに修正させる(最大4回)
7. **build** VOICEVOX(四国めたん)で音声→スライド→ffmpeg。1080p版と、メール用720p(20MB以下・字幕焼込)
8. **mail** Gmail SMTPで送信。履歴(state/history.json)を更新。送れなかった分は翌日に再送

各日の成果物は runs/YYYY-MM-DD/（video.mp4, video.srt, dossier.md, plan.md, review.md, daily_log.txt など）。

## 設定
- メール: `! python pipeline/setup_mail.py`（Gmailのアプリパスワード。config/mail.json に保存）
- 毎日実行の登録: `powershell -ExecutionPolicy Bypass -File pipeline\install_task.ps1 -Time 05:30`
- 対象誌・キーワード: config/journals.json
- 読み間違い対策: config/readings.json（{"誤読される語":"ひらがな"} を追記すると音声合成に自動適用）

## 手動実行
- `python pipeline/daily.py --no-mail`  今日の分（メールなし）
- `python pipeline/daily.py --doi 10.xxxx/xxxx`  論文を指定
- `python pipeline/daily.py --date 2026-12-08 --from script`  途中から再開

## 前提
PCが起動していること（スリープ中は復帰して実行、電源OFFなら次回起動後に実行）。Claude Code にログイン済みであること（利用枠を消費）。
音声: VOICEVOX:四国めたん
