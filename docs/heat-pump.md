# ❄️ エアコンのヒートポンプ（冷媒の循環と熱移動）

エアコンは冷たい空気を新しく作るのではなく、冷媒を 4 段階で循環させて **室内の熱を外へ運ぶ** 仕組みです（FFSS [`fluidlib/heat_pump.py`](https://github.com/myon-bioinformatics/FluidFullSpeedSimulation/pull/122)）。

## 冷媒循環の 4 段階

```ascii-figure
{
  "schema": "ascii-artist-figure/1",
  "kind": "checklist",
  "data": {
    "title": "ヒートポンプ 4 工程",
    "sections": [{
      "heading": "室内機 ⇄ 室外機",
      "items": [
        {"label": "1. 室内機（蒸発器 5°C）", "state": "done", "note": "冷たい液が気化するとき部屋の熱 Q_L を奪う（結露水はドレンへ）。"},
        {"label": "2. 圧縮機（仕事 W → 65°C）", "state": "doing", "note": "気体を圧縮して外気より熱い高温高圧ガスにする。"},
        {"label": "3. 室外機（凝縮器 40°C）", "state": "done", "note": "外気(35°C)へ熱 Q_H = Q_L + W を放出して液体に戻る。"},
        {"label": "4. 膨張弁（減圧 → 5°C）", "state": "done", "note": "圧力を下げ、一部が気化した低温の気液混合物を蒸発器へ戻す。"}
      ]
    }]
  }
}
```

## 循環フロー（DRAgoWing）

```dragowing-figure
{
  "kind": "graph",
  "args": {
    "nodes": ["evap", "comp", "cond", "valve"],
    "edges": [["evap", "comp"], ["comp", "cond"], ["cond", "valve"], ["valve", "evap"]],
    "positions": {"evap": [0, 1], "comp": [2, 2], "cond": [4, 1], "valve": [2, 0]},
    "node_labels": {
      "evap": "蒸発器 (5°C)",
      "comp": "圧縮機 (65°C)",
      "cond": "凝縮器 (40°C)",
      "valve": "膨張弁 (5°C)"
    },
    "edge_labels": ["低温ガス", "高温高圧ガス", "高圧液", "低温の気液混合物"],
    "directed": true,
    "margin": {"l": 72, "r": 72, "t": 64, "b": 64},
    "title": "冷媒ヒートポンプの閉鎖循環"
  }
}
```

## 熱収支と成績係数（COP）

**第一法則：** 定常状態では放熱量は吸熱量と入力仕事率の和である。ここでは Q_L、Q_H、W はいずれも仕事率・熱流率（W）を表し、入力仕事率は正とする。

```mathml
<math xmlns="http://www.w3.org/1998/Math/MathML" display="block"><mrow><msub><mi>Q</mi><mi>H</mi></msub><mo>=</mo><msub><mi>Q</mi><mi>L</mi></msub><mo>+</mo><mi>W</mi></mrow></math>
```

**第二法則：** 低温側の室内 T_L、高温側の室外 T_H（絶対温度 K、T_H > T_L）を熱源としたカルノー上限を超えてはならない。

```mathml
<math xmlns="http://www.w3.org/1998/Math/MathML" display="block"><mrow><msub><mi>COP</mi><mtext>冷房</mtext></msub><mo>=</mo><mfrac><msub><mi>Q</mi><mi>L</mi></msub><mi>W</mi></mfrac><mo>≤</mo><mfrac><msub><mi>T</mi><mi>L</mi></msub><mrow><msub><mi>T</mi><mi>H</mi></msub><mo>−</mo><msub><mi>T</mi><mi>L</mi></msub></mrow></mfrac></mrow></math>
```

```mathml
<math xmlns="http://www.w3.org/1998/Math/MathML" display="block"><mrow><msub><mi>COP</mi><mtext>暖房</mtext></msub><mo>=</mo><mfrac><msub><mi>Q</mi><mi>H</mi></msub><mi>W</mi></mfrac><mo>=</mo><msub><mi>COP</mi><mtext>冷房</mtext></msub><mo>+</mo><mn>1</mn><mo>≤</mo><mfrac><msub><mi>T</mi><mi>H</mi></msub><mrow><msub><mi>T</mi><mi>H</mi></msub><mo>−</mo><msub><mi>T</mi><mi>L</mi></msub></mrow></mfrac></mrow></math>
```

### 既定入力の計算例（実測ではない）

室内 27°C、室外 35°C、蒸発器出口 5°C、凝縮器出口 40°C、圧縮機出口 65°C のモデル。温度差は 8 K。

| 指標 | 計算値 |
| --- | ---: |
| 冷房能力 | 2,800 W |
| 入力仕事率 | 700 W |
| 放熱量 | 3,500 W |
| 冷房COP | 4.00 |
| 暖房COP | 5.00 |
| 冷房カルノー上限 | 37.51875 |
| 暖房カルノー上限 | 38.51875 |
| 理論最小仕事率 | 74.62935 W |

同じ冷房能力で入力仕事率を 50 W にすると、放熱量 2,850 W で第一法則は成立しても、冷房COP 56・暖房COP 57 が理論上限を超えるため **FFSS は第二法則違反として拒否する**。放熱量を独立に指定した場合は第一法則も検証する。可逆限界は浮動小数点の丸め誤差の範囲で受理する。

SSIS の [thermal_reference.py](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/main/ssislib/thermal_reference.py) を正本とし、FFSS は既存の固定SHA版を利用する（[モデル修正 #123](https://github.com/myon-bioinformatics/FluidFullSpeedSimulation/pull/123)）。

このモデルは室内から室外へ熱を運ぶ正の温度差の定常冷房循環に限定する。蒸発器出口 < 室内 < 室外 < 凝縮器出口 < 圧縮機出口 を要求し、同温・逆転・絶対零度以下などを拒否する。暖房COPは同一循環の放熱側の評価であり、暖房モードを別に再現するものではない。室内・室外を熱源とした理論限界は成立の必要条件であって、冷媒の状態量、相変化、圧力、熱交換損失や機器の実測性能を保証するものではない。
