# ⚡ 交流送電と変圧器（100V のまま送ると熱で逃げる）

同じ電力 P を送るとき、電圧 V を上げて電流 I = P / V を小さくすると送電線のジュール熱 I²R を激減させられる仕組みを、SSIS・FFSS・Markdown＋TOON で最小限に整理したノートです。

## なぜ昇圧と交流が選ばれるのか

```toon
blocks[1]:
  - type: gallery
    label: 弱点を潰す 3 段階
    items[3]{art,title,note}:
      1️⃣,100 V のまま送電,電流 I = P / 100 V が大きく、P_loss = I²R で熱として逃げる。
      2️⃣,電圧を k 倍へ昇圧,同じ電力でも電流が 1/k、送電損失が 1/k² に減る。
      3️⃣,変圧器で 100 V へ降圧,交流の電磁誘導（N₂/N₁）により家庭側で安全な 100 V に戻せる。
```

## 送電経路（DRAgoWing）

```toon
graph:
  nodes[5]: gen,stepup,line,stepdown,home
  edges[4]:
    - [2]: gen,stepup
    - [2]: stepup,line
    - [2]: line,stepdown
    - [2]: stepdown,home
  positions:
    gen[2]: 0,0
    stepup[2]: 1.5,0
    line[2]: 3,0
    stepdown[2]: 4.5,0
    home[2]: 6,0
  node_labels:
    gen: 発電所
    stepup: 昇圧変圧器
    line: 高圧送電線
    stepdown: 降圧変圧器
    home: 家庭 (100V)
  edge_labels[4]: 100V〜,k倍昇圧,I = P/(kV),100V降圧
  directed: true
  margin:
    l: 72
    r: 72
    t: 64
    b: 64
  title: 交流送電と変圧器の流れ
```

## ジュール熱と変圧器の式（SSIS `ac_transmission_reference`）

```toon
math: P_loss = (P/V)^2 R ; V_2/V_1 = N_2/N_1
```

```toon
blocks[1]:
  - type: switch
    label: 送電電圧を 10 倍に上げる
    note: P = 1000 W・R = 2 Ω
    blocks[1]:
      - type: list
        items[4]{icon,text,value}:
          ⚡,送電電圧,1000 V
          🔌,電流 I,1 A
          🔥,送電損失 I²R,2 W
          🏠,届く電力,998 W
    off[1]:
      - type: list
        items[4]{icon,text,value}:
          ⚡,送電電圧,100 V
          🔌,電流 I,10 A
          🔥,送電損失 I²R,200 W
          🏠,届く電力,800 W
```

上の数字は、次の表の式から計算しています。表の下の図は、同じ表から描いたつながりです。

```toon
calculation:
  title: 送電電圧と損失
  condition: 抵抗だけの送電線とみなす。
  graph: true
  symbols[4]{symbol,label,value,unit}:
    P,送る電力,1000,W
    R,送電線の抵抗,2,Ω
    V_1,そのままの電圧,100,V
    V_2,10 倍に上げた電圧,1000,V
  results[7]{symbol,label,expression,unit}:
    I_1,100 V のときの電流,P / V_1,A
    Q_1,100 V のときの損失,I_1^2 * R,W
    "",100 V のとき届く電力,P - Q_1,W
    I_2,1000 V のときの電流,P / V_2,A
    Q_2,1000 V のときの損失,I_2^2 * R,W
    "",1000 V のとき届く電力,P - Q_2,W
    "",損失の比,Q_1 / Q_2,"1"
```

```toon
blocks[1]:
  - type: pager
    prev: ❄️ エアコンのヒートポンプ
    prev_href: "https://github.com/myon-bioinformatics/myon-bioinformatics.github.io/blob/main/docs/heat-pump.md"
    next: 🔎 薄レンズの実像・虚像と倍率
    next_href: "https://github.com/myon-bioinformatics/myon-bioinformatics.github.io/blob/main/docs/thin-lens-imaging.md"
```
