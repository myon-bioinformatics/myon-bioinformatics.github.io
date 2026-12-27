# 腎臓のろ過・再吸収と流路遅延

ろ過で分かれた流れを、尿細管での再吸収と排出に分けて考えます。流路遅延の実験では、混合槽を出た量が観測点に届くまでの時間に注目します。

## ろ過と再吸収の経路

```toon
graph:
  title: ろ過・再吸収・排出の経路
  nodes[5]: blood,filter,tubule,return,urine
  edges[4]:
    - [2]: blood,filter
    - [2]: filter,tubule
    - [2]: tubule,return
    - [2]: tubule,urine
  positions:
    blood[2]: 0,1
    filter[2]: 2,1
    tubule[2]: 4,1
    return[2]: 6,2
    urine[2]: 6,0
  node_labels:
    blood: 血液
    filter: 糸球体
    tubule: 尿細管
    return: 血液に戻る
    urine: 尿へ
  edge_labels[4]: 流入,ろ過,再吸収,排出
  directed: true
```

[FFSS の腎ろ過モデル](https://github.com/myon-bioinformatics/FluidFullSpeedSimulation/blob/877767ebaa5b2de72f5721a8d252496162372985/fluidlib/nephron.py)では、1日の水のろ過量を180 L、再吸収を99%と置くと、残りは1.8 Lになります。

| 工程での役割 | このモデルで記述すること |
| --- | --- |
| ろ過を担う | どこで何を通し、何を保持するか |
| 除去される・除去を担う | 除去される物質と、その物質を移す仕組み |
| マーカーとして測る | どこで何を測り、どの過程を推定するか |
| 生成される・生成を調節する | 生成物、生成される場所、生成に関与する対象 |

役割は工程・対象・条件の組に付けます。マーカーの測定値と、その物質が工程を変化させる作用も個別に扱えます。

## 混合と流路遅延の比較

混合槽の初期量を 100（モデル量）、混合の時定数を 3（モデル時刻）に固定し、出口を遅延なしと遅延 3（モデル時刻）の二つに分けます。両方の弁の開き具合の和を1にし、遅延側の割合だけを0%・50%・100%と変えます。時間と量はモデル内の単位です。

```toon
"multi-series":
  title: 観測槽に到達した累積量
  x_title: モデル時刻
  y_title: 累積到達量（モデル量）
  series[3]:
    - name: 腎モデル・混合のみ
      x[11]: 0,1,2,3,4,5,6,7,8,9,10
      y[11]: 0,28.347,48.658,63.212,73.640,81.112,86.466,90.303,93.052,95.021,96.433
    - name: 腎モデル・半分が遅延
      x[11]: 0,1,2,3,4,5,6,7,8,9,10
      y[11]: 0,14.173,24.329,31.606,50.994,64.885,74.839,81.972,87.082,90.744,93.368
    - name: 腎モデル・すべて遅延
      x[11]: 0,1,2,3,4,5,6,7,8,9,10
      y[11]: 0,0,0,0,28.347,48.658,63.212,73.640,81.112,86.466,90.303
```

モデル時刻 3 までの到達量は順に 63.212、31.606、0（モデル量）です。遅延管の途中にある量も含めると、各条件の総量は 100（モデル量）のままです。図は回路の計算値で、ヒトのMRIで得た時間曲線は未入力です。

以下の TOON は「腎モデル」の3条件を FFSS 回路として書いた原稿です。🪄 シミュレーション工房がこの原稿を計算して図にします。

```toon
ffss:
  checkpoints[3]: 1,3,6
  unit: モデル量
  observe: outlet
  quantity: volume
  node_labels:
    mixing: 混合槽
    outlet: 観測槽
  circuit:
    dt: 1
    t_end: 10
    tanks[2]{name,area,volume}:
      mixing,1,100
      outlet,1,0
    links[2]{law,src,dst,tau,delay}:
      valve,mixing,outlet,3,0
      valve,mixing,outlet,3,3
  cases[3]:
    - label: 腎モデル・混合のみ
      openings[2]: 1,0
    - label: 腎モデル・半分が遅延
      openings[2]: 0.5,0.5
    - label: 腎モデル・すべて遅延
      openings[2]: 0,1
```

```toon
blocks[1]:
  - type: pager
    prev: 🧪 温度変化と一次反応の速度
    prev_href: "https://github.com/myon-bioinformatics/myon-bioinformatics.github.io/blob/main/docs/arrhenius-ramp.md"
    next: 🐟 流動性ろ材 vs ロールろ材
    next_href: "https://github.com/myon-bioinformatics/myon-bioinformatics.github.io/blob/main/docs/fluidized-filter.md"
```
