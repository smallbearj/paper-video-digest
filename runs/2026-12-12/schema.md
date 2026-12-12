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
- 最初のシーンは `canvas`(冒頭の場面) か `scene`、最後は `summary`。`paper` を1つ。`chapter` 4つ以上、`verdict` 2つ以上、**証拠の図(etype付きcanvas か evidence)6つ以上(種類3つ以上、`不在`か`推測`を含む)**、人・建物・箱・リング・棒の図を1つ以上、出典つき(src)のcanvasを6つ以上。`cap`(20字以内)は旧部品(bullets等)でのみ必須。シーンのキーは "1" からの連番。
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
| scene | lines[2〜5行の場面描写] | ats(各行の出現step) | 行ごとに順に出現(二人称・現在形・身体反応。数字なし) |
| evidence | etype(統計/研究/事例/推測/不在/会社の言い分), source, claim, cap | num(大きな数字), plain(自然頻度の言い換え), compare | 0:カード+num、1:plain(「つまり」)、2:compare |
| dots | n_total(5/10/20/50/100), n_hit(強調する人数), label, cap | label_hit, title, col, source | 0:全員、1:n_hit人を強調 |
| numcompare | left/right:{label,num,plain,col}, cap | note, source | 0:左、1:右+vs、2:note |
| verdict | hypothesis, verdict(正しい/半分正しい/誤り/分からない/条件つきで正しい), cap | reason, limit | 0:仮説、1:判定スタンプ+reason、2:限界(ただし) |

- bars/lines は `source`(例: "論文 Table 3") か `schematic:true` が必須。`schematic:true` の図には自動で「説明用のイメージ図」と表示される。
- bullets の `h` は短い見出し、`b` は補足(40字程度まで)。文字は自動で縮小されるが、長文は避ける。
- evidence の etype と、ナレーションで言う証拠の種類を一致させる。画面の文字はキーワード・数字のみ(説明文を写さない)。
- event study(処置前後の推移)は kind=lines で、vline に処置時点を入れる。


# ★ 主役の画面部品: canvas（自由配置の図解）と chapter（章カード）
映像の基本は **canvas**。台詞1〜2行ごとに、その台詞専用の小さな図を出す（4〜6秒ごとに画面が変わる）。全体で scene 30〜100個、lines 70〜130行。

## chapter（章カード）
`{"kind":"chapter","n":2,"title":"会社は、実力も見ていた。"}`（大きな輪郭の章番号＋タイトル）。導入のあと、章の変わり目ごとに入れる（4つ以上）。
**章カードの次のシーンには `chapter` を付ける**（例 `"chapter":"第2章 会社は、実力も見ていた。"`）。以降のシーンは省略すれば直前の chapter を引き継ぎ、画面左上に小さく表示される。導入部は `"chapter":"(イントロ)"`。

## canvas
```
{"kind":"canvas","chapter":"第1章 …","src":"厚生労働省 令和4年調査","etype":"統計","elements":[ {...}, {...} ]}
```
- `src`: 画面左上に「✱ 出典」として出る（数字の図には必ず付ける）。`etype`: 統計/研究/事例/推測/不在/会社の言い分（証拠の図に付ける。検証が数える）。
- elements は最大12個。座標 x,y は画面の％（x:3〜97, y:14〜84。**下端はナレーション字幕の帯、上端は見出し帯**）。各要素に `at`（出現step。省略=0）を付けると、台詞(line)の step が進むたびに順に現れる。**at が現在stepと同じ要素は動く**（数字がカウントアップ、リングや棒が伸びる）。動かしたい行には line に `"anim":true` を付ける。
- 同じstepで要素同士が重ならないよう、x,y を6%以上離す。

| type | 必須 | 任意 | 用途 |
|---|---|---|---|
| text | t,x,y | size(s/m/l/xl/xxl), col(text/acc/dim/red/green/steel), align(l/c/r), mark(✱), w,h | 短い語・キーワード(60字以内)。画面にナレーションの文を写さない |
| chip | t,x,y | label(小見出し。例「我々の説」「問い2」), acc(強調枠), w,h,fs | 仮説・問い・ラベルのカード |
| num | n,x,y | unit, label, size, col, count(カウントアップ), w | 大きな数字(「8.5」＋unit「%」)。出典は scene の src |
| gauge | pct,x,y | label, r, col | 円のリング(77%) |
| bar | pct,x,y | label, max, val, w, col | 横棒(5.0%)。値の大きさの実感 |
| people | n,x,y | hit, per, w, size, label, col, grow | 人の並び(25人中4人を強調)＝**自然頻度** |
| buildings | n,x,y | hit, w, label | 会社の並び(7社に1社) |
| boxes | n,x,y | hit, cols, w | 100マスの箱(9割を塗る) |
| timeline | ticks[{pos(0-100),label,hl,dash}],x,y | w, end | 時間軸(入社→3年→5年→無期)。hl は強調線 |
| flow | nodes[{t,hl,at}],x,y | w,h,edges[矢印の語] | 箱と矢印(派遣会社→派遣先) |
| quote | t,x,y | who, w,h | 引用カード(実在の発言のみ。出典を src に) |
| phone | t,x,y | label, w,h | スマホ画面の声(コメント・相談) |
| icon | name,x,y | size, label, hl, t(bubble用) | 線画: person, desk, chair, building, doc, bubble, x, check, lamp, money, clock, arrow |
| stairs | x,y | n, hl, w,h | 階段(n年目の段) |
| seats | labels[],x,y | hl[強調する席の添字], w | 空いた椅子の並び(誰がどの席で決めるか) |
| line | x0,y0,x1,y1 | dash, col | 線 |
| note | t,x,y | w | 「注」タグ(限界・断り書き。例「一人ひとりを追った数字ではない」) |

### 台詞→図の対応（演出の基本）
- 数字が出る: `num`（カウントアップ）＋ `people`/`buildings`/`boxes`/`gauge`/`bar` のいずれかで**自然頻度を見せる**。限界は `note`。
- 仮説を言う: `chip`(label「我々の説」)。判定は kind=verdict。
- 比較: `num` を左右2つ。
- 時間・順序: `timeline`、制度の流れ: `flow`、誰が決めるか: `seats`。
- 発言・声: `quote`/`phone`。場面: `icon`(person, desk, bubble, lamp)＋`chip`。
- 1つのシーンに長い説明を載せない。**画面の文字は語句のみ**。


# ★★ 新エンジン(2026-12): 動く図が主役・文字は最小・2話者
描画は新エンジン(motion.py)。**すべての部品は時間で動く**(入場アニメ、数字のカウントアップ、棒が伸びる、人が1人ずつ出て強調の人だけ色が変わる)。`anim` は不要(無視される)。
デザインは明るい背景＋太い黒文字＋青1色＋黄の蛍光ペン。色指定は col: text/acc(青)/dim/red だけ使う(orange・green・steel は使わない)。

## 2話者(lines の `who`)
- 各 line に `"who":"A"`(解説役。省略時はA)か `"who":"B"`(聞き手)。**Bは全体の10〜28%**、1行30字以内、半分以上は問い(「？」で終わる)。
- Bの役割は2つだけ: ①**深い問い**(「なぜそうなる？」「それは本当に同じ意味？」「もし違ったら？」) ②**引用・発言の読み上げ**(会社の言い分など。画面は quote か phone)。相づち(「なるほど」「へえ」)にしない。
- say の「？」は読み上げに使える(上がり調子になる)。

## 画面の作り(文字を減らし、図を増やす)
- **canvas は必ず図の部品を1つ以上**(num, gauge, bar, people, buildings, boxes, timeline, flow, quote, phone, icon, stairs, seats)。text/chip/note だけの画面は全体の15%以下。画面の語句は text 24字以内・chip 28字以内。ナレーションの文は画面に写さない(下に字幕が出る)。
- **動きは内容を表すもののみ**。飾りの図形・アイコンは置かない。1台詞で新しく動く対象は1〜3個。
- 画面の中心(x:20〜80, y:22〜78)を使い切る。小さな部品を端に散らさない。**大きく**: num は size xl/xxl、people は size 100〜130(w 60〜80)、icon は size 260〜380、text は size l/xl。

### レイアウト見本(座標はそのまま使ってよい)
1. 大きな数字＋自然頻度: `num{x:50,y:34,size:"xxl",unit:"%",label:"…"}` ＋ `people{n:10,hit:1,x:50,y:72,w:56,size:120,label:"10人に1人"}`(at:1で出す)
2. 数字の比較: `num{x:28,y:38,size:"xl"}` と `num{x:72,y:38,size:"xl",col:"text"}`(at:1) ＋ 下に `bar` 2本(x:50,y:70/80,w:60)
3. 場面(人物): `icon{name:"person",x:32,y:56,size:380}` ＋ `icon{name:"bubble",t:"台詞(8字以内)",x:68,y:42,size:420,at:1}` ＋ 必要なら `icon{name:"desk"|"lamp"|"clock"}`
4. 引用: `quote{t:"…",who:"出典",x:50,y:46,w:72,h:42}`(Bが読む)
5. 仮説の提示: `text{t:"…",size:"xl",hl:true,x:50,y:44,w:84}`(蛍光ペンで強調)
6. 制度・流れ: `flow{nodes:[…3つまで],x:50,y:50,w:88}` ＋ `note`
7. 時間: `timeline{x:50,y:56,w:84,ticks:[…],end:"…"}`
8. 席・役割: `seats{labels:[…5つまで],hl:[1],x:50,y:60,w:86}`
9. 規模の実感: `boxes{n:100,hit:9,cols:20,x:50,y:50,w:60}` か `buildings{n:7,hit:1,x:50,y:60,w:70,size:150}`
10. 比率: `gauge{pct:77,x:50,y:48,r:16,label:"…"}`
