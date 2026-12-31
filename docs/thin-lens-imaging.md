# 🔎 薄レンズの実像・虚像と倍率

物体の距離と焦点距離から、像の位置と倍率を求めます。符号で実像と虚像、正立と倒立が分かります。

:::details 📌 前提
近軸光線と薄いレンズの近似です。距離はレンズから測り、光が入る側にある実物体の距離を正とします。収差、レンズの厚さ、レンズメーカーの式、光線追跡、実機の性能は扱いません。
:::

## 結像条件

[像距離と倍率の計算](https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/fde98b807a48ef83fb860b000ff6e2ba8ec286e5/ssislib/thin_lens_reference.py)を、[別の計算](https://github.com/myon-bioinformatics/Aoi/blob/b188e3f4fdc9a701e0bdf282670377ca563e3416/research/physics-root-identities-4/README.md)でも確かめています。

```toon
checked-equation:
  title: 薄レンズの結像式
  condition: 近軸光線と薄レンズ。物体距離は正、焦点距離・像距離は非零で有限。焦点上および逆像距離の絶対値が元の計算の閾値未満となる条件では有限像を返さない。
  source: https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/fde98b807a48ef83fb860b000ff6e2ba8ec286e5/ssislib/thin_lens_reference.py
  equation: 1/f=1/a+1/b
  symbols[3]{symbol,label,unit,minimum,exclusive}:
    f,焦点距離（収束は正・発散は負）,m,null,false
    a,実物体距離,m,"0",true
    b,像距離（実像は正・虚像は負）,m,null,false
  examples[3]{label,premise,values{f,a,b}}:
    収束・実像,別の計算でも確かめた条件。,"0.1","0.3","0.15"
    収束・虚像,物体が収束レンズの焦点より内側にあると仮定。,"0.2","0.1","-0.2"
    発散・虚像,実物体を発散レンズの前方に置くと仮定。,"-0.2","0.2","-0.1"
```

```toon
checked-equation:
  title: 横倍率
  condition: 有限の像距離を用いる。物体距離は正。倍率の負は倒立、正は正立を表す。
  source: https://github.com/myon-bioinformatics/SciSeqInfSuites/blob/fde98b807a48ef83fb860b000ff6e2ba8ec286e5/ssislib/thin_lens_reference.py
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

像距離は、実像なら正、虚像なら負です。倍率は、倒立なら負、正立なら正です。物体が焦点の上にあると、有限の像距離はありません。条件を変えるときは [📐 単位付き算出工房](https://myon-bioinformatics.github.io/tools/#unit-studio) で距離の単位をそろえて計算できます。

```toon
blocks[1]:
  - type: pager
    prev: ⚡ 高電圧送電と電力損失
    prev_href: https://github.com/myon-bioinformatics/myon-bioinformatics.github.io/blob/main/docs/ac-transmission.md
    next: 💧 同じ高さの流線と静圧
    next_href: https://github.com/myon-bioinformatics/myon-bioinformatics.github.io/blob/main/docs/bernoulli-streamline.md
```
