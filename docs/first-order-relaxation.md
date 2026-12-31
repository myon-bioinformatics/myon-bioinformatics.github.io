# コンデンサの放電と一次の緩和

出ていく速さが残りの量に比例すると、残りは $Q(t) = Q_0 e^{-t/\tau}$ で減ります。時定数 τ だけたつと、平衡値からの差は 1/e ≈ 36.8% になります。

:::details 📌 前提と参照
流出を q = kQ とすると τ = 1/k で、k の単位は s⁻¹ です。普通の水槽の自由流出では流量が水深の平方根に比例するので、この指数の減り方は一般には成り立ちません。下の表のほかの現象も、線形とみなせる範囲での式です。参照：[RC 回路の放電（OpenStax）](https://openstax.org/books/university-physics-volume-2/pages/10-5-rc-circuits)
:::

## 同じ式で読める現象

| 現象 | 減っていく量 | 時定数 τ |
| --- | --- | --- |
| 水槽の排水 | 槽の水量 | 線形流出 q = kQ の場合、1/k (s) |
| コンデンサの放電 | 電荷（電圧） | 抵抗 R × 容量 C |
| ニュートンの冷却 | 周りとの温度差 | 熱容量 ÷（熱伝達率 × 表面積） |
| 薬の消失（1コンパートメント） | 体内の薬の量 | 分布容積 ÷ クリアランス |

どれも「出ていく速さ = 量 ÷ τ」という一次の法則です。τ が2倍になると、同じ割合まで減るのに2倍の時間がかかります。

## 時定数を変えた放電

初期電荷 100 µC のコンデンサを、時定数 2 秒の弁で大地につなぎます。弁の開き具合を 1・0.5・0.25 にすると、実際の時定数は 2・4・8 秒になります。2 秒後（グラフの 2000 ms）に残る電荷は順に初期値の `e^(−1)`、`e^(−1/2)`、`e^(−1/4)` 倍で、約 36.8・60.7・77.9 µC です。

次の図は、この3条件の計算です。

:::details ✍️ 軸の単位を変える
時間は秒で計算し、横軸だけを `scale: 1000` でミリ秒に換算しています。縦軸を mC で読むには、`ffss:` の `unit: µC` を `unit: mC` に変えて、同じ深さに `scale: 0.001` を加えます。初期値は 0.1 mC になります。
:::

```toon
ffss:
  checkpoints[3]: 1,2,10
  label: 残留電荷
  unit: µC
  observe: capacitor
  quantity: volume
  x:
    quantity: time
    label: 経過時間
    unit: ms
    scale: 1000
  node_labels:
    capacitor: コンデンサ
    ground: 大地
  circuit:
    dt: 1
    t_end: 10
    tanks[2]{name,area,volume}:
      capacitor,1,100
      ground,1,0
    links[1]{law,src,dst,tau,delay}:
      valve,capacitor,ground,2,0
  cases[3]:
    - label: RC = 2 s
      openings[1]: 1
    - label: RC = 4 s
      openings[1]: 0.5
    - label: RC = 8 s
      openings[1]: 0.25
```

```toon
blocks[1]:
  - type: pager
    prev: 🚧 ボトルネック通過と滞留の保存則
    prev_href: https://github.com/myon-bioinformatics/myon-bioinformatics.github.io/blob/main/docs/bottleneck-queue.md
```
