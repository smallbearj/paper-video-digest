# video.json の仕様

```
{
 "name": "短いファイル名用タイトル(例: Lazear2000_出来高給)",
 "tag": "画面左上の小さな文字(例: 人事経済学 論文解説 ｜ 著者 (年) 誌名)",
 "scenes": { "1": {...}, "2": {...}, ... },      // キーは文字列の連番
 "lines": [ {"scene":1, "step":0, "say":"読み上げ", "sub":"字幕", "gap":0.25, "anim":false}, ... ]
}
```
- `lines` は scene の昇順。1つの scene に複数行、`step` を 0,1,2… と増やす。`gap` は文末の無音(秒, 省略可。クイズ直前は3.0)。
- `anim:true` は bars / lines のシーンで、その台詞の間グラフが伸びるアニメーション。
- 最初のシーンは `hook`、最後は `summary`、`quiz` と `paper` を各1つ以上。章タイトル `cap`(20字以内)は hook と paper 以外で必須。
- 色名: blue, orange, red, purple, green, yellow, dim。意味づけ: 青=基準/処置前、オレンジ=対比/処置、赤=注意・NG・限界、緑=結果・正解、黄=強調・問い。

## シーン種別（kind）
| kind | 必須 | 任意 | step での出現 |
|---|---|---|---|
| hook | big | kicker(小見出し), num(巨大な数字/語), sub, col | 0:kicker+num+big、1:sub |
| big | lines:[{t,size,col,at,dy}] | y0 | at で順に |
| bullets | items:[{h, b?, col, at}] (最大5) | | 各 at(省略時は添字) |
| compare | left/right:{title, items[最大5], col} | | 0:左、1:右＋vs |
| stat | num, label | label_top, vs, col | 0:数字、1:vs(比較対象) |
| bars | labels[], values[](最大8本) | title, unit, ylabel, highlight:[添字], hcol, source or schematic | anim可 |
| lines | series:[{name,x[],y[],col}] | title, vline:{x,label}, xlabel, ylabel, source or schematic | anim可 |
| quiz | q, options[2-4], answer(0始まり) | explain | 0:問い、1:答え |
| flow | boxes:[{t, sub, col, at}] (2〜4個) | | at で順に |
| paper | title, journal, authors | year, doi, scope | 0 |
| summary | points[] (最大5) | next, next_label | points は step 0.., next は step=points数 |

- bars/lines は `source`(例: "論文 Table 3") か `schematic:true` が必須。`schematic:true` の図には自動で「説明用のイメージ図」と表示される。
- bullets の `h` は短い見出し、`b` は補足(40字程度まで)。文字は自動で縮小されるが、長文は避ける。
- event study(処置前後の推移)は kind=lines で、vline に処置時点を入れる。
