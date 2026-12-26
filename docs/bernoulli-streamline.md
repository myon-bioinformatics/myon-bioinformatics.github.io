# 💧 同じ高さの流線と静圧

流体の速さと静圧を比較する学習用の理想モデル。定常・非圧縮、密度一定、損失が無視でき、外部から仕事を加えない同一流線上の二点を考える。一般の流れにおいて速度だけで静圧を決めたり、異なる流線を無条件に比較したりするものではない。

## ベルヌーイの関係

同じ高さでは位置による項が相殺され、静圧と動圧の和（圧力の次元）が等しい。[SSIS の正規計算](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/fde98b807a48ef83fb860b000ff6e2ba8ec286e5/ssislib/bernoulli_potential_flow_reference.py) の `bernoulli_head` と `pressure_from_bernoulli` を用いる。[Aoi B1](https://github.com/myon-bioinformatics/Aoi/tree/main/research/bernoulli-streamline) は流線上での頭圧の残差を検算する。[OpenStax University Physics 14.6](https://openstax.org/books/university-physics-volume-1/pages/14-6-bernoullis-equation) も参照。

```toon
"checked-equation":
  title: 同じ高さのベルヌーイの関係
  condition: 同一流線上、定常・非圧縮・密度一定・損失なし、同じ高さ。ポンプやタービンによる仕事なし。
  source: "https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/fde98b807a48ef83fb860b000ff6e2ba8ec286e5/ssislib/bernoulli_potential_flow_reference.py"
  equation: p+r*u^2/2=q+r*v^2/2
  symbols[5]:
    - symbol: p
      label: 上流の静圧
      unit: Pa
    - symbol: r
      label: 密度
      unit: kg/m^3
      minimum: "0"
      exclusive: true
    - symbol: u
      label: 上流の速さ
      unit: m/s
      minimum: "0"
      exclusive: false
    - symbol: q
      label: 下流の静圧
      unit: Pa
    - symbol: v
      label: 下流の速さ
      unit: m/s
      minimum: "0"
      exclusive: false
  examples[3]{label,premise,values{p,r,u,q,v}}:
    加速,一定密度で同一高さの理想流線の仮定。,"101500","1000","1","100000","2"
    別の加速,一定密度で同一高さの理想流線の仮定。,"110000","1000","2","104000","4"
    一定速さ,一定密度で同一高さの理想流線の仮定。,"100000","1000","2","100000","2"
```


同じ高さの条件では、速度が増加した分の動圧が静圧の低下に対応する。速度が同じなら静圧差はない。単位付き計算工房で速度二乗の差に密度を掛けて半分にした圧力差を検算できる。この巻物は理想的な保存関係を示し、実流体の粘性・乱流・損失・抗力を予測するものではない。
