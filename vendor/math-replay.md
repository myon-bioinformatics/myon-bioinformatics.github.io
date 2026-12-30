# 数学演算・統計物理の共通記録

## 役割

- 単位を持つ現象はシミュレーション工房、計算の途中を追うものはアルゴリズム可視化工房を基本とする。単位の有無は機械的な禁止条件ではない。
- 累積和・累積積と極限の数値例はAoiの既存 `funclib.expressions.evaluate_expression`。行列はPythDRagorasの `matrix_approximation` / `matrix_approximation_view` で原本を維持し、誤差予算を超えた表示も明示する。
- 物理量の熱力学極限はSSISの既存1次元Ising鎖参照。有限4スピンの例は別モデル（周期境界、ゼロ場、4結合を各1回）として区別する。有限分配関数の和と結合重みの積、SSISの既存Metropolis受理則を使った固定温度の短い観測を同じ前提から作る。有限列挙はAoiの小さな検算用例であって汎用2Dソルバーではない。試行数は物理時間ではなく、平衡推定や極限の証明は主張しない。
- DRAWの既存系列・行列描画に原記録を渡す。エネルギー[J]は原記録を維持し、表示軸のみ明示的に 10^-21 J 単位にする。新しい描画器・再生時計・外部依存は不要。

## 実測の前提

Aoi checkout `a7a2f245b678738bf19bda9a8d37709049ffdc2c` の実コードと、そのPythDRagoras・DRAW subtree、SSIS `68c3aa5d1cd327a62955dae5432859454fff9fe8` を使う。Python 3.12.16 で `research.math_replay.build_cases()` から生成し、TOON往復・独立閉形式・拒否負例・DRAW SVGを結合検査した。定数・例題の値はこの明示した条件にだけ属する。

極限の記録のみ、Aoi checkout `a8ebb0a427b52483f71089604336c4eac569bde9` を基点とする本改訂で更新した。既存の式評価器に自然対数の安定計算 `log1p(x)`（x > -1）を追加し、n ln(1+1/n) と exp で戻した値を同じ行に保持する。横軸には ln n を明示的に記録し、1 と e を基準値、誤差を補助値にする。有限の数値標本は極限の証明ではない。数学的には x > 0 で x/(1+x) ≤ ln(1+x) ≤ x なので、n/(n+1) ≤ n ln(1+1/n) ≤ 1。はさみうちと exp の連続性から極限が e と分かる。

## 例題記録（既定条件）

```toon
schema: aoi-math-replay/1
cumulative[2]:
  - operation: sum
    terms[4]: 3,-2,5,4
    rows[5]{step,term,value}:
      0,null,0
      1,3,3
      2,-2,1
      3,5,6
      4,4,10
    result: 10
  - operation: product
    terms[4]: 2,-3,4,0
    rows[5]{step,term,value}:
      0,null,1
      1,2,2
      2,-3,-6
      3,4,-24
      4,0,0
    result: 0
matrix:
  source[3]:
    - [3]: 4,0,0
    - [3]: 0,2,0
    - [3]: 0,0,1
  error_budget: 1
  rows[3]:
    - shape[2]: 3,3
      source[3]:
        - [3]: 4,0,0
        - [3]: 0,2,0
        - [3]: 0,0,1
      approximation[3]:
        - [3]: 4,0,0
        - [3]: 0,0,0
        - [3]: 0,0,0
      rank: 1
      requested_rank: 1
      max_abs_error: 2
      error_budget: 1
      accepted: false
    - shape[2]: 3,3
      source[3]:
        - [3]: 4,0,0
        - [3]: 0,2,0
        - [3]: 0,0,1
      approximation[3]:
        - [3]: 4,0,0
        - [3]: 0,2,0
        - [3]: 0,0,0
      rank: 2
      requested_rank: 2
      max_abs_error: 1
      error_budget: 1
      accepted: true
    - shape[2]: 3,3
      source[3]:
        - [3]: 4,0,0
        - [3]: 0,2,0
        - [3]: 0,0,1
      approximation[3]:
        - [3]: 4,0,0
        - [3]: 0,2,0
        - [3]: 0,0,1
      rank: 3
      requested_rank: 3
      max_abs_error: 0
      error_budget: 1
      accepted: true
limit:
  expression:
    "^"[2]:
      - "+"[2]:
          - 1
          - "/"[2]: 1,n
      - n
  log_expression:
    "*"[2]:
      - n
      - log1p:
          "/"[2]: 1,n
  stable_expression:
    exp:
      "*"[2]:
        - n
        - log1p:
            "/"[2]: 1,n
  axis_expression:
    log: n
  natural_log_reference: 1
  reference: 2.718281828459045
  scope: numerical_samples_not_proof
  rows[10]{n,natural_log_n,scaled_natural_log,natural_log_error,value,absolute_error}:
    1,0,0.6931471805599453,0.3068528194400547,2,0.7182818284590451
    2,0.6931471805599453,0.8109302162163288,0.18906978378367123,2.25,0.4682818284590451
    4,1.3862943611198906,0.8925742052568391,0.10742579474316094,2.44140625,0.2768755784590451
    8,2.0794415416798357,0.9422642852510676,0.057735714748932354,2.565784513950348,0.1524973145086972
    16,2.772588722239781,0.9699939490629574,0.03000605093704256,2.6379284973666,0.08035333109244513
    32,3.4657359027997265,0.984693077336118,0.015306922663882006,2.676990129378183,0.041291699080862276
    64,4.1588830833596715,0.9922679383017763,0.007732061698223713,2.697344952565099,0.020936875893946105
    128,4.852030263919617,0.9961139765830335,0.003886023416966533,2.7077390196880207,0.010542808771024426
    1024,6.931471805599453,0.9995120364087899,0.00048796359121006105,2.7169557294664357,0.0013260989926093814
    1048576,13.862943611198906,0.999999523163145,4.76836855001217e-7,2.718280532282396,0.000001296176649123737
ising:
  premises:
    spins: 4
    coupling_j: 4.141947e-21
    temperature_k: 300
    thermal_energy_j: 4.141947e-21
    seed: 19
    steps: 32
    field: zero
    boundary: periodic
  physical_reference:
    scope: thermodynamic_limit
    energy_scale_j: 1e-21
    rows[3]{temperature_k,energy_per_spin_j,free_energy_per_spin_j}:
      150,-3.9929511432122894e-21,-4.1795350197446945e-21
      300,-3.1544826294785125e-21,-4.667676094555407e-21
      600,-1.9140647731616254e-21,-6.736973613662081e-21
  finite_partition:
    scope: four_spin_exact_enumeration
    rows[16]:
      - spins[4]: -1,-1,-1,-1
        energy_j: -1.6567788e-20
        weight: 54.598150033144236
        bond_weights[4]: 2.718281828459045,2.718281828459045,2.718281828459045,2.718281828459045
        product_weight: 54.59815003314423
        partition_partial: 54.598150033144236
      - spins[4]: -1,-1,-1,1
        energy_j: 0
        weight: 1
        bond_weights[4]: 2.718281828459045,2.718281828459045,0.36787944117144233,0.36787944117144233
        product_weight: 1
        partition_partial: 55.598150033144236
      - spins[4]: -1,-1,1,-1
        energy_j: 0
        weight: 1
        bond_weights[4]: 2.718281828459045,0.36787944117144233,0.36787944117144233,2.718281828459045
        product_weight: 1
        partition_partial: 56.598150033144236
      - spins[4]: -1,-1,1,1
        energy_j: 0
        weight: 1
        bond_weights[4]: 2.718281828459045,0.36787944117144233,2.718281828459045,0.36787944117144233
        product_weight: 1
        partition_partial: 57.598150033144236
      - spins[4]: -1,1,-1,-1
        energy_j: 0
        weight: 1
        bond_weights[4]: 0.36787944117144233,0.36787944117144233,2.718281828459045,2.718281828459045
        product_weight: 1
        partition_partial: 58.598150033144236
      - spins[4]: -1,1,-1,1
        energy_j: 1.6567788e-20
        weight: 0.01831563888873418
        bond_weights[4]: 0.36787944117144233,0.36787944117144233,0.36787944117144233,0.36787944117144233
        product_weight: 0.018315638888734186
        partition_partial: 58.61646567203297
      - spins[4]: -1,1,1,-1
        energy_j: 0
        weight: 1
        bond_weights[4]: 0.36787944117144233,2.718281828459045,0.36787944117144233,2.718281828459045
        product_weight: 1
        partition_partial: 59.61646567203297
      - spins[4]: -1,1,1,1
        energy_j: 0
        weight: 1
        bond_weights[4]: 0.36787944117144233,2.718281828459045,2.718281828459045,0.36787944117144233
        product_weight: 1
        partition_partial: 60.61646567203297
      - spins[4]: 1,-1,-1,-1
        energy_j: 0
        weight: 1
        bond_weights[4]: 0.36787944117144233,2.718281828459045,2.718281828459045,0.36787944117144233
        product_weight: 1
        partition_partial: 61.61646567203297
      - spins[4]: 1,-1,-1,1
        energy_j: 0
        weight: 1
        bond_weights[4]: 0.36787944117144233,2.718281828459045,0.36787944117144233,2.718281828459045
        product_weight: 1
        partition_partial: 62.61646567203297
      - spins[4]: 1,-1,1,-1
        energy_j: 1.6567788e-20
        weight: 0.01831563888873418
        bond_weights[4]: 0.36787944117144233,0.36787944117144233,0.36787944117144233,0.36787944117144233
        product_weight: 0.018315638888734186
        partition_partial: 62.6347813109217
      - spins[4]: 1,-1,1,1
        energy_j: 0
        weight: 1
        bond_weights[4]: 0.36787944117144233,0.36787944117144233,2.718281828459045,2.718281828459045
        product_weight: 1
        partition_partial: 63.6347813109217
      - spins[4]: 1,1,-1,-1
        energy_j: 0
        weight: 1
        bond_weights[4]: 2.718281828459045,0.36787944117144233,2.718281828459045,0.36787944117144233
        product_weight: 1
        partition_partial: 64.63478131092171
      - spins[4]: 1,1,-1,1
        energy_j: 0
        weight: 1
        bond_weights[4]: 2.718281828459045,0.36787944117144233,0.36787944117144233,2.718281828459045
        product_weight: 1
        partition_partial: 65.63478131092171
      - spins[4]: 1,1,1,-1
        energy_j: 0
        weight: 1
        bond_weights[4]: 2.718281828459045,2.718281828459045,0.36787944117144233,0.36787944117144233
        product_weight: 1
        partition_partial: 66.63478131092171
      - spins[4]: 1,1,1,1
        energy_j: -1.6567788e-20
        weight: 54.598150033144236
        bond_weights[4]: 2.718281828459045,2.718281828459045,2.718281828459045,2.718281828459045
        product_weight: 54.59815003314423
        partition_partial: 121.23293134406595
    partition: 121.23293134406595
    bond_product_example:
      operation: product
      terms[4]: 2.718281828459045,2.718281828459045,2.718281828459045,2.718281828459045
      rows[5]{step,term,value}:
        0,null,1
        1,2.718281828459045,2.718281828459045
        2,2.718281828459045,7.3890560989306495
        3,2.718281828459045,20.085536923187664
        4,2.718281828459045,54.59815003314423
      result: 54.59815003314423
  metropolis:
    scope: fixed_temperature_short_trace_not_equilibrium_estimate
    rows[32]:
      - step: 1
        site: 0
        before[4]: 1,1,1,1
        candidate[4]: -1,1,1,1
        after[4]: 1,1,1,1
        delta_energy_j: 1.6567788e-20
        accepted: false
        energy_j: -1.6567788e-20
        magnetization_per_spin: 1
      - step: 2
        site: 0
        before[4]: 1,1,1,1
        candidate[4]: -1,1,1,1
        after[4]: 1,1,1,1
        delta_energy_j: 1.6567788e-20
        accepted: false
        energy_j: -1.6567788e-20
        magnetization_per_spin: 1
      - step: 3
        site: 3
        before[4]: 1,1,1,1
        candidate[4]: 1,1,1,-1
        after[4]: 1,1,1,1
        delta_energy_j: 1.6567788e-20
        accepted: false
        energy_j: -1.6567788e-20
        magnetization_per_spin: 1
      - step: 4
        site: 2
        before[4]: 1,1,1,1
        candidate[4]: 1,1,-1,1
        after[4]: 1,1,1,1
        delta_energy_j: 1.6567788e-20
        accepted: false
        energy_j: -1.6567788e-20
        magnetization_per_spin: 1
      - step: 5
        site: 2
        before[4]: 1,1,1,1
        candidate[4]: 1,1,-1,1
        after[4]: 1,1,1,1
        delta_energy_j: 1.6567788e-20
        accepted: false
        energy_j: -1.6567788e-20
        magnetization_per_spin: 1
      - step: 6
        site: 3
        before[4]: 1,1,1,1
        candidate[4]: 1,1,1,-1
        after[4]: 1,1,1,1
        delta_energy_j: 1.6567788e-20
        accepted: false
        energy_j: -1.6567788e-20
        magnetization_per_spin: 1
      - step: 7
        site: 2
        before[4]: 1,1,1,1
        candidate[4]: 1,1,-1,1
        after[4]: 1,1,1,1
        delta_energy_j: 1.6567788e-20
        accepted: false
        energy_j: -1.6567788e-20
        magnetization_per_spin: 1
      - step: 8
        site: 2
        before[4]: 1,1,1,1
        candidate[4]: 1,1,-1,1
        after[4]: 1,1,1,1
        delta_energy_j: 1.6567788e-20
        accepted: false
        energy_j: -1.6567788e-20
        magnetization_per_spin: 1
      - step: 9
        site: 0
        before[4]: 1,1,1,1
        candidate[4]: -1,1,1,1
        after[4]: 1,1,1,1
        delta_energy_j: 1.6567788e-20
        accepted: false
        energy_j: -1.6567788e-20
        magnetization_per_spin: 1
      - step: 10
        site: 1
        before[4]: 1,1,1,1
        candidate[4]: 1,-1,1,1
        after[4]: 1,1,1,1
        delta_energy_j: 1.6567788e-20
        accepted: false
        energy_j: -1.6567788e-20
        magnetization_per_spin: 1
      - step: 11
        site: 1
        before[4]: 1,1,1,1
        candidate[4]: 1,-1,1,1
        after[4]: 1,1,1,1
        delta_energy_j: 1.6567788e-20
        accepted: false
        energy_j: -1.6567788e-20
        magnetization_per_spin: 1
      - step: 12
        site: 3
        before[4]: 1,1,1,1
        candidate[4]: 1,1,1,-1
        after[4]: 1,1,1,1
        delta_energy_j: 1.6567788e-20
        accepted: false
        energy_j: -1.6567788e-20
        magnetization_per_spin: 1
      - step: 13
        site: 0
        before[4]: 1,1,1,1
        candidate[4]: -1,1,1,1
        after[4]: 1,1,1,1
        delta_energy_j: 1.6567788e-20
        accepted: false
        energy_j: -1.6567788e-20
        magnetization_per_spin: 1
      - step: 14
        site: 3
        before[4]: 1,1,1,1
        candidate[4]: 1,1,1,-1
        after[4]: 1,1,1,-1
        delta_energy_j: 1.6567788e-20
        accepted: true
        energy_j: 0
        magnetization_per_spin: 0.5
      - step: 15
        site: 3
        before[4]: 1,1,1,-1
        candidate[4]: 1,1,1,1
        after[4]: 1,1,1,1
        delta_energy_j: -1.6567788e-20
        accepted: true
        energy_j: -1.6567788e-20
        magnetization_per_spin: 1
      - step: 16
        site: 3
        before[4]: 1,1,1,1
        candidate[4]: 1,1,1,-1
        after[4]: 1,1,1,1
        delta_energy_j: 1.6567788e-20
        accepted: false
        energy_j: -1.6567788e-20
        magnetization_per_spin: 1
      - step: 17
        site: 2
        before[4]: 1,1,1,1
        candidate[4]: 1,1,-1,1
        after[4]: 1,1,1,1
        delta_energy_j: 1.6567788e-20
        accepted: false
        energy_j: -1.6567788e-20
        magnetization_per_spin: 1
      - step: 18
        site: 1
        before[4]: 1,1,1,1
        candidate[4]: 1,-1,1,1
        after[4]: 1,1,1,1
        delta_energy_j: 1.6567788e-20
        accepted: false
        energy_j: -1.6567788e-20
        magnetization_per_spin: 1
      - step: 19
        site: 3
        before[4]: 1,1,1,1
        candidate[4]: 1,1,1,-1
        after[4]: 1,1,1,1
        delta_energy_j: 1.6567788e-20
        accepted: false
        energy_j: -1.6567788e-20
        magnetization_per_spin: 1
      - step: 20
        site: 0
        before[4]: 1,1,1,1
        candidate[4]: -1,1,1,1
        after[4]: 1,1,1,1
        delta_energy_j: 1.6567788e-20
        accepted: false
        energy_j: -1.6567788e-20
        magnetization_per_spin: 1
      - step: 21
        site: 3
        before[4]: 1,1,1,1
        candidate[4]: 1,1,1,-1
        after[4]: 1,1,1,1
        delta_energy_j: 1.6567788e-20
        accepted: false
        energy_j: -1.6567788e-20
        magnetization_per_spin: 1
      - step: 22
        site: 1
        before[4]: 1,1,1,1
        candidate[4]: 1,-1,1,1
        after[4]: 1,1,1,1
        delta_energy_j: 1.6567788e-20
        accepted: false
        energy_j: -1.6567788e-20
        magnetization_per_spin: 1
      - step: 23
        site: 0
        before[4]: 1,1,1,1
        candidate[4]: -1,1,1,1
        after[4]: 1,1,1,1
        delta_energy_j: 1.6567788e-20
        accepted: false
        energy_j: -1.6567788e-20
        magnetization_per_spin: 1
      - step: 24
        site: 3
        before[4]: 1,1,1,1
        candidate[4]: 1,1,1,-1
        after[4]: 1,1,1,-1
        delta_energy_j: 1.6567788e-20
        accepted: true
        energy_j: 0
        magnetization_per_spin: 0.5
      - step: 25
        site: 3
        before[4]: 1,1,1,-1
        candidate[4]: 1,1,1,1
        after[4]: 1,1,1,1
        delta_energy_j: -1.6567788e-20
        accepted: true
        energy_j: -1.6567788e-20
        magnetization_per_spin: 1
      - step: 26
        site: 3
        before[4]: 1,1,1,1
        candidate[4]: 1,1,1,-1
        after[4]: 1,1,1,1
        delta_energy_j: 1.6567788e-20
        accepted: false
        energy_j: -1.6567788e-20
        magnetization_per_spin: 1
      - step: 27
        site: 3
        before[4]: 1,1,1,1
        candidate[4]: 1,1,1,-1
        after[4]: 1,1,1,1
        delta_energy_j: 1.6567788e-20
        accepted: false
        energy_j: -1.6567788e-20
        magnetization_per_spin: 1
      - step: 28
        site: 3
        before[4]: 1,1,1,1
        candidate[4]: 1,1,1,-1
        after[4]: 1,1,1,1
        delta_energy_j: 1.6567788e-20
        accepted: false
        energy_j: -1.6567788e-20
        magnetization_per_spin: 1
      - step: 29
        site: 1
        before[4]: 1,1,1,1
        candidate[4]: 1,-1,1,1
        after[4]: 1,1,1,1
        delta_energy_j: 1.6567788e-20
        accepted: false
        energy_j: -1.6567788e-20
        magnetization_per_spin: 1
      - step: 30
        site: 1
        before[4]: 1,1,1,1
        candidate[4]: 1,-1,1,1
        after[4]: 1,1,1,1
        delta_energy_j: 1.6567788e-20
        accepted: false
        energy_j: -1.6567788e-20
        magnetization_per_spin: 1
      - step: 31
        site: 3
        before[4]: 1,1,1,1
        candidate[4]: 1,1,1,-1
        after[4]: 1,1,1,1
        delta_energy_j: 1.6567788e-20
        accepted: false
        energy_j: -1.6567788e-20
        magnetization_per_spin: 1
      - step: 32
        site: 0
        before[4]: 1,1,1,1
        candidate[4]: -1,1,1,1
        after[4]: 1,1,1,1
        delta_energy_j: 1.6567788e-20
        accepted: false
        energy_j: -1.6567788e-20
        magnetization_per_spin: 1
    accepted_count: 4
    rejected_count: 28
```
