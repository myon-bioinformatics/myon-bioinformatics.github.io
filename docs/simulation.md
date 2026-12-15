# 🪄 4次元ポケットシミュレーション

ためる所（🫙 槽）と流れる道（🚰 弁）だけの同じ回路で、薬・原子核・熱・地球の炭素・体・電気を計算して並べます。どれも「流れ出る速さは、いまある量に比例する」という同じ式で、違うのは槽の名前と弁の時定数（⏳ τ：量が約 37% に減るまでの時間）だけです。計算は FluidFullSpeedSimulation が整数で行うので、総量の誤差は 0 になります。

| 分野 | 🫙 槽 | 🚰 弁 | 👀 見るもの |
| --- | --- | --- | --- |
| 💊 薬 | 腸・血液・排泄 | 吸収・排泄 | 血中の量 |
| ☢️ 原子核 | 核種A・核種B・安定核種 | 崩壊 | 核種Bの量 |
| 🌡️ 熱 | 暖かい部屋・寒い部屋・外気 | 壁・窓 | 寒い部屋の熱 |
| 🌍 地球 | 大気・表層の海・深海 | 溶け込み・沈み込み | 大気の炭素 |

横軸には連続進行座標や計算ステップ（ターンやラウンドとしても指定可）のほか、別の状態の蓄積量や移送率も使えます。グラフ下の数値を横に送ると、横軸の値が同じ点を比べられます。「—」はその値での観測がない条件です。同じ進行点を比べるには進行座標かステップに切り替えます。「状態と移送」では各条件の中身をコマ送りできます。

## 💊 飲み薬が血の中で増えて減る

飲んだ薬は腸から血へ吸収され、腎臓から出ていきます。吸収が速いと山は高く早く、遅いと低く長く続きます。出口が細いと、同じ量でも血の中に長く残ります。

```toon
ffss:
  quantity: volume
  unit: 薬の量（モデル量）
  observe: blood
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

放射性核種Aは崩壊して核種Bとなり、Bも崩壊して安定核種となります。Aの半減期がBより長い場合、Bの量はAの減少に追随して減る「過渡平衡」の状態になります。逆にBの半減期が長い場合は、Bが蓄積します。化学の逐次反応 A → B → C も、同じ回路で表せます。

```toon
ffss:
  quantity: volume
  unit: 原子の数（モデル量）
  observe: daughter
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

横軸は暖かい部屋、縦軸は寒い部屋の熱量です。右下の (100, 0) から左へたどってください。窓を閉めたままなら、2つの値の和は常に 100 kJ です。窓を開けると、この直線からどちらに外れるでしょうか。「モデル進行座標」に切り替えると、壁の厚さによる移動の速さの違いも見えます。

```toon
ffss:
  quantity: volume
  label: 寒い部屋の熱量
  unit: kJ
  observe: cold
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

大気に増えた二酸化炭素は、表層の海へ溶け込み、ゆっくり深海へ沈みます。表層と大気はすぐにつり合うので、大気の量を長く減らすのは深海への沈み込みです。

```toon
ffss:
  quantity: volume
  unit: 炭素（モデル量）
  observe: air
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

解説ノートにある回路（`ffss:` の TOON）も、ここに集まります。ノートに回路を書き足すと、この下に図が増えます。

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

回路を足すときは、原稿に `ffss:` の `toon` フェンスを1つ書きます。横軸は `x` で指定し、省略するとモデル進行座標になります。ターン制などの更新回数で開くには、`x` の中で `quantity: step` を指定します。単位は「ターン」など任意で、なくても構いません。以前の原稿の `x_axis: step` も引き続き使えます。軸と単位の書き方は 📗 書き方の手引き、回路全体の例は 📒 の放電のノートを参照してください。

## 💡 ヒント

```toon
hints[3]{target,title,text}:
  "#simulation table",分野の一覧,どの分野も同じ回路で、状態や移送経路に分野ごとの名前と単位を付けています。
  "#simulation .dragowing-figure",図,弁の速さを変えたケースを重ねて、山の高さと続く長さを比べます。
  "#simulation .ui-tab:last-of-type",状態と移送,蓄積量とポテンシャルが各進行点でどう変わるかを追えます。
```
