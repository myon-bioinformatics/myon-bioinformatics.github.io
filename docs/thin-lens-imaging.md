# 🔎 薄レンズの実像・虚像と倍率

近軸・薄レンズ近似で、実物体から像までの位置と倍率を求める。距離の原点はレンズ、入射側の実物体距離を正とする。光学系の収差や厚さ、レンズメーカーの式とは別のモデルである。

## 結像条件

正規計算は [SSIS thin_lens_image()](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/fde98b807a48ef83fb860b000ff6e2ba8ec286e5/ssislib/thin_lens_reference.py)。独立検算は [Aoi PR4I4](https://github.com/myon-bioinformatics/Aoi/blob/b188e3f4fdc9a701e0bdf282670377ca563e3416/research/physics-root-identities-4/README.md)。

```toon
checked-equation:
  title: 薄レンズの結像式
  condition: 近軸光線と薄レンズ。物体距離は正、焦点距離・像距離は非零で有限。焦点上および逆像距離の絶対値が正規計算器の閾値未満となる条件では有限像を返さない。
  source: "https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/fde98b807a48ef83fb860b000ff6e2ba8ec286e5/ssislib/thin_lens_reference.py"
  equation: 1/f=1/a+1/b
  symbols[3]{symbol,label,unit,minimum,exclusive}:
    f,焦点距離（収束は正・発散は負）,m,null,false
    a,実物体距離,m,"0",true
    b,像距離（実像は正・虚像は負）,m,null,false
  examples[3]{label,premise,values{f,a,b}}:
    収束・実像,Aoi PR4I4の検算条件。,"0.1","0.3","0.15"
    収束・虚像,物体が収束レンズの焦点より内側にあると仮定。,"0.2","0.1","-0.2"
    発散・虚像,実物体を発散レンズの前方に置くと仮定。,"-0.2","0.2","-0.1"
```

```toon
checked-equation:
  title: 横倍率
  condition: 有限の像距離を用いる。物体距離は正。倍率の負は倒立、正は正立を表す。
  source: "https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/fde98b807a48ef83fb860b000ff6e2ba8ec286e5/ssislib/thin_lens_reference.py"
  equation: M=-b/a
  symbols[3]{symbol,label,unit,minimum,exclusive}:
    M,横倍率,"1",null,false
    b,像距離,m,null,false
    a,実物体距離,m,"0",true
  examples[3]{label,premise,values{M,b,a}}:
    収束・実像,上の実像条件で倒立する。,"-0.5","0.15","0.3"
    収束・虚像,上の収束虚像条件で正立する。,"2","-0.2","0.1"
    発散・虚像,上の発散虚像条件で正立する。,"0.5","-0.1","0.2"
```

像距離の符号は像の位置を、倍率の符号は像の上下を表す。焦点上の物体には有限の像距離を割り当てない。この巻物では式と符号を検算し、光線追跡や実機の性能は扱わない。条件を変えるときは [単位付き計算工房](https://myon-bioinformatics.github.io/tools/#unit-studio) で距離の単位をそろえ、正規計算で像距離と倍率を確認する。

```toon
blocks[1]:
  - type: pager
    prev: ⚡ 高電圧送電と電力損失
    prev_href: "https://github.com/myon-bioinformatics/myon-bioinformatics.github.io/blob/main/docs/ac-transmission.md"
    next: 💧 同じ高さの流線と静圧
    next_href: "https://github.com/myon-bioinformatics/myon-bioinformatics.github.io/blob/main/docs/bernoulli-streamline.md"
```
