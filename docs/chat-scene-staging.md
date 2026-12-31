# 💬 会話シーンの演出名（名前で頼むと起きること）

会話シーンの見せ方は、効果を長く説明せず **名前** で頼みます。名前と効果を 1 対 1 にしておけば、指示は 1 語になり、画面に何が起きるかも読み取れます。AI エージェントでも同じ発想です（[設計パターンのノート](https://github.com/myon-bioinformatics/myon-bioinformatics.github.io/blob/main/docs/ai-agent-design-patterns.md) の「効果の名前で頼む」）。

## 演出名 → 起きること

```toon
blocks[1]:
  - type: gallery
    label: 演出名 5
    items[5]{art,title,note}:
      🌗,dim_others,話していない人を半分の濃さにする（opacity: .5）。話している人だけがはっきり残る。
      🌑,darken_others,話していない人を半分の明るさにする。色味は残る（filter: brightness(.5)）。
      🩶,gray_others,話していない人を白黒にする（filter: grayscale(1)）。
      👈,bubble_left,吹き出しを左に寄せる。相手側の発言に使う。
      👉,bubble_right,吹き出しを右に寄せる。自分側の発言に使う。
```

## 同じ会話で比べる

話しているのはミナです。`stage` に演出名を書くと、名札の見え方だけが変わります。書かなければ全員が同じ濃さです。吹き出しの左右は `side` の `left`・`right` です。

:::samples 見本（3）
**`dim_others`**

話していないタロウとハナが半分の濃さになります。

```toon
chat-scene:
  title: 次の確認の相談
  stage: dim_others
  speaker: mina
  cast[3]{id,name,icon}:
    mina,ミナ,🧑‍🚀
    taro,タロウ,🧑‍🔬
    hana,ハナ,🧑‍🍳
  messages[2]{who,text,side}:
    mina,次の確認は、ファイルがあるかどうかだけで進めます。,left
    you,了解。足りないときだけ呼んでください。,right
```
---
**`darken_others`**

タロウとハナの名札が、色味を残して暗くなります。

```toon
chat-scene:
  title: 次の確認の相談
  stage: darken_others
  speaker: mina
  cast[3]{id,name,icon}:
    mina,ミナ,🧑‍🚀
    taro,タロウ,🧑‍🔬
    hana,ハナ,🧑‍🍳
  messages[2]{who,text,side}:
    mina,次の確認は、ファイルがあるかどうかだけで進めます。,left
    you,了解。足りないときだけ呼んでください。,right
```
---
**`gray_others`**

タロウとハナの名札から色が消えます。

```toon
chat-scene:
  title: 次の確認の相談
  stage: gray_others
  speaker: mina
  cast[3]{id,name,icon}:
    mina,ミナ,🧑‍🚀
    taro,タロウ,🧑‍🔬
    hana,ハナ,🧑‍🍳
  messages[2]{who,text,side}:
    mina,次の確認は、ファイルがあるかどうかだけで進めます。,left
    you,了解。足りないときだけ呼んでください。,right
```
:::
