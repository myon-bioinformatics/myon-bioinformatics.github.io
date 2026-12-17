# 🪄 4次元ポケットシミュレーション

ためる所（🫙 槽）と流れる道（🚰 弁）を使い、条件を変えたときの状態と移送を比べます。片方向の弁では、流れ出る速さは元の槽に残る量に比例します。時定数 τ は、弁が全開で流入がないときに量が約37%になるまでの進行量です。数値はモデルの出力で、実測ではありません。総量の誤差欄は、観測点だけでなく出口や移送途中を含む回路全体の帳尻を示します。

| 分野 | 🫙 槽 | 🚰 弁 | 👀 見るもの |
| --- | --- | --- | --- |
| 💊 薬 | 腸・血液・排泄 | 吸収・排泄 | 血中の量 |
| ☢️ 原子核 | 核種A・核種B・安定核種 | 崩壊 | 核種Bの量 |
| 🌡️ 熱 | 暖かい部屋・寒い部屋・外気 | 壁・窓 | 寒い部屋の熱 |
| 🌍 地球 | 大気・表層の海・深海 | 溶け込み・沈み込み | 大気の炭素 |

横軸には連続進行座標や計算ステップ（ターンやラウンドとしても指定可）のほか、別の状態の蓄積量や移送率も使えます。グラフ下の数値を横に送ると、横軸の値が同じ点を比べられます。「—」はその値での観測がない条件です。各実験の見出しの下に横軸の違うグラフが並びます。同じ進行点を比べるときは進行座標かステップのグラフを使います。「状態と移送」では各条件の中身をコマ送りできます。比較表には、同じ計算ステップの観測値が条件ごとに並びます。

原稿を Better than Word に貼り、各回路の TOON の `openings` や `checkpoints` を変えると再計算できます。回路は[このサイトが固定している FFSS](https://github.com/myon-bioinformatics/FluidFullSpeedSimulation/blob/4763673d947f3733502fd675935509ec49c11b9d/fluidlib/moniac_engine.py#L1642) が計算し、既存のグラフとコマ送りで表示します。

## 💊 飲み薬が血の中で増えて減る

飲んだ薬は腸から血へ吸収され、腎臓から出ていきます。吸収が速いと山は高く早く、遅いと低く長く続きます。出口が細いと、同じ量でも血の中に長く残ります。

初期量100はすべて腸に置き、血液と排泄は0から始めます。吸収の時定数2・排泄の時定数6を基準に、各条件で弁の開きだけを変えます。ステップ2・6・12で血中量を比べると、吸収が遅い条件と排泄が遅い条件の違いを追えます。服薬量の判断には使えません。

```toon
ffss:
  quantity: volume
  unit: 薬の量（モデル量）
  observe: blood
  checkpoints[3]: 2,6,12
  node_labels:
    gut: 腸
    blood: 血液
    urine: 排泄
  circuit:
    dt: 1
    t_end: 24
    tanks[3]{name,area,volume}:
      gut,1,100
      blood,1,0
      urine,1,0
    links[2]{law,src,dst,tau,delay}:
      valve,gut,blood,2,0
      valve,blood,urine,6,0
  cases[3]:
    - label: 速く溶ける錠剤
      openings[2]: 1,1
    - label: ゆっくり溶ける錠剤
      openings[2]: 0.3,1
    - label: 出口が半分
      openings[2]: 1,0.5
```

## ☢️ 放射性崩壊の系列（核種A → 核種B → 安定核種）

放射性核種Aは崩壊して核種Bとなり、Bも崩壊して安定核種となります。Aの半減期がBより長い条件では、十分に進むとBの減少がAに追随します。Bの半減期を長くするとBがたまり、山の位置も変わります。化学の逐次反応 A → B → C も、同じ回路で表せます。

A=100、B=0、安定核種=0から出発し、基準の時定数は両方4です。ステップ4・12・24でBを比べてください。Bの量だけでは崩壊した総量は分からないので、「状態と移送」で安定核種も確認します。

```toon
ffss:
  quantity: volume
  unit: 原子の数（モデル量）
  observe: daughter
  checkpoints[3]: 4,12,24
  node_labels:
    parent: 核種A
    daughter: 核種B
    stable: 安定核種
  circuit:
    dt: 1
    t_end: 30
    tanks[3]{name,area,volume}:
      parent,1,100
      daughter,1,0
      stable,1,0
    links[2]{law,src,dst,tau,delay}:
      valve,parent,daughter,4,0
      valve,daughter,stable,4,0
  cases[3]:
    - label: AとBの半減期が同じ
      openings[2]: 1,1
    - label: Aの半減期が長い（過渡平衡）
      openings[2]: 0.25,1
    - label: Bの半減期が長い
      openings[2]: 1,0.25
```

## 🌡️ 2つの部屋の熱

暖かい部屋の熱は壁を通って寒い部屋へ、寒い部屋からも同じように戻ります。行き来がつり合うと2つの部屋は同じ温度になります。窓が開いていると、熱は外へ逃げ続けます。

横軸は暖かい部屋、縦軸は寒い部屋の熱量です。右下の (100, 0) から左へたどってください。窓を閉めたままなら、2つの値の和は常に 100 kJ です。窓を開けると、この直線からどちらに外れるでしょうか。「モデル進行座標」の図では、壁の厚さによる移動の速さの違いも見えます。

初期状態と刻み幅を揃え、ステップ4・12・24で寒い部屋の熱量を比べます。窓を開けた条件で室内の熱が減っても、回路上では外気の槽へ移っています。室内2槽の和と、外気も含めた全体の誤差を区別します。

```toon
ffss:
  quantity: volume
  label: 寒い部屋の熱量
  unit: kJ
  observe: cold
  checkpoints[3]: 4,12,24
  x:
    quantity: volume
    observe: warm
    label: 暖かい部屋の熱量
    unit: kJ
  node_labels:
    warm: 暖かい部屋
    cold: 寒い部屋
    outside: 外気
  circuit:
    dt: 1
    t_end: 24
    tanks[3]{name,area,volume}:
      warm,1,100
      cold,1,0
      outside,1,0
    links[3]{law,src,dst,tau,delay}:
      valve,warm,cold,4,0
      valve,cold,warm,4,0
      valve,cold,outside,4,0
  cases[3]:
    - label: 窓を閉める
      openings[3]: 1,1,0
    - label: 窓を少し開ける
      openings[3]: 1,1,0.5
    - label: 壁が厚い
      openings[3]: 0.3,0.3,0
```

## 🌍 大気と海の炭素

大気に増えた二酸化炭素は、表層の海へ溶け込み、ゆっくり深海へ沈みます。表層と大気はすぐにつり合うので、大気に残る量だけでなく、炭素が表層と深海のどちらにあるかも確認します。

大気100、表層と深海0から始め、ステップ2・10・40を比べます。溶け込みを弱める条件は初期に、沈み込みを弱める条件はあとから違いが見えます。回路内での移送を表す例で、将来の大気濃度を予測するモデルではありません。

```toon
ffss:
  quantity: volume
  unit: 炭素（モデル量）
  observe: air
  checkpoints[3]: 2,10,40
  node_labels:
    air: 大気
    surface: 表層の海
    deep: 深海
  circuit:
    dt: 1
    t_end: 40
    tanks[3]{name,area,volume}:
      air,1,100
      surface,1,0
      deep,1,0
    links[3]{law,src,dst,tau,delay}:
      valve,air,surface,2,0
      valve,surface,air,2,0
      valve,surface,deep,10,0
  cases[3]:
    - label: 今の海
      openings[3]: 1,1,1
    - label: 沈み込みが弱い
      openings[3]: 1,1,0.3
    - label: 海が温まり溶けにくい
      openings[3]: 0.5,1,1
```

## 📒 解説ノートの回路

解説ノートにある回路（`ffss:` の TOON）も、ここに集まります。ノートに回路を書き足すと、この下に図が増えます。[腎臓の流路遅延](https://github.com/myon-bioinformatics/myon-bioinformatics.github.io/blob/main/docs/nephron-filtration.md#混合と流路遅延の比較)では到達しない時間帯を、[コンデンサの放電](https://github.com/myon-bioinformatics/myon-bioinformatics.github.io/blob/main/docs/first-order-relaxation.md#時定数を変えた放電)では同じ時間での残量を比べます。

```toon
gather:
  kind: ffss
```

## ❓ 使い方

| 見るもの | 読み方 |
| --- | --- |
| 🫙 槽と 🚰 弁 | 分野ごとに、ためる所と流れる道の名前だけが違う同じ回路 |
| ⏳ τ | 量が約 37% に減るまでの時間。小さいほど速く流れる |
| モデル進行座標・計算ステップ | 横軸は連続進行座標または更新回数。刻み幅が 0.5 なら座標 1 は 2 ステップ目。縦軸の単位は回路ごとに表示 |
| コマ送り | 状態と移送の変化を、進行点ごとの文字の絵で追う |
| 📊 横軸の違うグラフ | 各実験の下に、進行座標・ステップ・ほかの量を横軸にしたグラフが並ぶ。同じ進行点を比べるなら進行座標かステップ |
| 👆 グラフ下の数値 | 横に送ると、横軸の値が同じ点を条件どうしで比べられる。「—」はその値で観測がない条件 |
| 🧾 比較表 | 同じ計算ステップの観測値を条件ごとに並べる。総量の誤差欄は出口や移送途中も含めた回路全体の帳尻 |
| 📝 書き換え | 原稿を Better than Word に貼り、`openings` や `checkpoints` を変えると再計算できる |

回路を足すときは、原稿に `ffss:` の `toon` フェンスを1つ書きます。最初に出す図の横軸は `x` で指定し、省略するとモデル進行座標になります。ターン制などの更新回数を最初に見せるには、`x` の中で `quantity: step` を指定します。単位は「ターン」など任意で、なくても構いません。以前の原稿の `x_axis: step` も引き続き使えます。軸と単位の書き方は 📗 書き方の手引き、回路全体の例は 📒 の放電のノートを参照してください。

## 💡 ヒント

```toon
hints[4]{target,title,text}:
  "#simulation table",分野の一覧,どの分野も同じ回路で、状態や移送経路に分野ごとの名前と単位を付けています。
  "#simulation .dragowing-figure",図,弁の速さを変えたケースを重ねて、山の高さと続く長さを比べます。
  "#simulation .ffss-state",状態と移送,蓄積量とポテンシャルが各進行点でどう変わるかを追えます。
  "#simulation .dw-read",数値を送る,図の下の数値を横に送ると、同じ横軸の値で条件ごとの量を読み比べられます。
```
