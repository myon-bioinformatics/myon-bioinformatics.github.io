# ❄️ エアコンのヒートポンプ（冷媒の循環と熱移動）

エアコンは冷たい空気を新しく作るのではなく、冷媒を 4 段階で循環させて **室内の熱を外へ運ぶ** 仕組みです（FFSS [fluidlib/heat_pump.py](https://github.com/myon-bioinformatics/FluidFullSpeedSimulation/pull/122)）。

## 冷媒循環の 4 段階

```toon
blocks[1]:
  - type: gallery
    label: ヒートポンプ 4 工程（室内機 ⇄ 室外機）
    items[4]{art,title,note}:
      1️⃣,室内機（蒸発器）,冷たい液が気化するとき部屋の熱 Q_L を奪う（結露水はドレンへ）。
      2️⃣,圧縮機（仕事 W）,気体を圧縮して外気より熱い高温高圧ガスにする。
      3️⃣,室外機（凝縮器）,外気へ熱 Q_H = Q_L + W を放出して液体に戻る。
      4️⃣,膨張弁（減圧）,細い穴を通して圧力を下げ、低温・低圧の状態へ戻す。
```

## 循環フロー（DRAgoWing）

```toon
graph:
  nodes[4]: evap,comp,cond,valve
  edges[4]:
    - [2]: evap,comp
    - [2]: comp,cond
    - [2]: cond,valve
    - [2]: valve,evap
  positions:
    evap[2]: 0,1
    comp[2]: 2,2
    cond[2]: 4,1
    valve[2]: 2,0
  node_labels:
    evap: 蒸発器
    comp: 圧縮機
    cond: 凝縮器
    valve: 膨張弁
  edge_labels[4]: 低温ガス,高温高圧ガス,高圧液,低温液
  directed: true
  margin:
    l: 72
    r: 72
    t: 64
    b: 64
  title: 冷媒ヒートポンプの閉鎖循環
```

## 熱収支と成績係数（COP）

定常の冷房運転で、蒸発器が取り込む熱流率を L、凝縮器から放出する熱流率を H、圧縮機に入る仕事率を W とします。実機の損失や温度差は別に測定する必要があり、この例は運転条件の保証ではありません。

```toon
checked-equation:
  title: 熱収支
  condition: 定常サイクル、冷媒に入る熱と仕事は正。周囲との未計上の熱・仕事がない理想化。
  source: "https://github.com/myon-bioinformatics/FluidFullSpeedSimulation/pull/122"
  equation: H=L+W
  symbols[3]{symbol,label,unit,minimum,exclusive}:
    H,室外へ放出する熱流率,W,"0",false
    L,室内から取り込む熱流率,W,"0",false
    W,圧縮機への仕事率,W,"0",true
  examples[2]{label,premise,values{H,L,W}}:
    基本例,熱流率2000 W、仕事率500 Wの仮定。冷媒温度など実機条件は未測定。,"2500","2000","500"
    別条件,熱流率1200 W、仕事率400 Wの仮定。,"1600","1200","400"
```

```toon
checked-equation:
  title: 冷房の成績係数
  condition: 冷房のCOPは室内から取り込む熱流率を正の投入仕事率で割った比。運転可能性・カルノー限界は別の温度条件で判断する。
  source: "https://github.com/myon-bioinformatics/FluidFullSpeedSimulation/pull/122"
  equation: C=L/W
  symbols[3]{symbol,label,unit,minimum,exclusive}:
    C,冷房の成績係数 COP,"1","0",false
    L,室内から取り込む熱流率,W,"0",false
    W,圧縮機への仕事率,W,"0",true
  examples[2]{label,premise,values{C,L,W}}:
    基本例,熱流率2000 W、仕事率500 Wの仮定。比のみを検算し実機の能力は保証しない。,"4","2000","500"
    別条件,熱流率1200 W、仕事率400 Wの仮定。,"3","1200","400"
```

```toon
blocks[1]:
  - type: pager
    prev: 🎢 移動台と振り子
    prev_href: "https://github.com/myon-bioinformatics/myon-bioinformatics.github.io/blob/main/docs/moving-pendulum.md"
    next: ⚡ 高電圧送電と電力損失
    next_href: "https://github.com/myon-bioinformatics/myon-bioinformatics.github.io/blob/main/docs/ac-transmission.md"
```
