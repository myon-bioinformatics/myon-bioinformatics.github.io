# 🤖 AI エージェントの設計パターン（チェーン・評価ループ・人の確認・HarnessMM）

どれも「効果の名前で頼む」ための型です。名前を決めておけば、指示は短くなり、何が起きるかも読み取れます。同じ発想の例は [会話シーンの演出名ノート](https://github.com/myon-bioinformatics/myon-bioinformatics.github.io/blob/main/docs/chat-scene-staging.md) にもあります（「話していない人を半分の明るさにする」を名前で頼む）。

運用の型を12個に分けて図と早見表にしたものは [エージェント運用パターン12（早見表）](https://github.com/myon-bioinformatics/myon-bioinformatics.github.io/blob/main/docs/agent-pattern-sheet.md) にあります。

## 名前 → 起きること

```toon
blocks[1]:
  - type: gallery
    label: 設計パターン 4
    items[4]{art,title,note}:
      ⛓️,prompt chain,仕事を段に分け、前の段の出力を次の段の入力にする。1 回の指示が短くなり、段ごとに途中の結果を確認できる。
      🔁,evaluation loop,出力を基準で採点し、合格するまで書き直す。基準を超えた時点で止まる。回数の上限も置く。
      👤,human confirmation,送信・削除のように外へ出る操作の直前で止め、人が内容を見て承認してから実行する。
      🗺️,HarnessMM,決まった手順を先にグラフへ書いておく。「必要なファイルがある」「ビルドが通った」のような安い確認で進め、外れたときだけモデルを呼び直す。
```

## 1. prompt chain（短い例）

```toon
blocks[1]:
  - type: stepper
    label: 3 段のチェーン
    steps[3]: 下書きを作る,要約する,日本語に整える
```

各段の出力が、次の段の入力になります。

実例は [腎臓のろ過と再吸収](https://github.com/myon-bioinformatics/myon-bioinformatics.github.io/blob/main/docs/nephron-filtration.md) の 2 段です。糸球体で 180 L をろ過し、尿細管で必要なものだけを回収する流れが、そのまま「ろ過 → 再吸収」のチェーンです。

## 2. evaluation loop（短い例）

```toon
diagram:
  title: 合格するまで書き直す
  layout: strip
  nodes[4]{id,label,icon,shape,tone}:
    write,書く,✍️,"",accent
    score,採点する,📏,"",neutral
    ok,合格？,"",decision,warning
    done,終わり,✓,"",success
  rows[4]:
    - [1]: write
    - [1]: score
    - [1]: ok
    - [1]: done
  edges[4]{source,target,label,return,limit}:
    write,score,"","",""
    score,ok,"","",""
    ok,done,はい,"",""
    ok,write,いいえ・直す,true,3
```

評価ループでは案を todo / doing / done に分け、基準を満たした案だけを `done` にします。腎臓のノートでは、混合のみ・半分が遅延・すべて遅延という3条件を同じ観測時刻で比較できます。

## 3. human confirmation（短い例）

```toon
diagram:
  title: 送る前に人が確かめる
  layout: strip
  nodes[3]{id,label,icon,tone}:
    draft,下書き,📝,accent
    check,人が確認,👤,info
    send,送信,✓,success
  rows[3]:
    - [1]: draft
    - [1]: check
    - [1]: send
  edges[3]{source,target,label,return}:
    draft,check,"",""
    check,send,承認,""
    check,draft,却下,true
```

外へ出る操作（送信・投稿・削除・購入）の手前に 1 か所だけ置きます。確認の前までは、何度やり直しても外には影響しません。

## 4. HarnessMM（決まった手順はグラフに残し、外れたときだけモデル）

HarnessMinusMinus の略です。道具を使うたびにモデルへ聞き直すのをやめ、トークンを減らします（[技術報告](https://arxiv.org/pdf/2610.32813)・[コード](https://github.com/microsoft/HarnessMinusMinus)）。

```toon
graph:
  nodes[5]: plan,step,check,next,model
  edges[5]:
    - [2]: plan,step
    - [2]: step,check
    - [2]: check,next
    - [2]: check,model
    - [2]: model,step
  positions:
    plan[2]: 0,1
    step[2]: 1.5,1
    check[2]: 3,1
    next[2]: 4.5,1
    model[2]: 3,2
  node_labels:
    plan: 計画
    step: 実行
    check: 確認
    next: 次へ
    model: モデル
  edge_labels[5]: グラフに書く,安い確認,通過,外れた,書き直す
  directed: true
  margin:
    l: 72
    r: 72
    t: 64
    b: 64
  title: HarnessMM の流れ
```

- モデルが決めた操作と引数を、グラフのノードとして残す。例えば「ファイルを書く → ビルド → テスト」をまとめて決めておく。
- 「必要なファイルがある」「ビルドが通った」は、実際の結果だけで判定できるので、モデルを呼ばない。
- 確認が外れたら、残りの手順は捨ててモデルに戻す。モデルは新しいグラフを書ける（1つの仕事で何枚になってもよい）。

### 腎臓の 2 段と同じ最適化

| | ネフロン | HarnessMM |
| --- | --- | --- |
| 最初に大量にさばく | 糸球体で 180 L をろ過する | 決まった手順をまとめてグラフにする |
| 変わらないものは通す | 水 99%・糖 100% は再吸収して戻す | 確認が通ったノードは進める |
| 変わったものだけ重く扱う | 尿素など、残ったものを尿へ出す | 確認が外れたときだけモデルを呼ぶ |

どちらも「何かが変わったときだけ、重い計算をする」という同じ最適化です。

:::details ℹ️ 確認していないこと
HarnessMM の説明は技術報告の要約です。コードは動かしておらず、報告にある削減の割合も確かめていません。腎臓との対応は、このページで付けたたとえです。
:::

```toon
blocks[1]:
  - type: pager
    next: 📖 エージェント開発の用語集
    next_href: "https://myon-bioinformatics.github.io/tools/#better-than-word?edit=agent-terms-glossary"
```
