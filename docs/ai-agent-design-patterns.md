# 🤖 AI エージェントの設計パターン（チェーン・評価ループ・人の確認・HarnessMM）

どれも「効果の名前で頼む」ための型です。名前を決めておけば、指示は短くなり、何が起きるかも読み取れます。同じ発想の例は [会話シーンの演出名ノート](https://github.com/myon-bioinformatics/myon-bioinformatics.github.io/blob/main/docs/chat-scene-staging.md) にもあります（「話していない人を半分の明るさにする」を名前で頼む）。

## 名前 → 起きること

**prompt chain**
: 仕事を段に分け、前の段の出力を次の段の入力にする。1 回の指示が短くなり、段ごとに途中の結果を確認できる。

**evaluation loop**
: 出力を基準で採点し、合格するまで書き直す。基準を超えた時点で止まる。回数の上限も置く。

**human confirmation**
: 送信・削除のように外へ出る操作の直前で止め、人が内容を見て承認してから実行する。

**HarnessMM**
: 最初に 1 回だけ計画をグラフにする。進行は「ファイルがある」「テストが通った」のような安い確認で進め、新しいことが起きたときだけモデルを呼ぶ。

## 1. prompt chain（短い例）

```text
下書きを作る  ->  要約する  ->  日本語に整える
 (段 1)           (段 2)         (段 3)
各段の出力が、次の段の入力になる
```

実例は [腎臓のろ過と再吸収](https://github.com/myon-bioinformatics/myon-bioinformatics.github.io/blob/main/docs/nephron-filtration.md) の 2 段です。糸球体で 180 L をろ過し、尿細管で必要なものだけを回収する流れが、そのまま「ろ過 → 再吸収」のチェーンです。

```dragowing-figure
{
  "kind": "graph",
  "args": {
    "nodes": ["blood", "glom", "tubule", "reabs", "urine"],
    "edges": [["blood", "glom"], ["glom", "tubule"], ["tubule", "reabs"], ["tubule", "urine"]],
    "positions": {"blood": [0, 1], "glom": [1.5, 1], "tubule": [3, 0], "reabs": [4.5, 1], "urine": [4.5, 0]},
    "node_labels": {
      "blood": "血管 (血液)",
      "glom": "糸球体 (180L/日)",
      "tubule": "尿細管",
      "reabs": "血液へ回収",
      "urine": "尿 (1〜2L/日)"
    },
    "edge_labels": ["圧送", "ろ過", "水99%・糖100%", "尿素排出"],
    "directed": true,
    "margin": {"l": 72, "r": 72, "t": 64, "b": 64},
    "title": "ネフロンのろ過と再吸収フロー"
  }
}
```

## 2. evaluation loop（短い例）

```text
書く -> 採点する -> 合格?  -- はい --> 終わり
                     |
                    いいえ -> 直して書く（最大 3 回）
```

腎臓のノートのチェックリスト（todo / doing / done）は、案を基準で仕分ける評価の形です。基準を満たした案だけが `done` になります。

```ascii-figure
{
  "schema": "ascii-artist-figure/1",
  "kind": "checklist",
  "data": {
    "title": "尿素(MW60) と 糖(MW180) の仕分け",
    "sections": [{
      "heading": "方式ごとの結果",
      "items": [
        {"label": "網（尿素を通す目）", "state": "todo", "note": "より大きい糖や水まで一緒に流出してしまう。"},
        {"label": "網（糖を止める目）", "state": "doing", "note": "糖は守れるが、尿素が抜けず目詰まりする。"},
        {"label": "腎臓（180Lろ過 → 99%再吸収）", "state": "done", "note": "血球・たんぱく質を残し、糖100%と水99%を回収して尿1〜2Lにする。"}
      ]
    }]
  }
}
```

## 3. human confirmation（短い例）

```text
下書き -> 人が確認 -- 承認 --> 送信
              |
              +-- 却下 --> 下書きに戻す
```

外へ出る操作（送信・投稿・削除・購入）の手前に 1 か所だけ置きます。確認の前までは、何度やり直しても外には影響しません。

## 4. HarnessMM（計画は 1 回、モデルは新しいことが起きたときだけ）

```dragowing-figure
{
  "kind": "graph",
  "args": {
    "nodes": ["plan", "step", "check", "next", "model"],
    "edges": [["plan", "step"], ["step", "check"], ["check", "next"], ["check", "model"], ["model", "step"]],
    "positions": {"plan": [0, 1], "step": [1.5, 1], "check": [3, 1], "next": [4.5, 1], "model": [3, 2]},
    "node_labels": {"plan": "計画", "step": "実行", "check": "確認", "next": "次へ", "model": "モデル"},
    "edge_labels": ["1回だけ", "安い確認", "通過", "想定外", "再実行"],
    "directed": true,
    "margin": {"l": 72, "r": 72, "t": 64, "b": 64},
    "title": "HarnessMM の流れ"
  }
}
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

HarnessMM の説明は、このパターンについての説明を要約したものです。公開された出典は確認できておらず、実装も確認していません。
