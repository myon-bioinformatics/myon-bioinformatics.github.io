# 化学と物理の代表的な式

一般式・成立条件・記号の意味を先に読みます。数値を置くのは開閉式の例題だけです。単位の恒等式は定義値なので本文に残します。記載された検算条件で左右の値と次元が厳密に一致したものだけ数式を表示します。有限個の例は物理法則の一般証明ではありません。単位・定数の参照：[BIPM 国際単位系（SI）第9版](https://www.bipm.org/en/publications/si-brochure)。実際の実験条件や安全の判断には使いません。

## 単位をそろえる

単位の倍率は定義値です。数値例と区別し、同じ次元の量を別の単位で表します。

```toon
"checked-equation":
  title: 時と分
  condition: 同じ経過時間の単位換算。
  source: "https://www.bipm.org/en/publications/si-brochure"
  equation: 1*h=60*min
  symbols: []
  examples: []
```

```toon
"checked-equation":
  title: 分と秒
  condition: 同じ経過時間の単位換算。
  source: "https://www.bipm.org/en/publications/si-brochure"
  equation: 1*min=60*s
  symbols: []
  examples: []
```

```toon
"checked-equation":
  title: 時から秒へ
  condition: 同じ経過時間を h と s で表す。
  source: "https://www.bipm.org/en/publications/si-brochure"
  equation: x*h=y*s
  symbols[2]{symbol,label,unit,minimum,exclusive}:
    x,経過時間の時表示,"1","0",false
    y,同じ時間の秒表示,"1","0",false
  examples[2]{label,premise,values{x,y}}:
    基本例,経過時間を2時間と仮定する。,"2","7200"
    別条件,経過時間を半時間と仮定する。,"0.5","1800"
```

```toon
"checked-equation":
  title: 距離の換算
  condition: 同じ距離を km と m で表す。
  source: "https://www.bipm.org/en/publications/si-brochure"
  equation: x*km=y*m
  symbols[2]{symbol,label,unit,minimum,exclusive}:
    x,距離のキロメートル表示,"1","0",false
    y,距離のメートル表示,"1","0",false
  examples[2]{label,premise,values{x,y}}:
    基本例,道の長さを1.5 kmと仮定する。,"1.5","1500"
    別条件,道の長さを0.2 kmと仮定する。,"0.2","200"
```

## 速さ

移動距離を経過時間で割ります。平均の速さと瞬間の速さは別です。

```toon
"checked-equation":
  title: 平均の速さ
  condition: 移動距離 d と経過時間 t（正）を使用する定義。
  source: "https://www.bipm.org/en/publications/si-brochure"
  equation: v=d/t
  symbols[3]{symbol,label,unit,minimum,exclusive}:
    v,平均の速さ,m/s,"0",false
    d,移動距離,m,"0",false
    t,経過時間,s,"0",true
  examples[2]{label,premise,values{v,d,t}}:
    基本例,100 mを10 sで移動したとする。,"10","100","10"
    別条件,60 mを20 sで移動したとする。,"3","60","20"
```

```toon
"checked-equation":
  title: 速さの単位換算
  condition: 同じ速さを m/s と km/h で表す。
  source: "https://www.bipm.org/en/publications/si-brochure"
  equation: v=u
  symbols[2]{symbol,label,unit,minimum,exclusive}:
    v,時速,km/h,"0",false
    u,秒速,m/s,"0",false
  examples[2]{label,premise,values{v,u}}:
    基本例,秒速10 mの速さを換算する。,"36","10"
    別条件,秒速5 mの速さを換算する。,"18","5"
```

## 力

平均加速度と、一定質量に対するニュートンの第二法則を区別します。

```toon
"checked-equation":
  title: 平均加速度
  condition: 速度変化を経過時間（正）で割る。一方向の符号付き成分。
  source: "https://www.bipm.org/en/publications/si-brochure"
  equation: a=d/t
  symbols[3]{symbol,label,unit,minimum,exclusive}:
    a,平均加速度,m/s^2,null,false
    d,速度変化,m/s,null,false
    t,経過時間,s,"0",true
  examples[2]{label,premise,values{a,d,t}}:
    基本例,速度が2 sで6 m/s増加したとする。,"3","6","2"
    別条件,速度が4 sで8 m/s減少したとする。,"-2","-8","4"
```

```toon
"checked-equation":
  title: 合力
  condition: 一定質量・慣性系で、速度が非相対論的な運動を扱う。
  source: "https://www.bipm.org/en/publications/si-brochure"
  equation: F=m*a
  symbols[3]{symbol,label,unit,minimum,exclusive}:
    F,合力,N,null,false
    m,質量,kg,"0",true
    a,加速度,m/s^2,null,false
  examples[2]{label,premise,values{F,m,a}}:
    基本例,質量2 kg、加速度3 m/s²とする。,"6","2","3"
    別条件,質量4 kg、加速度0.5 m/s²とする。,"2","4","0.5"
```

```toon
"checked-equation":
  title: ニュートンの定義
  condition: SI組立単位 N の定義。
  source: "https://www.bipm.org/en/publications/si-brochure"
  equation: N=kg*m/s^2
  symbols: []
  examples: []
```

## エネルギー

古典力学の運動エネルギーは質量と速さの二乗から求めます。

```toon
"checked-equation":
  title: 運動エネルギー
  condition: 一定質量の非相対論的な並進運動。
  source: "https://www.bipm.org/en/publications/si-brochure"
  equation: E=m*v^2/2
  symbols[3]{symbol,label,unit,minimum,exclusive}:
    E,運動エネルギー,J,"0",false
    m,質量,kg,"0",true
    v,速さ,m/s,"0",false
  examples[2]{label,premise,values{E,m,v}}:
    基本例,質量2 kg、速さ4 m/sとする。,"16","2","4"
    別条件,質量3 kg、速さ2 m/sとする。,"6","3","2"
```

```toon
"checked-equation":
  title: ジュールの定義
  condition: SI組立単位 J の定義。
  source: "https://www.bipm.org/en/publications/si-brochure"
  equation: J=kg*m^2/s^2
  symbols: []
  examples: []
```

```toon
"checked-equation":
  title: 経過時間
  condition: 距離と正の一定速度（または平均の速さ）が既知。
  source: "https://www.bipm.org/en/publications/si-brochure"
  equation: t=d/v
  symbols[3]{symbol,label,unit,minimum,exclusive}:
    t,経過時間,s,"0",false
    d,移動距離,m,"0",false
    v,速さ,m/s,"0",true
  examples[2]{label,premise,values{t,d,v}}:
    基本例,20 mを4 m/sで移動するとする。,"5","20","4"
    別条件,50 mを10 m/sで移動するとする。,"5","50","10"
```

## 電流と電圧

抵抗の値が与えられたオームの法則を扱います。

```toon
"checked-equation":
  title: オームの法則
  condition: オーム性抵抗、同じ条件の電圧と電流。
  source: "https://www.bipm.org/en/publications/si-brochure"
  equation: V=I*R
  symbols[3]{symbol,label,unit,minimum,exclusive}:
    V,電圧,V,null,false
    I,電流,A,null,false
    R,抵抗,ohm,"0",true
  examples[2]{label,premise,values{V,I,R}}:
    基本例,電流2 A、抵抗3 Ωと仮定する。,"6","2","3"
    別条件,電流0.5 A、抵抗8 Ωと仮定する。,"4","0.5","8"
```

```toon
"checked-equation":
  title: ボルトの定義
  condition: SI組立単位 V の定義。
  source: "https://www.bipm.org/en/publications/si-brochure"
  equation: V=kg*m^2/(s^3*A)
  symbols: []
  examples: []
```

## 温度

セルシウス温度と熱力学温度は原点が異なるので、単位の倍率を掛けるだけでは換算できません。273.15 は例の値ではなく、単位の定義で決まる差です。

```toon
"checked-equation":
  title: セルシウス温度から熱力学温度へ
  condition: T は熱力学温度、t はセルシウス温度の数値（℃）。両辺は無次元の温度表示値。
  source: "https://www.bipm.org/en/publications/si-brochure"
  equation: T/K=t+273.15
  symbols[2]{symbol,label,unit,minimum,exclusive}:
    T,熱力学温度,K,"0",false
    t,セルシウス温度の数値（℃）,"1","-273.15",false
  examples[3]{label,premise,values{T,t}}:
    基本例,室温を25 ℃と仮定する。,"298.15","25"
    別条件,0 ℃の定義値を使う。,"273.15","0"
    境界,絶対零度に対応する−273.15 ℃を換算する。,"0","-273.15"
```

```toon
"checked-equation":
  title: 温度差の換算
  condition: セルシウス温度の差と熱力学温度の差は同じ大きさ。絶対温度の原点差を足さない。
  source: "https://www.bipm.org/en/publications/si-brochure"
  equation: D/K=d
  symbols[2]{symbol,label,unit,minimum,exclusive}:
    D,熱力学温度差,K,null,false
    d,セルシウス温度差の数値（℃）,"1",null,false
  examples[2]{label,premise,values{D,d}}:
    基本例,24 ℃から25 ℃へ上がった温度差を比べる。,"1","1"
    別条件,10 ℃から8 ℃へ下がった温度差を比べる。,"-2","-2"
```

## 物質量

質量、モル質量、溶液の体積を区別します。

```toon
"checked-equation":
  title: 物質量
  condition: 同じ物質の質量 m と正のモル質量 M を用いる。
  source: "https://www.bipm.org/en/publications/si-brochure"
  equation: n=m/M
  symbols[3]{symbol,label,unit,minimum,exclusive}:
    n,物質量,mol,"0",false
    m,質量,g,"0",false
    M,モル質量,g/mol,"0",true
  examples[2]{label,premise,values{n,m,M}}:
    基本例,物質の質量を36 g、モル質量を18 g/molとする。,"2","36","18"
    別条件,質量40 g、モル質量20 g/molとする。,"2","40","20"
```

```toon
"checked-equation":
  title: モル濃度
  condition: 溶液の体積 V は正で、物質量 n に対応する。
  source: "https://www.bipm.org/en/publications/si-brochure"
  equation: c=n/V
  symbols[3]{symbol,label,unit,minimum,exclusive}:
    c,モル濃度,mol/L,"0",false
    n,物質量,mol,"0",false
    V,溶液の体積,mL,"0",true
  examples[2]{label,premise,values{c,n,V}}:
    基本例,0.50 molが250 mLの溶液に含まれるとする。,"2","0.50","250"
    別条件,0.25 molが500 mLの溶液に含まれるとする。,"0.5","0.25","500"
```

## 理想気体

理想気体近似の下で圧力・体積・物質量・熱力学温度を結び付けます。実在気体への適用は条件に依存します。

```toon
"checked-equation":
  title: 理想気体の状態方程式
  condition: 理想気体近似・熱力学平衡、体積と熱力学温度は正。R_gas はSI定義値から決まるモル気体定数。
  source: "https://www.bipm.org/en/publications/si-brochure"
  equation: p*V=n*R_gas*T
  symbols[4]{symbol,label,unit,minimum,exclusive}:
    p,絶対圧力,Pa,"0",false
    V,体積,m^3,"0",true
    n,物質量,mol,"0",false
    T,熱力学温度,K,"0",true
  examples[2]{label,premise,values{p,V,n,T}}:
    基本例,物質量1 mol、熱力学温度300 K、体積1 m³と仮定する。,"2494.338785445972","1","1","300"
    別条件,同じ温度で物質量2 mol、体積2 m³と仮定する。,"2494.338785445972","2","2","300"
```

```toon
"checked-equation":
  title: パスカルの定義
  condition: SI組立単位 Pa の定義。
  source: "https://www.bipm.org/en/publications/si-brochure"
  equation: Pa=kg/(m*s^2)
  symbols: []
  examples: []
```

## 光度

光度の比は同じ向き・同じ測定条件の量を比較します。

```toon
"checked-equation":
  title: 光度比
  condition: 同じ方向の光度 I と正の基準光度 B を比較する。
  source: "https://www.bipm.org/en/publications/si-brochure"
  equation: r=I/B
  symbols[3]{symbol,label,unit,minimum,exclusive}:
    r,光度比,"1","0",false
    I,光度,cd,"0",false
    B,基準の光度,cd,"0",true
  examples[2]{label,premise,values{r,I,B}}:
    基本例,光度20 cd、基準10 cdとする。,"2","20","10"
    別条件,光度5 cd、基準10 cdとする。,"0.5","5","10"
```
