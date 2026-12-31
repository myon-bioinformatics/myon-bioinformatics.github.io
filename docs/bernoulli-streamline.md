# 💧 同じ高さの流線と静圧

同じ高さの流線で、速くなった分だけ静圧が下がることを確かめる、学習用の理想モデルです。

:::details 📌 前提
定常・非圧縮で密度は一定とし、損失と外から加える仕事がない、同じ流線の上の2点を考えます。一般の流れで、速さだけから静圧を決めたり、違う流線どうしを比べたりはできません。
:::

## ベルヌーイの関係

同じ高さでは位置の項が打ち消し合い、静圧と動圧の和が等しくなります。

```toon
checked-equation:
  title: 同じ高さのベルヌーイの関係
  condition: 同一流線上、定常・非圧縮・密度一定・損失なし、同じ高さ。ポンプやタービンによる仕事なし。
  source: https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/fde98b807a48ef83fb860b000ff6e2ba8ec286e5/ssislib/bernoulli_potential_flow_reference.py
  equation: p+r*u^2/2=q+r*v^2/2
  symbols[5]{symbol,label,unit,minimum,exclusive}:
    p,上流の静圧,Pa,null,false
    r,密度,kg/m^3,"0",true
    u,上流の速さ,m/s,"0",false
    q,下流の静圧,Pa,null,false
    v,下流の速さ,m/s,"0",false
  examples[3]{label,premise,values{p,r,u,q,v}}:
    加速,一定密度で同一高さの理想流線の仮定。,"101500","1000","1","100000","2"
    別の加速,一定密度で同一高さの理想流線の仮定。,"110000","1000","2","104000","4"
    一定速さ,一定密度で同一高さの理想流線の仮定。,"100000","1000","2","100000","2"
```

速さが同じなら静圧の差はありません。静圧の差（密度 × 速さの2乗の差 ÷ 2）は [📐 単位付き算出工房](https://myon-bioinformatics.github.io/tools/#unit-studio) で検算できます。

:::details 📎 計算と参照
[頭圧と静圧の計算](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/fde98b807a48ef83fb860b000ff6e2ba8ec286e5/ssislib/bernoulli_potential_flow_reference.py)、[流線の上での頭圧の残差の確かめ](https://github.com/myon-bioinformatics/Aoi/tree/main/research/bernoulli-streamline)、[OpenStax University Physics 14.6](https://openstax.org/books/university-physics-volume-1/pages/14-6-bernoullis-equation)。粘性・乱流・損失・抗力のある実際の流体の予測には使えません。
:::

```toon
blocks[1]:
  - type: pager
    prev: 🔎 薄レンズの実像・虚像と倍率
    prev_href: https://github.com/myon-bioinformatics/myon-bioinformatics.github.io/blob/main/docs/thin-lens-imaging.md
    next: 🔋 ダニエル電池と素焼き板
    next_href: https://github.com/myon-bioinformatics/myon-bioinformatics.github.io/blob/main/docs/daniell-cell.md
```
