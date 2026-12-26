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
      🗺️,HarnessMM,最初に 1 回だけ計画をグラフにする。進行は「ファイルがある」「テストが通った」のような安い確認で進め、新しいことが起きたときだけモデルを呼ぶ。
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

```text
書く -> 採点する -> 合格?  -- はい --> 終わり
                     |
                    いいえ -> 直して書く（最大 3 回）
```

評価ループでは案を todo / doing / done に分け、基準を満たした案だけを `done` にします。腎臓のノートでは、混合のみ・半分が遅延・すべて遅延という3条件を同じ観測時刻で比較できます。図と条件は参照先の原稿を正本とし、ここには複製しません。

## 3. human confirmation（短い例）

```text
下書き -> 人が確認 -- 承認 --> 送信
              |
              +-- 却下 --> 下書きに戻す
```

外へ出る操作（送信・投稿・削除・購入）の手前に 1 か所だけ置きます。確認の前までは、何度やり直しても外には影響しません。

## 4. HarnessMM（計画は 1 回、モデルは新しいことが起きたときだけ）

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
  edge_labels[5]: 1回だけ,安い確認,通過,想定外,再実行
  directed: true
  margin:
    l: 72
    r: 72
    t: 64
    b: 64
  title: HarnessMM の流れ
```

- 計画はグラフとして最初に 1 回つくり、以降は作り直さない。
- 「ファイルがある」「テストが通った」はプログラムだけで判定できるので、モデルを呼ばない。
- 想定外のこと（テスト失敗・ファイルがない）が起きたノードだけ、モデルに渡す。

### 腎臓の 2 段と同じ最適化

| | ネフロン | HarnessMM |
| --- | --- | --- |
| 最初に大量にさばく | 糸球体で 180 L をろ過する | 計画を 1 回つくる |
| 変わらないものは通す | 水 99%・糖 100% は再吸収して戻す | 確認が通ったノードは進める |
| 変わったものだけ重く扱う | 尿素など、残ったものを尿へ出す | 想定外のノードだけモデルを呼ぶ |

どちらも「何かが変わったときだけ、重い計算をする」という同じ最適化です。

## 確認していないこと

HarnessMM の説明は、このパターンについての説明を要約したものです。公開された出典は確認できておらず、実装も確認していません。論文は次の欄から探せます。

```toon
blocks[1]:
  - type: search
    label: 🎓 Google Scholar で探す
    action: "https://scholar.google.com/scholar"
    name: q
    value: HarnessMM
```

```toon
blocks[1]:
  - type: pager
    next: 📖 エージェント開発の用語集
    next_href: "https://myon-bioinformatics.github.io/tools/#better-than-word?edit=agent-terms-glossary"
```
