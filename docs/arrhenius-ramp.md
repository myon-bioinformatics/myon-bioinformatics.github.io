# 🧪 温度変化と一次反応の速度

温度が上がると一次反応がどれだけ速くなるかを見る、学習用のモデルです。特定の薬品や実験操作の値ではありません。

:::details 📌 前提
前指数因子と活性化エネルギーは一定で、温度は外から与えます。反応熱による温度の変化、可逆反応、競合する反応は含みません。
:::

## 温度と速度定数

速度定数 k は、温度 T が上がると指数で大きくなります（[アレニウスの式の計算](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/fde98b807a48ef83fb860b000ff6e2ba8ec286e5/ssislib/activation_reference.py)）。

```toon
k = A*e^(-E_a/(R*T))
```

A は前指数因子（s⁻¹）、$E_a$ は活性化エネルギー（J/mol、ここでは正）、R は気体定数、T は絶対温度です。k の単位は A と同じで、指数は無次元です。逆に、2つの絶対温度での k から $E_a$ を求めることもできます。

温度は、はじめの値から [一定の割合で上げる](https://github.com/myon-bioinformatics/FluidFullSpeedSimulation/blob/4ab1e0c9405d435bafe308dbf877f268417e3708/fluidlib/generalized_exam_suite.py) か、一定に保ちます。

```toon
checked-equation:
  title: 外部から与える温度
  condition: 初期絶対温度は正、時刻・上昇率は非負。一定上昇率で与える温度であって反応熱を予測する式ではない。
  source: https://github.com/myon-bioinformatics/FluidFullSpeedSimulation/blob/4ab1e0c9405d435bafe308dbf877f268417e3708/fluidlib/generalized_exam_suite.py
  equation: T=S+V*t
  symbols[4]{symbol,label,unit,minimum,exclusive}:
    T,絶対温度,K,"0",true
    S,初期絶対温度,K,"0",true
    V,温度上昇率,K/s,"0",false
    t,経過時間,s,"0",false
  examples[2]{label,premise,values{T,S,V,t}}:
    一定温度,上昇率を零とするモデル条件。,"290","290","0","10"
    一定上昇率,元の計算の既定の初期温度と上昇率で経過後の温度を求める。,"298","290","0.8","10"
```

## 保存量

減った反応物と同じ量だけ生成物が増えるので、足した量は変わりません。

```toon
checked-equation:
  title: 規格化した全量の保存
  condition: 単一の一次反応で反応物から生成物へ同量が移る。外への流出入はなく、全量で規格化する。各量は非負。
  source: https://github.com/myon-bioinformatics/FluidFullSpeedSimulation/blob/4ab1e0c9405d435bafe308dbf877f268417e3708/fluidlib/generalized_exam_suite.py
  equation: C=x+y
  symbols[3]{symbol,label,unit,minimum,exclusive}:
    C,規格化した全量,"1","0",true
    x,反応物の割合,"1","0",false
    y,生成物の割合,"1","0",false
  examples[2]{label,premise,values{C,x,y}}:
    初期状態,全量を反応物としたモデルの初期条件。,"1","1","0"
    仮の途中状態,正規化した保存関係の例。特定時刻の予測値ではない。,"1","0.25","0.75"
```

上の2つの式は [📐 単位付き算出工房](https://myon-bioinformatics.github.io/tools/#unit-studio) で厳密に検算できます。反応量は数値積分の近似値です。

```toon
blocks[1]:
  - type: pager
    prev: 🔋 ダニエル電池と素焼き板
    prev_href: https://github.com/myon-bioinformatics/myon-bioinformatics.github.io/blob/main/docs/daniell-cell.md
    next: 💧 腎臓のろ過と再吸収
    next_href: https://github.com/myon-bioinformatics/myon-bioinformatics.github.io/blob/main/docs/nephron-filtration.md
```
