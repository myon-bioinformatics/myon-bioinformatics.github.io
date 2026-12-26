# 🧪 温度変化と一次反応の速度

特定の薬品や実験操作ではなく、単一の一次反応を抽象化した学習モデルである。前指数因子と活性化エネルギーを一定とし、温度は外部から与える。反応熱や温度のフィードバック、可逆反応、競合反応は含まない。

## 温度と速度定数

[SSIS の正規 Arrhenius 計算](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/fde98b807a48ef83fb860b000ff6e2ba8ec286e5/ssislib/activation_reference.py) は、正の前指数因子に、活性化エネルギーを気体定数と絶対温度の積で割った値の負の指数関数を掛ける。一次反応の速度定数と前指数因子の単位は毎秒、指数は無次元である。正の活性化エネルギーを仮定したこのモデルでは温度が上がると速度定数が増える。二つの異なる絶対温度と正の速度定数から逆に活性化エネルギーを求める機能も提供される。

FFSS の [arrhenius_temperature_ramp](https://github.com/myon-bioinformatics/FluidFullSpeedSimulation/blob/4ab1e0c9405d435bafe308dbf877f268417e3708/fluidlib/generalized_exam_suite.py) では初期温度と非負の温度上昇率を入力として扱う。

```toon
checked-equation:
  title: 外部から与える温度
  condition: 初期絶対温度は正、時刻・上昇率は非負。一定上昇率で与える温度であって反応熱を予測する式ではない。
  source: "https://github.com/myon-bioinformatics/FluidFullSpeedSimulation/blob/4ab1e0c9405d435bafe308dbf877f268417e3708/fluidlib/generalized_exam_suite.py"
  equation: T=S+V*t
  symbols[4]{symbol,label,unit,minimum,exclusive}:
    T,絶対温度,K,"0",true
    S,初期絶対温度,K,"0",true
    V,温度上昇率,K/s,"0",false
    t,経過時間,s,"0",false
  examples[2]{label,premise,values{T,S,V,t}}:
    一定温度,上昇率を零とするモデル条件。,"290","290","0","10"
    一定上昇率,FFSSの既定初期温度と上昇率で経過後の温度を求める。,"298","290","0.8","10"
```

## 保存量

FFSSは反応物の減少分を生成物の増加分として同じ量だけ移し、規格化した全量の保存を観測する。

```toon
checked-equation:
  title: 規格化した全量の保存
  condition: 単一の一次反応で反応物から生成物へ同量が移る。外への流出入はなく、全量で規格化する。各量は非負。
  source: "https://github.com/myon-bioinformatics/FluidFullSpeedSimulation/blob/4ab1e0c9405d435bafe308dbf877f268417e3708/fluidlib/generalized_exam_suite.py"
  equation: C=x+y
  symbols[3]{symbol,label,unit,minimum,exclusive}:
    C,規格化した全量,"1","0",true
    x,反応物の割合,"1","0",false
    y,生成物の割合,"1","0",false
  examples[2]{label,premise,values{C,x,y}}:
    初期状態,全量を反応物とした正規モデルの初期条件。,"1","1","0"
    仮の途中状態,正規化した保存関係の例。特定時刻の予測値ではない。,"1","0.25","0.75"
```

この巻物は温度・保存量とモデルの適用範囲を解説する静的な参照である。指数・積分は正規 SSIS・FFSS 計算に委ね、単位付き計算工房で厳密に検算できる温度・保存量の関係と、近似数値積分の結果を混同しない。

```toon
blocks[1]:
  - type: pager
    prev: 🔋 ダニエル電池と素焼き板
    prev_href: "https://github.com/myon-bioinformatics/myon-bioinformatics.github.io/blob/main/docs/daniell-cell.md"
    next: 💧 腎臓のろ過と再吸収
    next_href: "https://github.com/myon-bioinformatics/myon-bioinformatics.github.io/blob/main/docs/nephron-filtration.md"
```
