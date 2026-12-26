# 💬 会話シーンの演出名（名前で頼むと起きること）

会話シーンの見せ方は、効果を長く説明せず **名前** で頼みます。名前と効果を 1 対 1 にしておけば、指示は 1 語になり、画面に何が起きるかも読み取れます。AI エージェントでも同じ発想です（[設計パターンのノート](https://github.com/myon-bioinformatics/myon-bioinformatics.github.io/blob/main/docs/ai-agent-design-patterns.md) の「効果の名前で頼む」）。

## 演出名 → 起きること

```toon
blocks[1]:
  - type: gallery
    label: 演出名 5
    items[5]{art,title,note}:
      🌗,dim_others,話していないキャラの立ち絵を、半分の明るさにする（opacity: .5）。話している人だけが通常の明るさで残る。
      🌑,darken_others,話していないキャラの立ち絵の明るさだけを半分に落とす。色味は残る（filter: brightness(.5)）。
      🩶,gray_others,話していないキャラの立ち絵を白黒にする（filter: grayscale(1)）。
      👈,bubble_left,吹き出しを左に寄せる。相手側の発言に使う（チャットの ui-chat-bot と同じ見た目）。
      👉,bubble_right,吹き出しを右に寄せる。自分側の発言に使う（チャットの ui-chat-you と同じ見た目）。
```

## 例: dim_others（話しているのはミナ）

指定しないとき（全員が同じ明るさ）:

<div class="ui-chat" style="flex-direction:row;flex-wrap:wrap">
<div class="ui-chat-msg ui-chat-bot">🧑‍🚀 ミナ</div>
<div class="ui-chat-msg ui-chat-bot">🧑‍🔬 タロウ</div>
<div class="ui-chat-msg ui-chat-bot">🧑‍🍳 ハナ</div>
</div>

`dim_others` を指定したとき（話していないタロウとハナが半分の明るさ）:

<div class="ui-chat" style="flex-direction:row;flex-wrap:wrap">
<div class="ui-chat-msg ui-chat-bot">🧑‍🚀 ミナ</div>
<div class="ui-chat-msg ui-chat-bot" style="opacity:.5">🧑‍🔬 タロウ</div>
<div class="ui-chat-msg ui-chat-bot" style="opacity:.5">🧑‍🍳 ハナ</div>
</div>

そのときの吹き出し（ミナの発言は `bubble_left`、あなたの返事は `bubble_right`）:

```toon
blocks[1]:
  - type: bubbles
    items[2]{who,side,text}:
      ミナ,left,次の確認は、ファイルがあるかどうかだけで進めます。
      あなた,right,了解。足りないときだけ呼んでください。
```

- 暗くするのは CSS の `opacity` と `filter` だけ。アニメーションや `transition` は使わず、静止した状態を並べています。
- 立ち絵の札は、このサイトのチャット欄と同じクラス（`ui-chat-msg` / `ui-chat-bot`）です。
- 吹き出しは `blocks` の `bubbles` で、`side` の `left` が `bubble_left`、`right` が `bubble_right` です。
