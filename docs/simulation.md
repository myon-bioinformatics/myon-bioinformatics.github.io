# 🪄 4次元ポケットシミュレーション

ためる所（🫙 槽）と流れる道（🚰 弁）だけの同じ回路で、薬・原子核・熱・地球の炭素・体・電気を計算して並べます。どれも「流れ出る速さは、いまある量に比例する」という同じ式で、違うのは槽の名前と弁の時定数（⏳ τ：量が約 37% に減るまでの時間）だけです。計算は FluidFullSpeedSimulation が整数で行うので、総量の誤差は 0 になります。

| 分野 | 🫙 槽 | 🚰 弁 | 👀 見るもの |
| --- | --- | --- | --- |
| 💊 薬 | 腸・血液・排泄 | 吸収・排泄 | 血中の量 |
| ☢️ 原子核 | 親核・娘核・安定核 | 崩壊 | 娘核の量 |
| 🌡️ 熱 | 暖かい部屋・寒い部屋・外気 | 壁・窓 | 寒い部屋の熱 |
| 🌍 地球 | 大気・表層の海・深海 | 溶け込み・沈み込み | 大気の炭素 |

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

## ☢️ 放射性崩壊の系列（親 → 娘 → 安定）

親の核が崩れて娘の核になり、娘もまた崩れて安定な核になります。親が長生きだと娘は親と同じ速さで減る「過渡平衡」に、娘が長生きだと娘がたまり続けます。化学の逐次反応 A → B → C も同じ回路です。

```toon
ffss:
  quantity: volume
  unit: 原子の数（モデル量）
  observe: daughter
  node_labels:
    parent: 親核
    daughter: 娘核
    stable: 安定核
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
    - label: 親と娘が同じ寿命
      openings[2]: 1,1
    - label: 親が長生き（過渡平衡）
      openings[2]: 0.25,1
    - label: 娘が長生き
      openings[2]: 1,0.25
```

## 🌡️ 2つの部屋の熱

暖かい部屋の熱は壁を通って寒い部屋へ、寒い部屋からも同じように戻ります。行き来がつり合うと2つの部屋は同じ温度になります。窓が開いていると、熱は外へ逃げ続けます。

```toon
ffss:
  quantity: volume
  unit: 熱（モデル量）
  observe: cold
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
